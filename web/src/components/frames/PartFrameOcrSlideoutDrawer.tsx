import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  Camera,
  Check,
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
  Code2,
  Cpu,
  Edit3,
  ExternalLink,
  Eye,
  EyeOff,
  FileCode2,
  FileText,
  Keyboard,
  Lock,
  Maximize2,
  Minimize2,
  RefreshCw,
  RotateCw,
  Search,
  Sparkles,
  Trash2,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import type { CodescanIndexEntry, FrameData } from '../../types';
import type { CrossSurfaceAnalyzerTarget, HierarchicalLineRecord } from '../../types/dag';
import { formatBytesCompact } from '../../utils/formatters';
import { startDrag } from '../../utils/apiClient';
import { OcrLineInspectorWorkspace } from '../ocr/OcrLineInspectorWorkspace';

export type PartFrameDrawerViewMode = 'image_ocr' | 'full_inspector' | 'ocr_only';

export interface PartFrameDrawerOpenPayload {
  projectId?: string;
  bundleId?: string;
  partNumber: number;
  partFileName?: string;
  fileEntry?: CodescanIndexEntry | null;
  frames: FrameData[];
  frameIndex: number;
  frame: FrameData;
  initialView?: PartFrameDrawerViewMode;
}

export interface PartFrameOcrSlideoutDrawerProps {
  apiBase: string;
  projectId?: string;
  partNumber: number;
  partFileName?: string;
  fileEntry?: CodescanIndexEntry | null;
  frames: FrameData[];
  selectedFrameIndex: number;
  targetLineNumber?: number;
  navigationNonce?: number;
  viewMode: PartFrameDrawerViewMode;
  leftOffsetPx: number;
  totalProjectLines?: number;
  reprocessingFrameId?: string | null;
  deletingFrameId?: string | null;
  onChangeFrameIndex: (nextIdx: number) => void;
  onChangeViewMode: (mode: PartFrameDrawerViewMode) => void;
  onClose: () => void;
  onOpenFullOcrTab?: (frame: FrameData, lineNumber?: number) => void;
  onJumpToAnalyzer?: (target: CrossSurfaceAnalyzerTarget) => void;
  onOpenTrace?: (frameId: string, e: React.MouseEvent) => void;
  onReprocessFrame?: (frameId: string, e: React.MouseEvent) => void;
  onDeleteFrame?: (frameId: string, e: React.MouseEvent) => void;
  onDocumentUpdated?: () => void;
}

interface InspectLineItem {
  line_number: number;
  gutter_number?: number;
  text: string;
  confidence?: number;
  is_blank?: boolean;
  blank_locked?: boolean;
  is_wrapped?: boolean;
  status?: string;
  bbox?: { x: number; y: number; width: number; height: number } | number[];
  gutter_bbox?: { x: number; y: number; width: number; height: number } | number[];
}

interface FrameInspectPayload {
  image_id: string;
  project_id?: string;
  page_index?: number;
  is_cross_part?: boolean;
  pending_ocr?: boolean;
  image_name?: string;
  image_url: string;
  image_width: number;
  image_height: number;
  top_line: number;
  bottom_line: number;
  model_used: string;
  lines: InspectLineItem[];
  bounding_boxes: Record<string, any>;
}

const DRAWER_WIDTH_STORAGE_KEY = 'rehydrate_part_frame_slideout_width_v1';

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

function resolveFrameImageSrc(apiBase: string, frame: FrameData | null, inspectUrl?: string): string {
  const raw = inspectUrl || frame?.image_url || (frame?.frame_id ? `/api/frames/${encodeURIComponent(frame.frame_id)}/image` : '');
  if (!raw) return '';
  if (raw.startsWith('http://') || raw.startsWith('https://') || raw.startsWith('data:')) return raw;
  return `${apiBase}${raw.startsWith('/') ? '' : '/'}${raw}`;
}

export const PartFrameOcrSlideoutDrawer: React.FC<PartFrameOcrSlideoutDrawerProps> = ({
  apiBase,
  projectId,
  partNumber,
  partFileName,
  fileEntry,
  frames,
  selectedFrameIndex,
  targetLineNumber,
  navigationNonce,
  viewMode,
  leftOffsetPx,
  totalProjectLines = 0,
  reprocessingFrameId = null,
  deletingFrameId = null,
  onChangeFrameIndex,
  onChangeViewMode,
  onClose,
  onOpenFullOcrTab,
  onJumpToAnalyzer,
  onOpenTrace,
  onReprocessFrame,
  onDeleteFrame,
  onDocumentUpdated,
}) => {
  const [isMaximized, setIsMaximized] = useState(false);
  const [drawerWidth, setDrawerWidth] = useState<number>(() => {
    try {
      const saved = Number(localStorage.getItem(DRAWER_WIDTH_STORAGE_KEY));
      if (Number.isFinite(saved) && saved >= 520 && saved <= 1500) return saved;
    } catch {}
    return 860;
  });
  const [isResizing, setIsResizing] = useState(false);

  const [zoomed, setZoomed] = useState(false);
  const [showYBandOverlay, setShowYBandOverlay] = useState(true);
  const [showCropColumn, setShowCropColumn] = useState(false);
  const [onlyFileRangeLines, setOnlyFileRangeLines] = useState(false);
  const [ocrSearch, setOcrSearch] = useState('');
  const [rowFilter, setRowFilter] = useState<'all' | 'blank' | 'pre_fixed'>('all');

  const [inspectData, setInspectData] = useState<FrameInspectPayload | null>(null);
  const [loadingInspect, setLoadingInspect] = useState(false);
  const [rescanningFrame, setRescanningFrame] = useState(false);
  const [inspectError, setInspectError] = useState<string | null>(null);
  const [activeLineNumber, setActiveLineNumber] = useState<number | null>(null);

  const [editingLineNum, setEditingLineNum] = useState<number | null>(null);
  const [editingText, setEditingText] = useState('');
  const [rescanningLineNums, setRescanningLineNums] = useState<Set<number>>(new Set());
  const [lineSliceCache, setLineSliceCache] = useState<Record<number, string>>({});
  const [frameCorrelationMap, setFrameCorrelationMap] = useState<Record<string, HierarchicalLineRecord>>({});

  const inspectCacheRef = useRef<Map<string, FrameInspectPayload>>(new Map());
  const inspectAbortRef = useRef<AbortController | null>(null);
  const ocrScrollRef = useRef<HTMLDivElement | null>(null);
  const lastTargetNavRef = useRef<string>('');
  const emptySelectedFrameIds = useMemo(() => new Set<string>(), []);

  const clampedIdx = frames.length > 0 ? Math.max(0, Math.min(selectedFrameIndex, frames.length - 1)) : 0;
  const activeFrame: FrameData | null = frames.length > 0 ? frames[clampedIdx] : null;
  const activeFrameId = activeFrame?.frame_id || '';

  const fileStartLine = Number(fileEntry?.start_line || 0);
  const fileEndLine = Number(fileEntry?.end_line || 0);
  const hasFileRange = fileStartLine > 0 && fileEndLine >= fileStartLine;

  const displayTitle =
    fileEntry?.short_name ||
    (fileEntry?.normalized_path || fileEntry?.path || '').split('/').pop() ||
    partFileName ||
    `Part ${partNumber}`;
  const fullPathSubtitle = fileEntry?.normalized_path || fileEntry?.path || partFileName || '';

  const fetchInspect = useCallback(
    async (frameId: string, forceRescan = false) => {
      if (!frameId) {
        setInspectData(null);
        return;
      }
      const cacheKey = `${apiBase}:${frameId}`;
      if (!forceRescan) {
        const cached = inspectCacheRef.current.get(cacheKey);
        if (cached) {
          setInspectData(cached);
          setInspectError(null);
          setLoadingInspect(false);
          return;
        }
      } else {
        inspectCacheRef.current.delete(cacheKey);
      }

      inspectAbortRef.current?.abort();
      const ctrl = new AbortController();
      inspectAbortRef.current = ctrl;

      if (forceRescan) setRescanningFrame(true);
      else setLoadingInspect(true);
      setInspectError(null);

      try {
        const url = `${apiBase}/api/ocr/inspect?image_id=${encodeURIComponent(frameId)}${forceRescan ? '&rescan=true' : ''}`;
        const res = await fetch(url, { signal: ctrl.signal });
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}: Failed to load OCR inspection`);
        }
        const data = await res.json();
        if (ctrl.signal.aborted) return;
        const payload: FrameInspectPayload = {
          image_id: data.image_id || frameId,
          project_id: data.project_id || projectId,
          page_index: data.page_index ?? activeFrame?.page_index,
          is_cross_part: Boolean(data.is_cross_part),
          pending_ocr: Boolean(data.pending_ocr),
          image_name: data.image_name || activeFrame?.filename || `${frameId}.png`,
          image_url: data.image_url || `/api/frames/${encodeURIComponent(frameId)}/image`,
          image_width: Number(data.image_width || 1920),
          image_height: Number(data.image_height || 1080),
          top_line: Number(data.top_line || activeFrame?.top_line || 0),
          bottom_line: Number(data.bottom_line || activeFrame?.bottom_line || 0),
          model_used: String(data.model_used || activeFrame?.model_used || 'OCR'),
          lines: Array.isArray(data.lines) ? data.lines : [],
          bounding_boxes: data.bounding_boxes || {},
        };
        if (inspectCacheRef.current.size >= 40) {
          const oldest = inspectCacheRef.current.keys().next().value;
          if (oldest) inspectCacheRef.current.delete(oldest);
        }
        if (!payload.pending_ocr) {
          inspectCacheRef.current.set(cacheKey, payload);
        }
        setInspectData(payload);
        if (forceRescan) {
          onDocumentUpdated?.();
        }
      } catch (err: any) {
        if (ctrl.signal.aborted) return;
        setInspectError(err?.message || 'Failed to load OCR inspection');
      } finally {
        if (inspectAbortRef.current === ctrl) {
          setLoadingInspect(false);
          setRescanningFrame(false);
        }
      }
    },
    [apiBase, projectId, activeFrame?.page_index, activeFrame?.filename, activeFrame?.top_line, activeFrame?.bottom_line, activeFrame?.model_used, onDocumentUpdated]
  );

  useEffect(() => {
    setLineSliceCache({});
    setEditingLineNum(null);
    setFrameCorrelationMap({});
    if (viewMode === 'full_inspector') return;
    if (activeFrameId) {
      void fetchInspect(activeFrameId, false);
    } else {
      setInspectData(null);
    }
    return () => {
      inspectAbortRef.current?.abort();
    };
  }, [activeFrameId, viewMode, fetchInspect]);

  // Auto-select frame containing targetLineNumber when opened from a stall alert
  useEffect(() => {
    if (!targetLineNumber || targetLineNumber <= 0 || frames.length === 0) return;
    const navKey = `${projectId || partNumber}:${navigationNonce || 0}:${targetLineNumber}`;
    if (lastTargetNavRef.current === navKey) return;
    let bestIdx = frames.findIndex(
      (f) => f.top_line > 0 && f.bottom_line >= f.top_line && targetLineNumber >= f.top_line && targetLineNumber <= f.bottom_line
    );
    if (bestIdx < 0) {
      let bestDist = Number.POSITIVE_INFINITY;
      frames.forEach((f, i) => {
        const ref = f.top_line > 0 ? f.top_line : f.bottom_line;
        if (ref > 0) {
          const d = Math.abs(ref - targetLineNumber);
          if (d < bestDist) {
            bestDist = d;
            bestIdx = i;
          }
        }
      });
    }
    lastTargetNavRef.current = navKey;
    if (bestIdx >= 0 && bestIdx !== clampedIdx) {
      onChangeFrameIndex(bestIdx);
    }
    setActiveLineNumber(targetLineNumber);
  }, [projectId, partNumber, frames, targetLineNumber, navigationNonce, clampedIdx, onChangeFrameIndex]);

  // Auto-scroll highlighted target line into view once OCR lines load
  useEffect(() => {
    if (!targetLineNumber || targetLineNumber <= 0 || !ocrScrollRef.current) return;
    const raf = requestAnimationFrame(() => {
      const el = ocrScrollRef.current?.querySelector(`[data-part-ocr-line="${targetLineNumber}"]`);
      if (el && typeof (el as HTMLElement).scrollIntoView === 'function') {
        (el as HTMLElement).scrollIntoView({ block: 'center', behavior: 'auto' });
      }
    });
    return () => cancelAnimationFrame(raf);
  }, [targetLineNumber, navigationNonce, inspectData?.image_id, inspectData?.lines?.length]);

  // Lightweight optional per-frame correlation lookup (never blocks OCR inspection)
  useEffect(() => {
    if (viewMode === 'full_inspector' || !activeFrameId) return;
    const pid = inspectData?.project_id || projectId;
    if (!pid) return;
    const ctrl = new AbortController();
    const params = new URLSearchParams();
    params.set('frame_id', activeFrameId);
    params.set('part_project_id', pid);
    const topL = inspectData?.top_line || activeFrame?.top_line || 0;
    const botL = inspectData?.bottom_line || activeFrame?.bottom_line || 0;
    if (topL > 0 && botL >= topL) {
      params.set('top_line', String(topL));
      params.set('bottom_line', String(botL));
    }
    fetch(`${apiBase}/api/analyzer/workspace/${encodeURIComponent(pid)}/frame-correlations?${params.toString()}`, {
      signal: ctrl.signal,
    })
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!ctrl.signal.aborted && data?.lines_by_gutter) {
          setFrameCorrelationMap(data.lines_by_gutter);
        }
      })
      .catch(() => {});
    return () => ctrl.abort();
  }, [apiBase, projectId, activeFrameId, viewMode, inspectData?.project_id, inspectData?.top_line, inspectData?.bottom_line, activeFrame?.top_line, activeFrame?.bottom_line]);

  // Escape exits maximize first, then closes the slide-out drawer cleanly
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        if (editingLineNum !== null) {
          setEditingLineNum(null);
          return;
        }
        e.preventDefault();
        if (isMaximized) setIsMaximized(false);
        else onClose();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isMaximized, editingLineNum, onClose]);

  const handleResizeMouseDown = (e: React.MouseEvent) => {
    if (isMaximized) return;
    e.preventDefault();
    setIsResizing(true);
    const startX = e.clientX;
    const startW = drawerWidth;
    let latestW = startW;
    const maxW = Math.max(580, window.innerWidth - leftOffsetPx - 40);
    startDrag(
      (m) => {
        latestW = Math.max(520, Math.min(maxW, Math.round(startW + (m.clientX - startX))));
        setDrawerWidth(latestW);
      },
      () => {
        setIsResizing(false);
        try {
          localStorage.setItem(DRAWER_WIDTH_STORAGE_KEY, String(latestW));
        } catch {}
      }
    );
  };

  const normalizedLines = useMemo<InspectLineItem[]>(() => {
    const raw = inspectData?.lines || [];
    const gBoxes = inspectData?.bounding_boxes?.gutter_boxes || {};
    const cBoxes = inspectData?.bounding_boxes?.code_boxes || inspectData?.bounding_boxes?.line_boxes || {};
    return raw.map((l) => {
      const ln = l.line_number;
      return {
        ...l,
        gutter_bbox: l.gutter_bbox || gBoxes[ln] || gBoxes[String(ln)],
        bbox: l.bbox || cBoxes[ln] || cBoxes[String(ln)],
      };
    });
  }, [inspectData]);

  const correlationByLine = useMemo(() => {
    const map = new Map<number, HierarchicalLineRecord>();
    for (const [k, rec] of Object.entries(frameCorrelationMap)) {
      const ln = Number(k);
      if (!Number.isNaN(ln) && rec) map.set(ln, rec);
    }
    return map;
  }, [frameCorrelationMap]);

  const filteredLines = useMemo(() => {
    const q = ocrSearch.trim().toLowerCase();
    return normalizedLines.filter((item) => {
      if (onlyFileRangeLines && hasFileRange) {
        if (item.line_number < fileStartLine || item.line_number > fileEndLine) return false;
      }
      if (rowFilter === 'blank' && !item.blank_locked && !item.is_blank) return false;
      if (rowFilter === 'pre_fixed') {
        const corr = correlationByLine.get(item.line_number);
        const fCnt = corr
          ? corr.fix_count ?? (Array.isArray(corr.fixes_applied) ? corr.fixes_applied.length : Number(corr.fixes_applied || 0))
          : 0;
        if (fCnt <= 0) return false;
      }
      if (!q) return true;
      return String(item.line_number).includes(q) || (item.text || '').toLowerCase().includes(q);
    });
  }, [normalizedLines, onlyFileRangeLines, hasFileRange, fileStartLine, fileEndLine, rowFilter, correlationByLine, ocrSearch]);

  const handleSelectLine = (ln: number, scrollRowIntoView = false) => {
    setActiveLineNumber(ln);
    if (scrollRowIntoView && ocrScrollRef.current) {
      const el = ocrScrollRef.current.querySelector(`[data-part-ocr-line="${ln}"]`) as HTMLElement | null;
      el?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    }
  };

  const handleRescanRow = async (lineNumber: number, e: React.MouseEvent) => {
    e.stopPropagation();
    const pid = inspectData?.project_id || projectId || 'default';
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
        setInspectData((prev) =>
          prev
            ? {
                ...prev,
                lines: prev.lines.map((l) =>
                  l.line_number === lineNumber ? { ...l, text: newText, blank_locked: Boolean(data.blank_locked) } : l
                ),
              }
            : prev
        );
        onDocumentUpdated?.();
      }
    } catch {
      // Non-fatal
    } finally {
      setRescanningLineNums((prev) => {
        const next = new Set(prev);
        next.delete(lineNumber);
        return next;
      });
    }
  };

  const handleSaveInlineEdit = async (lineNumber: number) => {
    try {
      const res = await fetch(`${apiBase}/api/lines/${lineNumber}/edit`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: editingText, status: 'manually_edited' }),
      });
      if (res.ok) {
        setInspectData((prev) =>
          prev
            ? {
                ...prev,
                lines: prev.lines.map((l) =>
                  l.line_number === lineNumber ? { ...l, text: editingText, status: 'manually_edited' } : l
                ),
              }
            : prev
        );
        setEditingLineNum(null);
        onDocumentUpdated?.();
      }
    } catch {
      // Non-fatal
    }
  };

  const imgW = inspectData?.image_width || 1920;
  const imgH = inspectData?.image_height || 1080;
  const frameImgSrc = resolveFrameImageSrc(apiBase, activeFrame, inspectData?.image_url);
  const effectiveTopLine = activeFrame?.top_line || inspectData?.top_line || 0;
  const effectiveBotLine = activeFrame?.bottom_line || activeFrame?.safe_bottom_line || inspectData?.bottom_line || 0;

  const drawerStyle: React.CSSProperties = isMaximized
    ? { left: `${leftOffsetPx}px`, right: 0 }
    : {
        left: `${leftOffsetPx}px`,
        width: `min(${drawerWidth}px, calc(100% - ${leftOffsetPx + 12}px))`,
      };

  return (
    <section
      className={`map-ocr-slideout-drawer part-frame-slideout-drawer ${isMaximized ? 'is-maximized' : ''} ${
        isResizing ? 'is-resizing' : ''
      }`}
      data-testid="part-frame-ocr-slideout-drawer"
      data-project-id={projectId || ''}
      data-part-number={partNumber}
      data-frame-id={activeFrameId}
      data-maximized={isMaximized ? 'true' : 'false'}
      style={drawerStyle}
      aria-label={`Part File Image & OCR Inspector Drawer for ${displayTitle}`}
    >
      {/* Top Drawer Bar matching MapOcrSlideoutDrawer */}
      <header className="map-drawer-header part-frame-drawer-header">
        <div className="map-drawer-title-group">
          <FileCode2 size={14} color="#38bdf8" style={{ flexShrink: 0 }} />
          <span className="part-frame-drawer-badge">PT {partNumber}</span>
          <span
            className="map-drawer-filename"
            data-testid="part-frame-drawer-title"
            title={fullPathSubtitle || displayTitle}
          >
            {displayTitle}
          </span>
          {activeFrame && (
            <span className="map-drawer-page-pill" data-testid="part-frame-drawer-page-pill">
              Pg {activeFrame.page_index || clampedIdx + 1}/{frames.length}
              {effectiveTopLine > 0 ? ` · L${effectiveTopLine}–${effectiveBotLine}` : ''}
            </span>
          )}
        </div>

        <div className="map-drawer-controls">
          <div className="map-drawer-mode-toggle part-frame-mode-toggle" role="group" aria-label="Part frame drawer view">
            <button
              type="button"
              className={viewMode === 'image_ocr' ? 'active' : ''}
              data-testid="part-frame-drawer-mode-image-ocr"
              onClick={() => onChangeViewMode('image_ocr')}
              title="Show Selected Capture Image alongside OCR Inspector"
            >
              <Camera size={11} />
              <span>Image + OCR</span>
            </button>
            <button
              type="button"
              className={viewMode === 'full_inspector' ? 'active' : ''}
              data-testid="part-frame-drawer-mode-full-inspector"
              onClick={() => onChangeViewMode('full_inspector')}
              title="Open full interactive OCR Line Inspector workspace inside drawer"
            >
              <Sparkles size={11} />
              <span>OCR Inspector</span>
            </button>
            <button
              type="button"
              className={viewMode === 'ocr_only' ? 'active' : ''}
              data-testid="part-frame-drawer-mode-ocr-only"
              onClick={() => onChangeViewMode('ocr_only')}
              title="Focus on OCR lines table only"
            >
              <Code2 size={11} />
              <span>OCR Only</span>
            </button>
          </div>

          <button
            type="button"
            className={`sw-tile-btn ${isMaximized ? 'active' : ''}`}
            data-testid="part-frame-drawer-maximize-btn"
            onClick={() => setIsMaximized((v) => !v)}
            title={isMaximized ? 'Restore slide-out width (Esc)' : 'Maximize drawer across workspace'}
          >
            {isMaximized ? <Minimize2 size={12} /> : <Maximize2 size={12} />}
          </button>

          <button
            type="button"
            className="sw-tile-btn close"
            data-testid="part-frame-drawer-close-btn"
            onClick={onClose}
            title="Close Part Frame OCR Drawer (Esc)"
          >
            <X size={12} />
          </button>
        </div>
      </header>

      {/* Main Drawer Body */}
      {viewMode === 'full_inspector' ? (
        <div className="part-frame-full-inspector-wrap" data-testid="part-frame-drawer-full-inspector">
          <OcrLineInspectorWorkspace
            apiBase={apiBase}
            projectId={inspectData?.project_id || projectId}
            isActive={true}
            compactMode={true}
            frames={frames}
            totalLines={totalProjectLines || effectiveBotLine || 0}
            selectedFrameId={activeFrameId || null}
            selectedFrameIds={emptySelectedFrameIds}
            reprocessingFrameId={reprocessingFrameId}
            deletingFrameId={deletingFrameId}
            onSelectFrame={(fid) => {
              const idx = frames.findIndex((f) => f.frame_id === fid);
              if (idx >= 0) onChangeFrameIndex(idx);
            }}
            onToggleSelectFrame={() => {}}
            onReprocessFrame={(fid, e) => {
              if (onReprocessFrame) onReprocessFrame(fid, e);
              else void fetchInspect(fid, true);
            }}
            onUpdateFramePosition={() => {}}
            onOpenTrace={(fid, e) => onOpenTrace?.(fid, e)}
            onDeleteFrame={(fid, e) => onDeleteFrame?.(fid, e)}
            onDocumentUpdated={onDocumentUpdated}
            onJumpToAnalyzer={onJumpToAnalyzer}
          />
        </div>
      ) : (
        <div className={`map-drawer-body mode-${viewMode}`} data-testid="part-frame-drawer-body">
          {/* LEFT PANE: Selected Capture Image + Interactive Y-Band Overlay */}
          {viewMode === 'image_ocr' && (
            <section className="map-drawer-pane pane-image" data-testid="part-frame-drawer-image-pane">
              <div className="bundle-map-pane-header">
                <div className="bundle-map-pane-title">
                  <Camera size={13} color="#38bdf8" />
                  <span>Selected Capture ({frames.length})</span>
                </div>
                {frames.length > 0 && (
                  <div className="bundle-map-frame-nav">
                    <button
                      type="button"
                      disabled={clampedIdx <= 0}
                      onClick={() => onChangeFrameIndex(0)}
                      title="First image"
                    >
                      <ChevronsLeft size={12} />
                    </button>
                    <button
                      type="button"
                      data-testid="part-frame-drawer-prev-btn"
                      disabled={clampedIdx <= 0}
                      onClick={() => onChangeFrameIndex(Math.max(0, clampedIdx - 1))}
                      title="Previous image"
                    >
                      <ChevronLeft size={12} />
                    </button>
                    <span>
                      Pg {activeFrame?.page_index || clampedIdx + 1} / {frames.length}
                    </span>
                    <button
                      type="button"
                      data-testid="part-frame-drawer-next-btn"
                      disabled={clampedIdx >= frames.length - 1}
                      onClick={() => onChangeFrameIndex(Math.min(frames.length - 1, clampedIdx + 1))}
                      title="Next image"
                    >
                      <ChevronRight size={12} />
                    </button>
                    <button
                      type="button"
                      disabled={clampedIdx >= frames.length - 1}
                      onClick={() => onChangeFrameIndex(frames.length - 1)}
                      title="Last image"
                    >
                      <ChevronsRight size={12} />
                    </button>
                    <button
                      type="button"
                      className={showYBandOverlay ? 'active' : ''}
                      data-testid="part-frame-drawer-boxes-toggle"
                      onClick={() => setShowYBandOverlay((v) => !v)}
                      title={showYBandOverlay ? 'Hide OCR Y-band bounding boxes' : 'Show OCR Y-band bounding boxes'}
                    >
                      {showYBandOverlay ? <Eye size={12} /> : <EyeOff size={12} />}
                    </button>
                    <button
                      type="button"
                      onClick={() => setZoomed((z) => !z)}
                      title={zoomed ? 'Fit image to pane' : 'Zoom image'}
                    >
                      {zoomed ? <ZoomOut size={12} /> : <ZoomIn size={12} />}
                    </button>
                    <button
                      type="button"
                      data-testid="part-frame-drawer-rescan-btn"
                      disabled={rescanningFrame || !activeFrameId}
                      onClick={() => void fetchInspect(activeFrameId, true)}
                      title="Re-run OCR on this captured image"
                    >
                      <RotateCw size={12} className={rescanningFrame ? 'spin' : ''} />
                    </button>
                    {onOpenTrace && activeFrameId && (
                      <button
                        type="button"
                        data-testid="part-frame-drawer-trace-btn"
                        onClick={(e) => onOpenTrace(activeFrameId, e)}
                        title="Open Frame Capture Trace"
                      >
                        <Keyboard size={12} />
                      </button>
                    )}
                    {onDeleteFrame && activeFrameId && (
                      <button
                        type="button"
                        data-testid="part-frame-drawer-delete-btn"
                        disabled={deletingFrameId === activeFrameId}
                        onClick={(e) => onDeleteFrame(activeFrameId, e)}
                        title="Delete captured frame"
                      >
                        <Trash2 size={12} />
                      </button>
                    )}
                  </div>
                )}
              </div>

              {!activeFrame ? (
                <div className="bundle-map-pane-empty">
                  <Camera size={22} color="#64748b" />
                  <p>No captured screenshot selected.</p>
                </div>
              ) : (
                <div className="map-drawer-active-stage">
                  <div className="bundle-map-stage-meta">
                    <span className="stage-fid" title={activeFrame.filename || activeFrame.frame_id}>
                      {activeFrame.filename || `${activeFrame.frame_id}.png`}
                    </span>
                    <div className="stage-badges">
                      {effectiveTopLine > 0 && (
                        <span className="stage-badge badge-lines">
                          L{effectiveTopLine}–L{effectiveBotLine}
                        </span>
                      )}
                      {activeFrame.file_size > 0 && (
                        <span className="stage-badge">{formatBytesCompact(activeFrame.file_size)}</span>
                      )}
                      {activeFrame.status && (
                        <span className={`stage-badge ${activeFrame.status.startsWith('error') ? 'badge-end' : 'badge-start'}`}>
                          {activeFrame.status}
                        </span>
                      )}
                    </div>
                  </div>
                  <div className={`bundle-map-stage-img-wrap map-drawer-img-wrap ${zoomed ? 'zoomed' : ''}`}>
                    <div className="part-frame-canvas-box">
                      <img
                        key={activeFrame.frame_id}
                        src={frameImgSrc}
                        alt={`Captured page ${activeFrame.page_index || clampedIdx + 1}`}
                        data-testid="part-frame-drawer-active-image"
                        className="bundle-map-stage-img"
                      />
                      {showYBandOverlay && normalizedLines.length > 0 && (
                        <svg
                          className="part-frame-yband-svg"
                          viewBox={`0 0 ${imgW} ${imgH}`}
                          preserveAspectRatio="none"
                          aria-label="OCR line bounding boxes"
                        >
                          {normalizedLines.map((ln, idx) => {
                            const box = normalizeBox(ln.bbox, idx, imgW, imgH);
                            const isSel = activeLineNumber === ln.line_number;
                            const inFile =
                              !hasFileRange || (ln.line_number >= fileStartLine && ln.line_number <= fileEndLine);
                            return (
                              <rect
                                key={`yband_${ln.line_number}`}
                                x={box.x}
                                y={box.y}
                                width={box.width}
                                height={box.height}
                                className={`part-frame-yband-rect ${isSel ? 'selected' : ''} ${inFile ? 'in-file' : 'outside-file'}`}
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleSelectLine(ln.line_number, true);
                                }}
                              >
                                <title>{`L${ln.line_number}: ${(ln.text || '(blank)').slice(0, 80)}`}</title>
                              </rect>
                            );
                          })}
                        </svg>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </section>
          )}

          {/* RIGHT PANE: OCR Inspector */}
          <section className="map-drawer-pane pane-ocr" data-testid="part-frame-drawer-ocr-pane">
            <div className="bundle-map-pane-header">
              <div className="bundle-map-pane-title">
                <Code2 size={13} color="#38bdf8" />
                <span>OCR Inspector ({filteredLines.length.toLocaleString()} ln)</span>
              </div>
              <div className="bundle-map-ocr-tools">
                {hasFileRange && (
                  <label
                    className="bundle-map-checkbox-pill"
                    title={`Filter OCR lines to ${displayTitle} (L${fileStartLine}–L${fileEndLine})`}
                  >
                    <input
                      type="checkbox"
                      data-testid="part-frame-drawer-file-only"
                      checked={onlyFileRangeLines}
                      onChange={(e) => setOnlyFileRangeLines(e.target.checked)}
                    />
                    <span>File L{fileStartLine}–{fileEndLine}</span>
                  </label>
                )}
                <button
                  type="button"
                  className={`smap-action-btn ${showCropColumn ? 'highlight' : ''}`}
                  data-testid="part-frame-drawer-crops-toggle"
                  onClick={() => setShowCropColumn((v) => !v)}
                  title="Toggle inline per-line image crop preview"
                >
                  <span>Crops</span>
                </button>
                {onOpenFullOcrTab && activeFrame && (
                  <button
                    type="button"
                    className="smap-action-btn"
                    data-testid="part-frame-drawer-open-ocr-tab"
                    onClick={() => onOpenFullOcrTab(activeFrame, activeLineNumber || effectiveTopLine || 1)}
                    title="Open this frame in the main OCR Inspector pane"
                  >
                    <ExternalLink size={10} />
                    <span>Full Tab</span>
                  </button>
                )}
              </div>
            </div>

            <div className="bundle-map-pane-search">
              <Search size={12} color="#64748b" />
              <input
                type="text"
                value={ocrSearch}
                onChange={(e) => setOcrSearch(e.target.value)}
                placeholder="Search OCR lines by # or text..."
                data-testid="part-frame-drawer-ocr-search"
              />
              <div className="part-frame-filter-pills">
                <button
                  type="button"
                  className={rowFilter === 'all' ? 'active' : ''}
                  onClick={() => setRowFilter('all')}
                >
                  All
                </button>
                <button
                  type="button"
                  className={rowFilter === 'blank' ? 'active' : ''}
                  onClick={() => setRowFilter('blank')}
                >
                  Blank
                </button>
                <button
                  type="button"
                  className={rowFilter === 'pre_fixed' ? 'active' : ''}
                  onClick={() => setRowFilter('pre_fixed')}
                >
                  Fixed
                </button>
              </div>
              <span className="ocr-source-pill" data-testid="part-frame-drawer-ocr-status">
                {rescanningFrame
                  ? 'RESCANNING'
                  : loadingInspect
                  ? 'LOADING'
                  : inspectData?.pending_ocr
                  ? 'OCR PENDING'
                  : normalizedLines.length > 0
                  ? 'LIVE OCR'
                  : 'READY'}
              </span>
            </div>

            <div className="bundle-map-ocr-lines part-frame-ocr-lines" ref={ocrScrollRef} data-testid="part-frame-drawer-ocr-lines">
              {loadingInspect && normalizedLines.length === 0 ? (
                <div className="bundle-map-reocr-banner">
                  <RefreshCw size={20} color="#38bdf8" className="spin" />
                  <strong>Loading OCR Inspector for Pg {activeFrame?.page_index || clampedIdx + 1}…</strong>
                  <p>Reading extracted lines and bounding boxes for {displayTitle}.</p>
                </div>
              ) : inspectError ? (
                <div className="bundle-map-reocr-banner">
                  <AlertTriangle size={20} color="#f87171" />
                  <strong>OCR Inspection Unavailable</strong>
                  <p>{inspectError}</p>
                  {activeFrameId && (
                    <button
                      type="button"
                      className="bundle-map-action-btn reocr-highlight"
                      onClick={() => void fetchInspect(activeFrameId, false)}
                    >
                      <RefreshCw size={12} />
                      <span>Retry</span>
                    </button>
                  )}
                </div>
              ) : inspectData?.pending_ocr || (normalizedLines.length === 0 && activeFrameId) ? (
                <div className="bundle-map-reocr-banner" data-testid="part-frame-drawer-ocr-pending">
                  {inspectData?.pending_ocr ? (
                    <RefreshCw size={20} color="#38bdf8" className="spin" />
                  ) : (
                    <FileText size={20} color="#64748b" />
                  )}
                  <strong>
                    {inspectData?.pending_ocr
                      ? `Captured Screenshot Waiting for G4 OCR (Pg ${activeFrame?.page_index || clampedIdx + 1})…`
                      : `No OCR Lines Stored for Pg ${activeFrame?.page_index || clampedIdx + 1} Yet`}
                  </strong>
                  <p>
                    {inspectData?.pending_ocr
                      ? `Extracted verbatim lines for ${displayTitle} will appear here as soon as OCR completes, or run OCR immediately below.`
                      : `Run on-demand OCR to extract verbatim lines and Y-band bounding boxes for ${displayTitle}.`}
                  </p>
                  <button
                    type="button"
                    className="bundle-map-action-btn reocr-highlight"
                    data-testid="part-frame-drawer-run-ocr-btn"
                    disabled={rescanningFrame}
                    onClick={() => void fetchInspect(activeFrameId, true)}
                  >
                    {rescanningFrame ? <RefreshCw size={12} className="spin" /> : <Cpu size={12} />}
                    <span>{rescanningFrame ? 'Running OCR…' : 'Run OCR Now'}</span>
                  </button>
                </div>
              ) : filteredLines.length === 0 ? (
                <div className="bundle-map-pane-empty">
                  <FileText size={20} color="#64748b" />
                  <p>No OCR lines match the current filter.</p>
                </div>
              ) : (
                filteredLines.map((line, idx) => {
                  const ln = line.line_number;
                  const isSel = activeLineNumber === ln;
                  const isEditing = editingLineNum === ln;
                  const isRowRescanning = rescanningLineNums.has(ln);
                  const corr = correlationByLine.get(ln);
                  const inFile = !hasFileRange || (ln >= fileStartLine && ln <= fileEndLine);
                  const isTag =
                    (line.text || '').includes('CODESCAN_FILE_START') ||
                    (line.text || '').includes('CODESCAN_FILE_END');
                  const cbox = normalizeBox(line.bbox, idx, imgW, imgH);
                  const bgPosYPercent = Math.max(0, Math.min(100, (cbox.y / Math.max(1, imgH - cbox.height)) * 100));
                  const cachedSliceUrl = lineSliceCache[ln];

                  return (
                    <div
                      key={`pf_ocr_ln_${ln}`}
                      data-testid="part-frame-drawer-ocr-row"
                      data-part-ocr-line={ln}
                      data-in-file-range={inFile ? 'true' : 'false'}
                      className={`bundle-map-ocr-row part-frame-ocr-row ${isSel ? 'in-active-frame is-selected-line' : ''} ${
                        isTag ? 'kind-marker' : ''
                      } ${!inFile ? 'is-outside-file' : ''}`}
                      onClick={() => handleSelectLine(ln, false)}
                      onDoubleClick={() => {
                        setEditingLineNum(ln);
                        setEditingText(line.text || '');
                      }}
                      title={`Line ${ln}${corr?.file_path ? ` · ${corr.file_path}:${corr.file_line}` : ''} — Click to highlight on image • Double-click to edit`}
                    >
                      <span className="ocr-ln-gutter">
                        {line.gutter_number || ln}
                        {line.blank_locked && <Lock size={9} style={{ marginLeft: 2, color: '#58a6ff' }} />}
                      </span>

                      {showCropColumn && (
                        <span className="part-frame-inline-crop">
                          {cachedSliceUrl ? (
                            <img src={cachedSliceUrl} alt={`L${ln}`} />
                          ) : frameImgSrc ? (
                            <span
                              className="part-frame-inline-crop-sprite"
                              style={{
                                backgroundImage: `url("${frameImgSrc}")`,
                                backgroundPosition: `2% ${bgPosYPercent.toFixed(2)}%`,
                              }}
                            />
                          ) : null}
                        </span>
                      )}

                      {isEditing ? (
                        <div className="part-frame-inline-edit" onClick={(e) => e.stopPropagation()}>
                          <input
                            type="text"
                            value={editingText}
                            autoFocus
                            onChange={(e) => setEditingText(e.target.value)}
                            onKeyDown={(e) => {
                              if (e.key === 'Enter') void handleSaveInlineEdit(ln);
                              if (e.key === 'Escape') setEditingLineNum(null);
                            }}
                          />
                          <button
                            type="button"
                            onClick={() => void handleSaveInlineEdit(ln)}
                            title="Save edited line"
                          >
                            <Check size={11} />
                          </button>
                        </div>
                      ) : (
                        <span className="ocr-ln-text">
                          {line.text || (
                            <span className="blank-line-tag">
                              {line.blank_locked ? '(blank-locked)' : '(blank)'}
                            </span>
                          )}
                        </span>
                      )}

                      <span className="part-frame-row-actions" onClick={(e) => e.stopPropagation()}>
                        {corr && onJumpToAnalyzer && (
                          <button
                            type="button"
                            className="part-frame-corr-pill"
                            onClick={() =>
                              onJumpToAnalyzer({
                                filePath: corr.file_path,
                                fileLine: corr.file_line,
                                bundleLine: corr.bundle_line,
                                viewMode: 'editor',
                              })
                            }
                            title={`Jump to ${corr.file_path}:${corr.file_line} in Analyzer & Sandbox IDE`}
                          >
                            F{corr.file_line}
                          </button>
                        )}
                        <button
                          type="button"
                          className="sidebar-nested-frame-btn"
                          onClick={() => {
                            setEditingLineNum(ln);
                            setEditingText(line.text || '');
                          }}
                          title="Inline edit line text"
                        >
                          <Edit3 size={10} />
                        </button>
                        <button
                          type="button"
                          className="sidebar-nested-frame-btn"
                          disabled={isRowRescanning}
                          onClick={(e) => void handleRescanRow(ln, e)}
                          title="1-Click re-crop & rescan this line from frame"
                        >
                          <RotateCw size={10} className={isRowRescanning ? 'spin' : ''} />
                        </button>
                      </span>
                    </div>
                  );
                })
              )}
            </div>
          </section>
        </div>
      )}

      {/* Draggable Right Edge Width Resizer */}
      {!isMaximized && (
        <div
          className={`map-drawer-resizer ${isResizing ? 'dragging' : ''}`}
          data-testid="part-frame-drawer-resizer"
          onMouseDown={handleResizeMouseDown}
          onDoubleClick={() => setDrawerWidth(860)}
          role="separator"
          aria-orientation="vertical"
          title="Drag to resize Part File OCR Slide-Out Drawer · Double-click to reset"
        />
      )}
    </section>
  );
};
