import assert from 'node:assert/strict';
import test from 'node:test';
import { applyConvertWorkbookSelection, runWorkflow } from './workflow-runner.js';
import type { WorkbookDocument } from './types.js';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { WorkflowDatabase } from './database.js';
import { latestArtifact, saveGraph } from './workflow-store.js';

test('applyConvertWorkbookSelection keeps only the selected sheet and applies row/column filtering', () => {
  const document: WorkbookDocument = {
    sourceFile: 'C:/test/file.xlsx',
    generatedAt: new Date(0).toISOString(),
    worksheets: [
      {
        name: 'Unselected Sheet 1',
        rows: [{ row: 1, cells: [{ column: 1, address: 'A1', value: 'ignore' }] }],
      },
      {
        name: 'Test Scenarios',
        rows: [
          { row: 1, cells: [{ column: 1, address: 'A1', value: 'Product' }, { column: 2, address: 'B1', value: 'Scenario' }] },
          { row: 2, cells: [{ column: 1, address: 'A2', value: 'Ficus' }, { column: 2, address: 'B2', value: 'Voice signature' }] },
          { row: 3, cells: [{ column: 1, address: 'A3', value: 'Ficus' }, { column: 2, address: 'B3', value: 'Coverage amounts' }] },
        ],
      },
      {
        name: 'Unselected Sheet 2',
        rows: [{ row: 1, cells: [{ column: 1, address: 'A1', value: 'ignore' }] }],
      },
    ],
  };

  const filtered = applyConvertWorkbookSelection(document, {
    selectedSheet: 'Test Scenarios',
    selectedColumns: [2],
    rowStart: 2,
    rowEnd: 3,
  });

  assert.equal(filtered.worksheets.length, 1);
  assert.equal(filtered.worksheets[0].name, 'Test Scenarios');
  assert.equal(filtered.worksheets[0].rows.length, 2);
  assert.equal(filtered.worksheets[0].rows[0].row, 2);
  assert.equal(filtered.worksheets[0].rows[0].cells.length, 1);
  assert.equal(filtered.worksheets[0].rows[0].cells[0].value, 'Voice signature');
  assert.equal(filtered.worksheets[0].rows[1].row, 3);
  assert.equal(filtered.worksheets[0].rows[1].cells[0].value, 'Coverage amounts');
});

test('applyConvertWorkbookSelection supports multiple sheets with distinct column selections', () => {
  const document: WorkbookDocument = {
    sourceFile: 'C:/test/file.xlsx',
    generatedAt: new Date(0).toISOString(),
    worksheets: [
      {
        name: 'Products',
        rows: [
          { row: 1, cells: [{ column: 1, address: 'A1', value: 'Product' }, { column: 2, address: 'B1', value: 'Scenario' }] },
          { row: 2, cells: [{ column: 1, address: 'A2', value: 'AWL 2.0' }, { column: 2, address: 'B2', value: 'Voice signature' }] },
        ],
      },
      {
        name: 'States',
        rows: [
          { row: 1, cells: [{ column: 1, address: 'A1', value: 'State' }, { column: 2, address: 'B1', value: 'Age' }, { column: 3, address: 'C1', value: 'Scenario' }] },
          { row: 2, cells: [{ column: 1, address: 'A2', value: 'CT, NY' }, { column: 2, address: 'B2', value: '18-85' }, { column: 3, address: 'C2', value: 'Voice signature unavailable' }] },
        ],
      },
    ],
  };

  const filtered = applyConvertWorkbookSelection(document, {
    selectedSheets: ['Products', 'States'],
    sheetSelections: {
      Products: { selectedColumns: [1] },
      States: { selectedColumns: [1, 3], rowStart: 2 },
    },
  });

  assert.deepEqual(filtered.worksheets.map((sheet) => sheet.name), ['Products', 'States']);
  assert.deepEqual(filtered.worksheets[0].rows[1].cells.map((cell) => cell.value), ['AWL 2.0']);
  assert.equal(filtered.worksheets[1].rows.length, 1);
  assert.deepEqual(filtered.worksheets[1].rows[0].cells.map((cell) => cell.value), ['CT, NY', 'Voice signature unavailable']);
});

test('Adhoc Query View publishes aggregate Results output from a connected row iterator', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-view-run-'));
  const database = await WorkflowDatabase.open(path.join(directory, 'workflow.db'));
  try {
    await database.run('INSERT INTO work_items (id,title) VALUES (1,?),(2,?)', ['Alpha', 'Beta']);
    await saveGraph(database, { version: 1, nodes: [{ id: 'sql', type: 'query-sqlite', label: 'SQL' }, { id: 'rows', type: 'for-each-row', label: 'Rows' }, { id: 'view', type: 'adhoc-query-view', label: 'View' }], edges: [{ id: 'sr', source: 'sql', sourcePort: 'output', target: 'rows', targetPort: 'data' }, { id: 'rv', source: 'rows', sourcePort: 'output', target: 'view', targetPort: 'data' }] });
    await database.saveNodeConfig('sql', { queries: [{ name: 'items', sql: 'SELECT title FROM work_items' }] });
    await database.saveNodeConfig('rows', { tableName: 'items' });
    await database.saveNodeConfig('view', { source: 'input', tabName: 'Results Titles', sortBy: [{ column: 'title', direction: 'desc' }] });
    await runWorkflow(database, { workbookPath: '', jsonPath: path.join(directory, 'workbook.json'), mediaPath: directory, inputDir: directory, maxPhrases: 10, skipAzure: true, useEntraAuth: false, syncContent: false }, { onNodeState: () => undefined });
    const artifact = await latestArtifact(database, 'view');
    const result = artifact?.data as { tables: Array<{ name: string; rows: Array<{ title: string }> }> };
    assert.equal(result.tables[0].name, 'Results Titles');
    assert.deepEqual(result.tables[0].rows.map(row => row.title), ['Beta', 'Alpha']);
  } finally { await database.close(); await rm(directory, { recursive: true, force: true }); }
});
