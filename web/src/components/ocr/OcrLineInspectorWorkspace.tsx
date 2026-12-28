import React, { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import {
  Search, RotateCw, Check, Edit3, Lock, AlertTriangle, Upload, Sparkles, Eye, EyeOff, ZoomIn, ZoomOut, X, FileText
} from 'lucide-react';
import type { FrameData, LineData } from '../../types';
import type {
  CrossSurfaceInspectorTarget,
  CrossSurfaceAnalyzerTarget,
  CrossSurfaceLineSync,
  HierarchicalLineRecord,
  OcrAndCorrectionScores,
  ReproducedMarkdownBlock,
} from '../../types/dag';
import { VirtualizedFrameStrip } from '../VirtualizedFrameStrip';
import { buildFrameThumbnailUrl } from '../frames/LazyFrameCard';
import { SurfaceFlowConnector } from '../dag/SurfaceFlowConnector';
import { loadOcrInspectorState, saveOcrInspectorState } from '../../utils/workspaceStateStore';
import { SERVER_RESYNCED_EVENT } from '../../hooks/useBackendPolling';

export interface OcrLineInspectorWorkspaceProps {
  apiBase: string;
  projectId?: string;
  isActive?: boolean;
  compactMode?: boolean;
  frames: FrameData[];
  totalLines: number;
  selectedFrameId: string | null;
  selectedFrameIds: Set<string>;
  reprocessingFrameId: string | null;
  deletingFrameId: string | null;
  onSelectFrame: (frameId: string) => void;
  onToggleSelectFrame: (frameId: string, e: React.ChangeEvent<HTMLInputElement>) => void;
  onReprocessFrame: (frameId: string, e: React.MouseEvent) => void;
  onUpdateFramePosition: (frameId: string, delta: number) => void;
  onOpenTrace: (frameId: string, e: React.MouseEvent) => void;
  onDeleteFrame: (frameId: string, e: React.MouseEvent) => void;
  onDocumentUpdated?: () => void;
  initialTarget?: CrossSurfaceInspectorTarget | null;
  onClearInitialTarget?: () => void;
  onJumpToAnalyzer?: (target: CrossSurfaceAnalyzerTarget) => void;
  syncedLineSelection?: CrossSurfaceLineSync | null;
  onLineSelectionChange?: (payload: Omit<CrossSurfaceLineSync, 'seq'>) => void;
}

interface InspectLineItem {
  line_number: number;
  gutter_number?: number;
  text: string;
  confidence?: number;
  is_blank?: boolean;
  blank_locked?: boolean;
  is_wrapped?: boolean;
  wrapped_line_count?: number;
  status?: string;
  bbox?: { x: number; y: number; width: number; height: number } | number[];
  gutter_bbox?: { x: number; y: number; width: number; height: number } | number[];
}

interface GroundTruthMismatch {
  line_number: number;
  frame_id: string;
  ocr_text: string;
  ref_text: string;
  char_accuracy: number;
  failure_category: string;
}

interface GroundTruthScoreReport {
  status: string;
  exact_line_match_rate: number;
  cer: number;
  indentation_accuracy: number;
  syntax_token_accuracy: number;
  total_compared_lines: number;
  mismatched_lines_count: number;
  mismatches: GroundTruthMismatch[];
}

function normalizeBox(
  box: any,
  lineIdx: number,
  imgW: number,
  imgH: number
): { x: number; y: number; width: number; height: number } {
  if (!box) {
    const scaleY = imgH / 1080.0;
    const yCenter = (296.0 + lineIdx * 27.0) * scaleY;
    const halfH = 0.42 * 27.0 * scaleY;
    return {
      x: Math.round(94 * (imgW / 1920.0)),
      y: Math.round(yCenter - halfH),
      width: Math.round(imgW - 118 * (imgW / 1920.0)),
      height: Math.max(16, Math.round(halfH * 2)),
    };
  }
  if (Array.isArray(box) && box.length >= 4) {
    const [x1, y1, x2, y2] = box;
    return {
      x: Number(x1) || 0,
      y: Number(y1) || 0,
      width: Math.max(12, (Number(x2) || 0) - (Number(x1) || 0)),
      height: Math.max(14, (Number(y2) || 0) - (Number(y1) || 0)),
    };
  }
  return {
    x: Number(box.x ?? box.left ?? 94),
    y: Number(box.y ?? box.top ?? 280),
    width: Math.max(12, Number(box.width ?? box.w ?? imgW - 120)),
    height: Math.max(14, Number(box.height ?? box.h ?? 22)),
  };
}

export const OcrLineInspectorWorkspace: React.FC<OcrLineInspectorWorkspaceProps> = ({
  apiBase,
  projectId,
  isActive = true,
  compactMode = false,
  frames,
  totalLines,
  selectedFrameId,
  selectedFrameIds,
  reprocessingFrameId,
  deletingFrameId,
  onSelectFrame,
  onToggleSelectFrame,
  onReprocessFrame,
  onUpdateFramePosition,
  onOpenTrace,
  onDeleteFrame,
  onDocumentUpdated,
  initialTarget,
  onClearInitialTarget,
  onJumpToAnalyzer,
  syncedLineSelection,
  onLineSelectionChange,
}) => {
  const savedInit = useMemo(() => loadOcrInspectorState(projectId), [projectId]);
  const [showFilmstrip, setShowFilmstrip] = useState<boolean>(() => !compactMode);
  const [showCropColumn, setShowCropColumn] = useState<boolean>(() => !compactMode);
  const [stripWidth, setStripWidth] = useState<number>(() => savedInit.stripWidth ?? (compactMode ? 190 : 255));
  const [leftSplitPct, setLeftSplitPct] = useState<number>(() => (compactMode ? 34 : (savedInit.leftSplitPct ?? 48)));
  const [isDraggingStrip, setIsDraggingStrip] = useState(false);
  const [isDraggingMainSplit, setIsDraggingMainSplit] = useState(false);
  const [armedSplitter, setArmedSplitter] = useState<'strip' | 'main' | null>(null);
  const hoverTimerRef = useRef<number | null>(null);

  // Fast on-demand per-frame VFS <-> Source Gutter correlation state (~4 KB per frame)
  const [frameCorrelationMap, setFrameCorrelationMap] = useState<Record<string, HierarchicalLineRecord>>({});
  const [analyzerScores, setAnalyzerScores] = useState<OcrAndCorrectionScores | null>(null);
  const [activeJumpBanner, setActiveJumpBanner] = useState<CrossSurfaceInspectorTarget | null>(null);

  const [inspectData, setInspectData] = useState<{
    image_id: string;
    project_id?: string;
    page_index?: number;
    is_cross_part?: boolean;
    image_url: string;
    image_width: number;
    image_height: number;
    top_line: number;
    bottom_line: number;
    model_used: string;
    lines: InspectLineItem[];
    bounding_boxes: any;
  } | null>(null);
  const [isLoadingInspect, setIsLoadingInspect] = useState(false);
  const [showYBandOverlay, setShowYBandOverlay] = useState<boolean>(() => savedInit.showYBandOverlay ?? true);
  const [canvasZoom, setCanvasZoom] = useState<number>(() => savedInit.canvasZoom ?? 1);
  const [activeLineNumber, setActiveLineNumber] = useState<number | null>(() => savedInit.activeLineNumber ?? null);
  const [showInlineMdDrawer, setShowInlineMdDrawer] = useState<boolean>(
    () => savedInit.showInlineMdDrawer ?? false
  );
  const [inlineMdDrawerHeight, setInlineMdDrawerHeight] = useState<number>(
    () => savedInit.inlineMdDrawerHeight ?? 215
  );
  const [inlineMdBlock, setInlineMdBlock] = useState<ReproducedMarkdownBlock | null>(null);
  const [isLoadingInlineMd, setIsLoadingInlineMd] = useState(false);
  const inlineMdScrollRef = useRef<HTMLDivElement>(null);
  const inlineMdCacheRef = useRef<Map<string, ReproducedMarkdownBlock>>(new Map());

  // Inline editing & 1-click row rescan states
  const [editingLineNum, setEditingLineNum] = useState<number | null>(null);
  const [editingText, setEditingText] = useState<string>('');
  const [rescanningLineNums, setRescanningLineNums] = useState<Set<number>>(new Set());
  const [lineSliceCache, setLineSliceCache] = useState<Record<number, string>>({});

  // Search & filter in right-hand virtualized table
  const [searchQuery, setSearchQuery] = useState<string>(() => savedInit.searchQuery ?? '');
  const [rowFilter, setRowFilter] = useState<'all' | 'mismatches' | 'blank_locked' | 'pre_fixed'>(
    () => savedInit.rowFilter ?? 'all'
  );
  const [viewScope, setViewScope] = useState<'frame' | 'document'>(() => savedInit.viewScope ?? 'frame');
  const [docWindowLines, setDocWindowLines] = useState<Map<number, InspectLineItem>>(new Map());

  // Ground-Truth Reference Markdown Score state
  const [gtScore, setGtScore] = useState<GroundTruthScoreReport | null>(null);
  const [_isScoringGt, setIsScoringGt] = useState(false);
  const [isAutoHealingGt, setIsAutoHealingGt] = useState(false);
  const refUploadInputRef = useRef<HTMLInputElement>(null);

  // Virtualized table scroll state (overscan = 15)
  const workspaceRootRef = useRef<HTMLDivElement>(null);
  const canvasScrollRef = useRef<HTMLDivElement>(null);
  const tableContainerRef = useRef<HTMLDivElement>(null);
  const [scrollTop, setScrollTop] = useState<number>(() => savedInit.tableScrollTop ?? 0);
  const [viewportHeight, setViewportHeight] = useState(600);
  const [isFastScrolling, setIsFastScrolling] = useState(false);
  const [isThumbDragging, setIsThumbDragging] = useState(false);
  const scrollHideTimerRef = useRef<number | null>(null);
  const rowHeight = 42;
  const overscan = 15;
  const savedTableScrollTopRef = useRef<number>(savedInit.tableScrollTop ?? 0);
  const savedCanvasScrollRef = useRef<{ top: number; left: number }>({
    top: savedInit.canvasScrollTop ?? 0,
    left: savedInit.canvasScrollLeft ?? 0,
  });
  const prevProjectIdRef = useRef<string | undefined>(projectId);
  const wasActiveRef = useRef<boolean>(isActive);
  const lastAppliedSyncSeqRef = useRef<number>(0);
  const pendingSyncedLineRef = useRef<{ frameId?: string; lineNumber: number } | null>(null);
  const pendingUserFrameSyncRef = useRef<string | null>(null);
  const onLineSelectionChangeRef = useRef(onLineSelectionChange);

  // Live glowing SVG overlay beam connecting Source Frame Canvas Y-band -> Gutter # Table Row
  const [overlayBeam, setOverlayBeam] = useState<{
    x1: number;
    y1: number;
    x2: number;
    y2: number;
    width: number;
    height: number;
    lineNumber: number;
    label?: string;
  } | null>(null);

  const activeFrame = useMemo(() => {
    if (selectedFrameId) {
      const found = frames.find((f) => f.frame_id === selectedFrameId);
      if (found) return found;
      // Cross-part jump target (e.g. Part 1 frame while active project is Part 2)
      const matchedInspect = inspectData && inspectData.image_id === selectedFrameId ? inspectData : null;
      return {
        frame_id: selectedFrameId,
        filename: `${selectedFrameId}.png`,
        top_line: matchedInspect?.top_line || 0,
        bottom_line: matchedInspect?.bottom_line || 0,
        page_index: matchedInspect?.page_index || 0,
      } as FrameData;
    }
    return frames[0] || null;
  }, [frames, selectedFrameId, inspectData]);

  // Stabilize callback props & StrictMode-safe request dedup refs to prevent parent poll re-render storms
  const isMountedRef = useRef(true);
  const onSelectFrameRef = useRef(onSelectFrame);
  const onClearInitialTargetRef = useRef(onClearInitialTarget);
  const inspectAbortRef = useRef<AbortController | null>(null);
  const corrAbortRef = useRef<AbortController | null>(null);
  const gtAbortRef = useRef<AbortController | null>(null);
  const inspectClientCacheRef = useRef<Map<string, NonNullable<typeof inspectData>>>(new Map());
  const loadedInspectKeyRef = useRef<string>('');
  const inFlightInspectKeyRef = useRef<string>('');
  const loadedCorrKeyRef = useRef<string>('');
  const inFlightCorrKeyRef = useRef<string>('');

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    onSelectFrameRef.current = onSelectFrame;
  }, [onSelectFrame]);
  useEffect(() => {
    onClearInitialTargetRef.current = onClearInitialTarget;
  }, [onClearInitialTarget]);
  useEffect(() => {
    onLineSelectionChangeRef.current = onLineSelectionChange;
  }, [onLineSelectionChange]);

  // Restore persisted UI state when switching between real projects (without wiping live state on initial undefined -> projectId hydration)
  useEffect(() => {
    const prevPid = prevProjectIdRef.current;
    if (prevPid === projectId) return;
    prevProjectIdRef.current = projectId;

    const restored = loadOcrInspectorState(projectId);
    const hasSavedForProject = Object.keys(restored).length > 0;
    const isRealProjectSwitch = Boolean(prevPid && projectId && prevPid !== projectId);

    if (!isRealProjectSwitch && !hasSavedForProject) {
      // Initial hydration from undefined -> first activeProject: keep current in-memory state and persist it under the real projectId
      return;
    }

    if (isRealProjectSwitch || restored.stripWidth !== undefined) setStripWidth(restored.stripWidth ?? 255);
    if (isRealProjectSwitch || restored.leftSplitPct !== undefined) setLeftSplitPct(restored.leftSplitPct ?? 48);
    if (isRealProjectSwitch || restored.showYBandOverlay !== undefined) setShowYBandOverlay(restored.showYBandOverlay ?? true);
    if (isRealProjectSwitch || restored.canvasZoom !== undefined) setCanvasZoom(restored.canvasZoom ?? 1);
    if (isRealProjectSwitch || restored.searchQuery !== undefined) setSearchQuery(restored.searchQuery ?? '');
    if (isRealProjectSwitch || restored.rowFilter !== undefined) setRowFilter(restored.rowFilter ?? 'all');
    if (isRealProjectSwitch || restored.viewScope !== undefined) setViewScope(restored.viewScope ?? 'frame');
    if (isRealProjectSwitch || restored.activeLineNumber !== undefined) setActiveLineNumber(restored.activeLineNumber ?? null);
    if (isRealProjectSwitch || restored.showInlineMdDrawer !== undefined) {
      setShowInlineMdDrawer(restored.showInlineMdDrawer ?? false);
    }
    if (isRealProjectSwitch || restored.inlineMdDrawerHeight !== undefined) {
      setInlineMdDrawerHeight(restored.inlineMdDrawerHeight ?? 215);
    }
    if (isRealProjectSwitch || restored.tableScrollTop !== undefined) {
      const tScroll = restored.tableScrollTop ?? 0;
      savedTableScrollTopRef.current = tScroll;
      setScrollTop(tScroll);
      if (tableContainerRef.current) tableContainerRef.current.scrollTop = tScroll;
    }
    if (isRealProjectSwitch || restored.canvasScrollTop !== undefined || restored.canvasScrollLeft !== undefined) {
      savedCanvasScrollRef.current = {
        top: restored.canvasScrollTop ?? 0,
        left: restored.canvasScrollLeft ?? 0,
      };
      if (canvasScrollRef.current) {
        canvasScrollRef.current.scrollTop = restored.canvasScrollTop ?? 0;
        canvasScrollRef.current.scrollLeft = restored.canvasScrollLeft ?? 0;
      }
    }
  }, [projectId]);

  // Continuously persist OCR Line Inspector UI state per project across switches/reloads
  useEffect(() => {
    if (!projectId) return;
    saveOcrInspectorState(projectId, {
      selectedFrameId: activeFrame?.frame_id ?? selectedFrameId ?? null,
      activeLineNumber,
      stripWidth,
      leftSplitPct,
      showYBandOverlay,
      canvasZoom,
      searchQuery,
      rowFilter,
      viewScope,
      showInlineMdDrawer,
      inlineMdDrawerHeight,
    });
  }, [
    projectId,
    activeFrame?.frame_id,
    selectedFrameId,
    activeLineNumber,
    stripWidth,
    leftSplitPct,
    showYBandOverlay,
    canvasZoom,
    searchQuery,
    rowFilter,
    viewScope,
    showInlineMdDrawer,
    inlineMdDrawerHeight,
  ]);

  // Load inspect data for selected frame (StrictMode-safe, deduplicated, instant LRU cache)
  const fetchFrameInspect = useCallback(
    async (frameId: string, forceRescan = false) => {
      if (!frameId) return;
      const inspKey = `${apiBase}:${projectId || ''}:${frameId}`;
      if (!forceRescan) {
        if (loadedInspectKeyRef.current === inspKey) {
          setIsLoadingInspect(false);
          return;
        }
        const cachedPayload = inspectClientCacheRef.current.get(inspKey);
        if (cachedPayload) {
          loadedInspectKeyRef.current = inspKey;
          setInspectData(cachedPayload);
          setIsLoadingInspect(false);
          return;
        }
        if (inFlightInspectKeyRef.current === inspKey) {
          return;
        }
      } else {
        inspectClientCacheRef.current.delete(inspKey);
      }

      inspectAbortRef.current?.abort();
      const controller = new AbortController();
      inspectAbortRef.current = controller;
      inFlightInspectKeyRef.current = inspKey;

      setIsLoadingInspect(true);
      try {
        const res = await fetch(
          `${apiBase}/api/ocr/inspect?image_id=${encodeURIComponent(frameId)}${forceRescan ? '&rescan=true' : ''}`,
          { signal: controller.signal }
        );
        if (res.ok && !controller.signal.aborted && isMountedRef.current) {
          const data = await res.json();
          if (controller.signal.aborted || !isMountedRef.current) return;
          const payload = {
            image_id: data.image_id || frameId,
            project_id: data.project_id || projectId,
            page_index: data.page_index,
            is_cross_part: Boolean(data.is_cross_part),
            image_url: data.image_url || `/api/frames/${encodeURIComponent(frameId)}/image`,
            image_width: data.image_width || 1920,
            image_height: data.image_height || 1080,
            top_line: data.top_line || 1,
            bottom_line: data.bottom_line || 1,
            model_used: data.model_used || 'MiniCPM-V + RapidOCR',
            lines: Array.isArray(data.lines) ? data.lines : [],
            bounding_boxes: data.bounding_boxes || {},
          };
          if (inspectClientCacheRef.current.size >= 40) {
            const firstKey = inspectClientCacheRef.current.keys().next().value;
            if (firstKey) inspectClientCacheRef.current.delete(firstKey);
          }
          inspectClientCacheRef.current.set(inspKey, payload);
          loadedInspectKeyRef.current = inspKey;
          setInspectData(payload);
        }
      } catch {
        // Ignore aborts / transient network errors (loadedInspectKeyRef stays unset for retry)
      } finally {
        if (inFlightInspectKeyRef.current === inspKey) {
          inFlightInspectKeyRef.current = '';
        }
        if (inspectAbortRef.current === controller && isMountedRef.current) {
          setIsLoadingInspect(false);
        }
      }
    },
    [apiBase, projectId]
  );

  useEffect(() => {
    setLineSliceCache({});
    setDocWindowLines(new Map());
    setGtScore(null);
    if (!isActive) return;
    if (activeFrame?.frame_id) {
      fetchFrameInspect(activeFrame.frame_id, false);
    } else {
      loadedInspectKeyRef.current = '';
      inFlightInspectKeyRef.current = '';
      setInspectData(null);
    }
  }, [isActive, projectId, activeFrame?.frame_id, fetchFrameInspect]);

  // Load Ground-Truth Score if reference markdown exists for project (with AbortController on rapid switches)
  const fetchGroundTruthScore = useCallback(async () => {
    if (!projectId || !isActive) return;
    gtAbortRef.current?.abort();
    const controller = new AbortController();
    gtAbortRef.current = controller;
    setIsScoringGt(true);
    try {
      const res = await fetch(`${apiBase}/api/projects/${encodeURIComponent(projectId)}/ground-truth-score`, {
        signal: controller.signal,
      });
      if (res.ok && !controller.signal.aborted && isMountedRef.current) {
        const data = await res.json();
        if (!controller.signal.aborted && isMountedRef.current && data && typeof data.exact_line_match_rate === 'number') {
          setGtScore(data);
        }
      }
    } catch {
      // No reference markdown uploaded yet or aborted by part switch
    } finally {
      if (gtAbortRef.current === controller && isMountedRef.current) {
        setIsScoringGt(false);
      }
    }
  }, [apiBase, projectId, isActive]);

  useEffect(() => {
    if (projectId && isActive) {
      fetchGroundTruthScore();
    }
  }, [projectId, isActive, fetchGroundTruthScore]);

  // Re-sync OCR frame inspection & ground-truth metrics after server reconnection
  useEffect(() => {
    const onServerResynced = () => {
      inspectClientCacheRef.current.clear();
      loadedInspectKeyRef.current = '';
      if (isActive && activeFrame?.frame_id) {
        void fetchFrameInspect(activeFrame.frame_id, false);
      }
      if (projectId && isActive) {
        void fetchGroundTruthScore();
      }
    };
    window.addEventListener(SERVER_RESYNCED_EVENT, onServerResynced);
    return () => window.removeEventListener(SERVER_RESYNCED_EVENT, onServerResynced);
  }, [isActive, projectId, activeFrame?.frame_id, fetchFrameInspect, fetchGroundTruthScore]);

  // Fetch lightweight (~4 KB) per-frame VFS <-> Source Gutter correlations on demand (StrictMode-safe, deduplicated)
  const fetchLineageCorrelation = useCallback(async () => {
    if (!isActive) return;
    const pid = projectId || 'default';
    const fId = inspectData?.image_id || activeFrame?.frame_id || '';
    const partPid = inspectData?.project_id || projectId || '';
    const topL = inspectData?.top_line || activeFrame?.top_line || 0;
    const botL = inspectData?.bottom_line || activeFrame?.bottom_line || 0;
    const corrKey = `${apiBase}:${pid}:${fId}:${partPid}:${topL}:${botL}`;
    if (loadedCorrKeyRef.current === corrKey || inFlightCorrKeyRef.current === corrKey) {
      return;
    }

    corrAbortRef.current?.abort();
    const controller = new AbortController();
    corrAbortRef.current = controller;
    inFlightCorrKeyRef.current = corrKey;

    try {
      const params = new URLSearchParams();
      if (fId) params.set('frame_id', fId);
      if (partPid) params.set('part_project_id', partPid);
      if (topL > 0 && botL >= topL) {
        params.set('top_line', String(topL));
        params.set('bottom_line', String(botL));
      }
      const res = await fetch(
        `${apiBase}/api/analyzer/workspace/${encodeURIComponent(pid)}/frame-correlations?${params.toString()}`,
        { signal: controller.signal }
      );
      if (res.ok && !controller.signal.aborted && isMountedRef.current) {
        const data = await res.json();
        if (controller.signal.aborted || !isMountedRef.current) return;
        loadedCorrKeyRef.current = corrKey;
        setFrameCorrelationMap(data?.lines_by_gutter || {});
        if (data?.ocr_and_correction_scores?.raw_ocr_score_pct !== undefined) {
          setAnalyzerScores(data.ocr_and_correction_scores);
        }
      }
    } catch {
      // Ignore aborts / non-blocking correlation errors
    } finally {
      if (inFlightCorrKeyRef.current === corrKey) {
        inFlightCorrKeyRef.current = '';
      }
    }
  }, [isActive, apiBase, projectId, inspectData?.image_id, inspectData?.project_id, inspectData?.top_line, inspectData?.bottom_line, activeFrame?.frame_id, activeFrame?.top_line, activeFrame?.bottom_line]);

  useEffect(() => {
    fetchLineageCorrelation();
  }, [fetchLineageCorrelation]);

  // Fast lookup: active frame gutter line -> HierarchicalLineRecord (filtered to active frame's part)
  const correlationByLine = useMemo(() => {
    const map = new Map<number, HierarchicalLineRecord>();
    const framePid = inspectData?.project_id || projectId;
    for (const [k, rec] of Object.entries(frameCorrelationMap)) {
      const ln = Number(k);
      if (!Number.isNaN(ln) && rec) {
        const recPid = (rec as any)?.part_project_id;
        if (framePid && recPid && recPid !== framePid) {
          continue;
        }
        map.set(ln, rec);
      }
    }
    return map;
  }, [frameCorrelationMap, inspectData?.project_id, projectId]);

  // Emit cross-surface line selection sync to Analyzer Sandbox (Reproduced Markdown & VFS)
  const emitLineSelection = useCallback(
    (ln: number, frameIdOverride?: string | null) => {
      if (!ln || ln <= 0) return;
      const corr = correlationByLine.get(ln);
      const docMatchFrame =
        viewScope === 'document'
          ? frames.find((f) => f.top_line <= ln && f.bottom_line >= ln)
          : undefined;
      const resolvedFrameId =
        frameIdOverride ||
        corr?.frame_id ||
        docMatchFrame?.frame_id ||
        activeFrame?.frame_id ||
        inspectData?.image_id ||
        undefined;
      onLineSelectionChangeRef.current?.({
        source: 'ocr_inspector',
        projectId,
        frameId: resolvedFrameId,
        partProjectId:
          (corr as any)?.part_project_id || inspectData?.project_id || projectId,
        partNumber: corr?.part_number,
        gutterLine: ln,
        bundleLine: corr?.bundle_line,
        filePath: corr?.file_path,
        fileLine: corr?.file_line ?? null,
      });
    },
    [
      correlationByLine,
      viewScope,
      frames,
      activeFrame?.frame_id,
      inspectData?.image_id,
      inspectData?.project_id,
      projectId,
    ]
  );

  const handleUserSelectLine = useCallback(
    (ln: number) => {
      pendingSyncedLineRef.current = null;
      setActiveLineNumber(ln);
      emitLineSelection(ln);
    },
    [emitLineSelection]
  );

  const handleUserSelectFrameFromStrip = useCallback(
    (frame: { frame_id: string; top_line: number }) => {
      pendingSyncedLineRef.current = null;
      pendingUserFrameSyncRef.current = frame.frame_id;
      onSelectFrame(frame.frame_id);
      if (frame.frame_id === activeFrame?.frame_id && activeLineNumber) {
        pendingUserFrameSyncRef.current = null;
        emitLineSelection(activeLineNumber, frame.frame_id);
      } else if (frame.top_line > 0) {
        // Optimistically emit top_line so switching tabs right away still syncs
        emitLineSelection(frame.top_line, frame.frame_id);
      }
    },
    [onSelectFrame, activeFrame?.frame_id, activeLineNumber, emitLineSelection]
  );

  // Respond to cross-surface jump targets coming from Analyzer Sandbox / OCR Diff / Lineage Map
  useEffect(() => {
    if (!initialTarget) return;
    setActiveJumpBanner(initialTarget);
    setViewScope('frame');
    setRowFilter('all');
    setSearchQuery('');
    if (initialTarget.frameId && initialTarget.frameId !== selectedFrameId) {
      onSelectFrameRef.current(initialTarget.frameId);
    }
    if (initialTarget.lineNumber) {
      pendingSyncedLineRef.current = {
        frameId: initialTarget.frameId || selectedFrameId || undefined,
        lineNumber: initialTarget.lineNumber,
      };
      setActiveLineNumber(initialTarget.lineNumber);
    }
    onClearInitialTargetRef.current?.();
  }, [initialTarget, selectedFrameId]);

  // Respond to bidirectional line selection sync coming from Analyzer Sandbox (Reproduced Markdown / VFS)
  useEffect(() => {
    if (!syncedLineSelection) return;
    if (syncedLineSelection.source === 'ocr_inspector') return;
    if (syncedLineSelection.seq <= lastAppliedSyncSeqRef.current) return;
    lastAppliedSyncSeqRef.current = syncedLineSelection.seq;

    const targetLine = syncedLineSelection.gutterLine || syncedLineSelection.bundleLine || 0;
    let targetFrameId = syncedLineSelection.frameId || '';
    if (targetFrameId && targetLine > 0) {
      const localMatch = frames.find((f) => f.frame_id === targetFrameId);
      if (
        localMatch &&
        localMatch.top_line > 0 &&
        localMatch.bottom_line >= localMatch.top_line &&
        (targetLine < localMatch.top_line || targetLine > localMatch.bottom_line)
      ) {
        const rangeMatch = frames.find(
          (f) => f.top_line <= targetLine && f.bottom_line >= targetLine
        );
        if (rangeMatch) {
          targetFrameId = rangeMatch.frame_id;
        }
      }
    } else if (!targetFrameId && targetLine > 0) {
      const rangeMatch = frames.find(
        (f) => f.top_line <= targetLine && f.bottom_line >= targetLine
      );
      if (rangeMatch) {
        targetFrameId = rangeMatch.frame_id;
      }
    }

    if (targetFrameId && targetFrameId !== selectedFrameId) {
      onSelectFrameRef.current(targetFrameId);
    }
    if (targetLine > 0) {
      pendingSyncedLineRef.current = {
        frameId: targetFrameId || selectedFrameId || undefined,
        lineNumber: targetLine,
      };
      setActiveLineNumber(targetLine);
    }
  }, [syncedLineSelection, frames, selectedFrameId]);

  const mismatchByLine = useMemo(() => {
    const map = new Map<number, GroundTruthMismatch>();
    if (gtScore?.mismatches) {
      for (const m of gtScore.mismatches) {
        map.set(m.line_number, m);
      }
    }
    return map;
  }, [gtScore]);

  // Measure right-hand table viewport
  useEffect(() => {
    const el = tableContainerRef.current;
    if (!el) return;
    const update = () => {
      if (el.clientHeight > 0) setViewportHeight(el.clientHeight);
    };
    update();
    const ro = new ResizeObserver(update);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // Build rows source (either current frame's lines with exact Y-bands, or full document lines)
  const sourceLines = useMemo<InspectLineItem[]>(() => {
    if (viewScope === 'frame') {
      const rawLines = inspectData?.lines || [];
      const gBoxes = inspectData?.bounding_boxes?.gutter_boxes || {};
      const cBoxes = inspectData?.bounding_boxes?.code_boxes || {};
      return rawLines.map((l) => {
        const ln = l.line_number;
        return {
          ...l,
          gutter_bbox: l.gutter_bbox || gBoxes[ln] || gBoxes[String(ln)],
          bbox: l.bbox || cBoxes[ln] || cBoxes[String(ln)],
        };
      });
    }
    // Full document scope: combine cached window lines
    return Array.from(docWindowLines.values()).sort((a, b) => a.line_number - b.line_number);
  }, [viewScope, inspectData, docWindowLines]);

  const filteredRows = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return sourceLines.filter((item) => {
      if (rowFilter === 'mismatches' && !mismatchByLine.has(item.line_number)) return false;
      if (rowFilter === 'blank_locked' && !item.blank_locked && !item.is_blank) return false;
      if (rowFilter === 'pre_fixed') {
        const corr = correlationByLine.get(item.line_number);
        const fCnt = corr ? (corr.fix_count ?? (Array.isArray(corr.fixes_applied) ? corr.fixes_applied.length : Number(corr.fixes_applied || 0))) : 0;
        if (fCnt <= 0) return false;
      }
      if (q) {
        const corr = correlationByLine.get(item.line_number);
        return (
          (item.text || '').toLowerCase().includes(q) ||
          String(item.line_number).includes(q) ||
          (corr?.file_path || '').toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [sourceLines, rowFilter, searchQuery, mismatchByLine, correlationByLine]);

  // Auto-scroll to jumped or synced line when arriving from Analyzer Sandbox / Reproduced Markdown
  useEffect(() => {
    const targetLine = pendingSyncedLineRef.current?.lineNumber || activeJumpBanner?.lineNumber;
    if (!targetLine || !isActive || !tableContainerRef.current) return;

    // If synced to a specific frame, wait until that frame's inspectData is loaded in frame scope
    if (
      viewScope === 'frame' &&
      pendingSyncedLineRef.current?.frameId &&
      inspectData?.image_id !== pendingSyncedLineRef.current.frameId
    ) {
      return;
    }

    const container = tableContainerRef.current;
    const centerDomRow = () => {
      const rowEl = container.querySelector(`tr[data-gutter-row="${targetLine}"]`) as HTMLElement | null;
      if (!rowEl) return false;
      const cRect = container.getBoundingClientRect();
      const rRect = rowEl.getBoundingClientRect();
      if (cRect.height <= 0 || rRect.height <= 0) return false;
      const delta = rRect.top - cRect.top - Math.max(36, (cRect.height - rRect.height) * 0.42);
      const nextTop = Math.max(0, container.scrollTop + delta);
      container.scrollTop = nextTop;
      savedTableScrollTopRef.current = nextTop;
      setScrollTop(nextTop);
      return true;
    };

    if (viewScope === 'document' && !searchQuery.trim() && rowFilter === 'all') {
      const approxTop = Math.max(0, (targetLine - 4) * rowHeight);
      container.scrollTop = approxTop;
      savedTableScrollTopRef.current = approxTop;
      setScrollTop(approxTop);
      pendingSyncedLineRef.current = null;
      window.requestAnimationFrame(() => centerDomRow());
      return;
    }

    const rowIdx = filteredRows.findIndex((r) => r.line_number === targetLine);
    if (rowIdx >= 0) {
      if (!centerDomRow()) {
        const approxTop = Math.max(0, (rowIdx - 3) * rowHeight);
        container.scrollTop = approxTop;
        savedTableScrollTopRef.current = approxTop;
        setScrollTop(approxTop);
        window.requestAnimationFrame(() => centerDomRow());
      }
      pendingSyncedLineRef.current = null;
    } else if (
      pendingSyncedLineRef.current &&
      sourceLines.some((l) => l.line_number === targetLine) &&
      (rowFilter !== 'all' || searchQuery.trim() !== '')
    ) {
      // Clear restrictive filter only when the synced line exists in this frame but is hidden by a filter
      setRowFilter('all');
      setSearchQuery('');
    }
  }, [activeJumpBanner, filteredRows, sourceLines, viewScope, searchQuery, rowFilter, isActive, inspectData?.image_id]);

  const totalCount = viewScope === 'document' && !searchQuery.trim() && rowFilter === 'all'
    ? Math.max(totalLines, filteredRows.length)
    : filteredRows.length;

  // Windowed virtual scroller indices (overscan = 15)
  const startIndex = Math.max(0, Math.floor(scrollTop / rowHeight) - overscan);
  const endIndex = Math.min(
    Math.max(0, totalCount - 1),
    Math.ceil((scrollTop + viewportHeight) / rowHeight) + overscan
  );

  // On-demand fetch when in full-document scope
  useEffect(() => {
    if (viewScope !== 'document' || totalCount === 0) return;
    const fromLn = startIndex + 1;
    const toLn = endIndex + 1;
    const timer = window.setTimeout(async () => {
      try {
        const res = await fetch(
          `${apiBase}/api/document/lines?from_line=${fromLn}&to_line=${toLn}&limit=${Math.min(1000, toLn - fromLn + 1)}`
        );
        if (res.ok) {
          const data = await res.json();
          if (data && Array.isArray(data.lines)) {
            setDocWindowLines((prev) => {
              const next = new Map(prev);
              for (const l of data.lines as LineData[]) {
                next.set(l.line_number, {
                  line_number: l.line_number,
                  gutter_number: l.gutter_number,
                  text: l.text,
                  is_blank: l.is_blank,
                  is_wrapped: l.is_wrapped,
                  status: l.status,
                });
              }
              return next;
            });
          }
        }
      } catch {}
    }, 65);
    return () => window.clearTimeout(timer);
  }, [viewScope, startIndex, endIndex, totalCount, apiBase]);

  const visibleItems = useMemo(() => {
    if (totalCount === 0 || endIndex < startIndex) return [];
    const list: InspectLineItem[] = [];
    for (let i = startIndex; i <= endIndex; i++) {
      if (viewScope === 'document' && !searchQuery.trim() && rowFilter === 'all') {
        const ln = i + 1;
        const existing = docWindowLines.get(ln);
        list.push(
          existing || {
            line_number: ln,
            gutter_number: ln,
            text: '',
            status: 'loading',
          }
        );
      } else {
        const row = filteredRows[i];
        if (row) list.push(row);
      }
    }
    return list;
  }, [totalCount, startIndex, endIndex, viewScope, searchQuery, rowFilter, docWindowLines, filteredRows]);

  // 1-Click Row Rescan from original frame crop
  const handleRescanRow = async (lineNumber: number, e?: React.MouseEvent) => {
    e?.stopPropagation();
    const pid = projectId || 'default';
    setRescanningLineNums((prev) => new Set(prev).add(lineNumber));
    try {
      const res = await fetch(
        `${apiBase}/api/analyzer/workspace/${encodeURIComponent(pid)}/verify-line-from-frame`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            global_md_line: lineNumber,
            run_vlm: false,
            apply_patch: true,
          }),
        }
      );
      if (res.ok) {
        const data = await res.json();
        if (data.cropped_data_url) {
          setLineSliceCache((prev) => ({ ...prev, [lineNumber]: data.cropped_data_url }));
        }
        const newText = data.re_transcribed_text ?? data.rapidocr_text ?? data.current_ocr_text ?? '';
        setInspectData((prev) => {
          if (!prev) return prev;
          return {
            ...prev,
            lines: prev.lines.map((l) =>
              l.line_number === lineNumber
                ? { ...l, text: newText, blank_locked: Boolean(data.blank_locked) }
                : l
            ),
          };
        });
        onDocumentUpdated?.();
      }
    } finally {
      setRescanningLineNums((prev) => {
        const next = new Set(prev);
        next.delete(lineNumber);
        return next;
      });
    }
  };

  // Save inline edit
  const handleSaveInlineEdit = async (lineNumber: number) => {
    try {
      const res = await fetch(`${apiBase}/api/lines/${lineNumber}/edit`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: editingText, status: 'manually_edited' }),
      });
      if (res.ok) {
        setInspectData((prev) => {
          if (!prev) return prev;
          return {
            ...prev,
            lines: prev.lines.map((l) =>
              l.line_number === lineNumber ? { ...l, text: editingText, status: 'manually_edited' } : l
            ),
          };
        });
        setEditingLineNum(null);
        onDocumentUpdated?.();
      }
    } catch {}
  };

  // Upload Reference Markdown (.md)
  const handleUploadReferenceMd = async (file: File) => {
    if (!projectId) return;
    const formData = new FormData();
    formData.append('file', file);
    try {
      const res = await fetch(
        `${apiBase}/api/projects/${encodeURIComponent(projectId)}/reference-markdown`,
        {
          method: 'POST',
          body: formData,
        }
      );
      if (res.ok) {
        await fetchGroundTruthScore();
      }
    } catch {}
  };

  // Auto-Heal Mismatches against Reference Markdown
  const handleAutoHealMismatches = async () => {
    if (!projectId) return;
    setIsAutoHealingGt(true);
    try {
      const res = await fetch(
        `${apiBase}/api/projects/${encodeURIComponent(projectId)}/auto-heal-mismatches`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({}),
        }
      );
      if (res.ok) {
        await fetchGroundTruthScore();
        if (activeFrame?.frame_id) {
          await fetchFrameInspect(activeFrame.frame_id, false);
        }
        onDocumentUpdated?.();
      }
    } finally {
      setIsAutoHealingGt(false);
    }
  };

  // Splitter drag handlers with 80ms hover arming
  const handleSplitterEnter = (which: 'strip' | 'main') => {
    if (hoverTimerRef.current) window.clearTimeout(hoverTimerRef.current);
    hoverTimerRef.current = window.setTimeout(() => setArmedSplitter(which), 80);
  };
  const handleSplitterLeave = () => {
    if (hoverTimerRef.current) window.clearTimeout(hoverTimerRef.current);
    setArmedSplitter(null);
  };

  const handleStripResizeDown = (e: React.MouseEvent) => {
    e.preventDefault();
    setIsDraggingStrip(true);
    const startX = e.clientX;
    const startW = stripWidth;
    const onMove = (m: MouseEvent) => {
      setStripWidth(Math.max(190, Math.min(380, startW + (m.clientX - startX))));
    };
    const onUp = () => {
      setIsDraggingStrip(false);
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
    };
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
  };

  const handleMainSplitDown = (e: React.MouseEvent) => {
    e.preventDefault();
    setIsDraggingMainSplit(true);
    const startX = e.clientX;
    const startPct = leftSplitPct;
    const availW = Math.max(400, window.innerWidth - stripWidth);
    const onMove = (m: MouseEvent) => {
      const deltaPct = ((m.clientX - startX) / availW) * 100;
      setLeftSplitPct(Math.max(25, Math.min(72, startPct + deltaPct)));
    };
    const onUp = () => {
      setIsDraggingMainSplit(false);
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
    };
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
  };

  const handleTableScroll = (e: React.UIEvent<HTMLDivElement>) => {
    const nextTop = e.currentTarget.scrollTop;
    savedTableScrollTopRef.current = nextTop;
    setScrollTop(nextTop);
    saveOcrInspectorState(projectId, { tableScrollTop: nextTop });
    setIsFastScrolling(true);
    if (scrollHideTimerRef.current) window.clearTimeout(scrollHideTimerRef.current);
    scrollHideTimerRef.current = window.setTimeout(() => {
      if (!isThumbDragging) setIsFastScrolling(false);
    }, 600);
  };

  const imgW = inspectData?.image_width || 1920;
  const imgH = inspectData?.image_height || 1080;
  const frameImgUrl = activeFrame
    ? `${apiBase}/api/frames/${encodeURIComponent(activeFrame.frame_id)}/image`
    : '';

  const topSpacerH = Math.max(0, startIndex * rowHeight);
  const bottomSpacerH = Math.max(0, (totalCount - 1 - endIndex) * rowHeight);
  const focusIdx = Math.min(
    Math.max(0, totalCount - 1),
    Math.floor((scrollTop + viewportHeight * 0.35) / rowHeight)
  );
  const focusLineNum =
    visibleItems.find((_, idx) => startIndex + idx === focusIdx)?.line_number ||
    (inspectData?.top_line ?? 1) + focusIdx;
  const currentPageNum = activeFrame?.page_index || Math.max(1, Math.ceil(focusLineNum / 45));
  const scrollRatio = Math.max(0, Math.min(1, scrollTop / Math.max(1, totalCount * rowHeight - viewportHeight)));
  const badgeTopPx = Math.max(42, Math.min(viewportHeight - 44, Math.round(scrollRatio * (viewportHeight - 86)) + 42));

  // Auto-select a sensible line when inspectData loads so the visual overlay connector beam renders immediately
  useEffect(() => {
    if (!inspectData?.lines?.length) return;
    if (activeFrame?.frame_id && inspectData.image_id !== activeFrame.frame_id) return;

    const pending = pendingSyncedLineRef.current;
    if (pending && (!pending.frameId || pending.frameId === inspectData.image_id)) {
      if (inspectData.lines.some((l) => l.line_number === pending.lineNumber)) {
        setActiveLineNumber(pending.lineNumber);
        return;
      }
    }

    setActiveLineNumber((prev) => {
      if (prev && inspectData.lines.some((l) => l.line_number === prev)) return prev;
      const firstNonBlank = inspectData.lines.find((l) => (l.text || '').trim().length > 0);
      const chosen = (firstNonBlank || inspectData.lines[0]).line_number;
      if (pendingUserFrameSyncRef.current === inspectData.image_id) {
        pendingUserFrameSyncRef.current = null;
        window.setTimeout(() => {
          emitLineSelection(chosen, inspectData.image_id);
        }, 0);
      }
      return chosen;
    });
  }, [inspectData, activeFrame?.frame_id, emitLineSelection]);

  // Compute live SVG overlay connector coordinates between active Source Canvas Y-band & Gutter Table row
  const recomputeOverlayBeam = useCallback(() => {
    const rootEl = workspaceRootRef.current;
    if (!rootEl || !activeLineNumber) {
      setOverlayBeam(null);
      return;
    }
    const bandEl = rootEl.querySelector(`[data-yband-line="${activeLineNumber}"]`) as Element | null;
    const rowEl = rootEl.querySelector(`[data-gutter-row="${activeLineNumber}"]`) as Element | null;
    if (!bandEl || !rowEl) {
      setOverlayBeam(null);
      return;
    }
    const rootRect = rootEl.getBoundingClientRect();
    const bandRect = bandEl.getBoundingClientRect();
    const rowRect = rowEl.getBoundingClientRect();
    if (bandRect.width <= 0 || rowRect.height <= 0) {
      setOverlayBeam(null);
      return;
    }
    // Ensure both anchors are within the visible vertical pane area
    const canvasRect = canvasScrollRef.current?.getBoundingClientRect();
    const tableRect = tableContainerRef.current?.getBoundingClientRect();
    if (canvasRect && (bandRect.bottom < canvasRect.top || bandRect.top > canvasRect.bottom)) {
      setOverlayBeam(null);
      return;
    }
    if (tableRect && (rowRect.bottom < tableRect.top + 28 || rowRect.top > tableRect.bottom)) {
      setOverlayBeam(null);
      return;
    }

    const x1 = bandRect.right - rootRect.left;
    const y1 = bandRect.top + bandRect.height * 0.5 - rootRect.top;
    const x2 = rowRect.left - rootRect.left + 4;
    const y2 = rowRect.top + rowRect.height * 0.5 - rootRect.top;
    const corr = correlationByLine.get(activeLineNumber);
    const shortF = corr?.file_path ? corr.file_path.split('/').pop() : '';
    const lbl = corr
      ? `L${activeLineNumber} • P${corr.part_number} · ${shortF}:${corr.file_line}`
      : `Gutter L${activeLineNumber}`;

    setOverlayBeam({
      x1,
      y1,
      x2,
      y2,
      width: rootRect.width,
      height: rootRect.height,
      lineNumber: activeLineNumber,
      label: lbl,
    });
  }, [activeLineNumber, correlationByLine]);

  // Restore scroll positions, viewport measurement, and glowing overlay beam when keep-alive tab becomes visible
  useEffect(() => {
    const becameActive = isActive && !wasActiveRef.current;
    wasActiveRef.current = isActive;
    if (!becameActive) return;

    const raf1 = window.requestAnimationFrame(() => {
      if (tableContainerRef.current) {
        if (tableContainerRef.current.clientHeight > 0) {
          setViewportHeight(tableContainerRef.current.clientHeight);
        }
        if (!pendingSyncedLineRef.current) {
          tableContainerRef.current.scrollTop = savedTableScrollTopRef.current;
          setScrollTop(savedTableScrollTopRef.current);
        }
      }
      if (canvasScrollRef.current && !pendingSyncedLineRef.current) {
        canvasScrollRef.current.scrollTop = savedCanvasScrollRef.current.top;
        canvasScrollRef.current.scrollLeft = savedCanvasScrollRef.current.left;
      }
      window.requestAnimationFrame(recomputeOverlayBeam);
    });
    return () => window.cancelAnimationFrame(raf1);
  }, [isActive, recomputeOverlayBeam]);

  const activeLineCorr = activeLineNumber ? correlationByLine.get(activeLineNumber) || null : null;

  // Fetch correlated Reproduced Markdown block on-demand when the inline MD drawer is open in OCR Inspector
  useEffect(() => {
    if (!isActive || !showInlineMdDrawer) return;
    const fp = activeLineCorr?.file_path?.replace(/^\/+/, '');
    if (!fp) {
      setInlineMdBlock(null);
      return;
    }
    const pid = projectId || 'default';
    const focusFl = activeLineCorr?.file_line || 1;
    const focusBl = activeLineCorr?.bundle_line || 0;
    const key = `${pid}::${fp}::${Math.floor(focusFl / 180)}`;
    const cached = inlineMdCacheRef.current.get(key);
    if (cached) {
      setInlineMdBlock(cached);
      return;
    }
    const controller = new AbortController();
    setIsLoadingInlineMd(true);
    const params = new URLSearchParams({ file_path: fp, max_lines: '360' });
    if (focusBl > 0) params.set('focus_bundle_line', String(focusBl));
    else if (focusFl > 1) params.set('focus_file_line', String(focusFl));

    fetch(
      `${apiBase}/api/analyzer/workspace/${encodeURIComponent(pid)}/reproduced-markdown-block?${params.toString()}`,
      { signal: controller.signal }
    )
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!controller.signal.aborted && isMountedRef.current && data && Array.isArray(data.rows)) {
          inlineMdCacheRef.current.set(key, data);
          if (inlineMdCacheRef.current.size > 20) {
            const firstKey = inlineMdCacheRef.current.keys().next().value;
            if (firstKey) inlineMdCacheRef.current.delete(firstKey);
          }
          setInlineMdBlock(data);
        }
      })
      .catch(() => {})
      .finally(() => {
        if (!controller.signal.aborted && isMountedRef.current) {
          setIsLoadingInlineMd(false);
        }
      });
    return () => controller.abort();
  }, [isActive, showInlineMdDrawer, activeLineCorr?.file_path, activeLineCorr?.file_line, activeLineCorr?.bundle_line, apiBase, projectId]);

  // Center the active line inside the OCR Inspector inline Reproduced Markdown drawer
  useEffect(() => {
    if (!isActive || !showInlineMdDrawer || !activeLineNumber || !inlineMdScrollRef.current) return;
    const raf = window.requestAnimationFrame(() => {
      const container = inlineMdScrollRef.current;
      if (!container) return;
      const targetRow = container.querySelector(
        `[data-ocr-inline-md-gutter="${activeLineNumber}"]`
      ) as HTMLElement | null;
      if (targetRow) {
        const cRect = container.getBoundingClientRect();
        const rRect = targetRow.getBoundingClientRect();
        const delta = rRect.top - cRect.top - (cRect.height - rRect.height) * 0.42;
        container.scrollTop = Math.max(0, container.scrollTop + delta);
      }
    });
    return () => window.cancelAnimationFrame(raf);
  }, [isActive, showInlineMdDrawer, activeLineNumber, inlineMdBlock, sourceLines]);

  const handleInlineMdDrawerResizeDown = (e: React.MouseEvent) => {
    e.preventDefault();
    const startY = e.clientY;
    const startH = inlineMdDrawerHeight;
    const onMove = (m: MouseEvent) => {
      setInlineMdDrawerHeight(Math.max(140, Math.min(420, Math.round(startH + (startY - m.clientY)))));
    };
    const onUp = () => {
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
      window.requestAnimationFrame(recomputeOverlayBeam);
    };
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
  };

  useEffect(() => {
    if (!isActive) return;
    const raf = window.requestAnimationFrame(recomputeOverlayBeam);
    const onResize = () => window.requestAnimationFrame(recomputeOverlayBeam);
    window.addEventListener('resize', onResize);
    let ro: ResizeObserver | null = null;
    if (typeof ResizeObserver !== 'undefined' && workspaceRootRef.current) {
      ro = new ResizeObserver(() => window.requestAnimationFrame(recomputeOverlayBeam));
      ro.observe(workspaceRootRef.current);
    }
    return () => {
      window.cancelAnimationFrame(raf);
      window.removeEventListener('resize', onResize);
      ro?.disconnect();
    };
  }, [isActive, recomputeOverlayBeam, scrollTop, canvasZoom, leftSplitPct, stripWidth, showFilmstrip, showCropColumn, showYBandOverlay, showInlineMdDrawer, inlineMdDrawerHeight, inspectData, filteredRows]);

  return (
    <div
      ref={workspaceRootRef}
      className="ocr-inspector-workspace"
      data-testid="ocr-line-inspector-workspace"
      style={{ position: 'relative' }}
    >
      {/* Left 1: Virtualized JIT Thumbnail Filmstrip (collapsible in simultaneous mode since Explorer already lists frames) */}
      {showFilmstrip && (
        <>
          <aside
            className="ocr-filmstrip-pane"
            style={{
              width: `${stripWidth}px`,
              flexShrink: 0,
              display: 'flex',
              flexDirection: 'column',
              height: '100%',
              minHeight: 0,
              overflow: 'hidden',
            }}
          >
            <div className="panel-header">
              <span>Frames ({frames.length})</span>
              <button
                type="button"
                className="ui-icon-btn"
                onClick={() => setShowFilmstrip(false)}
                title="Hide internal filmstrip (frames remain accessible in Left Explorer)"
                style={{ padding: '1px 5px', fontSize: '10px' }}
              >
                <X size={10} />
              </button>
            </div>
            <VirtualizedFrameStrip
              frames={frames}
              totalLines={totalLines}
              selectedFrameId={activeFrame?.frame_id || null}
              selectedFrameIds={selectedFrameIds}
              apiBase={apiBase}
              persistenceKey={`ocr_inspector_${projectId || 'default'}`}
              isActive={isActive}
              reprocessingFrameId={reprocessingFrameId}
              deletingFrameId={deletingFrameId}
              onSelectFrame={handleUserSelectFrameFromStrip}
              onDoubleClickFrame={(f) => handleUserSelectFrameFromStrip(f)}
              onToggleSelectFrame={onToggleSelectFrame}
              onReprocessFrame={onReprocessFrame}
              onUpdateFramePosition={onUpdateFramePosition}
              onOpenTrace={onOpenTrace}
              onDeleteFrame={onDeleteFrame}
            />
          </aside>

          {/* Splitter 1 */}
          <div
            className={`panel-resizer ${isDraggingStrip ? 'dragging' : ''} ${armedSplitter === 'strip' ? 'hover-armed' : ''}`}
            onMouseEnter={() => handleSplitterEnter('strip')}
            onMouseLeave={handleSplitterLeave}
            onMouseDown={handleStripResizeDown}
            role="separator"
          >
            <div className="panel-resizer-line" />
            <div className="panel-resizer-pill" onMouseDown={handleStripResizeDown} />
          </div>
        </>
      )}

      {/* Left 2: Interactive Source Frame Canvas with Horizontal Y-Band Overlays */}
      <section
        className="ocr-canvas-pane"
        style={{ flex: `${leftSplitPct} 1 0`, minWidth: compactMode ? '160px' : '280px', display: 'flex', flexDirection: 'column', overflow: 'hidden' }}
      >
        <div className="panel-header" style={{ flexWrap: 'wrap', gap: '4px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '4px', minWidth: 0 }}>
            <button
              type="button"
              className="ui-icon-btn"
              onClick={() => setShowFilmstrip((v) => !v)}
              data-testid="ocr-toggle-filmstrip-btn"
              style={showFilmstrip ? { color: 'var(--color-cyan)', borderColor: 'rgba(56, 189, 248, 0.4)', background: 'rgba(56, 189, 248, 0.1)' } : undefined}
              title={showFilmstrip ? 'Hide internal filmstrip' : `Show internal filmstrip (${frames.length} frames)`}
            >
              <span>Strip</span>
            </button>
            <span style={{ color: 'var(--text-main)', whiteSpace: 'nowrap', fontSize: '10.5px' }} title={activeFrame ? `Page ${activeFrame.page_index} · Lines ${activeFrame.top_line}–${activeFrame.bottom_line}` : 'Source Canvas'}>
              {activeFrame ? (compactMode ? `Pg ${activeFrame.page_index}` : `Pg ${activeFrame.page_index} · Ln ${activeFrame.top_line}–${activeFrame.bottom_line}`) : 'Source'}
            </span>
            {inspectData?.is_cross_part && (
              <span className="ui-pill" style={{ fontSize: '9px', color: 'var(--color-purple)' }}>
                Cross-Part
              </span>
            )}
            {isLoadingInspect && <RotateCw size={11} className="spin" color="var(--color-cyan)" />}
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
            <button
              type="button"
              className="ui-icon-btn"
              onClick={() => setShowYBandOverlay((v) => !v)}
              style={showYBandOverlay ? { color: 'var(--color-primary)', borderColor: 'var(--color-primary-border)', background: 'var(--color-primary-soft)' } : undefined}
              title="Toggle Horizontal Y-Band Gutter & Row Overlays"
            >
              {showYBandOverlay ? <Eye size={11} /> : <EyeOff size={11} />}
            </button>
            <div className="ui-segmented" style={{ gap: 0 }}>
              <button
                type="button"
                className="ui-segmented-btn"
                onClick={() => setCanvasZoom((z) => Math.max(0.5, Number((z - 0.25).toFixed(2))))}
                style={{ padding: '2px 4px' }}
                title="Zoom Out"
              >
                <ZoomOut size={10} />
              </button>
              <span style={{ fontSize: '9.5px', color: 'var(--text-muted)', padding: '0 3px', fontFamily: 'var(--font-mono)' }}>{Math.round(canvasZoom * 100)}%</span>
              <button
                type="button"
                className="ui-segmented-btn"
                onClick={() => setCanvasZoom((z) => Math.min(2.5, Number((z + 0.25).toFixed(2))))}
                style={{ padding: '2px 4px' }}
                title="Zoom In"
              >
                <ZoomIn size={10} />
              </button>
            </div>
            {activeFrame && (
              <button
                type="button"
                className="ui-icon-btn"
                onClick={() => fetchFrameInspect(activeFrame.frame_id, true)}
                disabled={isLoadingInspect}
                style={{ color: 'var(--color-primary)' }}
                title="Re-run deterministic gutter grid & pixel energy OCR on this frame"
              >
                <RotateCw size={11} className={isLoadingInspect ? 'spin' : ''} />
              </button>
            )}
          </div>
        </div>

        <div
          ref={canvasScrollRef}
          className="inspector-view-container pane-scrollable-with-buffer"
          onScroll={(e) => {
            savedCanvasScrollRef.current = {
              top: e.currentTarget.scrollTop,
              left: e.currentTarget.scrollLeft,
            };
            saveOcrInspectorState(projectId, {
              canvasScrollTop: e.currentTarget.scrollTop,
              canvasScrollLeft: e.currentTarget.scrollLeft,
            });
            window.requestAnimationFrame(recomputeOverlayBeam);
          }}
        >
          {!activeFrame ? (
            <div className="empty-inspector-state">
              <p>Select a captured frame from the filmstrip to inspect gutter Y-bands.</p>
            </div>
          ) : (
            <div
              className="source-image-wrapper"
              style={{
                position: 'relative',
                width: `${Math.round(100 * canvasZoom)}%`,
                maxWidth: canvasZoom === 1 ? '100%' : 'none',
              }}
            >
              <img
                key={`ocr_ws_img_${activeFrame.frame_id}`}
                src={frameImgUrl}
                alt={activeFrame.frame_id}
                onLoad={() => window.requestAnimationFrame(recomputeOverlayBeam)}
                onError={(e) => {
                  const imgEl = e.currentTarget;
                  if (imgEl.dataset.thumbFallbackApplied === '1') return;
                  imgEl.dataset.thumbFallbackApplied = '1';
                  imgEl.src = buildFrameThumbnailUrl(apiBase, activeFrame.frame_id);
                }}
                style={{ width: '100%', height: 'auto', display: 'block' }}
              />
              {showYBandOverlay && inspectData && (
                <svg
                  className="bbox-svg-overlay"
                  viewBox={`0 0 ${imgW} ${imgH}`}
                  preserveAspectRatio="none"
                  style={{ pointerEvents: 'auto' }}
                >
                  {sourceLines.map((line, idx) => {
                    const cbox = normalizeBox(line.bbox, idx, imgW, imgH);
                    const gbox = normalizeBox(
                      line.gutter_bbox || { x: 8, y: cbox.y, width: 78, height: cbox.height },
                      idx,
                      imgW,
                      imgH
                    );
                    const isSelected = activeLineNumber === line.line_number;
                    const hasMismatch = mismatchByLine.has(line.line_number);
                    const lineCorr = correlationByLine.get(line.line_number);
                    const lineFixCount = lineCorr
                      ? (lineCorr.fix_count ?? (Array.isArray(lineCorr.fixes_applied) ? lineCorr.fixes_applied.length : Number(lineCorr.fixes_applied || 0)))
                      : 0;
                    const hasPreFix = lineFixCount > 0;
                    const strokeColor = hasMismatch
                      ? '#f87171'
                      : isSelected
                      ? '#34d399'
                      : hasPreFix
                      ? 'rgba(96, 165, 250, 0.5)'
                      : line.blank_locked
                      ? 'rgba(96, 165, 250, 0.28)'
                      : 'rgba(52, 211, 153, 0.22)';
                    const fillColor = hasMismatch
                      ? 'rgba(248, 113, 113, 0.14)'
                      : isSelected
                      ? 'rgba(52, 211, 153, 0.16)'
                      : hasPreFix
                      ? 'rgba(96, 165, 250, 0.08)'
                      : line.blank_locked
                      ? 'rgba(96, 165, 250, 0.04)'
                      : 'rgba(52, 211, 153, 0.02)';

                    return (
                      <g
                        key={line.line_number}
                        style={{ cursor: 'pointer' }}
                        onClick={() => {
                          handleUserSelectLine(line.line_number);
                          const container = tableContainerRef.current;
                          if (container) {
                            const rowEl = container.querySelector(`tr[data-gutter-row="${line.line_number}"]`) as HTMLElement | null;
                            if (rowEl) {
                              const cRect = container.getBoundingClientRect();
                              const rRect = rowEl.getBoundingClientRect();
                              const delta = rRect.top - cRect.top - Math.max(36, (cRect.height - rRect.height) * 0.42);
                              const nextTop = Math.max(0, container.scrollTop + delta);
                              container.scrollTop = nextTop;
                              savedTableScrollTopRef.current = nextTop;
                              setScrollTop(nextTop);
                            } else {
                              const rowIdx = filteredRows.findIndex((r) => r.line_number === line.line_number);
                              if (rowIdx >= 0) {
                                const nextTop = Math.max(0, (rowIdx - 3) * rowHeight);
                                container.scrollTop = nextTop;
                                savedTableScrollTopRef.current = nextTop;
                                setScrollTop(nextTop);
                              }
                            }
                          }
                        }}
                      >
                        {/* Horizontal 1px guide line at y_bottom(ln) */}
                        <line
                          x1={0}
                          y1={cbox.y + cbox.height}
                          x2={imgW}
                          y2={cbox.y + cbox.height}
                          stroke={isSelected ? '#00ff9d' : 'rgba(88, 166, 255, 0.28)'}
                          strokeWidth={isSelected ? 2 : 1}
                        />
                        {/* Gutter number box */}
                        <rect
                          x={gbox.x}
                          y={cbox.y}
                          width={gbox.width}
                          height={cbox.height}
                          fill={isSelected ? 'rgba(0, 255, 157, 0.25)' : 'rgba(88, 166, 255, 0.12)'}
                          stroke={strokeColor}
                          strokeWidth={isSelected ? 2 : 1}
                        />
                        {/* Code strip Y-band */}
                        <rect
                          data-yband-line={line.line_number}
                          x={cbox.x}
                          y={cbox.y}
                          width={cbox.width}
                          height={cbox.height}
                          fill={fillColor}
                          stroke={strokeColor}
                          strokeWidth={isSelected ? 2 : 1}
                        />
                        {/* Synthetic [L{ln}] tag (shown on active, mismatched, or every 5th line to avoid clutter) */}
                        {(isSelected || hasMismatch || idx % 5 === 0) && (
                          <text
                            x={Math.max(4, gbox.x + 4)}
                            y={cbox.y + Math.min(16, cbox.height - 4)}
                            fill={hasMismatch ? '#fca5a5' : isSelected ? '#34d399' : 'rgba(182, 194, 207, 0.72)'}
                            fontSize="11"
                            fontFamily="JetBrains Mono, monospace"
                            fontWeight={isSelected ? '700' : '600'}
                          >
                            L{line.line_number}
                          </text>
                        )}
                      </g>
                    );
                  })}
                </svg>
              )}
            </div>
          )}
        </div>
      </section>

      {/* Splitter 2 */}
      <div
        className={`panel-resizer ${isDraggingMainSplit ? 'dragging' : ''} ${armedSplitter === 'main' ? 'hover-armed' : ''}`}
        onMouseEnter={() => handleSplitterEnter('main')}
        onMouseLeave={handleSplitterLeave}
        onMouseDown={handleMainSplitDown}
        role="separator"
      >
        <div className="panel-resizer-line" />
        <div className="panel-resizer-pill" onMouseDown={handleMainSplitDown} />
      </div>

      {/* Right Pane: Virtualized Line-by-Line Table (Gutter # | Optional Image Crop Preview | Extracted Text | Reference Diff / Status) */}
      <section
        className="ocr-lines-table-pane"
        style={{ flex: `${100 - leftSplitPct} 1 0`, minWidth: compactMode ? '240px' : '380px', display: 'flex', flexDirection: 'column', overflow: 'hidden' }}
      >
        <div className="panel-header">
          <div className="ocr-header-title-group">
            <span className="ocr-header-title-text">OCR Lines ({totalCount.toLocaleString()})</span>
            <div className="ui-segmented">
              <button
                type="button"
                className={`ui-segmented-btn ${viewScope === 'frame' ? 'active' : ''}`}
                onClick={() => setViewScope('frame')}
                style={{ padding: '2px 7px', fontSize: '10px' }}
              >
                Frame ({inspectData?.lines?.length || 0})
              </button>
              <button
                type="button"
                className={`ui-segmented-btn ${viewScope === 'document' ? 'active' : ''}`}
                onClick={() => setViewScope('document')}
                style={{ padding: '2px 7px', fontSize: '10px' }}
              >
                Doc ({totalLines})
              </button>
            </div>
          </div>

          {/* Reference Markdown Ingestion & Inline Reproduced MD Toggle */}
          <div className="ocr-header-controls-row">
            <button
              type="button"
              className="ui-icon-btn"
              onClick={() => setShowCropColumn((v) => !v)}
              data-testid="toggle-ocr-crop-col-btn"
              style={
                showCropColumn
                  ? { color: 'var(--color-cyan)', borderColor: 'rgba(56, 189, 248, 0.4)', background: 'rgba(56, 189, 248, 0.1)' }
                  : undefined
              }
              title={showCropColumn ? 'Hide inline row crop column for wider extracted code text' : 'Show per-line image crop column'}
            >
              <span>Crops</span>
            </button>
            {!compactMode && (
              <button
                type="button"
                className="ui-icon-btn"
                onClick={() => setShowInlineMdDrawer((v) => !v)}
                data-testid="toggle-ocr-inline-md-btn"
                style={
                  showInlineMdDrawer
                    ? { color: 'var(--color-primary)', borderColor: 'var(--color-primary-border)', background: 'var(--color-primary-soft)' }
                    : { color: 'var(--color-primary)' }
                }
                title="Toggle inline Reproduced Markdown & VFS code preview below the OCR table without switching views"
              >
                <FileText size={11} />
                <span>Reproduced MD</span>
              </button>
            )}
            {!compactMode && analyzerScores && onJumpToAnalyzer && (
              <SurfaceFlowConnector
                variant="surface-jump"
                fromLabel={`OCR ${analyzerScores.raw_ocr_score_pct.toFixed(0)}%`}
                toLabel={`Diff (${analyzerScores.counts?.total_fixes_applied ?? 0})`}
                isConnected={true}
                isActive={true}
                accentColor="#60a5fa"
                badgeText={`Fix ${analyzerScores.correction_score_pct.toFixed(0)}%`}
                title="Jump to Analyzer OCR Diff View & Dual Scoring Breakdown"
                onClick={() => onJumpToAnalyzer({ viewMode: 'diff' })}
                testId="ocr-inspector-jump-diff-connector"
              />
            )}
            <input
              ref={refUploadInputRef}
              type="file"
              accept=".md,.txt"
              style={{ display: 'none' }}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleUploadReferenceMd(f);
              }}
            />
            <button
              type="button"
              className="ui-icon-btn"
              onClick={() => refUploadInputRef.current?.click()}
              style={{ color: 'var(--color-cyan)' }}
              title="Upload Ground-Truth Reference Markdown (.md) to score line & character fidelity"
            >
              <Upload size={11} />
              <span>Ref .md</span>
            </button>
            {gtScore && (
              <>
                <span
                  className={`ui-pill ${gtScore.exact_line_match_rate >= 98 ? 'ui-pill-primary' : 'ui-pill-warning'}`}
                  title={`Exact Match: ${gtScore.exact_line_match_rate}% • CER: ${(gtScore.cer * 100).toFixed(2)}% • Indent: ${gtScore.indentation_accuracy}%`}
                >
                  Match {gtScore.exact_line_match_rate.toFixed(1)}% &middot; CER {(gtScore.cer * 100).toFixed(2)}%
                </span>
                {gtScore.mismatched_lines_count > 0 && (
                  <button
                    type="button"
                    className="btn btn-sm btn-primary"
                    onClick={handleAutoHealMismatches}
                    disabled={isAutoHealingGt}
                    style={{ padding: '2px 8px', fontSize: '10px', height: '24px' }}
                    title="Auto-crop and re-OCR all mismatched lines from their source PNG frames"
                  >
                    <Sparkles size={11} />
                    <span>{isAutoHealingGt ? 'Healing...' : `Heal (${gtScore.mismatched_lines_count})`}</span>
                  </button>
                )}
              </>
            )}
          </div>
        </div>

        {/* Search & Filter Sub-Bar */}
        <div className="filter-bar" style={{ gap: '8px', padding: '5px 10px', flexWrap: 'wrap' }}>
          <Search size={12} color="var(--text-muted)" />
          <input
            type="text"
            className="search-input"
            placeholder="Filter by line # or text..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            style={{ padding: '4px 8px' }}
          />
          <div className="ui-segmented">
            <button
              type="button"
              className={`ui-segmented-btn ${rowFilter === 'all' ? 'active' : ''}`}
              onClick={() => setRowFilter('all')}
              style={{ padding: '2px 7px', fontSize: '10px' }}
            >
              All
            </button>
            <button
              type="button"
              className={`ui-segmented-btn ${rowFilter === 'blank_locked' ? 'active' : ''}`}
              onClick={() => setRowFilter('blank_locked')}
              style={{ padding: '2px 7px', fontSize: '10px' }}
            >
              Blank
            </button>
            <button
              type="button"
              className={`ui-segmented-btn ${rowFilter === 'mismatches' ? 'active' : ''}`}
              onClick={() => setRowFilter('mismatches')}
              style={{ padding: '2px 7px', fontSize: '10px' }}
            >
              Mismatches ({gtScore?.mismatched_lines_count ?? 0})
            </button>
            <button
              type="button"
              className={`ui-segmented-btn ${rowFilter === 'pre_fixed' ? 'active' : ''}`}
              onClick={() => setRowFilter('pre_fixed')}
              style={{ padding: '2px 7px', fontSize: '10px' }}
              title="Filter lines that received Pre-Compile OCR substitutions"
            >
              Pre-Fixed ({analyzerScores?.counts?.changed_lines ?? 0})
            </button>
          </div>
        </div>

        {/* Cross-Surface Correlation Banner when jumped from Analyzer/Diff */}
        {activeJumpBanner && (
          <div className="ocr-correlation-jump-banner" data-testid="ocr-correlation-jump-banner">
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0 }}>
              <span className="dag-phase-telemetry-chip cyan">⚡ CORRELATED GUTTER</span>
              <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: '#e6edf3', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {activeJumpBanner.sourceLabel || 'VFS File Line'} ➔ Frame <strong>{activeJumpBanner.frameId || activeFrame?.frame_id || '—'}</strong> · Gutter <strong>L{activeJumpBanner.lineNumber || activeLineNumber || '—'}</strong>
              </span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexShrink: 0 }}>
              {onJumpToAnalyzer && activeJumpBanner.lineNumber && correlationByLine.get(activeJumpBanner.lineNumber) && (
                <SurfaceFlowConnector
                  variant="surface-jump"
                  fromLabel={`L${activeJumpBanner.lineNumber}`}
                  toLabel="Back to Diff"
                  accentColor="#00ff9d"
                  isActive={true}
                  onClick={() => {
                    const c = correlationByLine.get(activeJumpBanner.lineNumber!);
                    onJumpToAnalyzer({
                      filePath: c?.file_path,
                      fileLine: c?.file_line,
                      bundleLine: activeJumpBanner.lineNumber,
                      viewMode: 'diff',
                    });
                  }}
                />
              )}
              <button
                type="button"
                className="btn btn-sm btn-outline"
                onClick={() => setActiveJumpBanner(null)}
                style={{ padding: '1px 5px' }}
                title="Dismiss banner"
              >
                <X size={10} />
              </button>
            </div>
          </div>
        )}

        {/* Virtualized Table Container */}
        <div
          style={{ position: 'relative', flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}
        >
          <div
            ref={tableContainerRef}
            className="lines-table-container pane-scrollable-with-buffer"
            onScroll={handleTableScroll}
            onMouseDown={(e) => {
              const rect = e.currentTarget.getBoundingClientRect();
              if (e.clientX >= rect.right - 18) {
                setIsThumbDragging(true);
                setIsFastScrolling(true);
                const onUp = () => {
                  setIsThumbDragging(false);
                  window.setTimeout(() => setIsFastScrolling(false), 450);
                  window.removeEventListener('mouseup', onUp);
                };
                window.addEventListener('mouseup', onUp);
              }
            }}
          >
            <table className="clean-lines-table">
              <thead>
                <tr>
                  <th className="th-line-num" style={{ width: compactMode ? '44px' : '58px' }}>Line</th>
                  {showCropColumn && <th style={{ width: '138px' }}>Crop</th>}
                  <th className="th-line-text">Extracted Text</th>
                  <th style={{ width: compactMode ? '96px' : '158px', textAlign: 'right' }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {topSpacerH > 0 && (
                  <tr aria-hidden="true">
                    <td colSpan={showCropColumn ? 4 : 3} style={{ height: `${topSpacerH}px`, padding: 0, border: 'none' }} />
                  </tr>
                )}
                {visibleItems.map((line, idx) => {
                  const ln = line.line_number;
                  const isSelected = activeLineNumber === ln;
                  const isEditing = editingLineNum === ln;
                  const isRescanning = rescanningLineNums.has(ln);
                  const mismatch = mismatchByLine.get(ln);
                  const corr = correlationByLine.get(ln);
                  const shortCorrFile = corr?.file_path
                    ? corr.file_path.split('/').pop() || corr.file_path
                    : '';
                  const cbox = normalizeBox(line.bbox, idx, imgW, imgH);
                  const cachedSliceUrl = lineSliceCache[ln];

                  // Calculate CSS sprite crop positioning from active frame image
                  const bgPosYPercent = Math.max(0, Math.min(100, (cbox.y / Math.max(1, imgH - cbox.height)) * 100));

                  return (
                    <tr
                      key={ln}
                      data-gutter-row={ln}
                      style={{ height: `${rowHeight}px` }}
                      className={`table-line-row ocr-line-row ${isSelected ? 'selected' : ''} ${mismatch ? 'flagged' : ''}`}
                      onClick={() => handleUserSelectLine(ln)}
                    >
                      {/* Gutter # */}
                      <td className="td-line-num" style={{ fontWeight: 700, color: isSelected ? 'var(--color-primary)' : 'var(--text-muted)' }}>
                        <span>{line.gutter_number || ln}</span>
                        {line.blank_locked && (
                          <span title="Blank-Locked by Pixel Energy Gate (ink_px < 10)" style={{ marginLeft: '4px', color: '#58a6ff' }}>
                            <Lock size={10} />
                          </span>
                        )}
                        {line.is_wrapped && <span className="wrap-tag"> ↵</span>}
                      </td>

                      {/* Image Crop Preview (optional in compact simultaneous mode) */}
                      {showCropColumn && (
                      <td style={{ padding: '3px 8px', verticalAlign: 'middle' }}>
                        {cachedSliceUrl ? (
                          <img
                            src={cachedSliceUrl}
                            alt={`L${ln} crop`}
                            style={{
                              width: '150px',
                              height: '24px',
                              objectFit: 'cover',
                              objectPosition: 'left center',
                              borderRadius: '3px',
                              border: '1px solid #30363d',
                              display: 'block',
                            }}
                          />
                        ) : frameImgUrl ? (
                          <div
                            title={`Frame Y-band [${cbox.y}..${cbox.y + cbox.height}px]`}
                            style={{
                              width: '150px',
                              height: '24px',
                              borderRadius: '3px',
                              border: '1px solid #21262d',
                              backgroundImage: `url("${frameImgUrl}")`,
                              backgroundSize: '420px auto',
                              backgroundPosition: `2% ${bgPosYPercent.toFixed(2)}%`,
                              backgroundRepeat: 'no-repeat',
                              backgroundColor: '#0d1117',
                            }}
                          />
                        ) : (
                          <span style={{ fontSize: '10px', color: '#484f58' }}>—</span>
                        )}
                      </td>
                      )}

                      {/* Extracted Text / Inline Edit */}
                      <td
                        className="td-line-text"
                        onDoubleClick={() => {
                          setEditingLineNum(ln);
                          setEditingText(line.text || '');
                        }}
                      >
                        {isEditing ? (
                          <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }} onClick={(e) => e.stopPropagation()}>
                            <input
                              type="text"
                              value={editingText}
                              onChange={(e) => setEditingText(e.target.value)}
                              onKeyDown={(e) => {
                                if (e.key === 'Enter') handleSaveInlineEdit(ln);
                                if (e.key === 'Escape') setEditingLineNum(null);
                              }}
                              autoFocus
                              style={{
                                flex: 1,
                                background: '#0d1117',
                                border: '1px solid #58a6ff',
                                borderRadius: '4px',
                                color: '#f0f6fc',
                                fontFamily: 'var(--font-mono)',
                                fontSize: '11.5px',
                                padding: '2px 6px',
                              }}
                            />
                            <button
                              type="button"
                              className="btn btn-sm btn-primary"
                              onClick={() => handleSaveInlineEdit(ln)}
                              style={{ padding: '2px 6px' }}
                            >
                              <Check size={11} />
                            </button>
                          </div>
                        ) : (
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '1px' }}>
                            <pre className="table-code-text" style={{ margin: 0 }}>
                              {line.text || (
                                <span className="blank-line-tag">
                                  {line.blank_locked ? '(blank-locked • 0 ink px)' : '(blank line)'}
                                </span>
                              )}
                            </pre>
                            {mismatch && (
                              <div style={{ fontSize: '10px', color: '#f85149', fontFamily: 'var(--font-mono)' }}>
                                Ref: <code>{mismatch.ref_text || '(empty)'}</code>
                              </div>
                            )}
                          </div>
                        )}
                      </td>

                      {/* Reference Diff / VFS Lineage Connector / 1-Click Actions */}
                      <td style={{ padding: '2px 10px', textAlign: 'right', whiteSpace: 'nowrap' }}>
                        <div style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
                          {corr?.col0_risk && (
                            <span
                              className="col0-risk-chip"
                              title="Column-0 Lost-Indentation Risk Line (high OCR corruption density)"
                            >
                              COL-0
                            </span>
                          )}
                          {corr && onJumpToAnalyzer && (() => {
                            const corrFixCnt =
                              corr.fix_count ??
                              (Array.isArray(corr.fixes_applied)
                                ? corr.fixes_applied.length
                                : Number(corr.fixes_applied || 0));
                            const corrRules =
                              corr.fix_rules ||
                              (Array.isArray(corr.fixes_applied) ? corr.fixes_applied : []);
                            return (
                              <SurfaceFlowConnector
                                variant="surface-jump"
                                fromLabel={`P${corr.part_number}`}
                                toLabel={`${shortCorrFile}:${corr.file_line}`}
                                isConnected={true}
                                isActive={corrFixCnt > 0}
                                accentColor={corrFixCnt > 0 ? '#00ff9d' : '#38bdf8'}
                                badgeText={corrFixCnt > 0 ? `Δ${corrFixCnt}` : undefined}
                                title={`Correlated VFS Target:\nPart ${corr.part_number}/${corr.total_parts} (Part Ln ${corr.part_line}) • ${corr.file_path}:${corr.file_line}\n${corrFixCnt > 0 ? `${corrFixCnt} pre-compile fix(es): ${corrRules.join(', ')}` : 'Click to open in Analyzer VFS'}`}
                                onClick={(e) => {
                                  e.stopPropagation();
                                  onJumpToAnalyzer({
                                    filePath: corr.file_path,
                                    fileLine: corr.file_line,
                                    bundleLine: corr.bundle_line,
                                    viewMode: corrFixCnt > 0 ? 'diff' : 'editor',
                                  });
                                }}
                              />
                            );
                          })()}
                          {mismatch ? (
                            <span
                              className="status-badge flagged"
                              title={`Failure: ${mismatch.failure_category} (${Math.round(mismatch.char_accuracy * 100)}% char match)`}
                            >
                              <AlertTriangle size={9} style={{ marginRight: '3px' }} />
                              {mismatch.failure_category}
                            </span>
                          ) : line.blank_locked ? (
                            <span className="status-badge overlap" title="Blank-line pixel energy gate locked">
                              LOCKED
                            </span>
                          ) : null}

                          <span className="ocr-row-hover-actions">
                            <button
                              type="button"
                              className="ui-icon-btn"
                              onClick={(e) => {
                                e.stopPropagation();
                                setEditingLineNum(ln);
                                setEditingText(line.text || '');
                              }}
                              style={{ height: '20px', padding: '0 4px' }}
                              title="Inline edit line text"
                            >
                              <Edit3 size={10} />
                            </button>

                            <button
                              type="button"
                              className="ui-icon-btn"
                              onClick={(e) => handleRescanRow(ln, e)}
                              disabled={isRescanning}
                              style={{ height: '20px', padding: '0 5px', color: 'var(--color-primary)' }}
                              title="1-Click Re-Crop & Rescan this line from source PNG frame"
                            >
                              <RotateCw size={10} className={isRescanning ? 'spin' : ''} />
                            </button>
                          </span>
                        </div>
                      </td>
                    </tr>
                  );
                })}
                {bottomSpacerH > 0 && (
                  <tr aria-hidden="true">
                    <td colSpan={showCropColumn ? 4 : 3} style={{ height: `${bottomSpacerH}px`, padding: 0, border: 'none' }} />
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          {/* Fast-Scroll Floating Indicator Badge */}
          {totalCount > 0 && (isFastScrolling || isThumbDragging) && (
            <div
              className={`fast-scroll-indicator-badge ${isThumbDragging ? 'thumb-dragging' : ''}`}
              style={{ top: `${badgeTopPx}px` }}
            >
              <span className="fast-scroll-badge-dot" />
              <span>
                Page {currentPageNum} • Line {focusLineNum} / {Math.max(totalLines, totalCount)}
              </span>
            </div>
          )}
        </div>

        {/* Inline Reproduced Markdown & Correlated VFS Preview Drawer (no view switching needed!) */}
        {showInlineMdDrawer && (
          <div
            className="ocr-inline-md-drawer"
            data-testid="ocr-inline-reproduced-md-drawer"
            style={{ height: `${inlineMdDrawerHeight}px` }}
          >
            <div
              className="inline-md-scan-resizer"
              onMouseDown={handleInlineMdDrawerResizeDown}
              title="Drag to resize Reproduced Markdown preview drawer"
            >
              <div className="inline-md-scan-resizer-pill" />
            </div>
            <div className="ocr-inline-md-drawer-head">
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0 }}>
                <FileText size={11} color="#38bdf8" />
                <strong style={{ color: '#f0f6fc' }}>Reproduced Markdown</strong>
                {activeLineNumber && (
                  <span className="ocr-lineage-pill bundle">
                    G{activeLineNumber}
                    {activeLineCorr ? ` · ${activeLineCorr.file_path.split('/').pop()}:${activeLineCorr.file_line}` : ''}
                  </span>
                )}
                {isLoadingInlineMd && <RotateCw size={10} className="spin" color="#38bdf8" />}
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexShrink: 0 }}>
                {activeLineCorr && onJumpToAnalyzer && (
                  <SurfaceFlowConnector
                    variant="surface-jump"
                    fromLabel={`G${activeLineNumber}`}
                    toLabel="Open Analyzer"
                    accentColor="#38bdf8"
                    isActive={true}
                    onClick={() =>
                      onJumpToAnalyzer({
                        filePath: activeLineCorr.file_path,
                        fileLine: activeLineCorr.file_line,
                        bundleLine: activeLineCorr.bundle_line,
                        viewMode: 'bridge',
                      })
                    }
                  />
                )}
                <button
                  type="button"
                  className="btn btn-sm btn-outline"
                  onClick={() => setShowInlineMdDrawer(false)}
                  style={{ padding: '1px 4px' }}
                  title="Close Reproduced Markdown drawer"
                >
                  <X size={10} />
                </button>
              </div>
            </div>
            <div ref={inlineMdScrollRef} className="ocr-inline-md-drawer-body">
              {(() => {
                // Prefer full reproduced-markdown-block rows when active line falls inside the block window; otherwise use the frame's verbatim markdown lines
                const blockRows = inlineMdBlock?.rows || [];
                const blockHasActive =
                  activeLineNumber != null &&
                  blockRows.some((r) => r.image_gutter_line === activeLineNumber || r.part_line === activeLineNumber);
                if (blockHasActive && blockRows.length > 0) {
                  return blockRows.map((row) => {
                    const gLn = row.image_gutter_line || row.part_line;
                    const isSel = gLn === activeLineNumber;
                    const isMarker = row.kind === 'start_tag' || row.kind === 'end_tag';
                    return (
                      <div
                        key={`ocr-md-${row.bundle_line}-${row.kind}`}
                        data-ocr-inline-md-gutter={gLn}
                        className={`inline-md-row ${isSel ? 'selected' : ''} ${isMarker ? 'is-tag' : ''}`}
                        onClick={() => {
                          if (sourceLines.some((l) => l.line_number === gLn)) {
                            handleUserSelectLine(gLn);
                          }
                        }}
                      >
                        <span className="inline-md-gutter">G{gLn}</span>
                        <span className="inline-md-fileln">
                          {row.file_line !== null ? `F${row.file_line}` : isMarker ? (row.kind === 'start_tag' ? 'BEG' : 'END') : '—'}
                        </span>
                        <span className="inline-md-code">{row.raw_text || ' '}</span>
                        {row.changed && row.vfs_text !== null && (
                          <span
                            className="dag-phase-telemetry-chip emerald"
                            style={{ fontSize: '8.5px', padding: '0 4px', marginLeft: '6px', flexShrink: 0 }}
                            title={`VFS resolved text: ${row.vfs_text}`}
                          >
                            VFS: {row.vfs_text.trim().slice(0, 48)}
                          </span>
                        )}
                      </div>
                    );
                  });
                }

                // Instant fallback: show verbatim frame reproduced markdown lines with file correlation badges
                return sourceLines.map((lnItem) => {
                  const gLn = lnItem.line_number;
                  const isSel = gLn === activeLineNumber;
                  const corr = correlationByLine.get(gLn);
                  const isTag =
                    (lnItem.text || '').includes('CODESCAN_FILE_START') ||
                    (lnItem.text || '').includes('CODESCAN_FILE_END');
                  return (
                    <div
                      key={`ocr-src-md-${gLn}`}
                      data-ocr-inline-md-gutter={gLn}
                      className={`inline-md-row ${isSel ? 'selected' : ''} ${isTag ? 'is-tag' : ''}`}
                      onClick={() => handleUserSelectLine(gLn)}
                    >
                      <span className="inline-md-gutter">G{gLn}</span>
                      <span className="inline-md-fileln">
                        {corr?.file_line ? `F${corr.file_line}` : isTag ? 'TAG' : '—'}
                      </span>
                      <span className="inline-md-code">{lnItem.text || ' '}</span>
                    </div>
                  );
                });
              })()}
            </div>
          </div>
        )}
      </section>

      {/* Clean SVG Overlay Beam: Source Frame Canvas Y-Band -> Exact Gutter # Table Row */}
      {overlayBeam && overlayBeam.width > 0 && overlayBeam.height > 0 && (
        <svg
          className="ocr-overlay-beam-svg"
          data-testid="ocr-source-to-table-beam"
          width={overlayBeam.width}
          height={overlayBeam.height}
          viewBox={`0 0 ${overlayBeam.width} ${overlayBeam.height}`}
        >
          <line
            x1={overlayBeam.x1}
            y1={overlayBeam.y1}
            x2={overlayBeam.x2}
            y2={overlayBeam.y2}
            stroke="#34d399"
            strokeWidth="1.75"
            strokeOpacity="0.82"
            strokeLinecap="round"
          />
          <circle cx={overlayBeam.x1} cy={overlayBeam.y1} r="3.5" fill="#0b0e14" stroke="#34d399" strokeWidth="1.75" />
          <circle cx={overlayBeam.x2} cy={overlayBeam.y2} r="3.5" fill="#34d399" stroke="#0b0e14" strokeWidth="1.25" />
        </svg>
      )}
    </div>
  );
};

export default OcrLineInspectorWorkspace;
