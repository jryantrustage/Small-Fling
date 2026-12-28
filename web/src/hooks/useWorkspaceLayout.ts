import { useState, useRef, useCallback } from 'react';
import type { Dispatch, SetStateAction } from 'react';
import { startDrag } from '../utils/apiClient';
import type { LeftDrawerKind, RightDrawerKind } from '../components/common/ContextualSideSheet';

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
  // Left Pull-Out Drawer (slides out from under the Left Sidebar: File Audit, Bundle Map, Progress)
  const [leftDrawerKind, setLeftDrawerKind] = useState<LeftDrawerKind | null>(null);
  const [leftDrawerMaximized, setLeftDrawerMaximized] = useState(false);

  // Right Pull-Out Drawer (slides out from under the Right Sidebar: OCR, Sandbox, Live Cam, Lines, More, Trace)
  const [rightFlyoutKind, setRightFlyoutKind] = useState<RightDrawerKind | null>(null);
  const [rightDrawerMaximized, setRightDrawerMaximized] = useState(false);

  const openLeftDrawer = useCallback((kind: LeftDrawerKind, opts?: { maximized?: boolean }) => {
    setRightFlyoutKind(null);
    setRightDrawerMaximized(false);
    setLeftDrawerKind(kind);
    if (opts?.maximized !== undefined) setLeftDrawerMaximized(opts.maximized);
  }, []);

  const closeLeftDrawer = useCallback(() => {
    setLeftDrawerKind(null);
    setLeftDrawerMaximized(false);
  }, []);

  const toggleLeftDrawer = useCallback((kind: LeftDrawerKind) => {
    setLeftDrawerKind((prev) => {
      if (prev === kind) {
        setLeftDrawerMaximized(false);
        return null;
      }
      setRightFlyoutKind(null);
      setRightDrawerMaximized(false);
      return kind;
    });
  }, []);

  // Back-compat aliases for File Audit drawer callers
  const leftFileAuditOpen = leftDrawerKind === 'file_audit';
  const setLeftFileAuditOpen = useCallback((val: boolean | ((prev: boolean) => boolean)) => {
    setLeftDrawerKind((prev) => {
      const next = typeof val === 'function' ? val(prev === 'file_audit') : val;
      if (next) {
        setRightFlyoutKind(null);
        setRightDrawerMaximized(false);
        return 'file_audit';
      }
      return prev === 'file_audit' ? null : prev;
    });
  }, []);
  const openLeftFileAudit = useCallback(() => openLeftDrawer('file_audit'), [openLeftDrawer]);
  const closeLeftFileAudit = useCallback(() => closeLeftDrawer(), [closeLeftDrawer]);
  const toggleLeftFileAudit = useCallback(() => toggleLeftDrawer('file_audit'), [toggleLeftDrawer]);

  const openRightFlyout = useCallback((kind: RightDrawerKind, opts?: { maximized?: boolean }) => {
    setLeftDrawerKind(null);
    setLeftDrawerMaximized(false);
    setRightFlyoutKind(kind);
    if (opts?.maximized !== undefined) setRightDrawerMaximized(opts.maximized);
  }, []);

  const closeRightFlyout = useCallback(() => {
    setRightFlyoutKind(null);
    setRightDrawerMaximized(false);
  }, []);

  const toggleRightFlyout = useCallback((kind: RightDrawerKind) => {
    setRightFlyoutKind((prev) => {
      if (prev === kind) {
        setRightDrawerMaximized(false);
        return null;
      }
      setLeftDrawerKind(null);
      setLeftDrawerMaximized(false);
      return kind;
    });
  }, []);

  const toggleLeftDrawerMaximize = useCallback(() => setLeftDrawerMaximized((m) => !m), []);
  const toggleRightDrawerMaximize = useCallback(() => setRightDrawerMaximized((m) => !m), []);

  const closeAllDrawers = useCallback(() => {
    setLeftDrawerKind(null);
    setLeftDrawerMaximized(false);
    setRightFlyoutKind(null);
    setRightDrawerMaximized(false);
  }, []);

  const [studioInitialTab, setStudioInitialTab] = useState<'kiosk' | 'device' | 'processes' | 'telemetry'>('device');
  const [dagMinimized, setDagMinimized] = useState(false);
  const [framesMinimized, setFramesMinimized] = useState(false);
  const [framesMaximized, setFramesMaximized] = useState(false);
  const [linesMinimized, setLinesMinimized] = useState(false);
  const [linesMaximized, setLinesMaximized] = useState(false);
  const [inspectorMinimized, setInspectorMinimized] = useState(false);
  const [inspectorMaximized, setInspectorMaximized] = useState(false);

  const [framesPanelWidth, setFramesPanelWidth] = useState(() => {
    try { return Number(localStorage.getItem('mc_frames_panel_width')) || 300; } catch { return 300; }
  });
  const [inspectorPercent, setInspectorPercent] = useState(() => {
    try { return Number(localStorage.getItem('mc_inspector_split_percent')) || 48; } catch { return 48; }
  });

  const [isDraggingFrames, setIsDraggingFrames] = useState(false);
  const [isDraggingSplit, setIsDraggingSplit] = useState(false);
  const [armedSplitter, setArmedSplitter] = useState<'frames' | 'split' | null>(null);
  const splitterHoverTimerRef = useRef<number | null>(null);

  const handleTogglePhone = useCallback(() => {
    setInspectorMaximized(false);
    setFramesMaximized(false);
    setLinesMaximized(false);
    if (inspectorMinimized || inspectorMode !== 'live') {
      setInspectorMinimized(false);
      setInspectorMode('live');
      setLiveMode('desktop');
      setStreamKey(Date.now());
    } else {
      setInspectorMode('single');
    }
  }, [inspectorMinimized, inspectorMode, setInspectorMode, setLiveMode, setStreamKey]);

  const handleToggleFrames = useCallback(() => {
    setInspectorMaximized(false);
    setLinesMaximized(false);
    if (framesMaximized) setFramesMaximized(false);
    else setFramesMinimized((p) => !p);
  }, [framesMaximized]);

  const handleToggleLines = useCallback(() => {
    setInspectorMaximized(false);
    setFramesMaximized(false);
    if (linesMaximized) setLinesMaximized(false);
    else setLinesMinimized((p) => !p);
  }, [linesMaximized]);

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
      (m) => { latestW = Math.max(220, Math.min(520, startW + (m.clientX - startX))); setFramesPanelWidth(latestW); },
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

  const restoreFrames = () => { setFramesMinimized(false); setInspectorMaximized(false); setLinesMaximized(false); setFramesMaximized(false); };
  const minimizeFrames = () => { setFramesMinimized(true); setFramesMaximized(false); };
  const toggleMaximizeFrames = () => setFramesMaximized((m) => { const n = !m; if (n) { setInspectorMaximized(false); setLinesMaximized(false); setInspectorMinimized(false); } return n; });
  const restoreInspector = () => { setInspectorMinimized(false); setFramesMaximized(false); setLinesMaximized(false); };
  const minimizeInspector = () => { setInspectorMinimized(true); setInspectorMaximized(false); };
  const toggleMaximizeInspector = () => setInspectorMaximized((m) => { const n = !m; if (n) { setFramesMaximized(false); setLinesMaximized(false); setInspectorMinimized(false); } return n; });
  const focusOcrInspector = () => { setFramesMinimized(true); setLinesMinimized(true); setFramesMaximized(false); setLinesMaximized(false); setInspectorMinimized(false); setInspectorMaximized(true); };
  const restoreLines = () => { setLinesMinimized(false); setInspectorMaximized(false); setFramesMaximized(false); setLinesMaximized(false); };
  const minimizeLines = () => { setLinesMinimized(true); setLinesMaximized(false); };
  const toggleMaximizeLines = () => setLinesMaximized((m) => { const n = !m; if (n) { setInspectorMaximized(false); setFramesMaximized(false); setLinesMinimized(false); } return n; });

  return {
    leftDrawerKind, setLeftDrawerKind, openLeftDrawer, closeLeftDrawer, toggleLeftDrawer,
    leftDrawerMaximized, setLeftDrawerMaximized, toggleLeftDrawerMaximize,
    leftFileAuditOpen, setLeftFileAuditOpen, openLeftFileAudit, closeLeftFileAudit, toggleLeftFileAudit,
    rightFlyoutKind, setRightFlyoutKind, openRightFlyout, closeRightFlyout, toggleRightFlyout,
    rightDrawerMaximized, setRightDrawerMaximized, toggleRightDrawerMaximize,
    closeAllDrawers,
    studioInitialTab, setStudioInitialTab,
    dagMinimized, setDagMinimized,
    framesMinimized, setFramesMinimized, framesMaximized, setFramesMaximized,
    linesMinimized, setLinesMinimized, linesMaximized, setLinesMaximized,
    inspectorMinimized, setInspectorMinimized, inspectorMaximized, setInspectorMaximized,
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
