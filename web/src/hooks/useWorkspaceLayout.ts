import { useState, useRef, useCallback, useEffect } from 'react';
import type { Dispatch, SetStateAction } from 'react';
import { startDrag } from '../utils/apiClient';
import type { LeftDrawerKind, RightDrawerKind } from '../components/common/ContextualSideSheet';

export type WorkbenchPaneId =
  | 'explorer'
  | 'dag'
  | 'live_cam'
  | 'ocr_inspector'
  | 'analyzer_sandbox'
  | 'platform_master'
  | 'verified_lines'
  | 'bundle_map'
  | 'file_audit'
  | 'frame_trace'
  | 'dag_inspector';

export type VisiblePanesMap = Record<WorkbenchPaneId, boolean>;

export const DEFAULT_VISIBLE_PANES: VisiblePanesMap = {
  explorer: true,
  dag: true,
  live_cam: true,
  ocr_inspector: true,
  analyzer_sandbox: true,
  platform_master: false,
  verified_lines: false,
  bundle_map: false,
  file_audit: false,
  frame_trace: false,
  dag_inspector: false,
};

const STORAGE_PANES_KEY = 'rehydrate_simultaneous_panes_v1';
const STORAGE_TOP_HEIGHT_KEY = 'rehydrate_top_row_height_pct_v1';
const STORAGE_TOP_SPLIT_KEY = 'rehydrate_top_col_split_pct_v1';
const STORAGE_BOTTOM_SPLIT_KEY = 'rehydrate_bottom_col_split_pct_v1';
const STORAGE_RIGHT_SIDEBAR_PCT_KEY = 'rehydrate_right_sidebar_pct_v1';

function loadInitialVisiblePanes(): VisiblePanesMap {
  try {
    const raw = localStorage.getItem(STORAGE_PANES_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === 'object') {
        const merged: VisiblePanesMap = { ...DEFAULT_VISIBLE_PANES };
        for (const k of Object.keys(DEFAULT_VISIBLE_PANES) as WorkbenchPaneId[]) {
          if (typeof parsed[k] === 'boolean') merged[k] = parsed[k];
        }
        // Map inspection now lives in the consolidated Map Chip + Left Sidebar Map OCR Slide-Out Drawer
        merged.bundle_map = false;
        // Always ensure at least one main canvas pane is visible on startup
        if (!merged.dag && !merged.live_cam && !merged.ocr_inspector && !merged.analyzer_sandbox && !merged.platform_master && !merged.verified_lines && !merged.bundle_map && !merged.file_audit) {
          return { ...DEFAULT_VISIBLE_PANES };
        }
        return merged;
      }
    }
  } catch {}
  return { ...DEFAULT_VISIBLE_PANES };
}

function loadPct(key: string, fallback: number, min = 20, max = 80): number {
  try {
    const v = Number(localStorage.getItem(key));
    if (Number.isFinite(v) && v >= min && v <= max) return v;
  } catch {}
  return fallback;
}

export interface UseWorkspaceLayoutParams {
  inspectorMode: 'live' | 'single' | 'ocr_inspect';
  setInspectorMode: Dispatch<SetStateAction<'live' | 'single' | 'ocr_inspect'>>;
  setLiveMode: Dispatch<SetStateAction<'desktop' | 'phone'>>;
  setStreamKey: Dispatch<SetStateAction<number>>;
}

export function useWorkspaceLayout({
  inspectorMode,
  setInspectorMode,
  setLiveMode,
  setStreamKey,
}: UseWorkspaceLayoutParams) {
  // Simultaneous Multi-Pane Workbench state — EVERY pane is additive (toggling one NEVER closes or covers another!)
  const [visiblePanes, setVisiblePanes] = useState<VisiblePanesMap>(loadInitialVisiblePanes);
  const visiblePanesRef = useRef<VisiblePanesMap>(visiblePanes);
  visiblePanesRef.current = visiblePanes;
  const [soloPaneId, setSoloPaneId] = useState<WorkbenchPaneId | null>(null);

  // Resizable grid split ratios (persisted in localStorage)
  const [topRowHeightPct, setTopRowHeightPct] = useState<number>(() => loadPct(STORAGE_TOP_HEIGHT_KEY, 46, 22, 78));
  const [topPrimaryColPct, setTopPrimaryColPct] = useState<number>(() => loadPct(STORAGE_TOP_SPLIT_KEY, 58, 22, 78));
  const [bottomPrimaryColPct, setBottomPrimaryColPct] = useState<number>(() => loadPct(STORAGE_BOTTOM_SPLIT_KEY, 46, 22, 78));
  const [rightSidebarWidthPct, setRightSidebarWidthPct] = useState<number>(() => loadPct(STORAGE_RIGHT_SIDEBAR_PCT_KEY, 54, 28, 76));

  const [isDraggingRowSplit, setIsDraggingRowSplit] = useState(false);
  const [isDraggingTopColSplit, setIsDraggingTopColSplit] = useState(false);
  const [isDraggingBottomColSplit, setIsDraggingBottomColSplit] = useState(false);
  const [isDraggingRightSidebar, setIsDraggingRightSidebar] = useState(false);

  useEffect(() => {
    try { localStorage.setItem(STORAGE_PANES_KEY, JSON.stringify(visiblePanes)); } catch {}
  }, [visiblePanes]);

  // Escape exits Solo mode cleanly back to the full simultaneous multi-pane grid
  useEffect(() => {
    if (!soloPaneId) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        setSoloPaneId(null);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [soloPaneId]);

  // Open a pane additively without hiding/closing any other open pane!
  const openPane = useCallback((paneId: WorkbenchPaneId) => {
    setVisiblePanes((prev) => (prev[paneId] ? prev : { ...prev, [paneId]: true }));
    setSoloPaneId((prev) => (prev && prev !== paneId ? null : prev));
  }, []);

  // Close only the specified pane
  const closePane = useCallback((paneId: WorkbenchPaneId) => {
    setVisiblePanes((prev) => {
      if (!prev[paneId]) return prev;
      return { ...prev, [paneId]: false };
    });
    setSoloPaneId((prev) => (prev === paneId ? null : prev));
  }, []);

  // Toggle a single pane on/off independently (never shifts or closes sibling panes)
  const togglePane = useCallback((paneId: WorkbenchPaneId) => {
    const nextVal = !visiblePanesRef.current[paneId];
    setVisiblePanes((prev) => ({ ...prev, [paneId]: !prev[paneId] }));
    if (!nextVal) {
      setSoloPaneId((s) => (s === paneId ? null : s));
    } else {
      setSoloPaneId((s) => (s && s !== paneId ? null : s));
    }
  }, []);

  // Non-destructive temporary expand/restore for any single pane
  const toggleSoloPane = useCallback((paneId: WorkbenchPaneId) => {
    setVisiblePanes((prev) => (prev[paneId] ? prev : { ...prev, [paneId]: true }));
    setSoloPaneId((prev) => (prev === paneId ? null : paneId));
  }, []);

  // Restore the default balanced 5-pane simultaneous layout
  const resetSimultaneousLayout = useCallback(() => {
    setVisiblePanes({ ...DEFAULT_VISIBLE_PANES });
    setSoloPaneId(null);
    setFramesPanelWidth(286);
    setTopRowHeightPct(46);
    setTopPrimaryColPct(58);
    setBottomPrimaryColPct(46);
    setRightSidebarWidthPct(54);
    try {
      localStorage.setItem('mc_frames_panel_width', '286');
      localStorage.setItem(STORAGE_TOP_HEIGHT_KEY, '46');
      localStorage.setItem(STORAGE_TOP_SPLIT_KEY, '58');
      localStorage.setItem(STORAGE_BOTTOM_SPLIT_KEY, '46');
      localStorage.setItem(STORAGE_RIGHT_SIDEBAR_PCT_KEY, '54');
    } catch {}
  }, []);

  // Drag handlers for the simultaneous multi-pane grid splitters
  const handleRowResizer = useCallback((e: React.MouseEvent, containerHeight: number) => {
    e.preventDefault();
    setIsDraggingRowSplit(true);
    const startY = e.clientY;
    const startPct = topRowHeightPct;
    const denom = Math.max(240, containerHeight);
    let latestPct = startPct;
    startDrag(
      (m) => {
        latestPct = Math.max(22, Math.min(78, Math.round((startPct + ((m.clientY - startY) / denom) * 100) * 10) / 10));
        setTopRowHeightPct(latestPct);
      },
      () => {
        setIsDraggingRowSplit(false);
        try { localStorage.setItem(STORAGE_TOP_HEIGHT_KEY, String(latestPct)); } catch {}
      }
    );
  }, [topRowHeightPct]);

  const handleTopColResizer = useCallback((e: React.MouseEvent, rowWidth: number) => {
    e.preventDefault();
    setIsDraggingTopColSplit(true);
    const startX = e.clientX;
    const startPct = topPrimaryColPct;
    const denom = Math.max(320, rowWidth);
    let latestPct = startPct;
    startDrag(
      (m) => {
        latestPct = Math.max(22, Math.min(78, Math.round((startPct + ((m.clientX - startX) / denom) * 100) * 10) / 10));
        setTopPrimaryColPct(latestPct);
      },
      () => {
        setIsDraggingTopColSplit(false);
        try { localStorage.setItem(STORAGE_TOP_SPLIT_KEY, String(latestPct)); } catch {}
      }
    );
  }, [topPrimaryColPct]);

  const handleBottomColResizer = useCallback((e: React.MouseEvent, rowWidth: number) => {
    e.preventDefault();
    setIsDraggingBottomColSplit(true);
    const startX = e.clientX;
    const startPct = bottomPrimaryColPct;
    const denom = Math.max(320, rowWidth);
    let latestPct = startPct;
    startDrag(
      (m) => {
        latestPct = Math.max(22, Math.min(78, Math.round((startPct + ((m.clientX - startX) / denom) * 100) * 10) / 10));
        setBottomPrimaryColPct(latestPct);
      },
      () => {
        setIsDraggingBottomColSplit(false);
        try { localStorage.setItem(STORAGE_BOTTOM_SPLIT_KEY, String(latestPct)); } catch {}
      }
    );
  }, [bottomPrimaryColPct]);

  const handleRightSidebarResizer = useCallback((e: React.MouseEvent, totalStageWidth: number) => {
    e.preventDefault();
    setIsDraggingRightSidebar(true);
    const startX = e.clientX;
    const startPct = rightSidebarWidthPct;
    const denom = Math.max(480, totalStageWidth);
    let latestPct = startPct;
    startDrag(
      (m) => {
        // Dragging left increases right sidebar width; dragging right decreases it
        latestPct = Math.max(28, Math.min(76, Math.round((startPct - ((m.clientX - startX) / denom) * 100) * 10) / 10));
        setRightSidebarWidthPct(latestPct);
      },
      () => {
        setIsDraggingRightSidebar(false);
        try { localStorage.setItem(STORAGE_RIGHT_SIDEBAR_PCT_KEY, String(latestPct)); } catch {}
      }
    );
  }, [rightSidebarWidthPct]);

  // Back-compat shims mapped onto additive simultaneous panes (no mutually-exclusive closing!)
  const leftDrawerKind: LeftDrawerKind | null = visiblePanes.file_audit
    ? 'file_audit'
    : visiblePanes.bundle_map
      ? 'bundle_map'
      : null;
  const rightFlyoutKind: RightDrawerKind | null = visiblePanes.ocr_inspector
    ? 'ocr_inspector'
    : visiblePanes.analyzer_sandbox
      ? 'analyzer_sandbox'
      : visiblePanes.live_cam
        ? 'live_viewport'
        : visiblePanes.verified_lines
          ? 'verified_lines'
          : visiblePanes.frame_trace
            ? 'frame_trace'
            : null;

  const openLeftDrawer = useCallback((kind: LeftDrawerKind) => {
    if (kind === 'file_audit') openPane('file_audit');
    else if (kind === 'bundle_map') openPane('bundle_map');
  }, [openPane]);

  const closeLeftDrawer = useCallback(() => {
    closePane('file_audit');
    closePane('bundle_map');
  }, [closePane]);

  const toggleLeftDrawer = useCallback((kind: LeftDrawerKind) => {
    if (kind === 'file_audit') togglePane('file_audit');
    else if (kind === 'bundle_map') togglePane('bundle_map');
  }, [togglePane]);

  const openRightFlyout = useCallback((kind: RightDrawerKind) => {
    if (kind === 'ocr_inspector') openPane('ocr_inspector');
    else if (kind === 'analyzer_sandbox') openPane('analyzer_sandbox');
    else if (kind === 'live_viewport') openPane('live_cam');
    else if (kind === 'verified_lines') openPane('verified_lines');
    else if (kind === 'frame_trace') openPane('frame_trace');
  }, [openPane]);

  const closeRightFlyout = useCallback(() => {
    setSoloPaneId(null);
  }, []);

  const toggleRightFlyout = useCallback((kind: RightDrawerKind) => {
    if (kind === 'ocr_inspector') togglePane('ocr_inspector');
    else if (kind === 'analyzer_sandbox') togglePane('analyzer_sandbox');
    else if (kind === 'live_viewport') togglePane('live_cam');
    else if (kind === 'verified_lines') togglePane('verified_lines');
    else if (kind === 'frame_trace') togglePane('frame_trace');
  }, [togglePane]);

  const closeAllDrawers = useCallback(() => {
    setSoloPaneId(null);
  }, []);

  const [studioInitialTab, setStudioInitialTab] = useState<'kiosk' | 'device' | 'processes' | 'telemetry'>('device');
  const [dagMinimized, setDagMinimized] = useState(false);
  const [, setFramesMinimized] = useState(false);
  const [framesMaximized, setFramesMaximized] = useState(false);
  const [, setLinesMinimized] = useState(false);
  const [linesMaximized, setLinesMaximized] = useState(false);
  const [, setInspectorMinimized] = useState(false);
  const [inspectorMaximized, setInspectorMaximized] = useState(false);

  const [framesPanelWidth, setFramesPanelWidth] = useState(() => {
    try { return Number(localStorage.getItem('mc_frames_panel_width')) || 286; } catch { return 286; }
  });
  const [inspectorPercent, setInspectorPercent] = useState(() => {
    try { return Number(localStorage.getItem('mc_inspector_split_percent')) || 48; } catch { return 48; }
  });

  const [isDraggingFrames, setIsDraggingFrames] = useState(false);
  const [isDraggingSplit, setIsDraggingSplit] = useState(false);
  const [armedSplitter, setArmedSplitter] = useState<'frames' | 'split' | null>(null);
  const splitterHoverTimerRef = useRef<number | null>(null);

  const handleTogglePhone = useCallback(() => {
    openPane('live_cam');
    if (inspectorMode !== 'live') {
      setInspectorMode('live');
      setLiveMode('desktop');
      setStreamKey(Date.now());
    } else {
      setInspectorMode('single');
    }
  }, [inspectorMode, openPane, setInspectorMode, setLiveMode, setStreamKey]);

  const handleToggleFrames = useCallback(() => {
    togglePane('explorer');
  }, [togglePane]);

  const handleToggleLines = useCallback(() => {
    togglePane('verified_lines');
  }, [togglePane]);

  const handleSplitterMouseEnter = useCallback((which: 'frames' | 'split') => {
    if (splitterHoverTimerRef.current) window.clearTimeout(splitterHoverTimerRef.current);
    splitterHoverTimerRef.current = window.setTimeout(() => setArmedSplitter(which), 80);
  }, []);

  const handleSplitterMouseLeave = useCallback(() => {
    if (splitterHoverTimerRef.current) { window.clearTimeout(splitterHoverTimerRef.current); splitterHoverTimerRef.current = null; }
    setArmedSplitter(null);
  }, []);

  const handleFramesResizer = (e: React.MouseEvent) => {
    e.preventDefault();
    setIsDraggingFrames(true);
    const startX = e.clientX, startW = framesPanelWidth;
    let latestW = startW;
    startDrag(
      (m) => { latestW = Math.max(220, Math.min(480, startW + (m.clientX - startX))); setFramesPanelWidth(latestW); },
      () => { setIsDraggingFrames(false); try { localStorage.setItem('mc_frames_panel_width', String(latestW)); } catch {} }
    );
  };

  const handleSplitResizer = (e: React.MouseEvent) => {
    e.preventDefault();
    setIsDraggingSplit(true);
    const startX = e.clientX, startPct = inspectorPercent;
    let latestPct = startPct;
    const denom = Math.max(320, window.innerWidth - framesPanelWidth - 48);
    startDrag(
      (m) => { latestPct = Math.max(20, Math.min(80, startPct + ((m.clientX - startX) / denom) * 100)); setInspectorPercent(latestPct); },
      () => { setIsDraggingSplit(false); try { localStorage.setItem('mc_inspector_split_percent', String(latestPct)); } catch {} }
    );
  };

  const restoreFrames = () => openPane('explorer');
  const minimizeFrames = () => closePane('explorer');
  const toggleMaximizeFrames = () => setFramesMaximized((m) => !m);
  const restoreInspector = () => openPane('live_cam');
  const minimizeInspector = () => closePane('live_cam');
  const toggleMaximizeInspector = () => toggleSoloPane('live_cam');
  const focusOcrInspector = () => openPane('ocr_inspector');
  const restoreLines = () => openPane('verified_lines');
  const minimizeLines = () => closePane('verified_lines');
  const toggleMaximizeLines = () => toggleSoloPane('verified_lines');

  return {
    // Primary Simultaneous Multi-Pane API
    visiblePanes, setVisiblePanes,
    openPane, closePane, togglePane,
    soloPaneId, setSoloPaneId, toggleSoloPane,
    resetSimultaneousLayout,
    topRowHeightPct, setTopRowHeightPct,
    topPrimaryColPct, setTopPrimaryColPct,
    bottomPrimaryColPct, setBottomPrimaryColPct,
    rightSidebarWidthPct, setRightSidebarWidthPct,
    isDraggingRowSplit, isDraggingTopColSplit, isDraggingBottomColSplit, isDraggingRightSidebar,
    handleRowResizer, handleTopColResizer, handleBottomColResizer, handleRightSidebarResizer,
    // Legacy/compat aliases
    leftDrawerKind, openLeftDrawer, closeLeftDrawer, toggleLeftDrawer,
    leftDrawerMaximized: soloPaneId === 'file_audit' || soloPaneId === 'bundle_map',
    setLeftDrawerMaximized: (v: boolean) => setSoloPaneId(v ? (visiblePanes.file_audit ? 'file_audit' : 'bundle_map') : null),
    toggleLeftDrawerMaximize: () => toggleSoloPane(visiblePanes.file_audit ? 'file_audit' : 'bundle_map'),
    leftFileAuditOpen: visiblePanes.file_audit,
    openLeftFileAudit: () => openPane('file_audit'),
    closeLeftFileAudit: () => closePane('file_audit'),
    toggleLeftFileAudit: () => togglePane('file_audit'),
    rightFlyoutKind, openRightFlyout, closeRightFlyout, toggleRightFlyout,
    rightDrawerMaximized: Boolean(soloPaneId && soloPaneId !== 'file_audit' && soloPaneId !== 'bundle_map' && soloPaneId !== 'explorer'),
    setRightDrawerMaximized: (v: boolean) => setSoloPaneId(v ? 'analyzer_sandbox' : null),
    toggleRightDrawerMaximize: () => setSoloPaneId((p) => (p ? null : 'analyzer_sandbox')),
    closeAllDrawers,
    studioInitialTab, setStudioInitialTab,
    dagMinimized, setDagMinimized,
    framesMinimized: !visiblePanes.explorer, setFramesMinimized, framesMaximized, setFramesMaximized,
    linesMinimized: !visiblePanes.verified_lines, setLinesMinimized, linesMaximized, setLinesMaximized,
    inspectorMinimized: !visiblePanes.live_cam, setInspectorMinimized, inspectorMaximized, setInspectorMaximized,
    framesPanelWidth, setFramesPanelWidth, inspectorPercent, setInspectorPercent,
    isDraggingFrames, isDraggingSplit, armedSplitter,
    handleTogglePhone, handleToggleFrames, handleToggleLines,
    handleSplitterMouseEnter, handleSplitterMouseLeave, handleFramesResizer, handleSplitResizer,
    restoreFrames, minimizeFrames, toggleMaximizeFrames,
    restoreInspector, minimizeInspector, toggleMaximizeInspector, focusOcrInspector,
    restoreLines, minimizeLines, toggleMaximizeLines,
  };
}

export type WorkspaceLayoutController = ReturnType<typeof useWorkspaceLayout>;
