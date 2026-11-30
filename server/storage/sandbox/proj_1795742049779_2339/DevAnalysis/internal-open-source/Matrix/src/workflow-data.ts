import path from 'node:path';
import { deriveSearchPhrases } from './workbook-service.js';
import { loadWorkbookSync } from './workbook-cache.js';
import { applyConvertWorkbookSelection, type ConvertWorkbookSelection } from './workbook-selection.js';
import type { SearchPhrase, WorkbookDocument } from './types.js';
import { validateMappingConfig, valuesAtPath, type DataMapping, type WorkflowGraph, type GraphEdge } from './workflow-model.js';
import { isWorkbook, textRecords } from './workflow-values.js';
export { isWorkbook, textRecords } from './workflow-values.js';
export function readSelectedWorkbook(inputDir: string, fallbackPath: string, config: ConvertWorkbookSelection): WorkbookDocument {
  const fullPath = config.selectedFile ? path.resolve(inputDir, config.selectedFile) : fallbackPath;
  if (config.selectedFile && !fullPath.startsWith(path.resolve(inputDir) + path.sep)) throw new Error('Workbook must be inside the input directory.');
  if (!fullPath) throw new Error('Select a workbook file.');
  return { ...applyConvertWorkbookSelection(loadWorkbookSync(fullPath), config), generatedAt: new Date().toISOString() };
}
export function mapEdgeData(inputs: Array<{ nodeId: string; data: unknown }>, config: Record<string, unknown>, edge: GraphEdge): unknown {
  validateMappingConfig(config);
  const mappings = (config.mappings ?? []) as DataMapping[];
  if (!Array.isArray(mappings)) throw new Error('Splitter mappings must be an array.');
  const passthrough = (config.passthroughEdges ?? []) as string[];
  const selected = mappings.filter((mapping) => mapping.edgeId === edge.id);
  if (!selected.length) {
    if (!passthrough.includes(edge.id)) return [];
    return inputs.length === 1 ? inputs[0].data : inputs.map((input) => input.data);
  }
  const results = selected.flatMap((mapping) => {
    const matchingInputs = inputs.filter((input) => !mapping.inputNodeId || input.nodeId === mapping.inputNodeId);
    if (!matchingInputs.length) throw new Error(`Mapping ${mapping.id} references a disconnected input.`);
    return matchingInputs.flatMap((input) => {
      if (mapping.sheetName) {
        if (!isWorkbook(input.data)) throw new Error(`Mapping ${mapping.id} expects workbook data.`);
        const sheet = input.data.worksheets.find((sheet) => sheet.name === mapping.sheetName);
        if (!sheet) throw new Error(`Mapped sheet ${mapping.sheetName} is no longer selected.`);
        if (mapping.columns?.some((column) => !sheet.metadata?.columns.some((item) => item.column === column))) throw new Error(`Mapping ${mapping.id} references an unselected column.`);
        if (mapping.rowStart !== undefined && mapping.rowEnd !== undefined && mapping.rowStart > mapping.rowEnd) throw new Error(`Invalid row range in mapping ${mapping.id}.`);
        return [applyConvertWorkbookSelection(input.data, {
          selectedSheet: mapping.sheetName,
          selectedColumns: mapping.columns,
          rowStart: mapping.rowStart ?? sheet.metadata?.rowStart,
          rowEnd: mapping.rowEnd ?? sheet.metadata?.rowEnd,
        })];
      }
      const values = valuesAtPath(input.data, mapping.path ?? '/');
      if (!values.length) throw new Error(`Mapped path ${mapping.path} no longer exists.`);
      return values;
    });
  });
  return results.length === 1 ? results[0] : results;
}
export function deriveFromData(data: unknown, config: Record<string, unknown>, defaultLimit = 0): SearchPhrase[] {
  const records = textRecords(data);
  const max = config.maxPhrases ?? defaultLimit;
  if (typeof max !== 'number' || !Number.isInteger(max) || max < 0) throw new Error('Max phrases must be a non-negative integer.');
  const workbook: WorkbookDocument = {
    sourceFile: 'mapped-json', generatedAt: new Date().toISOString(),
    worksheets: records.map((record) => ({ name: record.source, rows: [{ row: record.row, cells: [{ column: 1, address: record.address, value: record.text }] }] })),
  };
  const excluded = new Set((config.excludedPhrases ?? []) as string[]);
  const phrases = deriveSearchPhrases(workbook, max).filter((phrase) => !excluded.has(phrase.phrase));
  const additional = [...(config.additionalPhrases ?? []) as string[], ...Object.values((config.additionalPhrasesByScenario ?? {}) as Record<string, string[]>).flat()];
  for (const phrase of additional.map((phrase) => phrase.trim()).filter(Boolean)) if (!phrases.some((existing) => existing.phrase === phrase)) phrases.push({ worksheetName: 'Custom', sourceRow: 0, sourceAddress: 'custom', sourceText: phrase, phrase });
  return phrases;
}
export function upstreamRevisionInput(graph: WorkflowGraph, nodeId: string, configs: Record<string, Record<string, unknown>>): unknown {
  return { node: graph.nodes.find((node) => node.id === nodeId), config: configs[nodeId] ?? {}, inputs: graph.edges.filter((edge) => edge.target === nodeId).map((edge) => ({ edge, upstream: upstreamRevisionInput(graph, edge.source, configs) })) };
}
