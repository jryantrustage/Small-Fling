import assert from 'node:assert/strict';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import XLSX from 'xlsx';
import { WorkflowDatabase } from './database.js';
import { describeArtifactData, envelope, latestArtifact, loadGraph, persistJson, saveArtifact, saveGraph } from './workflow-store.js';
import { runWorkflow } from './workflow-runner.js';
import { resolveNodeContext } from './workflow-routes.js';
import type { SupplementalSchema, WorkflowGraph } from './workflow-model.js';
test('persists lossless nested JSON with typed values, parent foreign keys and supplemental business relationships', async () => {
  const database = await WorkflowDatabase.open(':memory:');
  try {
    const runId = await database.createRun('json');
    const data = { customers: [{ id: 'c1', name: 'Alice' }], orders: [{ id: 3, customerId: 'c1', enabled: true, amount: 12.5, items: [null, 'text', { nested: false }] }] };
    const supplemental: SupplementalSchema = {
      fields: { '/orders/*/customerId': { type: 'string', required: true, semantic: 'foreign-key' } },
      keys: [{ path: '/customers/*', field: '/id' }],
      relationships: [{ sourcePath: '/orders/*', sourceKey: '/customerId', targetPath: '/customers/*', targetKey: '/id', required: true }],
    };
    const id = await persistJson(database, runId, 'persist', data, supplemental);
    const stored = await database.get<{ payload_json: string }>('SELECT payload_json FROM json_documents WHERE id=?', [id]);
    assert.deepEqual(JSON.parse(stored!.payload_json), data);
    assert.equal((await database.all('SELECT * FROM json_relationships')).length, 1);
    assert.equal((await database.get<{ number_value: number }>("SELECT number_value FROM json_values WHERE path='/orders/0/amount'"))?.number_value, 12.5);
    assert.deepEqual(await database.all('PRAGMA foreign_key_check'), []);
    await assert.rejects(persistJson(database, runId, 'invalid', { ...data, orders: [{ customerId: 'missing' }] }, supplemental), /Unresolved/);
    await assert.rejects(persistJson(database, runId, 'invalid', { ...data, customers: [{ id: 'c1' }, { id: 'c1' }] }, supplemental), /Duplicate/);
    await assert.rejects(persistJson(database, runId, 'invalid', { orders: [{ customerId: 'c1' }, { id: 4 }] }, supplemental), /Required field is missing/);
    assert.equal((await database.all('SELECT * FROM json_documents')).length, 1);
    await saveArtifact(database, runId, envelope('persist', data, supplemental), 'config');
    assert.deepEqual((await latestArtifact(database, 'persist'))?.data, data);
  } finally { await database.close(); }
});
test('migrates legacy mapping/configuration and positions only once', async () => {
  const database = await WorkflowDatabase.open(':memory:');
  try {
    await database.saveNodeConfig('persist-workbook', { selectedSheets: ['Stories'], outputMappings: [{ id: 'f', sheetName: 'Designs', scenarioColumn: 4, output: 'figmas' }] });
    await database.saveNodePosition('persist-workbook', 12, 34);
    const graph = await loadGraph(database);
    assert.ok(graph.nodes.some((node) => node.type === 'persist-json'));
    const configs = await database.getNodeConfigs();
    const mappings = configs['map-data-splitter'].mappings as Array<{ sheetName: string; columns?: number[] }>;
    assert.deepEqual(mappings.map((mapping) => mapping.sheetName), ['Stories', 'Designs']);
    assert.deepEqual(mappings[1].columns, [4]);
    assert.deepEqual((await database.getNodePositions())['persist-json'], { x: 12, y: 34 });
    await database.saveNodeConfig('map-data-splitter', { mappings: [] });
    await loadGraph(database);
    assert.deepEqual((await database.getNodeConfigs())['map-data-splitter'], { mappings: [] });
  } finally { await database.close(); }
});
test('executes saved topology with repeated generic node types and isolated fan-out mappings', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-graph-'));
  const database = await WorkflowDatabase.open(path.join(directory, 'test.db'));
  try {
    const file = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(file, XLSX.utils.aoa_to_sheet([['Scenario', 'Other'], ['Collect routing number', 'Collect voice signature']]), 'Stories');
    XLSX.writeFile(file, path.join(directory, 'test.xlsx'));
    const graph: WorkflowGraph = {
      version: 1,
      nodes: [{ id: 'convert', type: 'convert-workbook-to-json', label: 'Convert' }, { id: 'persist', type: 'persist-json', label: 'Persist' }, { id: 'split', type: 'map-data-splitter', label: 'Split' }, { id: 'derive-a', type: 'derive-search-phrases', label: 'A' }, { id: 'derive-b', type: 'derive-search-phrases', label: 'B' }],
      edges: [
        { id: 'cp', source: 'convert', sourcePort: 'output', target: 'persist', targetPort: 'data' },
        { id: 'ps', source: 'persist', sourcePort: 'output', target: 'split', targetPort: 'data' },
        { id: 'sa', source: 'split', sourcePort: 'output', target: 'derive-a', targetPort: 'data' },
        { id: 'sb', source: 'split', sourcePort: 'output', target: 'derive-b', targetPort: 'data' },
      ],
    };
    await saveGraph(database, graph);
    await database.saveNodeConfig('convert', { selectedFile: 'test.xlsx', selectedSheets: ['Stories'] });
    await database.saveNodeConfig('split', { mappings: [{ id: 'a', edgeId: 'sa', sheetName: 'Stories', columns: [1] }, { id: 'b', edgeId: 'sb', sheetName: 'Stories', columns: [2] }] });
    const states: string[] = [];
    await runWorkflow(database, { workbookPath: '', inputDir: directory, jsonPath: path.join(directory, 'result.json'), mediaPath: directory, maxPhrases: 0, skipAzure: true, useEntraAuth: false, syncContent: false }, { onNodeState: (id, state) => { if (state === 'completed') states.push(id); } });
    assert.deepEqual(states, ['convert', 'persist', 'split', 'derive-a', 'derive-b']);
    const a = await latestArtifact(database, 'derive-a');
    const b = await latestArtifact(database, 'derive-b');
    assert.match(JSON.stringify(a?.data), /routing number/);
    assert.doesNotMatch(JSON.stringify(a?.data), /voice signature/);
    assert.match(JSON.stringify(b?.data), /voice signature/);
    assert.equal((await database.all('SELECT * FROM json_documents')).length, 1);
    const context = await resolveNodeContext(database, graph, await database.getNodeConfigs(), 'persist', directory);
    assert.equal(context.inputs[0].preview, false);
    assert.equal(context.stale, false);
    await database.saveNodeConfig('convert', { selectedFile: 'test.xlsx', selectedSheet: 'Stories', selectedColumns: [1] });
    const updated = await resolveNodeContext(database, graph, await database.getNodeConfigs(), 'persist', directory);
    assert.equal(updated.inputs[0].preview, true);
    assert.equal(updated.stale, true);
  } finally { await database.close(); await rm(directory, { recursive: true, force: true }); }
});
test('describes artifacts from their shape for node card telemetry', () => {
  assert.deepEqual(describeArtifactData({ sourceFile: 'a.xlsx', worksheets: [{ name: 's', rows: [{}, {}] }] }), { sourceFile: 'a.xlsx', worksheets: [{ name: 's', count: 2 }] });
  assert.deepEqual(describeArtifactData({ e1: [1, 2], e2: { worksheets: [{}] } }), { outputs: [{ name: 'e1', count: 2 }, { name: 'e2', count: 1 }] });
  const phrase = (value: string) => ({ worksheetName: 'Stories', phrase: value });
  assert.deepEqual(describeArtifactData([phrase('A b'), phrase('a B'), phrase('c')]), { phrases: 2, phraseSources: [{ name: 'Stories', count: 3 }] });
  assert.deepEqual(describeArtifactData([{ id: 1, workItemType: 'Bug', matchedPhrase: phrase('x') }, { id: 1, workItemType: 'Bug', matchedPhrase: phrase('y') }, { id: 2, workItemType: 'Story', matchedPhrase: phrase('x') }]), {
    workItems: 2, workItemTypes: [{ name: 'Bug', count: 2 }, { name: 'Story', count: 1 }], topPhrases: [{ name: 'x', count: 2 }, { name: 'y', count: 1 }],
  });
  assert.deepEqual(describeArtifactData([{ workItemType: 'Bug' }]), { workItems: 1, workItemTypes: [{ name: 'Bug', count: 1 }] });
  assert.deepEqual(describeArtifactData([3, 4]), { workItems: 2 });
  assert.deepEqual(describeArtifactData([]), {});
});

test('executes Qualiframe Data to JSON -> Persist JSON -> Tab Data Table Result with PK/FK folder hierarchy, typed CSV tables, and 1:N scenario correlations', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-qualiframe-'));
  const database = await WorkflowDatabase.open(path.join(directory, 'test.db'));
  try {
    const { mkdir, writeFile } = await import('node:fs/promises');
    const testDataDir = path.join(directory, 'FicusEapp', 'TestData');
    const testPlanDir = path.join(directory, 'FicusEapp', 'TestPlan', 'CancelApp');
    await mkdir(testDataDir, { recursive: true });
    await mkdir(testPlanDir, { recursive: true });

    await writeFile(
      path.join(testDataDir, 'StartApp.csv'),
      [
        'Scenario,Flow,Iteration,Active,Amount,CreatedDate,Request',
        'CancelApplication,ReviewSegment,1,true,10000.5,2026-05-12,"{""productCode"":""2020MSIWLALB"",""applicant"":{""state"":""FL""}}"',
        'EappConsumer,TAWL,2,false,25000.0,2026-05-13,"{""productCode"":""TAWL"",""applicant"":{""state"":""WI""}}"',
      ].join('\n'),
      'utf-8'
    );

    await writeFile(
      path.join(testPlanDir, 'Cancel App Steps.csv'),
      [
        'Step,ObjectName,Description,Action',
        '1,Cancel Application Button,Click Cancel Application to open modal,clickByJS',
        '2,Yes Cancel Application,Confirm Yes Cancel Application,clickByJS',
      ].join('\n'),
      'utf-8'
    );

    // Seed an Excel "Test Scenarios" worksheet in workbook_rows to test 1:N correlation
    const seedRunId = await database.createRun('State Requirements.xlsx');
    await database.saveWorkbook(seedRunId, {
      sourceFile: 'State Requirements.xlsx',
      generatedAt: new Date().toISOString(),
      worksheets: [
        {
          name: 'Test Scenarios',
          rows: [
            {
              row: 1,
              cells: [
                { column: 1, address: 'A1', value: 'Product' },
                { column: 2, address: 'B1', value: 'Channel' },
                { column: 3, address: 'C1', value: 'State' },
                { column: 4, address: 'D1', value: 'Age' },
                { column: 5, address: 'E1', value: 'Scenario' },
              ],
            },
            {
              row: 2,
              cells: [
                { column: 1, address: 'A2', value: 'TAWL 2.0' },
                { column: 2, address: 'B2', value: 'Agent Voice Signature' },
                { column: 3, address: 'C2', value: 'FL' },
                { column: 4, address: 'D2', value: '18-85' },
                { column: 5, address: 'E2', value: 'When the agent clicks Cancel Application, a modal is displayed' },
              ],
            },
          ],
        },
      ],
    });

    const graph: WorkflowGraph = {
      version: 1,
      nodes: [
        { id: 'qf', type: 'qualiframe-scanner', label: 'Qualiframe Data to JSON' },
        { id: 'persist', type: 'persist-json', label: 'Persist JSON' },
        { id: 'tab', type: 'tab-data-table-result', label: 'Tab Data Table Result' },
      ],
      edges: [
        { id: 'qf-persist', source: 'qf', sourcePort: 'output', target: 'persist', targetPort: 'data' },
        { id: 'persist-tab', source: 'persist', sourcePort: 'output', target: 'tab', targetPort: 'data' },
      ],
    };
    await saveGraph(database, graph);
    await database.saveNodeConfig('qf', { folderPath: path.join(directory, 'FicusEapp') });

    const states: string[] = [];
    await runWorkflow(
      database,
      {
        workbookPath: '',
        inputDir: directory,
        jsonPath: path.join(directory, 'result.json'),
        mediaPath: directory,
        maxPhrases: 0,
        skipAzure: true,
        useEntraAuth: false,
        syncContent: false,
      },
      { onNodeState: (id, state) => { if (state === 'completed') states.push(id); } }
    );

    assert.deepEqual(states, ['qf', 'persist', 'tab']);

    const folders = await database.all<{ folder_name: string; relative_path: string; parent_folder_id: number | null }>('SELECT folder_name, relative_path, parent_folder_id FROM qualiframe_folders ORDER BY depth ASC, relative_path ASC');
    assert.equal(folders.length, 4); // '.', 'TestData', 'TestPlan', 'TestPlan/CancelApp'

    const files = await database.all<{ file_name: string; table_name: string; columns_json: string }>('SELECT file_name, table_name, columns_json FROM qualiframe_csv_files ORDER BY table_name ASC');
    assert.equal(files.length, 2);

    const startAppFile = files.find(f => f.file_name === 'StartApp.csv')!;
    const colSchemas = JSON.parse(startAppFile.columns_json) as Array<{ name: string; sqlType: string }>;
    const byCol = Object.fromEntries(colSchemas.map(c => [c.name, c.sqlType]));
    assert.equal(byCol.Iteration, 'INTEGER');
    assert.equal(byCol.Active, 'BOOLEAN');
    assert.equal(byCol.Amount, 'REAL');
    assert.equal(byCol.CreatedDate, 'DATETIME');
    assert.equal(byCol.Request, 'JSON');

    // Verify dynamic child table rows and FK integrity
    const startAppRows = await database.all(`SELECT * FROM "${startAppFile.table_name}"`);
    assert.equal(startAppRows.length, 2);
    assert.deepEqual(await database.all('PRAGMA foreign_key_check'), []);

    // Verify 1:N correlation mapped the Cancel Application scenario across both CSV tables
    const correlations = await database.all<{ csv_table_name: string; excel_source_row: number }>('SELECT csv_table_name, excel_source_row FROM scenario_csv_correlations');
    assert.ok(correlations.length >= 2);
    assert.equal(new Set(correlations.map(c => c.csv_table_name)).size, 2);

    // Verify Tab Data Table Result artifact contains correlated rows
    const tabArtifact = await latestArtifact(database, 'tab');
    assert.ok(Array.isArray(tabArtifact?.data));
    assert.ok((tabArtifact!.data as unknown[]).length >= 2);
  } finally {
    await database.close();
    await rm(directory, { recursive: true, force: true });
  }
});
