export type WorkflowTelemetryKind = 'workbook' | 'worksheets' | 'phraseCount' | 'phraseMatches' | 'matchCount' | 'contentSync' | 'workItemFetch' | 'resultsDisplay';

export interface ArtifactCount { name: string; count: number }
export interface NodeArtifactSummary {
  count: number;
  revision: string;
  types: string[];
  createdAt?: string;
  details?: { sourceFile?: string; worksheets?: ArtifactCount[]; phrases?: number; phraseSources?: ArtifactCount[]; workItems?: number; workItemTypes?: ArtifactCount[]; topPhrases?: ArtifactCount[]; outputs?: ArtifactCount[] };
}
export interface WorkItemCacheStatus {
  workItemCount: number;
  mediaAssetCount: number;
  workItemsByType: ArtifactCount[];
  newestChangedDate: string | null;
  watermarks: Record<string, string | null>;
  testQueries?: Record<string, { count: number; at: string }>;
}

export interface WorkflowNodeDefinition {
  id: string;
  type?: string;
  label: string;
  dependencies: string[];
  telemetry: WorkflowTelemetryKind;
}

export interface SearchTraceEvent {
  phase: 'searching' | 'result' | 'error';
  phrase: string;
  wiql: string;
  matchCount?: number;
  error?: string;
}

export type ProcessTraceLevel = 'high' | 'medium' | 'low';

export interface ProcessTraceEvent {
  nodeName: string;
  level: ProcessTraceLevel;
  message: string;
  details?: Record<string, unknown>;
  timestamp: string;
}


export type NodeExecutionStatus = 'idle' | 'running' | 'completed' | 'failed';

export interface NodeState {
  node_name: string;
  status: string;
  error_message: string | null;
  updated_at: string;
}

export interface WorkItemMatchRow {
  work_item_id: number;
  title: string;
  work_item_type: string;
  state: string;
  url: string;
  worksheet_name: string;
  source_row: number;
  source_address: string;
  source_text: string;
  matched_phrase: string;
  assigned_to: string;
  updated_by: string;
  matched_field: string;
  matched_term: string;
  matched_value: string;
}

export interface FigmaLinkRow {
  url: string;
  work_item_ids: number[];
  work_item_titles: string[];
  work_item_urls: string[];
  occurrence_count: number;
}

export interface RunSummary {
  run?: { id: number; sourceFile: string; startedAt: string };
  nodes: NodeState[];
  worksheets: Array<{ worksheet_name: string; row_count: number }>;
  phraseCount: number;
  matches: WorkItemMatchRow[];
  phraseMatchCounts: Array<{ worksheet_name: string; source_row: number; matched_phrase: string; count: number }>;
  figmaLinks: FigmaLinkRow[];
  contentSync: { workItemCount: number; mediaAssetCount: number; workItemsByType: Array<{ work_item_type: string; count: number }> };
}

export function nodeStatus(summary: RunSummary | null, nodeId: string, live?: Record<string, { status: string }>): NodeExecutionStatus {
  const liveState = live?.[nodeId];
  if (liveState) {
    if (liveState.status === 'failed') return 'failed';
    if (liveState.status === 'completed') return 'completed';
    if (liveState.status === 'running') return 'running';
  }
  if (!summary) return 'idle';
  const entries = summary.nodes.filter((n) => n.node_name === nodeId);
  if (entries.length === 0) return 'idle';
  const latest = entries[entries.length - 1];
  if (latest.status === 'failed') return 'failed';
  if (latest.status === 'completed') return 'completed';
  if (latest.status === 'running') return 'running';
  return 'idle';
}

export function nodeError(summary: RunSummary | null, nodeId: string, live?: Record<string, { error: string | null }>): string | null {
  const liveState = live?.[nodeId];
  if (liveState?.error) return liveState.error;
  if (!summary) return null;
  const entries = summary.nodes.filter((n) => n.node_name === nodeId && n.error_message);
  return entries.length > 0 ? entries[entries.length - 1].error_message : null;
}
