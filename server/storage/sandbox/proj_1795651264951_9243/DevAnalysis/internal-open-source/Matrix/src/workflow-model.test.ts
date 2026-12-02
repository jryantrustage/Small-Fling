import assert from 'node:assert/strict';
import test from 'node:test';
import { DEFAULT_GRAPH } from './workflow-definition.js';
import { inferSchema, schemaPaths, validateGraph, validateSupplemental, valuesAtPath, type WorkflowGraph } from './workflow-model.js';
import { applyConvertWorkbookSelection } from './workbook-selection.js';
import { mapEdgeData, deriveFromData } from './workflow-data.js';
import type { WorkbookDocument } from './types.js';
const workbook: WorkbookDocument = { sourceFile: 'test.xlsx', generatedAt: '', worksheets: [
  { name: 'First', rows: [
    { row: 1, cells: [{ column: 1, address: 'A1', value: 'Product' }, { column: 3, address: 'C1', value: 'Scenario' }] },
    { row: 2, cells: [{ column: 1, address: 'A2', value: 'One' }, { column: 3, address: 'C2', value: 'Collect routing number' }] },
    { row: 3, cells: [{ column: 1, address: 'A3', value: 'Two' }, { column: 3, address: 'C3', value: 'Collect voice signature' }] },
  ] },
  { name: 'Second', rows: [{ row: 1, cells: [{ column: 2, address: 'B1', value: 'Figma URL' }] }] },
] };
test('registered types support repeated instances, fan-out, and reject cycles or incompatible inputs', () => {
  validateGraph(DEFAULT_GRAPH);
  const graph: WorkflowGraph = { version: 1, nodes: [{ id: 'a', type: 'persist-json', label: 'A' }, { id: 'b', type: 'persist-json', label: 'B' }, { id: 'c', type: 'persist-json', label: 'C' }], edges: [{ id: 'ab', source: 'a', sourcePort: 'output', target: 'b', targetPort: 'data' }, { id: 'ac', source: 'a', sourcePort: 'output', target: 'c', targetPort: 'data' }] };
  validateGraph(graph);
  assert.throws(() => validateGraph({ ...graph, edges: [...graph.edges, { id: 'ba', source: 'b', sourcePort: 'output', target: 'a', targetPort: 'data' }] }), /cycle/);
  assert.throws(() => validateGraph({ ...graph, nodes: [...graph.nodes, graph.nodes[0]] }), /unique/);
  assert.throws(() => validateGraph({ ...graph, edges: [{ ...graph.edges[0], targetPort: 'missing' }] }), /Incompatible/);
});
test('workbook selection preserves sparse original headers and types even when rows exclude header', () => {
  const selected = applyConvertWorkbookSelection(workbook, { selectedSheets: ['First'], sheetSelections: { First: { selectedColumns: [3], rowStart: 2, rowEnd: 2 } } });
  assert.deepEqual(selected.worksheets[0].metadata?.columns, [{ column: 3, label: 'Scenario', types: ['string'] }]);
  assert.equal(selected.worksheets[0].metadata?.headerRow, 1);
  assert.equal(selected.worksheets[0].metadata?.rowCount, 1);
  assert.deepEqual(selected.worksheets[0].rows[0].cells.map((cell) => cell.column), [3]);
  assert.deepEqual(applyConvertWorkbookSelection(workbook, { selectedSheets: [] }).worksheets, []);
  assert.deepEqual(applyConvertWorkbookSelection(workbook, { selectedSheet: 'First', selectedColumns: [] }).worksheets[0].metadata?.columns, []);
  assert.throws(() => applyConvertWorkbookSelection(workbook, { selectedSheet: 'First', rowStart: 3, rowEnd: 2 }), /Start row/);
});
test('splitter routes exact selected columns and row ranges per edge, preserves shapes and rejects stale fields', () => {
  const selected = applyConvertWorkbookSelection(workbook, { selectedSheets: ['First'] });
  const edge = { id: 'one', source: 'split', sourcePort: 'output', target: 'derive', targetPort: 'data' };
  const config = { mappings: [{ id: 'm', edgeId: 'one', sheetName: 'First', columns: [3], rowStart: 2, rowEnd: 2 }] };
  const result = mapEdgeData([{ nodeId: 'persist', data: selected }], config, edge) as WorkbookDocument;
  assert.equal(result.worksheets[0].rows.length, 1);
  assert.deepEqual(result.worksheets[0].rows[0].cells.map((cell) => cell.address), ['C2']);
  assert.ok(deriveFromData(result, {}).some((phrase) => phrase.phrase === 'routing number'));
  assert.deepEqual(mapEdgeData([{ nodeId: 'persist', data: selected }], config, { ...edge, id: 'other' }), []);
  assert.throws(() => mapEdgeData([{ nodeId: 'persist', data: applyConvertWorkbookSelection(workbook, { selectedSheet: 'First', selectedColumns: [1] }) }], config, edge), /unselected column/);
  assert.deepEqual(mapEdgeData([{ nodeId: 'source', data: { people: [{ id: 1, name: 'A' }] } }], { mappings: [{ id: 'p', edgeId: 'one', path: '/people' }] }, edge), [{ id: 1, name: 'A' }]);
});
test('heterogeneous JSON schemas and supplemental settings preserve explicit semantics', () => {
  const schema = inferSchema({ list: [{ id: 1 }, { id: 'two', optional: true }] });
  assert.deepEqual(schema.properties?.list.items?.properties?.id.types, ['number', 'string']);
  assert.equal(schema.properties?.list.items?.properties?.optional.optional, true);
  assert.ok(schemaPaths(schema).includes('/list/*/optional'));
  assert.deepEqual(valuesAtPath({ list: [{ id: 1 }, { id: 2 }] }, '/list/*/id'), [1, 2]);
  validateSupplemental({ keys: [{ path: '/list/*', field: '/id' }] });
  assert.throws(() => validateSupplemental({ relationships: [{ sourcePath: 'bad' }] }), /pointer/);
  assert.throws(() => validateSupplemental({ guesses: true }), /Unknown/);
});
