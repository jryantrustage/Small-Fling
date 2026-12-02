import assert from 'node:assert/strict';
import express from 'express';
import { createServer } from 'node:http';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { createServer as createViteServer, loadConfigFromFile } from 'vite';
import XLSX from 'xlsx';
import { WorkflowDatabase } from './database.js';
import { registerWorkflowRoutes, resolveNodeContext } from './workflow-routes.js';
import { saveGraph } from './workflow-store.js';
import { validateDataNodeConfig, type WorkflowGraph } from './workflow-model.js';

test('connected metadata reflects saved column/row changes immediately and graph survives reload', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-api-'));
  const databasePath = path.join(directory, 'workflow.db');
  const file = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(file, XLSX.utils.aoa_to_sheet([['Product', 'Link', 'Scenario'], ['One', 'https://figma.com/design/ABC/example', 'Collect routing number'], ['Two', '', 'Voice signature']]), 'Stories');
  XLSX.writeFile(file, path.join(directory, 'sample.xlsx'));
  const graph: WorkflowGraph = { version: 1, nodes: [{ id: 'c', type: 'convert-workbook-to-json', label: 'c' }, { id: 'p', type: 'persist-json', label: 'p' }], edges: [{ id: 'cp', source: 'c', sourcePort: 'output', target: 'p', targetPort: 'data' }] };
  let database = await WorkflowDatabase.open(databasePath);
  await saveGraph(database, graph);
  await database.saveNodeConfig('c', { selectedFile: 'sample.xlsx', selectedSheet: 'Stories', selectedColumns: [2, 3], rowStart: 2, rowEnd: 2 });
  await database.close();
  const app = express();
  app.use(express.json());
  let running = false;
  registerWorkflowRoutes(app, databasePath, directory, () => running);
  app.use((error: Error, _req: express.Request, res: express.Response, _next: express.NextFunction) => res.status(400).json({ error: error.message }));
  const server = createServer(app);
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const address = server.address();
  assert.ok(address && typeof address !== 'string');
  const base = `http://127.0.0.1:${address.port}`;
  try {
    let response = await fetch(`${base}/api/nodes/p/context`);
    assert.equal(response.status, 200);
    let context = await response.json();
    assert.deepEqual(context.inputs[0].artifact.data.worksheets[0].metadata.columns.map((column: { label: string }) => column.label), ['Link', 'Scenario']);
    assert.equal(context.inputs[0].artifact.data.worksheets[0].rows.length, 1);
    const firstRevision = context.inputs[0].artifact.revision;
    database = await WorkflowDatabase.open(databasePath);
    await database.saveNodeConfig('c', { selectedFile: 'sample.xlsx', selectedSheet: 'Stories', selectedColumns: [1], rowStart: 3 });
    await database.close();
    context = await (await fetch(`${base}/api/nodes/p/context`)).json();
    assert.deepEqual(context.inputs[0].artifact.data.worksheets[0].metadata.columns.map((column: { label: string }) => column.label), ['Product']);
    assert.equal(context.inputs[0].artifact.data.worksheets[0].rows[0].row, 3);
    assert.notEqual(context.inputs[0].artifact.revision, firstRevision);
    assert.deepEqual(await (await fetch(`${base}/api/workflow/graph`)).json(), graph);
    response = await fetch(`${base}/api/workflow/graph`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...graph, edges: [...graph.edges, { id: 'pc', source: 'p', sourcePort: 'output', target: 'c', targetPort: 'data' }] }) });
    assert.equal(response.status, 400);
    assert.deepEqual(await (await fetch(`${base}/api/workflow/graph`)).json(), graph);
    const removed = { ...graph, nodes: [graph.nodes[0]], edges: [] };
    await fetch(`${base}/api/workflow/graph`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(removed) });
    assert.equal((await fetch(`${base}/api/workflow/history/undo`, { method: 'POST' })).status, 200);
    assert.deepEqual(await (await fetch(`${base}/api/workflow/graph`)).json(), graph);
    assert.equal((await fetch(`${base}/api/workflow/history/redo`, { method: 'POST' })).status, 200);
    assert.deepEqual(await (await fetch(`${base}/api/workflow/graph`)).json(), removed);
    assert.equal((await fetch(`${base}/api/workflow/history/undo`, { method: 'POST', headers: { Origin: 'https://unrelated.test' } })).status, 403);
    const catalog = await (await fetch(`${base}/api/workflows`)).json();
    assert.equal(catalog.activeId, 'main');
    const exported = await (await fetch(`${base}/api/workflows/export`)).json();
    assert.deepEqual(exported.graph, removed);
    response = await fetch(`${base}/api/workflows`, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: base }, body: JSON.stringify({ name: 'Sandbox' }) });
    assert.equal(response.status, 200);
    const sandbox = await response.json();
    assert.deepEqual((await (await fetch(`${base}/api/workflow/graph`)).json()).nodes, []);
    assert.equal((await fetch(`${base}/api/workflows/main/select`, { method: 'POST' })).status, 200);
    assert.deepEqual(await (await fetch(`${base}/api/workflow/graph`)).json(), removed);
    response = await fetch(`${base}/api/workflows/import`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(exported) });
    assert.equal(response.status, 200);
    assert.notEqual((await response.json()).id, 'main');
    assert.deepEqual(await (await fetch(`${base}/api/workflow/graph`)).json(), removed);
    assert.equal((await fetch(`${base}/api/workflows/import`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...exported, version: 99 }) })).status, 400);
    assert.equal((await fetch(`${base}/api/workflows`, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: 'https://unrelated.test' }, body: JSON.stringify({ name: 'Bad' }) })).status, 403);
    const objects = await (await fetch(`${base}/api/database/objects`)).json();
    assert.ok(objects.some((object: { name: string }) => object.name === 'work_items'));
    assert.ok(objects.some((object: { name: string }) => object.name === 'figma_links'));
    response = await fetch(`${base}/api/database/query`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ queries: [{ name: 'figma_links', sql: 'SELECT * FROM figma_links' }] }) });
    assert.equal(response.status, 200);
    assert.deepEqual((await response.json()).tables[0].rows, []);
    response = await fetch(`${base}/api/database/query`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ queries: [{ name: 'test', sql: 'SELECT ? AS value', parameters: ['bound'] }] }) });
    assert.equal(response.status, 200);
    assert.equal((await response.json()).tables[0].rows[0].value, 'bound');
    assert.equal((await fetch(`${base}/api/database/query`, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: 'https://unrelated.test' }, body: JSON.stringify({ queries: [] }) })).status, 403);
    running = true;
    assert.equal((await fetch(`${base}/api/workflows/${sandbox.id}/select`, { method: 'POST' })).status, 409);
    assert.equal((await fetch(`${base}/api/workflows`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: 'Busy' }) })).status, 409);
    assert.equal((await fetch(`${base}/api/workflow/history/undo`, { method: 'POST' })).status, 409);
    assert.deepEqual(await (await fetch(`${base}/api/workflow/graph`)).json(), removed);
  } finally {
    server.closeAllConnections();
    await new Promise<void>((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
    await rm(directory, { recursive: true, force: true });
  }
});

test('Vite API proxy permits same-origin workflow changes and rejects unrelated origins', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-proxy-'));
  const app = express();
  app.use(express.json());
  registerWorkflowRoutes(app, path.join(directory, 'workflow.db'), directory, () => false);
  const backend = createServer(app);
  let frontend: ReturnType<typeof createServer> | undefined;
  let vite: Awaited<ReturnType<typeof createViteServer>> | undefined;
  try {
    await new Promise<void>(resolve => backend.listen(0, '127.0.0.1', resolve));
    const backendAddress = backend.address();
    assert.ok(backendAddress && typeof backendAddress !== 'string');
    const config = await loadConfigFromFile({ command: 'serve', mode: 'test' }, path.resolve('vite.config.ts'));
    const proxy = config?.config.server?.proxy?.['/api'];
    assert.ok(proxy && typeof proxy === 'object');
    vite = await createViteServer({ configFile: false, root: directory, server: {
      middlewareMode: true, hmr: false,
      proxy: { '/api': { ...proxy, target: `http://127.0.0.1:${backendAddress.port}` } },
    } });
    frontend = createServer(vite.middlewares);
    await new Promise<void>(resolve => frontend!.listen(0, '127.0.0.1', resolve));
    const address = frontend.address();
    assert.ok(address && typeof address !== 'string');
    const base = `http://127.0.0.1:${address.port}`;
    const headers = { 'Content-Type': 'application/json', Origin: base };
    const response = await fetch(`${base}/api/workflows`, { method: 'POST', headers, body: JSON.stringify({ name: 'Proxy sandbox' }) });
    assert.equal(response.status, 200);
    const created = await response.json();
    const catalog = await (await fetch(`${base}/api/workflows`)).json();
    assert.equal(catalog.activeId, created.id);
    assert.ok(catalog.workflows.some((workflow: { name: string }) => workflow.name === 'Proxy sandbox'));
    assert.equal((await fetch(`${base}/api/workflows/main/select`, { method: 'POST', headers, body: '{}' })).status, 200);
    const blocked = await fetch(`${base}/api/workflows`, { method: 'POST', headers: { ...headers, Origin: 'https://unrelated.test' }, body: JSON.stringify({ name: 'Blocked' }) });
    assert.equal(blocked.status, 403);
    assert.match((await blocked.json()).error, /Cross-origin/);
    assert.equal((await (await fetch(`${base}/api/workflows`)).json()).workflows.length, 2);
  } finally {
    if (frontend) {
      frontend.closeAllConnections();
      await new Promise<void>((resolve, reject) => frontend!.close(error => error ? reject(error) : resolve()));
    }
    await vite?.close();
    backend.closeAllConnections();
    await new Promise<void>((resolve, reject) => backend.close(error => error ? reject(error) : resolve()));
    await rm(directory, { recursive: true, force: true });
  }
});

test('Results views expose saved SQL and connected outputs with safe database metadata', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-results-'));
  const databasePath = path.join(directory, 'workflow.db');
  const database = await WorkflowDatabase.open(databasePath);
  const graph: WorkflowGraph = { version: 1, nodes: [{ id: 'sql', type: 'query-sqlite', label: 'SQL' }, { id: 'view', type: 'adhoc-query-view', label: 'View' }], edges: [{ id: 'link', source: 'sql', sourcePort: 'output', target: 'view', targetPort: 'data' }] };
  await saveGraph(database, graph);
  await database.run('INSERT INTO work_items (id,title) VALUES (1,?),(2,?)', ['Alpha', 'Beta']);
  await database.saveNodeConfig('sql', { queries: [{ name: 'items', sql: 'SELECT title FROM work_items' }] });
  await database.saveNodeConfig('view', { source: 'input', tabName: 'Titles', groupBy: ['title'], filters: [{ column: 'title', operator: 'contains', value: 'alp' }] });
  await database.close();
  const app = express(); app.use(express.json());
  registerWorkflowRoutes(app, databasePath, directory, () => false);
  const server = createServer(app);
  await new Promise<void>(resolve => server.listen(0, '127.0.0.1', resolve));
  const address = server.address(); assert.ok(address && typeof address !== 'string');
  const base = `http://127.0.0.1:${address.port}`;
  try {
    const metadata = await (await fetch(`${base}/api/workflow/database`)).json();
    assert.ok(metadata.sql.tables.some((table: { name: string; sql: string }) => table.name === 'work_items' && table.sql.includes('CREATE TABLE')));
    assert.ok(!metadata.view.tables.some((table: { name: string }) => table.name === 'sync_state'));
    const views = await (await fetch(`${base}/api/workflow/results-views`)).json();
    assert.equal(views.views[0].name, 'Titles');
    assert.deepEqual(views.views[0].table.rows, [{ title: 'Alpha' }]);
    const preview = await fetch(`${base}/api/nodes/view/query-view/preview`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ tabName: 'Count', queries: [{ name: 'count', sql: 'SELECT count(*) AS total FROM work_items' }] }) });
    assert.equal(preview.status, 200);
    assert.deepEqual((await preview.json()).tables[0].rows, [{ total: 2 }]);
    const blocked = await fetch(`${base}/api/nodes/view/query-view/preview`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ queries: [{ name: 'bad', sql: 'DELETE FROM work_items' }] }) });
    assert.equal(blocked.status, 400);
    assert.equal((await fetch(`${base}/api/nodes/view/query-view/preview`, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: 'https://unrelated.test' }, body: '{}' })).status, 403);
    assert.throws(() => validateDataNodeConfig({ filters: [{ column: 'title', operator: 'unsafe' }] }), /Filters/);
  } finally {
    server.closeAllConnections();
    await new Promise<void>((resolve, reject) => server.close(error => error ? reject(error) : resolve()));
    await rm(directory, { recursive: true, force: true });
  }
});

test('iterator metadata exposes per-row schema and splitter previews use per-row paths', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-row-context-'));
  const database = await WorkflowDatabase.open(path.join(directory, 'workflow.db'));
  try {
    await database.run('INSERT INTO work_items (id,title) VALUES (1,?),(2,?)', ['First', 'Second']);
    const graph: WorkflowGraph = { version: 1, nodes: [
      { id: 'query', type: 'query-sqlite', label: 'Query' }, { id: 'rows', type: 'for-each-row', label: 'Rows' },
      { id: 'map', type: 'map-data-splitter', label: 'Map' }, { id: 'persist', type: 'persist-json', label: 'Persist' },
    ], edges: [
      { id: 'qr', source: 'query', sourcePort: 'output', target: 'rows', targetPort: 'data' },
      { id: 'rm', source: 'rows', sourcePort: 'output', target: 'map', targetPort: 'data' },
      { id: 'mp', source: 'map', sourcePort: 'output', target: 'persist', targetPort: 'data' },
    ] };
    await saveGraph(database, graph);
    const configs = {
      query: { queries: [{ name: 'work_items', sql: 'SELECT title FROM work_items ORDER BY id' }] },
      rows: { tableName: 'work_items' }, map: { mappings: [{ id: 'title', edgeId: 'mp', inputNodeId: 'rows', path: '/title' }] },
    };
    const mapper = await resolveNodeContext(database, graph, configs, 'map', directory);
    assert.ok(mapper.inputs[0].artifact.schema.properties?.title);
    assert.equal(mapper.inputs[0].artifact.schema.items, undefined);
    const target = await resolveNodeContext(database, graph, configs, 'persist', directory);
    assert.deepEqual(target.inputs[0].artifact.data, ['First', 'Second']);
    assert.deepEqual(target.warnings, []);
  } finally { await database.close(); await rm(directory, { recursive: true, force: true }); }
});
