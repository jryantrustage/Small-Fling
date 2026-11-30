import { nodeType, type WorkflowGraph } from './workflow-model.js';
export const NODE_IDS = {
  fetchWorkItems: 'fetch-work-items',
  upsertWorkItems: 'upsert-work-items',
  convertWorkbook: 'convert-workbook-to-json',
  persistWorkbook: 'persist-json',
  mapData: 'map-data-splitter',
  deriveSearchPhrases: 'derive-search-phrases',
  deriveFigmaSearchPhrases: 'derive-search-phrases-for-figmas',
  searchAzureDevOps: 'search-azure-devops',
  searchFigmas: 'search-figmas',
  persistMatches: 'persist-work-item-matches',
  syncWorkItemContent: 'sync-work-item-content',
  resultsWorkItemMatches: 'results-work-item-matches',
  resultsFigmaLinks: 'results-figma-links',
} as const;
const instances = [
  [NODE_IDS.fetchWorkItems, 'fetch-work-items'],
  [NODE_IDS.upsertWorkItems, 'upsert-work-items'],
  [NODE_IDS.convertWorkbook, 'convert-workbook-to-json'],
  [NODE_IDS.persistWorkbook, 'persist-json'],
  [NODE_IDS.mapData, 'map-data-splitter'],
  [NODE_IDS.deriveSearchPhrases, 'derive-search-phrases'],
  [NODE_IDS.deriveFigmaSearchPhrases, 'derive-search-phrases'],
  [NODE_IDS.searchAzureDevOps, 'search-azure-devops'],
  [NODE_IDS.searchFigmas, 'search-figmas'],
  [NODE_IDS.persistMatches, 'persist-work-item-matches'],
  [NODE_IDS.syncWorkItemContent, 'sync-work-item-content'],
  [NODE_IDS.resultsWorkItemMatches, 'adhoc-query-view'],
  [NODE_IDS.resultsFigmaLinks, 'adhoc-query-view'],
];
const connections = [
  [NODE_IDS.fetchWorkItems, NODE_IDS.upsertWorkItems, 'items'],
  [NODE_IDS.convertWorkbook, NODE_IDS.persistWorkbook, 'data'],
  [NODE_IDS.persistWorkbook, NODE_IDS.mapData, 'data'],
  [NODE_IDS.mapData, NODE_IDS.deriveSearchPhrases, 'data'],
  [NODE_IDS.mapData, NODE_IDS.deriveFigmaSearchPhrases, 'data'],
  [NODE_IDS.deriveSearchPhrases, NODE_IDS.searchAzureDevOps, 'phrases'],
  [NODE_IDS.upsertWorkItems, NODE_IDS.searchAzureDevOps, 'cache'],
  [NODE_IDS.deriveFigmaSearchPhrases, NODE_IDS.searchFigmas, 'phrases'],
  [NODE_IDS.upsertWorkItems, NODE_IDS.searchFigmas, 'cache'],
  [NODE_IDS.searchAzureDevOps, NODE_IDS.persistMatches, 'matches'],
  [NODE_IDS.searchAzureDevOps, NODE_IDS.syncWorkItemContent, 'matches'],
  [NODE_IDS.searchAzureDevOps, NODE_IDS.resultsWorkItemMatches, 'data'],
  [NODE_IDS.persistMatches, NODE_IDS.resultsWorkItemMatches, 'data'],
  [NODE_IDS.searchFigmas, NODE_IDS.resultsFigmaLinks, 'data'],
  [NODE_IDS.syncWorkItemContent, NODE_IDS.resultsFigmaLinks, 'data'],
];
const DEFAULT_LABELS: Record<string, string> = {
  [NODE_IDS.deriveFigmaSearchPhrases]: 'Derive Search Phrases for Figmas',
  [NODE_IDS.resultsWorkItemMatches]: 'Work Item Matches',
  [NODE_IDS.resultsFigmaLinks]: 'Figmas Extracted from Work Item Description',
};
export const DEFAULT_NODE_CONFIGS: Record<string, Record<string, unknown>> = {
  [NODE_IDS.resultsWorkItemMatches]: {
    source: 'sqlite',
    tabName: 'Work Item Matches',
    inputTable: 'work_item_matches',
    queries: [
      {
        name: 'work_item_matches',
        sql: 'SELECT CAST(work_item_id AS TEXT) AS work_item_id, title, work_item_type, state, url, worksheet_name, source_row, source_address, source_text, matched_phrase, assigned_to, updated_by, matched_field, matched_term, matched_value FROM work_item_matches ORDER BY id DESC',
        parameters: [],
      },
    ],
    groupBy: ['worksheet_name', 'matched_phrase'],
  },
  [NODE_IDS.resultsFigmaLinks]: {
    source: 'sqlite',
    tabName: 'Figmas Extracted from Work Item Description',
    inputTable: 'figma_links',
    queries: [
      {
        name: 'figma_links',
        sql: 'SELECT url, work_item_ids, work_item_titles, work_item_urls, occurrence_count FROM figma_links ORDER BY url',
        parameters: [],
      },
    ],
  },
};
export const DEFAULT_GRAPH: WorkflowGraph = {
  version: 1,
  nodes: instances.map(([id, type]) => ({ id, type, label: DEFAULT_LABELS[id] ?? nodeType(type).label })),
  edges: connections.map(([source, target, targetPort]) => ({ id: `${source}--${target}`, source, sourcePort: 'output', target, targetPort })),
};
export interface WorkflowNodeDefinition {
  id: string;
  type?: string;
  label: string;
  dependencies: string[];
  telemetry: ReturnType<typeof nodeType>['telemetry'];
}
export function graphDefinitions(graph: WorkflowGraph): WorkflowNodeDefinition[] {
  return graph.nodes.map((node) => ({ ...node, dependencies: [...new Set(graph.edges.filter((edge) => edge.target === node.id).map((edge) => edge.source))], telemetry: nodeType(node.type).telemetry }));
}
