import assert from 'node:assert/strict';
import test from 'node:test';
import {
  createDefaultSampleDirectoryTreePayload,
  createDefaultSampleWorkbookPayload,
  indexDirectoryTree,
  normalizeDirectoryTreePayload,
  normalizeWorkbookPayload,
  type DirectoryTreeJsonNode,
  type WorkbookJsonPayload,
} from './web/types/workbookTreeMapping.types.js';
import {
  buildMapperOutputPayload,
  createInitialMappingState,
  generateAzureDevOpsWikiMarkdown,
  resolveTargetVisualAnchor,
  workbookTreeMappingReducer,
} from './web/hooks/useWorkbookTreeMappingReducer.js';
import { nodeType, validateGraph, type WorkflowGraph } from './workflow-model.js';

test('normalizeWorkbookPayload adapts both WorkbookJsonPayload and Matrix WorkbookDocument', () => {
  const samplePayload: WorkbookJsonPayload = createDefaultSampleWorkbookPayload();
  const normalizedA = normalizeWorkbookPayload(samplePayload);
  assert.equal(normalizedA.sheets.length, 2);
  assert.equal(normalizedA.sheets[0].sheetName, 'Test Scenarios');
  assert.equal(normalizedA.sheets[0].rows.length, 5);
  assert.equal(normalizedA.sheets[0].rows[0].rowId, 'Test Scenarios::R2');

  // Matrix WorkbookDocument shape
  const matrixDoc = {
    sourceFile: 'input/Matrix.xlsx',
    generatedAt: '2026-11-03T00:00:00Z',
    worksheets: [
      {
        name: 'SheetA',
        metadata: {
          columns: [
            { column: 1, label: 'Product', types: ['string'] },
            { column: 2, label: 'State', types: ['string'] },
          ],
          headerRow: 1,
          rowCount: 2,
        },
        rows: [
          {
            row: 1,
            cells: [
              { column: 1, address: 'A1', value: 'Product' },
              { column: 2, address: 'B1', value: 'State' },
            ],
          },
          {
            row: 2,
            cells: [
              { column: 1, address: 'A2', value: 'TAWL 2.0' },
              { column: 2, address: 'B2', value: 'NY' },
            ],
          },
        ],
      },
    ],
  };

  const normalizedB = normalizeWorkbookPayload(matrixDoc);
  assert.equal(normalizedB.sheets.length, 1);
  assert.equal(normalizedB.sheets[0].sheetName, 'SheetA');
  assert.deepEqual(normalizedB.sheets[0].headers, ['Product', 'State']);
  assert.equal(normalizedB.sheets[0].rows.length, 1);
  assert.equal(normalizedB.sheets[0].rows[0].cells.Product, 'TAWL 2.0');
  assert.equal(normalizedB.sheets[0].rows[0].cells.State, 'NY');
});

test('normalizeDirectoryTreePayload and indexDirectoryTree index folders, csv files, and rows with ancestor chains', () => {
  const rawTree: DirectoryTreeJsonNode = createDefaultSampleDirectoryTreePayload();
  const normalized = normalizeDirectoryTreePayload(rawTree);
  const index = indexDirectoryTree(normalized);

  assert.equal(index.allFiles.length, 3);
  assert.equal(index.allRows.length, 6);

  const avsRow0 = index.rowsById.get('TestData/VoiceSignature/AVS_StateRestrictions.csv::r0');
  assert.ok(avsRow0);
  assert.equal(avsRow0.fileName, 'AVS_StateRestrictions.csv');
  assert.deepEqual(avsRow0.ancestorNodeIds, [
    'folder::root',
    'folder::TestData',
    'folder::TestData/VoiceSignature',
    'file::TestData/VoiceSignature/AVS_StateRestrictions.csv',
  ]);
});

test('resolveTargetVisualAnchor falls back to collapsed parent folder or collapsed CSV file port', () => {
  const index = indexDirectoryTree(
    normalizeDirectoryTreePayload(createDefaultSampleDirectoryTreePayload())
  );
  const targetRowId = 'TestData/VoiceSignature/AVS_StateRestrictions.csv::r0';

  // 1. When all ancestors and CSV file are expanded -> anchors directly to CSV row port
  const allExpanded = new Set([
    'folder::root',
    'folder::TestData',
    'folder::TestData/VoiceSignature',
    'file::TestData/VoiceSignature/AVS_StateRestrictions.csv',
  ]);
  const direct = resolveTargetVisualAnchor(targetRowId, index, allExpanded);
  assert.ok(direct);
  assert.equal(direct.kind, 'csv_row');
  assert.equal(direct.isCollapsedFallback, false);
  assert.equal(direct.anchorNodeId, targetRowId);

  // 2. When CSV file is collapsed -> anchors to the collapsed CSV file port
  const fileCollapsed = new Set([
    'folder::root',
    'folder::TestData',
    'folder::TestData/VoiceSignature',
  ]);
  const fallbackFile = resolveTargetVisualAnchor(targetRowId, index, fileCollapsed);
  assert.ok(fallbackFile);
  assert.equal(fallbackFile.kind, 'collapsed_file');
  assert.equal(fallbackFile.isCollapsedFallback, true);
  assert.equal(
    fallbackFile.anchorNodeId,
    'file::TestData/VoiceSignature/AVS_StateRestrictions.csv'
  );

  // 3. When parent folder 'folder::TestData' is collapsed -> anchors to 'folder::TestData' port
  const folderCollapsed = new Set(['folder::root']);
  const fallbackFolder = resolveTargetVisualAnchor(targetRowId, index, folderCollapsed);
  assert.ok(fallbackFolder);
  assert.equal(fallbackFolder.kind, 'collapsed_folder');
  assert.equal(fallbackFolder.isCollapsedFallback, true);
  assert.equal(fallbackFolder.anchorNodeId, 'folder::TestData');
});

test('workbookTreeMappingReducer supports 1:N linking, duplicate prevention, removal, clear, and tree toggle', () => {
  let state = createInitialMappingState({
    initialSheet: 'Test Scenarios',
    initialExpandedNodeIds: ['folder::root', 'folder::TestData'],
  });

  // START_LINK from Workbook Row #0
  state = workbookTreeMappingReducer(state, {
    type: 'START_LINK',
    payload: {
      sourceSheet: 'Test Scenarios',
      sourceRowIndex: 0,
      sourceRowId: 'Test Scenarios::R2',
      sourceKeyColumn: 'Scenario',
      sourceRowSummary: 'Voice signature restriction',
      startX: 100,
      startY: 120,
    },
  });
  assert.ok(state.activeDragLink);
  assert.equal(state.activeDragLink.sourceRowId, 'Test Scenarios::R2');

  // COMPLETE_LINK to Target CSV Row #0
  state = workbookTreeMappingReducer(state, {
    type: 'COMPLETE_LINK',
    payload: {
      targetFileId: 'file::TestData/VoiceSignature/AVS_StateRestrictions.csv',
      targetFilePath: 'TestData/VoiceSignature/AVS_StateRestrictions.csv',
      targetFileName: 'AVS_StateRestrictions.csv',
      targetCsvRowIndex: 0,
      targetRowId: 'TestData/VoiceSignature/AVS_StateRestrictions.csv::r0',
      keepSourceActive: true,
    },
  });
  assert.equal(state.links.length, 1);
  assert.ok(state.activeDragLink); // kept active for 1:N

  // Attempt duplicate COMPLETE_LINK to the exact same Target CSV Row #0 -> prevented
  state = workbookTreeMappingReducer(state, {
    type: 'COMPLETE_LINK',
    payload: {
      targetFileId: 'file::TestData/VoiceSignature/AVS_StateRestrictions.csv',
      targetFilePath: 'TestData/VoiceSignature/AVS_StateRestrictions.csv',
      targetFileName: 'AVS_StateRestrictions.csv',
      targetCsvRowIndex: 0,
      targetRowId: 'TestData/VoiceSignature/AVS_StateRestrictions.csv::r0',
      keepSourceActive: true,
    },
  });
  assert.equal(state.links.length, 1);

  // COMPLETE_LINK from same Workbook Row #0 to a second Target CSV Row #1 (1:N allowed!)
  state = workbookTreeMappingReducer(state, {
    type: 'COMPLETE_LINK',
    payload: {
      targetFileId: 'file::TestData/VoiceSignature/AVS_StateRestrictions.csv',
      targetFilePath: 'TestData/VoiceSignature/AVS_StateRestrictions.csv',
      targetFileName: 'AVS_StateRestrictions.csv',
      targetCsvRowIndex: 1,
      targetRowId: 'TestData/VoiceSignature/AVS_StateRestrictions.csv::r1',
      keepSourceActive: false,
    },
  });
  assert.equal(state.links.length, 2);
  assert.equal(state.activeDragLink, null);

  // TOGGLE_TREE_NODE collapses 'folder::TestData'
  state = workbookTreeMappingReducer(state, {
    type: 'TOGGLE_TREE_NODE',
    payload: { nodeId: 'folder::TestData' },
  });
  assert.ok(!state.expandedNodeIds.includes('folder::TestData'));

  // REMOVE_LINK removes first link
  const firstLinkId = state.links[0].id;
  state = workbookTreeMappingReducer(state, {
    type: 'REMOVE_LINK',
    payload: { linkId: firstLinkId },
  });
  assert.equal(state.links.length, 1);

  // CLEAR_ALL_LINKS clears remaining links
  state = workbookTreeMappingReducer(state, { type: 'CLEAR_ALL_LINKS' });
  assert.equal(state.links.length, 0);
});

test('buildMapperOutputPayload and generateAzureDevOpsWikiMarkdown emit correlated 1:N dataset and Mermaid graph LR', () => {
  const wbRaw = createDefaultSampleWorkbookPayload();
  const dirRaw = createDefaultSampleDirectoryTreePayload();
  const output = buildMapperOutputPayload(wbRaw, dirRaw, [
    {
      id: 'link-1',
      sourceSheet: 'Test Scenarios',
      sourceRowIndex: 0,
      sourceRowId: 'Test Scenarios::R2',
      sourceKeyColumn: 'Scenario',
      targetFileId: 'file::TestData/VoiceSignature/AVS_StateRestrictions.csv',
      targetFilePath: 'TestData/VoiceSignature/AVS_StateRestrictions.csv',
      targetFileName: 'AVS_StateRestrictions.csv',
      targetCsvRowIndex: 0,
      targetRowId: 'TestData/VoiceSignature/AVS_StateRestrictions.csv::r0',
      createdAt: '2026-11-03T00:00:00Z',
    },
    {
      id: 'link-2',
      sourceSheet: 'Test Scenarios',
      sourceRowIndex: 0,
      sourceRowId: 'Test Scenarios::R2',
      sourceKeyColumn: 'Scenario',
      targetFileId: 'file::TestData/VoiceSignature/AVS_StateRestrictions.csv',
      targetFilePath: 'TestData/VoiceSignature/AVS_StateRestrictions.csv',
      targetFileName: 'AVS_StateRestrictions.csv',
      targetCsvRowIndex: 1,
      targetRowId: 'TestData/VoiceSignature/AVS_StateRestrictions.csv::r1',
      createdAt: '2026-11-03T00:00:00Z',
    },
  ]);

  assert.equal(output.metrics.totalLinks, 2);
  assert.equal(output.metrics.totalSheetsLinked, 1);
  assert.equal(output.metrics.totalCsvFilesTargeted, 1);
  assert.equal(output.correlatedDataset.length, 1);
  assert.equal(output.correlatedDataset[0].targetCount, 2);
  assert.equal(output.flatJoinedRows.length, 2);
  assert.ok(output.azureDevOpsWikiMarkdown.includes('graph LR'));
  assert.ok(output.azureDevOpsWikiMarkdown.includes('subgraph Workbook'));
  assert.ok(output.azureDevOpsWikiMarkdown.includes('subgraph DirectoryTree'));
  assert.ok(output.azureDevOpsWikiMarkdown.includes('==>|"1:N"|'));
});

test('workbook-to-directory-mapper is registered in NODE_TYPES and validates in DAG graphs', () => {
  const def = nodeType('workbook-to-directory-mapper');
  assert.equal(def.label, 'Workbook to Directory Mapper');
  assert.equal(def.inputs.length, 2);

  const graph: WorkflowGraph = {
    version: 1,
    nodes: [
      { id: 'wb-source', type: 'convert-workbook-to-json', label: 'Convert Workbook to JSON' },
      { id: 'dir-source', type: 'qualiframe-scanner', label: 'Qualiframe Data to JSON' },
      {
        id: 'wb-dir-mapper',
        type: 'workbook-to-directory-mapper',
        label: 'Workbook to Directory Mapper',
      },
    ],
    edges: [
      {
        id: 'e1',
        source: 'wb-source',
        sourcePort: 'output',
        target: 'wb-dir-mapper',
        targetPort: 'workbook',
      },
      {
        id: 'e2',
        source: 'dir-source',
        sourcePort: 'output',
        target: 'wb-dir-mapper',
        targetPort: 'directoryTree',
      },
    ],
  };

  validateGraph(graph);
});
