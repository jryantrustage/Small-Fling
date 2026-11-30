import assert from 'node:assert/strict';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { WorkflowDatabase } from './database.js';
import { databaseObjects, executeSqliteQuery, nodeDatabaseObjects } from './sqlite-query.js';
import { executeQueryView, queryViewTable, validateQueryViewConfig } from './query-view.js';
import { createWorkflow, selectWorkflow } from './workflow-workspaces.js';

test('ad hoc queries discover data objects, bind parameters, and reject writes and private state', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-query-'));
  const databasePath = path.join(directory, 'test.db');
  const database = await WorkflowDatabase.open(databasePath);
  try {
    await database.run('INSERT INTO work_items (id,title,description_html) VALUES (?,?,?)', [1, 'Test', '<a href="https://figma.com/design/ABC/Test">Design</a>']);
    await database.run('INSERT INTO work_items (id,title) VALUES (?,?)', [2, 'Other']);
    await database.exec('CREATE VIEW public_items AS SELECT id,title FROM work_items; CREATE VIEW private_state AS SELECT * FROM sync_state;');
    const objects = await databaseObjects(databasePath);
    assert.ok(objects.find(object => object.name === 'work_items')?.columns.some(column => column.name === 'description_html'));
    assert.match(objects.find(object => object.name === 'work_items')!.sql, /CREATE TABLE/);
    assert.ok(objects.some(object => object.name === 'public_items'));
    assert.ok(!objects.some(object => ['sync_state', 'private_state', 'workflows'].includes(object.name)));
    const query = (sql: string, parameters: unknown[] = []) => executeSqliteQuery(databasePath, { queries: [{ name: 'work_items', sql, parameters }] });
    const result = await query('SELECT id,title,description_html FROM work_items WHERE id = ?', [1]);
    assert.equal(result.tables[0].rows.length, 1);
    assert.ok((await query('SELECT id,title FROM work_items WHERE id=99')).tables[0].columns.some(column => column.name === 'title'));
    assert.match(String(result.tables[0].rows[0].description_html), /figma/);
    assert.equal((await executeSqliteQuery(databasePath, { maxRows: 1, queries: [{ name: 'all', sql: 'SELECT * FROM work_items' }] })).tables[0].truncated, true);
    await assert.rejects(query('DELETE FROM work_items'), /read-only/);
    await assert.rejects(query('SELECT * FROM sync_state'), /not queryable/);
    await assert.rejects(query('SELECT * FROM work_items; DELETE FROM work_items'), /read-only/);
    await assert.rejects(query('SELECT * FROM private_state'), /not queryable/);
    await assert.rejects(query('SELECT * FROM work_items UNION SELECT key,value,NULL FROM sync_state'), /not queryable/);
    await assert.rejects(query('SELECT 9223372036854775807 AS precise'), /CAST/);
    assert.equal((await query('SELECT CAST(9223372036854775807 AS TEXT) AS precise')).tables[0].rows[0].precise, '9223372036854775807');
    assert.equal((await database.get<{ count: number }>('SELECT count(*) AS count FROM work_items'))?.count, 2);
    const view = await executeQueryView(databasePath, [], { tabName: 'Titles', queries: [{ name: 'items', sql: 'SELECT title FROM work_items' }], filters: [{ column: 'title', operator: 'contains', value: 'test' }] });
    assert.equal(view.tables[0].name, 'Titles');
    assert.deepEqual(view.tables[0].rows, [{ title: 'Test' }]);
    await assert.rejects(executeQueryView(databasePath, [], { queries: [{ name: 'bad', sql: 'DELETE FROM work_items' }] }), /read-only/);
  } finally { await database.close(); await rm(directory, { recursive: true, force: true }); }
});

test('Results views validate headers, group, sort and filter connected tables without mutating input', async () => {
  const input = { tables: [{ name: 'items', columns: [{ name: 'team', type: 'TEXT' }, { name: 'score', type: 'INTEGER' }], rows: [{ team: 'B', score: 3 }, { team: 'A', score: 2 }, { team: 'A', score: 5 }, { team: null, score: 1 }], truncated: true }] };
  const original = JSON.stringify(input);
  const result = queryViewTable(input, { tabName: 'Ranked', headers: [{ column: 'score', header: 'Score' }], groupBy: ['team'], sortBy: [{ column: 'score', direction: 'desc' }], filters: [{ column: 'score', operator: 'gt', value: 1 }] });
  assert.deepEqual(result.rows.map(row => row.score), [5, 2, 3]);
  assert.equal(result.truncated, true);
  assert.equal(JSON.stringify(input), original);
  assert.throws(() => queryViewTable(input, { groupBy: ['missing'] }), /unavailable/);
  assert.throws(() => validateQueryViewConfig({ sortBy: [{ column: 'score', direction: 'invalid' as 'asc' }] }), /Sort/);
  assert.throws(() => validateQueryViewConfig({ filters: [{ column: 'score', operator: 'arbitrary-sql' }] }), /Filters/);
  assert.equal((await executeQueryView('', [input], { source: 'input' })).tables[0].rows.length, 4);
  const decimals = { tables: [{ name: 'decimal', columns: [{ name: 'value', type: 'REAL' }], rows: [{ value: 2.03 }, { value: 2.1 }], truncated: false }] };
  assert.deepEqual(queryViewTable(decimals, { filters: [{ column: 'value', operator: 'gt', value: '2.09' }] }).rows, [{ value: 2.1 }]);
});

test('Figma query source matches the Results tab, refreshes cached edits, and works across workflows', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-figma-query-'));
  const databasePath = path.join(directory, 'test.db');
  const database = await WorkflowDatabase.open(databasePath);
  const firstUrl = 'https://www.figma.com/design/ABC/Payment?node-id=1&t=test';
  const secondUrl = 'https://figma.com/file/XYZ/Other';
  const query = (sql = 'SELECT * FROM figma_links', parameters: unknown[] = []) =>
    executeSqliteQuery(databasePath, { queries: [{ name: 'figma_links', sql, parameters }] });
  try {
    await database.createRun('requirements.xlsx');
    await database.run('INSERT INTO work_items (id,title,url,description_html) VALUES (?,?,?,?)', [
      101, 'Payment', 'https://example.test/101',
      `<a href="${firstUrl.replace('&', '&amp;')}">Design</a> ${firstUrl}). https://figma.com.evil.test/not-figma`,
    ]);
    await database.run('INSERT INTO work_items (id,title,description_html) VALUES (?,?,?)', [
      102, 'Other', `${firstUrl} ${secondUrl}`,
    ]);
    await database.run('INSERT INTO work_items (id,title,description_html,is_deleted) VALUES (?,?,?,1)', [103, 'Deleted', secondUrl]);
    await database.run('INSERT INTO work_items (id,title) VALUES (?,?)', [104, 'No description']);
    const schema = await database.all('SELECT name,sql FROM sqlite_schema ORDER BY name');
    const objects = await databaseObjects(databasePath);
    const derived = objects.find(object => object.name === 'figma_links');
    assert.deepEqual(derived?.columns.map(column => column.name), ['url', 'work_item_ids', 'work_item_titles', 'work_item_urls', 'occurrence_count']);
    assert.equal(derived?.columns[4].type, 'INTEGER');
    assert.ok(nodeDatabaseObjects('query-sqlite', { queries: [{ sql: 'SELECT * FROM figma_links' }] }, objects).some(object => object.name === 'figma_links'));
    const summary = await database.getLatestRunSummary();
    const result = await query();
    assert.equal(result.tables[0].rows.length, 2);
    assert.deepEqual(result.tables[0].rows, summary.figmaLinks.map(row => ({
      ...row, work_item_ids: JSON.stringify(row.work_item_ids),
      work_item_titles: JSON.stringify(row.work_item_titles), work_item_urls: JSON.stringify(row.work_item_urls),
    })));
    const payment = result.tables[0].rows.find(row => row.url === firstUrl)!;
    assert.equal(payment.occurrence_count, 3);
    assert.equal(payment.work_item_ids, '[101,102]');
    assert.equal(payment.work_item_urls, '["https://example.test/101",""]');
    assert.equal((await query('SELECT url FROM figma_links WHERE url = ?', [firstUrl])).tables[0].rows.length, 1);
    const multiple = await executeSqliteQuery(databasePath, { maxRows: 1, queries: [
      { name: 'links', sql: 'SELECT * FROM figma_links' },
      { name: 'joined', sql: 'SELECT f.url, w.title FROM figma_links f JOIN work_items w ON w.id = 101 WHERE f.occurrence_count = 3' },
    ] });
    assert.equal(multiple.tables[0].truncated, true);
    assert.equal(multiple.tables[1].rows[0].title, 'Payment');
    const figmaWorkflow = await createWorkflow(database, 'figma flow');
    assert.equal((await database.getLatestRunSummary()).run, undefined);
    assert.deepEqual((await query()).tables, result.tables);
    await database.createRun('figma workflow');
    assert.deepEqual((await database.getLatestRunSummary()).figmaLinks, summary.figmaLinks);
    const view = await executeQueryView(databasePath, [], { tabName: 'Figma links', queries: [{ name: 'links', sql: 'SELECT * FROM figma_links' }] });
    assert.deepEqual(view.tables[0].rows, result.tables[0].rows);
    await selectWorkflow(database, 'main');
    assert.deepEqual((await query()).tables, result.tables);
    await selectWorkflow(database, figmaWorkflow);
    await database.run('UPDATE work_items SET description_html = NULL WHERE id = 101');
    assert.equal((await query()).tables[0].rows.find(row => row.url === firstUrl)?.occurrence_count, 1);
    await database.run('UPDATE work_items SET is_deleted = 1 WHERE id = 102');
    const empty = await query();
    assert.deepEqual(empty.tables[0].rows, []);
    assert.deepEqual(empty.tables[0].columns, result.tables[0].columns);
    await assert.rejects(query('DELETE FROM figma_links'), /read-only/);
    assert.deepEqual(await database.all('SELECT name,sql FROM main_workflow.sqlite_schema ORDER BY name'), schema);
  } finally { await database.close(); await rm(directory, { recursive: true, force: true }); }
});