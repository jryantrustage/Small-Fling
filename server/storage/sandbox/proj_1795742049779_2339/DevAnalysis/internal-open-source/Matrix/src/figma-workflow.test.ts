import assert from 'node:assert/strict';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import XLSX from 'xlsx';
import { loadFigmaConfig, loadEntraConfig } from './config.js';
import { WorkflowDatabase } from './database.js';
import { compileFigmaAst } from './figma-service.js';
import { executeFigmaNode } from './figma-workflow.js';
import { latestArtifact, saveGraph } from './workflow-store.js';
import { runWorkflow } from './workflow-runner.js';
import { discoverFigmaUrls } from './workflow-values.js';

test('loads exact requested credential names and preserves explicit provider configuration', () => {
  assert.equal(loadFigmaConfig({ FIGMA_PERSONAL_ACCESS_TOKEN: ' requested-token ', FIGMA_PAT: 'legacy' }).personalAccessToken, 'requested-token');
  assert.deepEqual(loadEntraConfig({ ADO_CLIENT_ID: ' client ', ADO_TENANT_ID: 'tenant', ADO_SCOPE: 'scope' }), { clientId: 'client', tenantId: 'tenant', scope: 'scope' });
  assert.throws(() => loadEntraConfig({ ADO_CLIENT_ID: 'client' }), /ADO_SCOPE/);
});
test('compiles required Field: Type - Label syntax and explicit layout/corner metadata', () => {
  const ast = compileFigmaAst({ id: '1:1', type: 'DOCUMENT', name: 'Root', children: [
    { id: '1:2', type: 'FRAME', name: 'Step: Apply', children: [
      { id: '1:3', type: 'FRAME', name: 'Section: Contact', layoutMode: 'HORIZONTAL', children: [
        { id: '1:4', type: 'INSTANCE', name: 'Field: Text - First name [required]', cornerRadius: 8, componentProperties: { Type: { value: 'Input' } }, children: [] },
      ] },
    ] },
  ] }, { '1:3': { layoutColumns: 2 } });
  const section = ast.steps[0].sections[0];
  assert.equal(section.label, 'Contact');
  assert.deepEqual(section.metadata.layout, { mode: 'HORIZONTAL', columns: 2 });
  assert.equal(section.fields[0].label, 'First name');
  assert.equal(section.fields[0].fieldType, 'Text');
  assert.equal(section.fields[0].required, true);
  assert.equal(section.fields[0].metadata.cornerRadius, 8);
});
test('Figma executor discovers workbook hyperlinks, processes batches, and persists into the same workflow run', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-figma-workflow-'));
  const databasePath = path.join(directory, 'test.db');
  const database = await WorkflowDatabase.open(databasePath);
  const oldPat = process.env.FIGMA_PERSONAL_ACCESS_TOKEN;
  const oldOAuth = [process.env.FIGMA_CLIENT_ID, process.env.FIGMA_CLIENT_SECRET, process.env.FIGMA_REDIRECT_URI];
  const originalFetch = globalThis.fetch;
  process.env.FIGMA_PERSONAL_ACCESS_TOKEN = 'test-only-pat';
  delete process.env.FIGMA_CLIENT_ID;
  delete process.env.FIGMA_CLIENT_SECRET;
  delete process.env.FIGMA_REDIRECT_URI;
  const calls: string[] = [];
  globalThis.fetch = async (input, init) => {
    const url = String(input);
    calls.push(url);
    assert.match(url, /^https:\/\/api\.figma\.com\/v1\/files\//);
    assert.equal(new Headers(init?.headers).get('X-Figma-Token'), 'test-only-pat');
    return new Response(JSON.stringify({ name: 'Test design', document: { id: '1:1', name: 'Step: Apply', type: 'FRAME', children: [{ id: '1:2', type: 'FRAME', name: 'Section: Contact', children: [{ id: '1:3', type: 'INSTANCE', name: 'Field: Text - First name (optional)' }] }] } }), { status: 200, headers: { 'Content-Type': 'application/json' } });
  };
  try {
    const book = XLSX.utils.book_new();
    const sheet = XLSX.utils.aoa_to_sheet([['Scenario', 'Design'], ['Collect routing number', 'Design link']]);
    sheet.B2.l = { Target: 'https://www.figma.com/design/ABC/Test' };
    XLSX.utils.book_append_sheet(book, sheet, 'Stories');
    XLSX.writeFile(book, path.join(directory, 'test.xlsx'));
    await saveGraph(database, {
      version: 1,
      nodes: [{ id: 'source', type: 'convert-workbook-to-json', label: 'Workbook' }, { id: 'figma', type: 'convert-figma-to-json', label: 'Figma' }, { id: 'persist', type: 'persist-json', label: 'Persist' }],
      edges: [{ id: 'sf', source: 'source', sourcePort: 'output', target: 'figma', targetPort: 'data' }, { id: 'fp', source: 'figma', sourcePort: 'output', target: 'persist', targetPort: 'data' }],
    });
    await database.saveNodeConfig('source', { selectedFile: 'test.xlsx', selectedSheet: 'Stories', selectedColumns: [2], rowStart: 2 });
    await database.saveNodeConfig('figma', { batchAll: true, annotations: { '1:2': { layoutColumns: 1 } } });
    const { runId } = await runWorkflow(database, { workbookPath: '', inputDir: directory, jsonPath: path.join(directory, 'output.json'), mediaPath: directory, maxPhrases: 0, skipAzure: true, useEntraAuth: false, syncContent: false }, { onNodeState: () => {} });
    assert.equal(calls.length, 1);
    const output = await latestArtifact(database, 'figma');
    assert.equal(output?.runId, runId);
    assert.match(JSON.stringify(output?.data), /First name/);
    assert.deepEqual(discoverFigmaUrls((await latestArtifact(database, 'source'))?.data), ['https://www.figma.com/design/ABC/Test']);
    assert.deepEqual((await latestArtifact(database, 'persist'))?.data, output?.data);
    const docs = await database.all<{ run_id: number; node_id: string }>('SELECT run_id,node_id FROM json_documents');
    assert.deepEqual(docs.map((doc) => doc.run_id), [runId, runId]);
    await assert.rejects(executeFigmaNode(databasePath, runId, 'figma', { selectedUrls: ['https://figma.com/design/REMOVED/Test'] }, []), /no longer present/);
    const batch = await executeFigmaNode(databasePath, runId, 'figma', { batchAll: true }, ['https://figma.com/design/ONE/Test', 'https://figma.com/design/TWO/Test']);
    assert.equal(batch.length, 2);
    assert.equal(calls.length, 3);
  } finally {
    globalThis.fetch = originalFetch;
    if (oldPat === undefined) delete process.env.FIGMA_PERSONAL_ACCESS_TOKEN; else process.env.FIGMA_PERSONAL_ACCESS_TOKEN = oldPat;
    ['FIGMA_CLIENT_ID', 'FIGMA_CLIENT_SECRET', 'FIGMA_REDIRECT_URI'].forEach((key, index) => { if (oldOAuth[index] === undefined) delete process.env[key]; else process.env[key] = oldOAuth[index]; });
    await database.close();
    await rm(directory, { recursive: true, force: true });
  }
});

test('SQLite rows flow through a per-row Figma branch and aggregate into a multi-sheet Excel workbook', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-figma-rows-'));
  const database = await WorkflowDatabase.open(path.join(directory, 'test.db'));
  const oldPat = process.env.FIGMA_PERSONAL_ACCESS_TOKEN;
  const originalFetch = globalThis.fetch;
  process.env.FIGMA_PERSONAL_ACCESS_TOKEN = 'test-only-pat';
  const calls: string[] = [];
  globalThis.fetch = async input => {
    calls.push(String(input));
    return new Response(JSON.stringify({ name: `Design ${calls.length}`, document: { id: '1:1', name: 'Step: Apply', type: 'FRAME' } }), { status: 200 });
  };
  try {
    for (const [id, key] of [[1, 'ONE'], [2, 'TWO']] as const) await database.run('INSERT INTO work_items (id,title,description_html) VALUES (?,?,?)', [id, `Item ${id}`, `<a href="https://figma.com/design/${key}/Test">Design</a>`]);
    const graph = {
      version: 1,
      nodes: [{ id: 'query', type: 'query-sqlite', label: 'Query' }, { id: 'rows', type: 'for-each-row', label: 'Rows' }, { id: 'figma', type: 'convert-figma-to-json', label: 'Figma' }, { id: 'persist', type: 'persist-json', label: 'Persist' }, { id: 'excel', type: 'export-excel', label: 'Excel' }],
      edges: [
        { id: 'qr', source: 'query', sourcePort: 'output', target: 'rows', targetPort: 'data' },
        { id: 'rf', source: 'rows', sourcePort: 'output', target: 'figma', targetPort: 'data' },
        { id: 'fp', source: 'figma', sourcePort: 'output', target: 'persist', targetPort: 'data' },
        { id: 'pe', source: 'persist', sourcePort: 'output', target: 'excel', targetPort: 'data' },
        { id: 'qe', source: 'query', sourcePort: 'output', target: 'excel', targetPort: 'data' },
      ],
    };
    await saveGraph(database, graph);
    await database.saveNodeConfig('query', { queries: [{ name: 'work_items', sql: 'SELECT CAST(id AS TEXT) AS id,title,description_html FROM work_items ORDER BY id' }] });
    await database.saveNodeConfig('rows', { tableName: 'work_items' });
    await database.saveNodeConfig('figma', { batchAll: true });
    await database.saveNodeConfig('excel', { fileName: 'designs.xlsx', sheets: [
      { table: 'work_items', columns: [{ source: 'id', header: 'ID', type: 'integer' }, { source: 'title', header: 'Title', type: 'text' }] },
      { table: 'Results', sheetName: 'Figma', columns: [{ source: 'fileKey', header: 'File key', type: 'text' }, { source: 'name', header: 'Name', type: 'text' }] },
    ] });
    const options = { workbookPath: '', inputDir: directory, jsonPath: path.join(directory, 'output.json'), mediaPath: directory, maxPhrases: 0, skipAzure: true, useEntraAuth: false, syncContent: false };
    const { runId } = await runWorkflow(database, options, { onNodeState: () => {} });
    assert.equal(calls.length, 2);
    assert.match(calls[0], /ONE/); assert.match(calls[1], /TWO/);
    const persisted = await latestArtifact(database, 'persist');
    assert.equal(persisted?.runId, runId);
    assert.deepEqual((persisted?.data as Array<Array<{ fileKey: string }>>).map(row => row[0].fileKey), ['ONE', 'TWO']);
    const exported = (await latestArtifact(database, 'excel'))?.data as { fileName: string };
    const book = XLSX.readFile(path.join(directory, 'exports', exported.fileName));
    assert.deepEqual(book.SheetNames, ['work_items', 'Figma']);
    assert.equal(book.Sheets.Figma.A3.v, 'TWO');
    await saveGraph(database, { ...graph, nodes: graph.nodes.filter(node => node.id !== 'excel'), edges: graph.edges.filter(edge => edge.target !== 'excel') });
    await database.saveNodeConfig('figma', { selectedUrls: ['https://figma.com/design/ONE/Test'] });
    await runWorkflow(database, options, { onNodeState: () => {} });
    assert.equal(calls.length, 3);
    assert.deepEqual(((await latestArtifact(database, 'persist'))?.data as unknown[])[1], []);
    await database.saveNodeConfig('query', { queries: [{ name: 'work_items', sql: 'SELECT id,title FROM work_items WHERE id > 99' }] });
    await database.saveNodeConfig('figma', { batchAll: true });
    await runWorkflow(database, options, { onNodeState: () => {} });
    assert.equal(calls.length, 3);
    assert.deepEqual((await latestArtifact(database, 'persist'))?.data, []);
  } finally {
    globalThis.fetch = originalFetch;
    if (oldPat === undefined) delete process.env.FIGMA_PERSONAL_ACCESS_TOKEN; else process.env.FIGMA_PERSONAL_ACCESS_TOKEN = oldPat;
    await database.close(); await rm(directory, { recursive: true, force: true });
  }
});
