export interface WorkbookCell {
  column: number;
  address: string;
  value: string | number | boolean | null;
  hyperlink?: string;
}

export interface WorkbookRow {
  row: number;
  cells: WorkbookCell[];
}

export interface WorkbookSheet {
  name: string;
  rows: WorkbookRow[];
  metadata?: {
    columns: Array<{ column: number; label: string; types: string[] }>;
    headerRow: number;
    rowStart?: number;
    rowEnd?: number;
    rowCount: number;
  };
}

export interface WorkbookDocument {
  sourceFile: string;
  generatedAt: string;
  worksheets: WorkbookSheet[];
}

export interface SearchPhrase {
  worksheetName: string;
  sourceRow: number;
  sourceAddress: string;
  sourceText: string;
  phrase: string;
}

export type ProcessTraceLevel = 'high' | 'medium' | 'low';

export interface ProcessTraceEvent {
  nodeName: string;
  level: ProcessTraceLevel;
  message: string;
  details?: Record<string, unknown>;
  timestamp: string;
}

export interface WorkItemMatch {
  id: number;
  title: string;
  workItemType: string;
  state: string;
  url: string;
  assignedTo: string;
  updatedBy: string;
  matchedField: string;
  matchedTerm: string;
  matchedValue: string;
  matchedPhrase: SearchPhrase;
}

export interface WorkflowNode {
  name: string;
  dependencies: string[];
  run: () => Promise<void>;
}

export interface WorkItemContent {
  id: number;
  rev: number;
  workItemType: string;
  title: string;
  state: string;
  url: string;
  areaPath: string;
  changedDate: string;
  descriptionHtml: string;
  acceptanceCriteriaHtml: string;
  commentsText: string;
  attachmentsText: string;
  linksText: string;
  fields: Record<string, unknown>;
  searchableText: string;
}

export interface MediaAsset {
  workItemId: number;
  attachmentId: string;
  fileName: string;
  relativePath: string;
  sourceUrl: string;
}

export interface CodeArtifact {
  filePath: string;
  symbolName?: string;
  lineStart?: number;
  lineEnd?: number;
  artifactType?: string;
}

export interface TraceabilityLink {
  workItemId: number;
  codeArtifactId: number;
  relationshipType: string;
}
