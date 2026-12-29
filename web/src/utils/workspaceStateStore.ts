// Persistent per-project UI state store for Explorer Tree, Chained Descending Selections,
// OCR Line Inspector, and Analyzer Sandbox IDE.
// Keeps state across tab switches, sub-view toggles, project switches, and reloads.

export interface ExplorerTreeSavedState {
  expandedBundleIds: string[];
  expandedPartKeys: string[];
  expandedFileFrameKeys: string[];
  expandedPartOnlyFramesKeys: string[];
  collapsedPartFolderKeys: string[];
  collapsedMapChipKeys: string[];
  expandedMapJsonKeys: string[];
  partFileFilters: Record<string, string>;
  lastPartProjectByBundle: Record<string, string>;
}

export interface ProjectChainedSelection {
  selectedFileKey?: string | null;
  selectedFilePath?: string | null;
  selectedFrameId?: string | null;
  selectedLineNumber?: number | null;
  inspectorMode?: 'live' | 'single' | 'ocr_inspect';
  updatedAt?: number;
}

export interface OcrInspectorSavedState {
  selectedFrameId?: string | null;
  activeLineNumber?: number | null;
  stripWidth?: number;
  leftSplitPct?: number;
  showYBandOverlay?: boolean;
  canvasZoom?: number;
  searchQuery?: string;
  rowFilter?: 'all' | 'mismatches' | 'blank_locked' | 'pre_fixed';
  viewScope?: 'frame' | 'document';
  tableScrollTop?: number;
  canvasScrollTop?: number;
  canvasScrollLeft?: number;
  showInlineMdDrawer?: boolean;
  inlineMdDrawerHeight?: number;
}

export interface AnalyzerSandboxSavedState {
  centerViewMode?: 'sandbox' | 'table' | 'bridge' | 'editor' | 'diff' | 'lineage';
  vfsScopeFilter?: 'all' | 'parsed_100' | 'ast_errors';
  monacoDiffMode?: boolean;
  activeCategoryFilter?: string | null;
  selectedFilePath?: string;
  focusedFileLine?: number;
  selectedBundleLine?: number | null;
  fileSearchQuery?: string;
  showLoupe?: boolean;
  showInlineMdScanPanel?: boolean;
  inlineMdScanPanelHeight?: number;
  inlineScanViewMode?: 'context' | 'full';
  showAttributeTable?: boolean;
  mdLeftScrollTop?: number;
  mdRightScrollTop?: number;
  editorScrollTop?: number;
  vfsTreeScrollTop?: number;
  diffScope?: 'all' | 'active';
  diffLayoutMode?: 'side-by-side' | 'unified';
}

const EXPLORER_TREE_STORAGE_KEY = 'rehydrate_explorer_tree_v1';
const PROJECT_CHAIN_STORAGE_PREFIX = 'rehydrate_project_chain_v1_';

let explorerTreeMemCache: ExplorerTreeSavedState | null = null;
const projectChainMemoryStore = new Map<string, ProjectChainedSelection>();
const ocrMemoryStore = new Map<string, OcrInspectorSavedState>();
const analyzerMemoryStore = new Map<string, AnalyzerSandboxSavedState>();

function safeLocalRead<T>(storageKey: string): T | null {
  try {
    const raw = window.localStorage.getItem(storageKey);
    if (!raw) return null;
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

function safeLocalWrite(storageKey: string, value: unknown): void {
  try {
    window.localStorage.setItem(storageKey, JSON.stringify(value));
  } catch {
    // Ignore storage quota or restricted-mode errors
  }
}

function safeSessionRead<T>(storageKey: string): T | null {
  try {
    const raw = window.sessionStorage.getItem(storageKey);
    if (!raw) return null;
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

function safeSessionWrite(storageKey: string, value: unknown): void {
  try {
    window.sessionStorage.setItem(storageKey, JSON.stringify(value));
  } catch {
    // Ignore storage quota or restricted-mode errors
  }
}

const DEFAULT_EXPLORER_TREE_STATE: ExplorerTreeSavedState = {
  expandedBundleIds: [],
  expandedPartKeys: [],
  expandedFileFrameKeys: [],
  expandedPartOnlyFramesKeys: [],
  collapsedPartFolderKeys: [],
  collapsedMapChipKeys: [],
  expandedMapJsonKeys: [],
  partFileFilters: {},
  lastPartProjectByBundle: {},
};

export function loadExplorerTreeState(): ExplorerTreeSavedState {
  if (explorerTreeMemCache) return explorerTreeMemCache;
  const fromDisk = safeLocalRead<Partial<ExplorerTreeSavedState>>(EXPLORER_TREE_STORAGE_KEY);
  const merged: ExplorerTreeSavedState = {
    expandedBundleIds: Array.isArray(fromDisk?.expandedBundleIds) ? fromDisk.expandedBundleIds : [],
    expandedPartKeys: Array.isArray(fromDisk?.expandedPartKeys) ? fromDisk.expandedPartKeys : [],
    expandedFileFrameKeys: Array.isArray(fromDisk?.expandedFileFrameKeys) ? fromDisk.expandedFileFrameKeys : [],
    expandedPartOnlyFramesKeys: Array.isArray(fromDisk?.expandedPartOnlyFramesKeys) ? fromDisk.expandedPartOnlyFramesKeys : [],
    collapsedPartFolderKeys: Array.isArray(fromDisk?.collapsedPartFolderKeys) ? fromDisk.collapsedPartFolderKeys : [],
    collapsedMapChipKeys: Array.isArray(fromDisk?.collapsedMapChipKeys) ? fromDisk.collapsedMapChipKeys : [],
    expandedMapJsonKeys: Array.isArray(fromDisk?.expandedMapJsonKeys) ? fromDisk.expandedMapJsonKeys : [],
    partFileFilters: fromDisk?.partFileFilters && typeof fromDisk.partFileFilters === 'object' ? fromDisk.partFileFilters : {},
    lastPartProjectByBundle: fromDisk?.lastPartProjectByBundle && typeof fromDisk.lastPartProjectByBundle === 'object' ? fromDisk.lastPartProjectByBundle : {},
  };
  explorerTreeMemCache = merged;
  return merged;
}

export function saveExplorerTreeState(patch: Partial<ExplorerTreeSavedState>): ExplorerTreeSavedState {
  const prev = loadExplorerTreeState();
  const next: ExplorerTreeSavedState = {
    ...prev,
    ...patch,
  };
  explorerTreeMemCache = next;
  safeLocalWrite(EXPLORER_TREE_STORAGE_KEY, next);
  return next;
}

export function loadProjectSelectionChain(projectId?: string | null): ProjectChainedSelection {
  if (!projectId) return {};
  const mem = projectChainMemoryStore.get(projectId);
  if (mem) return mem;
  const fromDisk = safeLocalRead<ProjectChainedSelection>(`${PROJECT_CHAIN_STORAGE_PREFIX}${projectId}`);
  if (fromDisk && typeof fromDisk === 'object') {
    projectChainMemoryStore.set(projectId, fromDisk);
    return fromDisk;
  }
  return {};
}

export function saveProjectSelectionChain(
  projectId: string | undefined | null,
  patch: Partial<ProjectChainedSelection>
): ProjectChainedSelection {
  if (!projectId) return {};
  const next: ProjectChainedSelection = {
    ...loadProjectSelectionChain(projectId),
    ...patch,
    updatedAt: Date.now(),
  };
  projectChainMemoryStore.set(projectId, next);
  safeLocalWrite(`${PROJECT_CHAIN_STORAGE_PREFIX}${projectId}`, next);
  return next;
}

export function loadOcrInspectorState(projectId?: string): OcrInspectorSavedState {
  const key = projectId || 'default';
  const mem = ocrMemoryStore.get(key);
  if (mem) return mem;
  const fromSession =
    safeLocalRead<OcrInspectorSavedState>(`sf_ocr_inspector_state_${key}`) ||
    safeSessionRead<OcrInspectorSavedState>(`sf_ocr_inspector_state_${key}`);
  if (fromSession && typeof fromSession === 'object') {
    ocrMemoryStore.set(key, fromSession);
    return fromSession;
  }
  return {};
}

export function saveOcrInspectorState(
  projectId: string | undefined,
  patch: Partial<OcrInspectorSavedState>
): OcrInspectorSavedState {
  const key = projectId || 'default';
  const next: OcrInspectorSavedState = {
    ...loadOcrInspectorState(key),
    ...patch,
  };
  ocrMemoryStore.set(key, next);
  safeSessionWrite(`sf_ocr_inspector_state_${key}`, next);
  safeLocalWrite(`sf_ocr_inspector_state_${key}`, next);
  return next;
}

export function loadAnalyzerSandboxState(projectId?: string): AnalyzerSandboxSavedState {
  const key = projectId || 'default';
  const mem = analyzerMemoryStore.get(key);
  if (mem) return mem;
  const fromSession =
    safeLocalRead<AnalyzerSandboxSavedState>(`sf_analyzer_sandbox_state_${key}`) ||
    safeSessionRead<AnalyzerSandboxSavedState>(`sf_analyzer_sandbox_state_${key}`);
  if (fromSession && typeof fromSession === 'object') {
    analyzerMemoryStore.set(key, fromSession);
    return fromSession;
  }
  return {};
}

export function saveAnalyzerSandboxState(
  projectId: string | undefined,
  patch: Partial<AnalyzerSandboxSavedState>
): AnalyzerSandboxSavedState {
  const key = projectId || 'default';
  const next: AnalyzerSandboxSavedState = {
    ...loadAnalyzerSandboxState(key),
    ...patch,
  };
  analyzerMemoryStore.set(key, next);
  safeSessionWrite(`sf_analyzer_sandbox_state_${key}`, next);
  safeLocalWrite(`sf_analyzer_sandbox_state_${key}`, next);
  return next;
}

export { DEFAULT_EXPLORER_TREE_STATE };
