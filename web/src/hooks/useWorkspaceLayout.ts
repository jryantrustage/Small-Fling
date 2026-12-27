import { useState, useRef, useCallback } from 'react';
import type { Dispatch, SetStateAction } from 'react';
import { startDrag } from '../utils/apiClient';
import type { SideSheetKind } from '../components/common/ContextualSideSheet';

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
  const [sideSheetKind, setSideSheetKind] = useState<SideSheetKind | null>(null);
  const showStudioDrawer = sideSheetKind === 'device_studio';
  const setShowStudioDrawer: Dispatch<SetStateAction<boolean>> = useCallback((next) => {
    setSideSheetKind((prev) => {
      const wantOpen = typeof next === 'function' ? next(prev === 'device_studio') : next;
      if (wantOpen) return 'device_studio';
      return prev === 'device_studio' ? null : prev;
    });
  }, []);
  const [captureLeftTab, setCaptureLeftTab] = useState<'projects' | 'frames'>(() => {
    try {
      const s = localStorage.getItem('mc_capture_left_tab');
      return s === 'projects' || s === 'frames' ? s : 'frames';
    } catch {
      return 'frames';
    }
  });
  const handleSelectCaptureLeftTab = useCallback((tab: 'projects' | 'frames') => {
    setCaptureLeftTab(tab);
    try { localStorage.setItem('mc_capture_left_tab', tab); } catch {}
  }, []);
  const openSideSheet = useCallback((kind: SideSheetKind) => {
    setSideSheetKind(kind);
  }, []);
  const closeSideSheet = useCallback(() => {
    setSideSheetKind(null);
  }, []);
  const [studioInitialTab, setStudioInitialTab] = useState<'kiosk' | 'device' | 'processes' | 'telemetry'>('kiosk');
  const [dagMinimized, setDagMinimized] = useState(false);
  const [studioMinimized, setStudioMinimized] = useState(false);
  const [studioMaximized, setStudioMaximized] = useState(false);
  const [framesMinimized, setFramesMinimized] = useState(false);
  const [framesMaximized, setFramesMaximized] = useState(false);
  const [linesMinimized, setLinesMinimized] = useState(false);
  const [linesMaximized, setLinesMaximized] = useState(false);
  const [inspectorMinimized, setInspectorMinimized] = useState(false);
  const [inspectorMaximized, setInspectorMaximized] = useState(false);

  const [framesPanelWidth, setFramesPanelWidth] = useState(() => {
    try { return Number(localStorage.getItem('mc_frames_panel_width')) || 280; } catch { return 280; }
  });
  const [inspectorPercent, setInspectorPercent] = useState(() => {
    try { return Number(localStorage.getItem('mc_inspector_split_percent')) || 48; } catch { return 48; }
  });
  const [studioPanelWidth, setStudioPanelWidth] = useState(() => {
    try { return Number(localStorage.getItem('mc_studio_panel_width')) || 460; } catch { return 460; }
  });

  const [isDraggingFrames, setIsDraggingFrames] = useState(false);
  const [isDraggingSplit, setIsDraggingSplit] = useState(false);
  const [isDraggingStudio, setIsDraggingStudio] = useState(false);
  const [armedSplitter, setArmedSplitter] = useState<'frames' | 'split' | 'studio' | null>(null);
  const splitterHoverTimerRef = useRef<number | null>(null);

  const handleCloseStudio = useCallback(() => {
    setSideSheetKind((prev) => (prev === 'device_studio' ? null : prev));
    try { localStorage.setItem('mc_show_studio_drawer', 'false'); } catch {}
  }, []);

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

  const handleToggleStudio = useCallback((tab?: 'kiosk' | 'device' | 'processes' | 'telemetry') => {
    if (sideSheetKind !== 'device_studio') {
      if (tab) setStudioInitialTab(tab);
      setSideSheetKind('device_studio');
      setStudioMinimized(false);
      try { localStorage.setItem('mc_show_studio_drawer', 'true'); } catch {}
    } else if (tab && studioInitialTab !== tab) {
      setStudioInitialTab(tab);
    } else {
      setSideSheetKind(null);
      try { localStorage.setItem('mc_show_studio_drawer', 'false'); } catch {}
    }
  }, [sideSheetKind, studioInitialTab]);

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

  const handleSplitterMouseEnter = useCallback((which: 'frames' | 'split' | 'studio') => {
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
      (m) => { latestW = Math.max(180, Math.min(600, startW + (m.clientX - startX))); setFramesPanelWidth(latestW); },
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

  const handleStudioResizer = (e: React.MouseEvent) => {
    e.preventDefault();
    setIsDraggingStudio(true);
    const startX = e.clientX, startW = studioPanelWidth;
    let latestW = startW;
    startDrag(
      (m) => { latestW = Math.max(320, Math.min(850, startW - (m.clientX - startX))); setStudioPanelWidth(latestW); },
      () => { setIsDraggingStudio(false); try { localStorage.setItem('mc_studio_panel_width', String(latestW)); } catch {} }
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
  const toggleMaximizeLines = () => setLinesMaximized((m) => { const n = !m; if (n) { setInspectorMaximized(false); setFramesMaximized(false); setInspectorMinimized(false); } return n; });

  return {
    sideSheetKind, setSideSheetKind, openSideSheet, closeSideSheet,
    captureLeftTab, setCaptureLeftTab: handleSelectCaptureLeftTab,
    showStudioDrawer, setShowStudioDrawer, studioInitialTab, setStudioInitialTab, handleCloseStudio,
    dagMinimized, setDagMinimized, studioMinimized, setStudioMinimized, studioMaximized, setStudioMaximized,
    framesMinimized, setFramesMinimized, framesMaximized, setFramesMaximized,
    linesMinimized, setLinesMinimized, linesMaximized, setLinesMaximized,
    inspectorMinimized, setInspectorMinimized, inspectorMaximized, setInspectorMaximized,
    framesPanelWidth, setFramesPanelWidth, inspectorPercent, setInspectorPercent, studioPanelWidth,
    isDraggingFrames, isDraggingSplit, isDraggingStudio, armedSplitter,
    handleTogglePhone, handleToggleStudio, handleToggleFrames, handleToggleLines,
    handleSplitterMouseEnter, handleSplitterMouseLeave, handleFramesResizer, handleSplitResizer, handleStudioResizer,
    restoreFrames, minimizeFrames, toggleMaximizeFrames,
    restoreInspector, minimizeInspector, toggleMaximizeInspector, focusOcrInspector,
    restoreLines, minimizeLines, toggleMaximizeLines,
  };
}

export type WorkspaceLayoutController = ReturnType<typeof useWorkspaceLayout>;
