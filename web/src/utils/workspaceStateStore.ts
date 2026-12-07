// Persistent per-project UI state store for OCR Line Inspector & Analyzer Sandbox IDE.
// Keeps state across tab switches, sub-view toggles, project switches, and session reloads.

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
  centerViewMode?: 'bridge' | 'editor' | 'diff' | 'lineage';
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

const ocrMemoryStore = new Map<string, OcrInspectorSavedState>();
const analyzerMemoryStore = new Map<string, AnalyzerSandboxSavedState>();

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

export function loadOcrInspectorState(projectId?: string): OcrInspectorSavedState {
  const key = projectId || 'default';
  const mem = ocrMemoryStore.get(key);
  if (mem) return mem;
  const fromSession = safeSessionRead<OcrInspectorSavedState>(`sf_ocr_inspector_state_${key}`);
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
  return next;
}

export function loadAnalyzerSandboxState(projectId?: string): AnalyzerSandboxSavedState {
  const key = projectId || 'default';
  const mem = analyzerMemoryStore.get(key);
  if (mem) return mem;
  const fromSession = safeSessionRead<AnalyzerSandboxSavedState>(`sf_analyzer_sandbox_state_${key}`);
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
  return next;
}
