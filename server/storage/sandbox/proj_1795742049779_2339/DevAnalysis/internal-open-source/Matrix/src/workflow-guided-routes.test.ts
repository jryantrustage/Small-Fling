import assert from 'node:assert/strict';
import express from 'express';
import { createServer } from 'node:http';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import XLSX from 'xlsx';
import { WorkflowDatabase } from './database.js';
import { registerWorkflowRoutes } from './workflow-routes.js';
import { saveGraph } from './workflow-store.js';
import type { WorkflowGraph } from './workflow-model.js';

test('guided node routes expose unfiltered phrase candidates, cache status, streamed search preview and missing-source warnings', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-guided-'));
  const databasePath = path.join(directory, 'workflow.db');
  const file = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(file, XLSX.utils.aoa_to_sheet([['Scenario'], ['Collect routing number for payment'], ['Capture voice signature']]), 'Stories');
  XLSX.writeFile(file, path.join(directory, 'sample.xlsx'));
  const graph: WorkflowGraph = {
    version: 1,
    nodes: [
      { id: 'f', type: 'fetch-work-items', label: 'Fetch' },
      { id: 'c', type: 'convert-workbook-to-json', label: 'Convert' },
      { id: 'd', type: 'derive-search-phrases', label: 'Derive' },
      { id: 's', type: 'search-azure-devops', label: 'Search' },
    ],
    edges: [
      { id: 'cd', source: 'c', sourcePort: 'output', target: 'd', targetPort: 'data' },
      { id: 'ds', source: 'd', sourcePort: 'output', target: 's', targetPort: 'phrases' },
    ],
  };
  let database = await WorkflowDatabase.open(databasePath);
  await saveGraph(database, graph);
  await database.saveNodeConfig('c', { selectedFile: 'sample.xlsx', selectedSheet: 'Stories', selectedColumns: [1], rowStart: 2 });
  await database.createRun('sample.xlsx');
  await database.upsertWorkItem({
    id: 7, rev: 1, workItemType: 'User Story', title: 'Payment routing number', state: 'Active', url: 'https://example.test/7', areaPath: 'A',
    changedDate: '2024-01-02T00:00:00.000Z', descriptionHtml: '', acceptanceCriteriaHtml: '', commentsText: '', attachmentsText: '', linksText: '',
    fields: { 'System.Title': 'Payment routing number' }, searchableText: 'Payment routing number',
  }, '', '');
  await database.close();
  const app = express();
  app.use(express.json());
  registerWorkflowRoutes(app, databasePath, directory, () => false);
  app.use((error: Error, _req: express.Request, res: express.Response, _next: express.NextFunction) => res.status(400).json({ error: error.message }));
  const server = createServer(app);
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const address = server.address();
  assert.ok(address && typeof address !== 'string');
  const base = `http://127.0.0.1:${address.port}`;
  try {
    const initial = await (await fetch(`${base}/api/nodes/d/phrase-candidates`)).json();
    const derived: string[] = initial.phrases.map((phrase: { phrase: string }) => phrase.phrase);
    const excluded = derived.find((phrase) => !phrase.includes('routing'));
    assert.ok(excluded, 'expected a non-routing phrase to exclude');
    assert.deepEqual(initial.inputs.map((input: { label: string }) => input.label), ['Convert']);
    assert.deepEqual(initial.warnings, []);

    database = await WorkflowDatabase.open(databasePath);
    await database.saveNodeConfig('d', { excludedPhrases: [excluded], additionalPhrases: ['routing number'] });
    await database.close();
    const candidates = await (await fetch(`${base}/api/nodes/d/phrase-candidates`)).json();
    assert.ok(candidates.phrases.some((phrase: { phrase: string }) => phrase.phrase === excluded), 'excluded phrases stay restorable in the editor');
    assert.equal(candidates.phrases.some((phrase: { worksheetName: string }) => phrase.worksheetName === 'Custom'), false, 'custom phrases are not presented as derived');

    const cache = await (await fetch(`${base}/api/work-items/cache`)).json();
    assert.equal(cache.workItemCount, 1);
    assert.deepEqual(cache.workItemsByType, [{ name: 'User Story', count: 1 }]);
    assert.equal(cache.newestChangedDate, '2024-01-02T00:00:00.000Z');
    assert.deepEqual(Object.keys(cache.watermarks), ['f']);

    const preview = await fetch(`${base}/api/nodes/s/search-preview`);
    assert.equal(preview.status, 200);
    const messages = (await preview.text()).trim().split('\n').map((line) => JSON.parse(line));
    assert.ok(messages.some((message) => message.type === 'progress' && message.stage === 'search'));
    const result = messages.at(-1);
    assert.equal(result.type, 'result');
    assert.equal(result.phraseCount, derived.length - 1 + (derived.includes('routing number') ? 0 : 1));
    assert.ok(result.matches.some((match: { id: number; matchedPhrase: { phrase: string } }) => match.id === 7 && match.matchedPhrase.phrase === 'routing number'));
    assert.equal(result.matches.some((match: { matchedPhrase: { phrase: string } }) => match.matchedPhrase.phrase === excluded), false);

    const matches = await (await fetch(`${base}/api/nodes/s/matches`)).json();
    assert.deepEqual(matches.matches, []);
    assert.equal(matches.phraseSource, 'Derive');
    assert.equal((await fetch(`${base}/api/nodes/d/matches`)).status, 404);

    database = await WorkflowDatabase.open(databasePath);
    await database.saveNodeConfig('c', { selectedFile: 'missing.xlsx', selectedSheet: 'Stories', selectedColumns: [1] });
    await database.close();
    const response = await fetch(`${base}/api/nodes/s/context`);
    assert.equal(response.status, 200, 'a missing source workbook must not break downstream forms');
    const context = await response.json();
    assert.equal(context.warnings.length, 1);
    assert.match(context.warnings[0], /^Convert: /);
    assert.equal(context.stale, true);
  } finally {
    server.closeAllConnections();
    await new Promise<void>((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
    await rm(directory, { recursive: true, force: true });
  }
});

test('downstream contexts degrade to warnings when a splitter cannot map an unavailable workbook', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-guided-split-'));
  const databasePath = path.join(directory, 'workflow.db');
  const graph: WorkflowGraph = {
    version: 1,
    nodes: [
      { id: 'c', type: 'convert-workbook-to-json', label: 'Convert' },
      { id: 'm', type: 'map-data-splitter', label: 'Split' },
      { id: 'd', type: 'derive-search-phrases', label: 'Derive' },
      { id: 's', type: 'search-azure-devops', label: 'Search' },
    ],
    edges: [
      { id: 'cm', source: 'c', sourcePort: 'output', target: 'm', targetPort: 'data' },
      { id: 'md', source: 'm', sourcePort: 'output', target: 'd', targetPort: 'data' },
      { id: 'ds', source: 'd', sourcePort: 'output', target: 's', targetPort: 'phrases' },
    ],
  };
  const database = await WorkflowDatabase.open(databasePath);
  await saveGraph(database, graph);
  await database.saveNodeConfig('c', { selectedFile: 'missing.xlsx', selectedSheet: 'Stories', selectedColumns: [1] });
  await database.saveNodeConfig('m', { mappings: [{ id: 'map-1', edgeId: 'md', inputNodeId: 'c', sheetName: 'Stories', columns: [1] }] });
  await database.close();
  const app = express();
  registerWorkflowRoutes(app, databasePath, directory, () => false);
  const server = createServer(app);
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const address = server.address();
  assert.ok(address && typeof address !== 'string');
  const base = `http://127.0.0.1:${address.port}`;
  try {
    for (const route of ['/api/nodes/d/phrase-candidates', '/api/nodes/s/matches', '/api/nodes/s/context']) {
      const response = await fetch(`${base}${route}`);
      assert.equal(response.status, 200, route);
      const body = await response.json();
      assert.deepEqual(body.warnings.map((warning: string) => warning.split(':')[0]), ['Convert'], route);
      assert.equal(body.stale, true, route);
    }
    const preview = (await (await fetch(`${base}/api/nodes/s/search-preview`)).text()).trim().split('\n').map((line) => JSON.parse(line));
    assert.equal(preview.at(-1).type, 'result');
    assert.deepEqual(preview.at(-1).matches, []);
  } finally {
    server.closeAllConnections();
    await new Promise<void>((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
    await rm(directory, { recursive: true, force: true });
  }
});
