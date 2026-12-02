import assert from 'node:assert/strict';
import { mkdtemp, readFile, readdir, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { WorkflowDatabase } from './database.js';
import { databaseObjects, executeSqliteQuery } from './sqlite-query.js';
import { loadGraph, saveGraph } from './workflow-store.js';
import { createWorkflow, selectWorkflow } from './workflow-workspaces.js';
import { attachWorkflow, closeSqlite, openSqlite, readCatalog, sqlAll, sqlExec, sqlRun, workflowDirectory, workflowFile, workflowSchemaName } from './workflow-databases.js';

test('attached databases qualify repeated table names, join across files, and stay read-only', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix attached-'));
  const file = path.join(directory, 'workflow.db');
  const database = await WorkflowDatabase.open(file);
  try {
    await database.createRun('main.xlsx');
    await database.run('INSERT INTO work_items (id,title,description_html) VALUES (?,?,?)', [101, 'Payment', 'https://figma.com/design/ABC/Payment']);
    const second = await createWorkflow(database, 'figma flow');
    await database.createRun('second.xlsx');
    const catalog = await readCatalog(file);
    assert.deepEqual(catalog.workflows.map(workflow => workflow.schema_name).sort(), ['figma_flow', 'main_workflow']);
    const objects = await databaseObjects(file);
    assert.equal(objects.filter(object => object.name === 'workflow_runs').length, 2);
    assert.equal(objects.find(object => object.name === 'work_items')?.schema, 'main_workflow');
    assert.equal(objects.find(object => object.name === 'workflow_runs' && object.default)?.schema, 'figma_flow');
    assert.equal(objects.some(object => ['settings', 'node_configs', 'matrix_catalog', 'sync_state', 'workflows'].includes(object.name)), false);
    const query = (sql: string, parameters: unknown[] = []) => executeSqliteQuery(file, { queries: [{ name: 'data', sql, parameters }] });
    const joined = await query('SELECT a.source_file AS original, b.source_file AS second FROM main_workflow.workflow_runs a JOIN figma_flow.workflow_runs b ON a.id = b.id');
    assert.deepEqual(joined.tables[0].rows, [{ original: 'main.xlsx', second: 'second.xlsx' }]);
    assert.deepEqual((await query('SELECT source_file FROM workflow_runs')).tables[0].rows, [{ source_file: 'second.xlsx' }]);
    assert.equal((await query('SELECT * FROM "main_workflow"."figma_links" WHERE occurrence_count = ?', [1])).tables[0].rows.length, 1);
    assert.deepEqual((await query('SELECT f.url,w.title FROM main_workflow.figma_links f JOIN main_workflow.work_items w ON w.id = 101')).tables[0].rows,
      [{ url: 'https://figma.com/design/ABC/Payment', title: 'Payment' }]);
    assert.equal((await query('SELECT title FROM (SELECT * FROM main_workflow.work_items) AS data')).tables[0].rows[0].title, 'Payment');
    await assert.rejects(query('SELECT * FROM figma_flow.node_configs'), /not queryable/);
    await assert.rejects(query('SELECT * FROM catalog.settings'), /not queryable/);
    await assert.rejects(query('SELECT * FROM unknown.work_items'), /not queryable/);
    await assert.rejects(query('DELETE FROM main_workflow.work_items'), /read-only/);
    await assert.rejects(query("ATTACH DATABASE 'other.db' AS other"));
    const readonly = await openSqlite(':memory:');
    try {
      await attachWorkflow(readonly, file, catalog.workflows.find(workflow => workflow.id === 'main')!, true);
      await assert.rejects(sqlRun(readonly, 'DELETE FROM main_workflow.work_items'), /readonly/);
    } finally { await closeSqlite(readonly); }
    await database.run('UPDATE work_items SET title=? WHERE id=101', ['Updated through shared attachment']);
    await selectWorkflow(database, 'main');
    assert.equal((await database.get<{ title: string }>('SELECT title FROM work_items WHERE id=101'))?.title, 'Updated through shared attachment');
    await selectWorkflow(database, second);
    assert.equal((await query('SELECT title FROM main_workflow.work_items')).tables[0].rows[0].title, 'Updated through shared attachment');
    const physical = await openSqlite(file, true);
    try {
      assert.deepEqual((await sqlAll<{ name: string }>(physical, "SELECT name FROM sqlite_schema WHERE type='table' ORDER BY name")).map(row => row.name), ['matrix_catalog', 'settings', 'workflows']);
    } finally { await closeSqlite(physical); }
  } finally { await database.close(); await rm(directory, { recursive: true, force: true }); }
});

test('workflow aliases handle punctuation, reserved names, and duplicate names', async () => {
  assert.equal(workflowSchemaName('Main workflow', 'main', []), 'main_workflow');
  assert.equal(workflowSchemaName('123 / Test', 'first', []), 'workflow_123_test');
  assert.equal(workflowSchemaName('main', 'first', []), 'workflow_main');
  assert.match(workflowSchemaName('Figma flow', 'second', ['figma_flow']), /^figma_flow_[a-f0-9]{12}$/);
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-alias-'));
  const file = path.join(directory, 'workflow.db');
  const first = await WorkflowDatabase.open(file);
  const second = await WorkflowDatabase.open(file);
  try {
    await loadGraph(first);
    await Promise.all([createWorkflow(first, 'Same / name'), createWorkflow(second, 'Same / name')]);
    const catalog = await readCatalog(file);
    assert.equal(catalog.workflows.length, 3);
    assert.equal(new Set(catalog.workflows.map(workflow => workflow.schema_name)).size, 3);
    for (const workflow of catalog.workflows) assert.equal((await readFile(workflowFile(file, workflow))).subarray(0, 15).toString(), 'SQLite format 3');
  } finally { await first.close(); await second.close(); await rm(directory, { recursive: true, force: true }); }
});

test('legacy migration backs up all data, partitions rows, and restores both editor states', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-migration-'));
  const templatePath = path.join(directory, 'template.db');
  const template = await WorkflowDatabase.open(templatePath);
  const definitions = await template.all<{ sql: string }>("SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY rowid");
  await template.close();
  const file = path.join(directory, 'legacy.db');
  const legacy = await openSqlite(file);
  const graphA = { version: 1 as const, nodes: [{ id: 'a', type: 'query-sqlite', label: 'Main query' }], edges: [] };
  const graphB = { version: 1 as const, nodes: [{ id: 'b', type: 'query-sqlite', label: 'Figma query' }], edges: [] };
  const query = { queries: [{ name: 'links', sql: 'SELECT * FROM figma_links' }] };
  const stateA = { graph: graphA, configs: { a: query }, positions: { a: { x: 10, y: 20 } }, edits: [], cursor: '0' };
  try {
    for (const definition of definitions) await sqlExec(legacy, definition.sql);
    await sqlExec(legacy, 'CREATE TABLE workflows (id TEXT PRIMARY KEY, name TEXT NOT NULL, state_json TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)');
    await sqlRun(legacy, 'INSERT INTO workflows VALUES (?,?,?,?,?)', ['main', 'Main workflow', JSON.stringify(stateA), '1', '1']);
    await sqlRun(legacy, 'INSERT INTO workflows VALUES (?,?,?,?,?)', ['second', 'figma flow', JSON.stringify({ ...stateA, graph: { version: 1, nodes: [], edges: [] } }), '2', '2']);
    await sqlRun(legacy, "INSERT INTO sync_state VALUES ('workspace:active','second')");
    await sqlRun(legacy, "INSERT INTO sync_state VALUES ('workflow:graph:v1',?)", [JSON.stringify(graphB)]);
    await sqlRun(legacy, "INSERT INTO sync_state VALUES ('auth-test','retained')");
    await sqlRun(legacy, 'INSERT INTO node_configs VALUES (?,?,?)', ['b', JSON.stringify(query), 'now']);
    await sqlRun(legacy, 'INSERT INTO node_positions VALUES (?,?,?)', ['b', 30, 40]);
    await sqlRun(legacy, 'INSERT INTO workflow_runs VALUES (?,?,?,?)', [1, 'main.xlsx', 'now', 'main']);
    await sqlRun(legacy, 'INSERT INTO workflow_runs VALUES (?,?,?,?)', [2, 'second.xlsx', 'now', 'second']);
    await sqlRun(legacy, 'INSERT INTO worksheets (run_id,worksheet_name,row_count) VALUES (?,?,?)', [1, 'Main', 5]);
    await sqlRun(legacy, 'INSERT INTO worksheets (run_id,worksheet_name,row_count) VALUES (?,?,?)', [2, 'Secondary', 3]);
    await sqlRun(legacy, 'INSERT INTO work_items (id,title,description_html) VALUES (?,?,?)', [101, 'Payment', 'https://figma.com/design/ABC/Payment']);
    await sqlRun(legacy, 'INSERT INTO json_documents(id,run_id,node_id,schema_json,payload_json) VALUES (?,?,?,?,?)', [7, 2, 'b', '{}', '{"hello":"world"}']);
    await sqlRun(legacy, 'INSERT INTO json_values(id,document_id,path,property_name,kind,string_value) VALUES (?,?,?,?,?,?)', [11, 7, '/hello', 'hello', 'string', 'world']);
    await sqlExec(legacy, 'CREATE TABLE custom_data (id INTEGER PRIMARY KEY, value TEXT); CREATE VIEW public_titles AS SELECT title FROM work_items');
    await sqlRun(legacy, 'INSERT INTO custom_data VALUES (?,?)', [1, 'custom retained']);
    await sqlRun(legacy, "INSERT INTO code_artifacts (id,file_path) VALUES (500,'deleted')");
    await sqlRun(legacy, 'DELETE FROM code_artifacts');
  } finally { await closeSqlite(legacy); }
  let migrated: WorkflowDatabase | undefined;
  try {
    migrated = await WorkflowDatabase.open(file);
    assert.equal(await migrated.activeWorkflowId(), 'second');
    assert.deepEqual(await loadGraph(migrated), graphB);
    assert.deepEqual(await migrated.getNodeConfigs(), { b: query });
    assert.deepEqual(await migrated.getNodePositions(), { b: { x: 30, y: 40 } });
    assert.equal(await migrated.getSyncState('auth-test'), 'retained');
    assert.equal((await migrated.get<{ n: number }>('SELECT count(*) AS n FROM json_values'))?.n, 1);
    await selectWorkflow(migrated, 'main');
    assert.deepEqual(await loadGraph(migrated), graphA);
    assert.deepEqual(await migrated.getNodeConfigs(), { a: query });
    assert.deepEqual(await migrated.getNodePositions(), stateA.positions);
    assert.equal(await migrated.run("INSERT INTO code_artifacts (file_path) VALUES ('new')"), 501);
    assert.equal((await migrated.get<{ n: number }>('SELECT count(*) AS n FROM json_values'))?.n, 0);
    const catalog = await readCatalog(file);
    const data = await executeSqliteQuery(file, { queries: [
      { name: 'rows', sql: 'SELECT a.worksheet_name AS original,b.worksheet_name AS second FROM main_workflow.worksheets a JOIN figma_flow.worksheets b ON 1 = 1' },
      { name: 'custom', sql: 'SELECT * FROM main_workflow.custom_data' },
    ] });
    assert.deepEqual(data.tables[0].rows, [{ original: 'Main', second: 'Secondary' }]);
    assert.deepEqual(data.tables[1].rows, [{ id: 1, value: 'custom retained' }]);
    const audit = JSON.parse(await readFile(path.join(workflowDirectory(file), 'migration.json'), 'utf8'));
    assert.ok(audit.backup);
    const backup = await openSqlite(audit.backup, true);
    try {
      assert.equal((await sqlAll<{ n: number }>(backup, 'SELECT count(*) AS n FROM workflow_runs'))[0].n, 2);
      assert.equal((await sqlAll<{ n: number }>(backup, 'SELECT count(*) AS n FROM workflows'))[0].n, 2);
    } finally { await closeSqlite(backup); }
    await saveGraph(migrated, { ...graphA, nodes: [{ ...graphA.nodes[0], label: 'Changed after migration' }] });
    await migrated.close(); migrated = undefined;
    migrated = await WorkflowDatabase.open(file);
    assert.equal((await loadGraph(migrated)).nodes[0].label, 'Changed after migration');
    assert.deepEqual((await readCatalog(file)).workflows, catalog.workflows);
    assert.equal((await readdir(directory)).filter(name => name.includes('.bak')).length, 1);
    await selectWorkflow(migrated, 'second');
    assert.deepEqual(await loadGraph(migrated), graphB);
    assert.equal((await executeSqliteQuery(file, { queries: [{ name: 'figma', sql: 'SELECT * FROM main_workflow.figma_links' }] })).tables[0].rows.length, 1);
  } finally { if (migrated) await migrated.close(); await rm(directory, { recursive: true, force: true }); }
});
