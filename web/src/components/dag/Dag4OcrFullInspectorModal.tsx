import React, { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import {
  FileText, Check, Copy, RotateCw, Eye, EyeOff, ZoomIn, ZoomOut,
  Maximize2, Minimize2, Search, Link2, AlertCircle, Image as ImageIcon,
  X, CheckSquare, Square, Zap, Layers
} from 'lucide-react';
import { copyToClipboard } from '../../utils/dagDiagnostics';
import { buildFrameThumbnailUrl } from '../frames/LazyFrameCard';

export interface BoundingBox {
  x: number;
  y: number;
  width: number;
  height: number;
  line_number?: number;
  interpolated?: boolean;
  confidence?: number;
}

export interface OcrLineItem {
  line_number: number;
  gutter_number?: number;
  text: string;
  row_slice_text?: string;
  bbox?: BoundingBox;
  gutter_bbox?: BoundingBox;
  is_blank?: boolean;
  blank_locked?: boolean;
  is_wrapped?: boolean;
  wrapped_line_count?: number;
  confidence?: number;
  status?: string;
  overwritten?: boolean;
  rescanned_at?: string;
  position_verified?: boolean;
  shift_detected?: boolean;
  shift_repaired?: boolean;
  shifted_from_line?: number | null;
  row_alignment_score?: number;
}

export interface LinePositionVerificationReport {
  position_verified?: boolean;
  total_lines?: number;
  verified_lines_count?: number;
  shifted_lines_detected?: number;
  repaired_lines_count?: number;
  shifted_lines?: number[];
  repaired_lines?: number[];
  summary?: string;
}

export interface AvailableOcrImage {
  id: string;
  name: string;
  label: string;
  category?: string;
  size?: number;
  created_at?: string;
  url: string;
  top_line?: number;
  bottom_line?: number;
  lines_count?: number;
  model_used?: string;
  is_latest?: boolean;
}

export interface OcrInspectionData {
  status: string;
  image_id: string;
  image_name: string;
  image_url: string;
  image_width: number;
  image_height: number;
  top_line: number;
  bottom_line: number;
  lines_count: number;
  model_used: string;
  extracted_text: string;
  lines: OcrLineItem[];
  bounding_boxes: {
    first_line?: BoundingBox;
    last_line?: BoundingBox;
    wrapped_lines?: BoundingBox[];
    line_boxes?: Record<number | string, BoundingBox>;
    gutter_boxes?: Record<number | string, BoundingBox>;
  };
  line_position_verification?: LinePositionVerificationReport;
  available_images?: AvailableOcrImage[];
}

export interface Dag4OcrFullInspectorModalProps {
  isOpen: boolean;
  onClose: () => void;
  apiBase?: string;
  initialImageId?: string;
  nodeExtractedText?: string;
  nodeModelUsed?: string;
  nodeLinesCount?: number;
  onRefresh?: () => void;
  inline?: boolean;
  hasFramesPanel?: boolean;
  isFramesMinimized?: boolean;
  onToggleFramesPanel?: () => void;
  hasLinesPanel?: boolean;
  isLinesPanelMinimized?: boolean;
  onToggleLinesPanel?: () => void;
  hasStudioPanel?: boolean;
  isStudioPanelOpen?: boolean;
  onToggleStudioPanel?: () => void;
  onFocusInspector?: () => void;
  selectedPageNum?: number;
  totalPagesCount?: number;
}

export type OcrModalMode = 'inline' | 'fullscreen' | 'standard' | 'reduced';

interface ConnectorPath {
  lineNumber: number;
  d: string;
  ribbonD?: string;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  gutterBox: { left: number; top: number; right: number; bottom: number; width: number; height: number };
  rowBox: { left: number; top: number; right: number; bottom: number; width: number; height: number };
  isHovered: boolean;
  isSelected: boolean;
  isFlagged: boolean;
}

const SPLIT_PRESETS = [
  { pct: 50, label: '50/50', title: '50% Image / 50% Text split' },
  { pct: 65, label: 'Img 65%', title: 'Image Focus: 65% Image / 35% Text' },
  { pct: 35, label: 'Txt 65%', title: 'Text Focus: 35% Image / 65% Text' },
] as const;

const FIT_MODES = [
  { mode: 'contain' as const, label: 'Fit Page', title: 'Fit entire image in view (no scrolling)' },
  { mode: 'width' as const, label: 'Fit Width', title: 'Fit width of pane (readable code, scroll vertically)' },
];

const clampCoord = (val: number, min: number, max: number): number => Math.max(min, Math.min(max, val));

const getGutterRect = (
  line: OcrLineItem,
  gutterBoxes?: Record<number | string, BoundingBox>
): { x: number; y: number; width: number; height: number; interpolated?: boolean } | null => {
  const gBox = line.gutter_bbox || gutterBoxes?.[line.line_number];
  if (!gBox) return null;
  return {
    x: gBox.x,
    y: gBox.y,
    width: Math.max(gBox.width, 74),
    height: Math.max(gBox.height, 22),
    interpolated: gBox.interpolated,
  };
};

const getLinePalette = (isFlagged: boolean, isSelected: boolean, isHovered: boolean) => {
  const active = isHovered || isSelected;
  return {
    stateClass: isFlagged ? 'flagged' : (isSelected ? 'selected' : (isHovered ? 'hovered' : '')),
    gutterStroke: isFlagged ? '#ffa657' : (isSelected ? '#00ff9d' : (isHovered ? '#38bdf8' : 'rgba(56, 189, 248, 0.45)')),
    gutterFill: isFlagged ? 'rgba(255, 166, 87, 0.24)' : (isSelected ? 'rgba(0, 255, 157, 0.22)' : (isHovered ? 'rgba(56, 189, 248, 0.16)' : 'rgba(13, 17, 23, 0.45)')),
    contentStroke: isFlagged ? 'rgba(255, 166, 87, 0.85)' : (isSelected ? '#00ff9d' : (isHovered ? '#38bdf8' : 'rgba(56, 189, 248, 0.6)')),
    contentFill: isFlagged ? 'rgba(255, 166, 87, 0.14)' : (isSelected ? 'rgba(0, 255, 157, 0.22)' : (isHovered ? 'rgba(56, 189, 248, 0.15)' : 'rgba(56, 189, 248, 0.05)')),
    connStroke: isFlagged ? '#ffa657' : (isSelected ? '#00ff9d' : (isHovered ? '#38bdf8' : 'rgba(56, 189, 248, 0.22)')),
    connRibbonFill: isFlagged ? 'rgba(255, 166, 87, 0.12)' : (isSelected ? 'rgba(0, 255, 157, 0.14)' : 'rgba(56, 189, 248, 0.14)'),
    connBoxFill: isFlagged ? 'rgba(255, 166, 87, 0.12)' : (isSelected ? 'rgba(0, 255, 157, 0.12)' : 'rgba(56, 189, 248, 0.1)'),
    dotColor: isFlagged ? '#ffa657' : (isSelected ? '#00ff9d' : (isHovered ? '#38bdf8' : 'rgba(56, 189, 248, 0.4)')),
    numColor: isFlagged ? '#ffa657' : (isSelected ? '#00ff9d' : (isHovered ? '#38bdf8' : '#58a6ff')),
    glowFilter: isFlagged ? 'url(#neonGlowAmber)' : (active ? 'url(#neonGlowCyan)' : undefined),
    connFilter: isFlagged ? 'url(#connectorGlowAmber)' : (active ? 'url(#connectorGlowCyan)' : undefined),
  };
};

const buildConnectorPath = (
  lineNumber: number,
  anchorEl: HTMLDivElement,
  rowEl: HTMLDivElement,
  containerRect: DOMRect,
  vpRect: DOMRect | undefined,
  tpRect: DOMRect | undefined,
  flags: { isHovered: boolean; isSelected: boolean; isFlagged: boolean }
): ConnectorPath | null => {
  const { isHovered, isSelected, isFlagged } = flags;
  const isActive = isHovered || isSelected || isFlagged;
  const aRect = anchorEl.getBoundingClientRect();
  const rRect = rowEl.getBoundingClientRect();

  if (!isActive) {
    const anchorVisible = !vpRect || (aRect.bottom >= vpRect.top && aRect.top <= vpRect.bottom);
    const rowVisible = !tpRect || (rRect.bottom >= tpRect.top && rRect.top <= tpRect.bottom);
    if (!anchorVisible || !rowVisible) return null;
  }

  const gutterBox = {
    left: aRect.left - containerRect.left,
    top: aRect.top - containerRect.top,
    right: aRect.right - containerRect.left,
    bottom: aRect.bottom - containerRect.top,
    width: aRect.width,
    height: aRect.height,
  };
  const rowBox = {
    left: rRect.left - containerRect.left,
    top: rRect.top - containerRect.top,
    right: rRect.right - containerRect.left,
    bottom: rRect.bottom - containerRect.top,
    width: rRect.width,
    height: rRect.height,
  };

  let x1 = gutterBox.right;
  let y1 = gutterBox.top + gutterBox.height / 2;
  const x2 = rowBox.left;
  let y2 = rowBox.top + rowBox.height / 2;

  if (vpRect && isActive) {
    y1 = clampCoord(y1, vpRect.top - containerRect.top + 8, vpRect.bottom - containerRect.top - 8);
  }
  if (tpRect && isActive) {
    y2 = clampCoord(y2, tpRect.top - containerRect.top + 8, tpRect.bottom - containerRect.top - 8);
  }
  if (vpRect) {
    x1 = Math.min(x1, vpRect.right - containerRect.left);
  }
  if (!Number.isFinite(x1) || !Number.isFinite(y1) || !Number.isFinite(x2) || !Number.isFinite(y2)) {
    return null;
  }
  if (x1 >= x2) x1 = x2 - 15;

  const dx = Math.max(25, (x2 - x1) * 0.45);
  const d = `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`;

  let ribbonD: string | undefined;
  if (isActive) {
    const topY1 = Math.max(gutterBox.top, (vpRect?.top ?? containerRect.top) - containerRect.top);
    const botY1 = Math.min(gutterBox.bottom, (vpRect?.bottom ?? containerRect.bottom) - containerRect.top);
    const topY2 = Math.max(rowBox.top, (tpRect?.top ?? containerRect.top) - containerRect.top);
    const botY2 = Math.min(rowBox.bottom, (tpRect?.bottom ?? containerRect.bottom) - containerRect.top);
    ribbonD = `M ${x1} ${topY1} C ${x1 + dx} ${topY1}, ${x2 - dx} ${topY2}, ${x2} ${topY2} L ${x2} ${botY2} C ${x2 - dx} ${botY2}, ${x1 + dx} ${botY1}, ${x1} ${botY1} Z`;
  }

  return { lineNumber, d, ribbonD, x1, y1, x2, y2, gutterBox, rowBox, isHovered, isSelected, isFlagged };
};

export const Dag4OcrFullInspectorModal: React.FC<Dag4OcrFullInspectorModalProps> = ({
  isOpen, onClose, apiBase = '', initialImageId = 'dag_node3_capture_temp',
  nodeExtractedText = '', nodeModelUsed = 'MiniCPM-V (Ollama)', nodeLinesCount = 0,
  onRefresh, inline = false,
  hasFramesPanel, isFramesMinimized, onToggleFramesPanel,
  hasLinesPanel, isLinesPanelMinimized, onToggleLinesPanel,
  hasStudioPanel, isStudioPanelOpen, onToggleStudioPanel,
  onFocusInspector, selectedPageNum, totalPagesCount,
}) => {
  const [modalMode, setModalMode] = useState<OcrModalMode>(inline ? 'inline' : 'fullscreen');
  useEffect(() => { if (inline) setModalMode('inline'); }, [inline]);

  const [selectedImageId, setSelectedImageId] = useState<string>(initialImageId || '');
  const [inspectData, setInspectData] = useState<OcrInspectionData | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [isRescanningAll, setIsRescanningAll] = useState<boolean>(false);
  const [isRescanningSelected, setIsRescanningSelected] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [rescanSuccessMessage, setRescanSuccessMessage] = useState<string | null>(null);

  const onRefreshRef = useRef(onRefresh);
  useEffect(() => { onRefreshRef.current = onRefresh; }, [onRefresh]);
  const fetchingIdRef = useRef<string | null>(null);

  const [hoveredLineNumber, setHoveredLineNumber] = useState<number | null>(null);
  const [selectedLineNumber, setSelectedLineNumber] = useState<number | null>(null);
  const [selectedLinesToOverwrite, setSelectedLinesToOverwrite] = useState<Set<number>>(new Set());
  const [isRescanningSequential, setIsRescanningSequential] = useState<boolean>(false);
  const [sequentialProgress, setSequentialProgress] = useState<{
    current_index?: number;
    total_frames?: number;
    current_top_line?: number;
    current_bottom_line?: number;
    total_verified_lines?: number;
    status_message?: string;
  } | null>(null);

  const [showContentBoxes, setShowContentBoxes] = useState<boolean>(true);
  const [showGutterBoxes, setShowGutterBoxes] = useState<boolean>(true);
  const [showAllConnectors, setShowAllConnectors] = useState<boolean>(false);
  const [showGutterBadges, setShowGutterBadges] = useState<boolean>(true);
  const [searchFilter, setSearchFilter] = useState<string>('');
  const [copiedAll, setCopiedAll] = useState<boolean>(false);
  const [copiedLine, setCopiedLine] = useState<number | null>(null);

  const [zoom, setZoom] = useState<number>(1.0);
  const [pan, setPan] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [isPanning, setIsPanning] = useState<boolean>(false);
  const [panStart, setPanStart] = useState<{ x: number; y: number }>({ x: 0, y: 0 });

  const modalBodyRef = useRef<HTMLDivElement>(null);
  const imageViewportRef = useRef<HTMLDivElement>(null);
  const imageElementRef = useRef<HTMLImageElement>(null);
  const textPanelRef = useRef<HTMLDivElement>(null);
  const lineRowRefs = useRef<Map<number, HTMLDivElement>>(new Map());
  const boxAnchorRefs = useRef<Map<number, HTMLDivElement>>(new Map());

  const [viewportSize, setViewportSize] = useState<{ width: number; height: number }>({ width: 0, height: 0 });
  const [fitMode, setFitMode] = useState<'contain' | 'width'>('contain');

  const imgNaturalWidth = inspectData?.image_width || 1920;
  const imgNaturalHeight = inspectData?.image_height || 1080;

  const fitScale = useMemo(() => {
    if (!viewportSize.width || !viewportSize.height || !imgNaturalWidth || !imgNaturalHeight) return 1.0;
    const scaleW = Math.max(100, viewportSize.width - 24) / imgNaturalWidth;
    const scaleH = Math.max(100, viewportSize.height - 24) / imgNaturalHeight;
    return fitMode === 'width' ? scaleW : Math.min(scaleW, scaleH);
  }, [viewportSize, imgNaturalWidth, imgNaturalHeight, fitMode]);

  const effectiveScale = fitScale * zoom;

  const [splitPercent, setSplitPercent] = useState<number>(() => {
    try { return Number(localStorage.getItem('mc_ocr_split_percent')) || 52; } catch { return 52; }
  });
  const [isDraggingSplitter, setIsDraggingSplitter] = useState<boolean>(false);
  const [connectorPaths, setConnectorPaths] = useState<ConnectorPath[]>([]);

  const applySplitPercent = (pct: number) => {
    setSplitPercent(pct);
    try { localStorage.setItem('mc_ocr_split_percent', String(pct)); } catch {}
    requestAnimationFrame(updateConnectors);
  };

  const fetchAvailableImages = useCallback(async () => {
    try {
      const res = await fetch(`${apiBase}/api/ocr/images`);
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data.images)) return data.images as AvailableOcrImage[];
      }
    } catch (e) {
      console.warn('[Dag4OcrFullInspectorModal] Failed to fetch available images:', e);
    }
    return [];
  }, [apiBase]);

  const fetchInspectData = useCallback(async (imgId: string, forceRescan = false) => {
    if (!imgId || imgId === 'none') {
      setInspectData(null);
      setConnectorPaths([]);
      setIsLoading(false);
      return;
    }
    if (fetchingIdRef.current === imgId && !forceRescan) return;

    fetchingIdRef.current = imgId;
    if (forceRescan) setIsRescanningAll(true);
    else setIsLoading(true);
    setError(null);

    try {
      const url = `${apiBase}/api/ocr/inspect?image_id=${encodeURIComponent(imgId)}&include_available=true${forceRescan ? '&rescan=true' : ''}`;
      const res = await fetch(url);
      if (!res.ok) {
        throw new Error(res.status === 404
          ? 'No capture frame found on disk. Run DAG or capture a new frame to inspect.'
          : `HTTP ${res.status}: ${res.statusText}`);
      }
      const data: OcrInspectionData = await res.json();
      setInspectData(data);
      if (forceRescan) onRefreshRef.current?.();
    } catch (err: any) {
      setError(err?.message || 'Failed to inspect image OCR text and bounding boxes');
      setInspectData(null);
      setConnectorPaths([]);
      setSelectedLinesToOverwrite(new Set());
    } finally {
      setIsLoading(false);
      setIsRescanningAll(false);
      fetchingIdRef.current = null;
    }
  }, [apiBase]);

  useEffect(() => {
    if (!isOpen) return;
    fetchAvailableImages().then((imgs) => {
      if (imgs.length > 0) {
        setSelectedImageId((prev) => {
          if (prev && imgs.some((i) => i.id === prev)) return prev;
          if (initialImageId && imgs.some((i) => i.id === initialImageId)) return initialImageId;
          return imgs[0].id;
        });
      } else {
        setSelectedImageId('');
        setInspectData(null);
        setConnectorPaths([]);
      }
    });
  }, [isOpen, fetchAvailableImages, initialImageId]);

  useEffect(() => {
    if (!isOpen) return;
    if (selectedImageId) fetchInspectData(selectedImageId);
    else {
      setInspectData(null);
      setConnectorPaths([]);
      setIsLoading(false);
    }
  }, [isOpen, selectedImageId, fetchInspectData]);

  useEffect(() => {
    if (initialImageId && initialImageId !== selectedImageId) setSelectedImageId(initialImageId);
  }, [initialImageId, selectedImageId]);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => { if (e.key === 'Escape') { e.preventDefault(); onClose(); } };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  const toggleLineOverwrite = useCallback((ln: number) => {
    setSelectedLinesToOverwrite((prev) => {
      const next = new Set(prev);
      if (next.has(ln)) next.delete(ln);
      else next.add(ln);
      return next;
    });
  }, []);

  const selectAllLinesToOverwrite = useCallback(() => {
    if (!inspectData?.lines) return;
    setSelectedLinesToOverwrite(new Set(inspectData.lines.map((l) => l.line_number)));
  }, [inspectData]);

  const clearAllSelectedLines = useCallback(() => setSelectedLinesToOverwrite(new Set()), []);

  const handleRescanSelectedLines = async () => {
    if (selectedLinesToOverwrite.size === 0 || isRescanningSelected) return;
    setIsRescanningSelected(true);
    setRescanSuccessMessage(null);
    setError(null);
    const lnsArray = Array.from(selectedLinesToOverwrite).sort((a, b) => a - b);

    try {
      const res = await fetch(`${apiBase}/api/ocr/rescan-lines`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          image_id: selectedImageId,
          line_numbers: lnsArray,
          lines: inspectData?.lines,
          bounding_boxes: inspectData?.bounding_boxes,
        }),
      });
      if (!res.ok) throw new Error(`Rescan failed with HTTP ${res.status}`);
      const data = await res.json();
      if (data.status !== 'success') throw new Error(data.message || 'Rescan failed');
      if (data.lines) {
        setInspectData((prev) => prev ? {
          ...prev,
          lines: data.lines,
          extracted_text: data.extracted_text || prev.extracted_text,
          bounding_boxes: data.bounding_boxes || prev.bounding_boxes,
        } : prev);
      }
      setRescanSuccessMessage(`✓ Rescanned & overwritten ${lnsArray.length} line(s): #${lnsArray.join(', #')}`);
      setTimeout(() => setRescanSuccessMessage(null), 4500);
      onRefreshRef.current?.();
    } catch (err: any) {
      setError(err?.message || 'Failed to rescan selected line numbers');
    } finally {
      setIsRescanningSelected(false);
    }
  };

  const handleSequentialRescanAllFrames = async () => {
    if (isRescanningSequential) return;
    setIsRescanningSequential(true);
    setSequentialProgress(null);
    setRescanSuccessMessage(null);
    setError(null);

    try {
      const res = await fetch(`${apiBase}/api/ocr/rescan-all-frames`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ clear_existing: false }),
      });
      if (!res.ok) throw new Error(`Sequential rescan failed with HTTP ${res.status}`);
      const data = await res.json();
      if (data.status === 'started' || data.status === 'success') {
        const intervalId = setInterval(async () => {
          try {
            const sRes = await fetch(`${apiBase}/api/ocr/rescan-all-frames/status`);
            if (!sRes.ok) return;
            const sData = await sRes.json();
            if (sData.progress) setSequentialProgress(sData.progress);
            if (!sData.is_running && sData.progress?.current_index > 0) {
              clearInterval(intervalId);
              setIsRescanningSequential(false);
              setRescanSuccessMessage(`✓ Sequential rescan complete! ${sData.progress.total_frames || 'All'} frames processed (${sData.progress.total_verified_lines || 0} lines verified)`);
              setTimeout(() => setRescanSuccessMessage(null), 5000);
              fetchInspectData(selectedImageId, false);
              onRefreshRef.current?.();
            }
          } catch {}
        }, 1200);
      }
    } catch (err: any) {
      setError(err?.message || 'Failed to start sequential frame rescan');
      setIsRescanningSequential(false);
    }
  };

  const handleCancelSequentialRescan = async () => {
    try {
      await fetch(`${apiBase}/api/ocr/cancel-rescan-all-frames`, { method: 'POST' });
      setRescanSuccessMessage('Sequential rescan cancellation requested');
      setTimeout(() => setRescanSuccessMessage(null), 3000);
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    const handleUpdate = (e: any) => {
      const detail = e.detail;
      if (detail?.type === 'rescan_all_frames_progress') {
        setIsRescanningSequential(true);
        setSequentialProgress(detail);
      } else if (detail?.type === 'rescan_all_frames_complete') {
        setIsRescanningSequential(false);
        setRescanSuccessMessage(`✓ Sequential rescan complete! ${detail.total_frames_processed} frames processed (${detail.total_verified_lines} lines verified)`);
        setTimeout(() => setRescanSuccessMessage(null), 5000);
        fetchInspectData(selectedImageId, false);
        onRefreshRef.current?.();
      }
    };
    window.addEventListener('rescan_all_frames_update', handleUpdate);
    return () => window.removeEventListener('rescan_all_frames_update', handleUpdate);
  }, [selectedImageId, fetchInspectData]);

  const updateConnectors = useCallback(() => {
    if (!isOpen || !modalBodyRef.current || !inspectData?.lines) {
      setConnectorPaths([]);
      return;
    }
    const containerRect = modalBodyRef.current.getBoundingClientRect();
    const vpRect = imageViewportRef.current?.getBoundingClientRect();
    const tpRect = textPanelRef.current?.getBoundingClientRect();
    const effectiveHovered = hoveredLineNumber !== null ? hoveredLineNumber : selectedLineNumber;
    const paths: ConnectorPath[] = [];

    for (const line of inspectData.lines) {
      const ln = line.line_number;
      const isHovered = ln === effectiveHovered;
      const isSelected = ln === selectedLineNumber;
      const isFlagged = selectedLinesToOverwrite.has(ln);
      if (!showAllConnectors && !isHovered && !isSelected && !isFlagged) continue;

      const anchorEl = boxAnchorRefs.current.get(ln);
      const rowEl = lineRowRefs.current.get(ln);
      if (!anchorEl || !rowEl) continue;

      const path = buildConnectorPath(ln, anchorEl, rowEl, containerRect, vpRect, tpRect, { isHovered, isSelected, isFlagged });
      if (path) paths.push(path);
    }
    setConnectorPaths(paths);
  }, [isOpen, inspectData, hoveredLineNumber, selectedLineNumber, showAllConnectors, selectedLinesToOverwrite]);

  useEffect(() => {
    if (!isOpen) return;
    const vpEl = imageViewportRef.current;
    const bodyEl = modalBodyRef.current;
    const textEl = textPanelRef.current;

    const updateMeasurements = () => {
      if (vpEl) {
        const rect = vpEl.getBoundingClientRect();
        setViewportSize((prev) => (Math.abs(prev.width - rect.width) > 1 || Math.abs(prev.height - rect.height) > 1)
          ? { width: rect.width, height: rect.height }
          : prev);
      }
      updateConnectors();
    };

    updateMeasurements();
    const ro = new ResizeObserver(() => requestAnimationFrame(updateMeasurements));
    if (bodyEl) ro.observe(bodyEl);
    if (vpEl) ro.observe(vpEl);
    if (textEl) ro.observe(textEl);

    const onScrollOrResize = () => requestAnimationFrame(updateConnectors);
    window.addEventListener('resize', onScrollOrResize);
    textEl?.addEventListener('scroll', onScrollOrResize, { passive: true });
    vpEl?.addEventListener('scroll', onScrollOrResize, { passive: true });

    return () => {
      ro.disconnect();
      window.removeEventListener('resize', onScrollOrResize);
      textEl?.removeEventListener('scroll', onScrollOrResize);
      vpEl?.removeEventListener('scroll', onScrollOrResize);
    };
  }, [isOpen, updateConnectors, modalMode]);

  useEffect(() => {
    if (!isOpen) return;
    const raf = requestAnimationFrame(updateConnectors);
    return () => cancelAnimationFrame(raf);
  }, [isOpen, effectiveScale, pan, updateConnectors]);

  const handleMouseDownImage = (e: React.MouseEvent) => {
    if (e.button !== 0) return;
    const target = e.target as HTMLElement;
    if (target.tagName === 'INPUT' || target.tagName === 'BUTTON' || target.closest('button') || target.closest('input')) return;
    setIsPanning(true);
    setPanStart({ x: e.clientX - pan.x, y: e.clientY - pan.y });
  };

  const handleMouseMoveImage = (e: React.MouseEvent) => {
    if (!isPanning) return;
    setPan({ x: e.clientX - panStart.x, y: e.clientY - panStart.y });
    requestAnimationFrame(updateConnectors);
  };

  const handleWheelImage = (e: React.WheelEvent) => {
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault();
      const delta = e.deltaY < 0 ? 0.15 : -0.15;
      setZoom((z) => clampCoord(Number((z + delta).toFixed(2)), 0.3, 3.5));
    }
  };

  const handleResetZoom = () => {
    setZoom(1.0);
    setPan({ x: 0, y: 0 });
    requestAnimationFrame(updateConnectors);
  };

  const handleSplitterMouseDown = (e: React.MouseEvent) => {
    e.preventDefault();
    const bodyEl = modalBodyRef.current;
    if (!bodyEl) return;
    setIsDraggingSplitter(true);
    const startX = e.clientX;
    const initialRect = bodyEl.getBoundingClientRect();
    const initialSplit = splitPercent;

    const onMouseMove = (moveEvent: MouseEvent) => {
      const pct = ((initialRect.width * (initialSplit / 100) + (moveEvent.clientX - startX)) / initialRect.width) * 100;
      applySplitPercent(clampCoord(Math.round(pct), 20, 80));
    };
    const onMouseUp = () => {
      setIsDraggingSplitter(false);
      window.removeEventListener('mousemove', onMouseMove);
      window.removeEventListener('mouseup', onMouseUp);
      requestAnimationFrame(updateConnectors);
    };
    window.addEventListener('mousemove', onMouseMove);
    window.addEventListener('mouseup', onMouseUp);
  };

  const scrollMappedElement = (ln: number, target: 'row' | 'anchor') => {
    setSelectedLineNumber(ln);
    const el = target === 'row' ? lineRowRefs.current.get(ln) : boxAnchorRefs.current.get(ln);
    el?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  };

  const handleCopyAll = async () => {
    const textToCopy = inspectData?.extracted_text || nodeExtractedText;
    if (textToCopy && await copyToClipboard(textToCopy)) {
      setCopiedAll(true);
      setTimeout(() => setCopiedAll(false), 2000);
    }
  };

  const handleCopySingleLine = async (e: React.MouseEvent, line: OcrLineItem) => {
    e.stopPropagation();
    if (await copyToClipboard(line.text)) {
      setCopiedLine(line.line_number);
      setTimeout(() => setCopiedLine(null), 1800);
    }
  };

  if (!isOpen) return null;

  const rawLines = inspectData?.lines || [];
  const filteredLines = searchFilter.trim()
    ? rawLines.filter((l) => {
        const q = searchFilter.toLowerCase();
        return String(l.line_number).includes(q) || (l.text || '').toLowerCase().includes(q);
      })
    : rawLines;

  const activeModel = inspectData?.model_used || nodeModelUsed;
  const activeCount = inspectData?.lines_count ?? nodeLinesCount;
  const posVerif = inspectData?.line_position_verification;

  const viewToggles = [
    { key: 'gutter', active: showGutterBoxes, activeCls: 'active-amber', onClick: () => setShowGutterBoxes((p) => !p), icon: showGutterBoxes ? <CheckSquare size={12} /> : <Square size={12} />, label: 'Gutter Boxes', title: 'Toggle bounding boxes and checkboxes for individual line numbers in the gutter' },
    { key: 'content', active: showContentBoxes, activeCls: 'active-cyan', onClick: () => setShowContentBoxes((p) => !p), icon: showContentBoxes ? <Eye size={12} /> : <EyeOff size={12} />, label: 'Text Boxes', title: 'Toggle text line bounding boxes on source image' },
    { key: 'badges', active: showGutterBadges, activeCls: 'active-cyan', onClick: () => setShowGutterBadges((p) => !p), icon: null, label: showGutterBadges ? 'Badges: ON' : 'Badges: OFF', title: 'Toggle line number badges next to bounding boxes on the source image' },
    { key: 'connectors', active: showAllConnectors, activeCls: 'active-green', onClick: () => setShowAllConnectors((p) => !p), icon: <Link2 size={12} />, label: showAllConnectors ? 'Connectors: All' : 'Connectors: Focus', title: showAllConnectors ? 'All line connectors active. Click to only show hovered/selected.' : 'Showing connectors for hovered line only. Click to show all.' },
  ];

  const externalPanelBtns = [
    hasFramesPanel !== false && onToggleFramesPanel ? { label: 'Frames', activeCls: !isFramesMinimized ? 'active-green' : '', onClick: onToggleFramesPanel, title: !isFramesMinimized ? 'Minimize Captured Frames sidebar' : 'Restore Captured Frames sidebar' } : null,
    hasLinesPanel !== false && onToggleLinesPanel ? { label: 'Lines', activeCls: !isLinesPanelMinimized ? 'active-green' : '', onClick: onToggleLinesPanel, title: !isLinesPanelMinimized ? 'Minimize Determined Lines panel' : 'Restore Determined Lines panel' } : null,
    hasStudioPanel !== false && onToggleStudioPanel ? { label: 'Phone', activeCls: isStudioPanelOpen ? 'active-cyan' : '', onClick: onToggleStudioPanel, title: isStudioPanelOpen ? 'Close Phone Studio drawer' : 'Open Phone Studio drawer' } : null,
    onFocusInspector ? { label: 'Focus View', activeCls: 'focus', onClick: onFocusInspector, title: 'Maximize OCR Inspector aspect ratio by auto-collapsing outer sidebars' } : null,
  ].filter(Boolean) as Array<{ label: string; activeCls: string; onClick: () => void; title: string }>;

  return (
    <>
      {modalMode !== 'inline' && (
        <div
          className="ocr-insp-backdrop"
          onClick={(e) => { if (modalMode !== 'fullscreen' && e.target === e.currentTarget) onClose(); }}
        />
      )}

      <div className={`ocr-insp-modal mode-${modalMode}`} role="dialog" aria-modal="true">
        {/* MODAL HEADER */}
        <div className="ocr-insp-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', minWidth: 0 }}>
            <div className="ocr-insp-title-icon"><FileText size={16} color="var(--color-cyan)" /></div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', minWidth: 0 }}>
              <span style={{ fontSize: '13px', fontWeight: 700, color: 'var(--text-main)' }}>
                {inline && modalMode === 'inline' ? 'OCR Full Inspector' : 'DAG 4: Local AI OCR Inspector'}
              </span>
              <span style={{ fontSize: '11px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                {activeModel} · {activeCount} lines
                {posVerif && (
                  <>
                    {' · '}
                    <span style={{ color: 'var(--color-primary)' }} title={posVerif.summary || 'Every OCR line verified 1:1 against its physical horizontal row slice'}>
                      {posVerif.verified_lines_count ?? activeCount}/{activeCount} verified
                      {(posVerif.repaired_lines_count || 0) > 0 ? ` (${posVerif.repaired_lines_count} shift fixed)` : ''}
                    </span>
                  </>
                )}
              </span>
            </div>
          </div>

          <div className="ocr-insp-toolbar-group" style={{ flexShrink: 0 }}>
            {inline ? (
              <button
                type="button"
                className="btn btn-sm btn-outline"
                onClick={() => setModalMode((m) => (m === 'fullscreen' ? 'inline' : 'fullscreen'))}
                style={{ padding: '4px 9px', fontSize: '11px' }}
                title={modalMode === 'fullscreen' ? 'Dock inspector inline into center panel' : 'Expand to Full Screen View (100% viewport)'}
              >
                {modalMode === 'fullscreen' ? <Minimize2 size={12} /> : <Maximize2 size={12} />}
                <span>{modalMode === 'fullscreen' ? 'Dock Inline' : 'Fullscreen'}</span>
              </button>
            ) : (
              <>
                <button
                  type="button"
                  className="btn btn-sm btn-outline"
                  onClick={() => setModalMode((m) => (m === 'reduced' ? 'standard' : 'reduced'))}
                  style={{ padding: '4px 9px', fontSize: '11px' }}
                  title={modalMode === 'reduced' ? 'Restore to standard window size' : 'Reduce window size to compact floating view'}
                >
                  <Minimize2 size={12} />
                  <span>{modalMode === 'reduced' ? 'Standard' : 'Compact'}</span>
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-outline"
                  onClick={() => setModalMode((m) => (m === 'fullscreen' ? 'standard' : 'fullscreen'))}
                  style={{ padding: '4px 9px', fontSize: '11px' }}
                  title={modalMode === 'fullscreen' ? 'Restore to standard window size' : 'Expand to Full Screen Mode (100% viewport)'}
                >
                  <Maximize2 size={12} />
                  <span>{modalMode === 'fullscreen' ? 'Restore' : 'Fullscreen'}</span>
                </button>
              </>
            )}
            <button type="button" className="modal-close-btn" onClick={onClose} title="Close OCR Inspector (Esc)" aria-label="Close modal">
              <X size={15} />
            </button>
          </div>
        </div>

        {/* TOP TOOLBAR */}
        <div className="ocr-insp-toolbar">
          <div className="ocr-insp-toolbar-group" style={{ gap: '8px' }}>
            <div className="ocr-insp-image-badge" title="Currently inspected image (Click any frame in the Captured Frames pane on the left to inspect that frame)">
              <ImageIcon size={13} color="#58a6ff" />
              <span style={{ color: '#58a6ff', fontWeight: 800 }}>IMAGE:</span>
              {selectedPageNum ? <span className="ocr-insp-page-pill">Pg {selectedPageNum}{totalPagesCount ? ` / ${totalPagesCount}` : ''}</span> : null}
              <span style={{ color: '#f0f6fc', fontWeight: 700 }}>{inspectData?.image_name || selectedImageId}</span>
              {inspectData?.top_line && inspectData?.bottom_line ? <span className="ocr-insp-line-pill">Ln {inspectData.top_line} → {inspectData.bottom_line}</span> : null}
              {inspectData?.image_width && inspectData?.image_height ? <span style={{ color: '#8b949e', fontSize: '10px' }}>{inspectData.image_width}×{inspectData.image_height}</span> : null}
            </div>

            <button
              type="button"
              onClick={() => fetchInspectData(selectedImageId, true)}
              disabled={isRescanningAll}
              className={`ocr-insp-toggle-btn ${isRescanningAll ? 'active-cyan' : ''}`}
              style={{ borderColor: '#38bdf888', color: '#38bdf8', background: isRescanningAll ? 'rgba(56, 189, 248, 0.2)' : '#21262d', cursor: isRescanningAll ? 'wait' : 'pointer' }}
              title="Force complete fresh OCR scan on this entire image"
            >
              <RotateCw size={11} className={isRescanningAll ? 'spin' : ''} />
              <span>{isRescanningAll ? 'Scanning...' : 'Rescan All'}</span>
            </button>
          </div>

          <div className="ocr-insp-toolbar-group">
            <button
              type="button"
              className="btn btn-sm btn-outline"
              onClick={handleRescanSelectedLines}
              disabled={selectedLinesToOverwrite.size === 0 || isRescanningSelected}
              style={{
                padding: '4px 10px',
                fontSize: '11px',
                ...(selectedLinesToOverwrite.size > 0 ? { background: 'var(--color-warning-soft)', borderColor: 'rgba(234, 179, 8, 0.45)', color: 'var(--color-warning)' } : {}),
              }}
              title={selectedLinesToOverwrite.size > 0
                ? `Rescan OCR for selected lines: #${Array.from(selectedLinesToOverwrite).join(', #')} and overwrite result text`
                : 'Select line checkboxes in the image gutter or text list to enable selective OCR rescan'}
            >
              <Zap size={12} className={isRescanningSelected ? 'spin' : ''} />
              <span>{isRescanningSelected ? `Rescanning ${selectedLinesToOverwrite.size}...` : `Rescan Selected (${selectedLinesToOverwrite.size})`}</span>
            </button>

            {selectedLinesToOverwrite.size > 0 && (
              <button type="button" className="btn btn-sm btn-outline" onClick={clearAllSelectedLines} style={{ padding: '4px 7px', fontSize: '10.5px' }} title="Clear selected line numbers">
                Clear
              </button>
            )}

            <button
              type="button"
              className="btn btn-sm btn-outline"
              onClick={handleSequentialRescanAllFrames}
              disabled={isRescanningSequential}
              style={{ padding: '4px 10px', fontSize: '11px', borderColor: 'var(--color-primary-border)', color: 'var(--color-primary)', background: 'var(--color-primary-soft)' }}
              title="Sequentially rescan every captured frame from top to bottom with RapidOCR to align line numbers and reconstruct the master document"
            >
              <Layers size={12} className={isRescanningSequential ? 'spin' : ''} />
              <span>
                {isRescanningSequential
                  ? (sequentialProgress?.total_frames ? `Rescanning ${sequentialProgress.current_index}/${sequentialProgress.total_frames}...` : 'Rescanning Frames...')
                  : `Rescan All Frames (${inspectData?.available_images?.length || 'All'})`}
              </span>
            </button>

            {isRescanningSequential && (
              <button type="button" onClick={handleCancelSequentialRescan} style={{ background: 'none', border: '1px solid #f85149', color: '#f85149', fontSize: '10.5px', padding: '4px 7px', borderRadius: '4px', cursor: 'pointer' }} title="Cancel sequential rescan">
                Cancel
              </button>
            )}

            {rescanSuccessMessage && (
              <span style={{ fontSize: '11px', color: '#00ff9d', fontWeight: 800, animation: 'fadeIn 0.2s ease' }}>{rescanSuccessMessage}</span>
            )}
          </div>

          <div className="ocr-insp-toolbar-group">
            {viewToggles.map((t) => (
              <button key={t.key} type="button" onClick={t.onClick} className={`ocr-insp-toggle-btn ${t.active ? t.activeCls : ''}`} title={t.title}>
                {t.icon}<span>{t.label}</span>
              </button>
            ))}

            <div className="ocr-insp-pill-group">
              <span className="ocr-insp-pill-label">Split</span>
              {SPLIT_PRESETS.map((p) => (
                <button key={p.pct} type="button" onClick={() => applySplitPercent(p.pct)} className={`ocr-insp-seg-btn ${splitPercent === p.pct ? 'active' : ''}`} title={p.title}>
                  {p.label}
                </button>
              ))}
            </div>

            {externalPanelBtns.length > 0 && (
              <div className="ocr-insp-pill-group" style={{ gap: '4px', padding: '2px 4px' }}>
                <span className="ocr-insp-pill-label" style={{ padding: '0 3px' }}>Panels:</span>
                {externalPanelBtns.map((b) => (
                  <button key={b.label} type="button" onClick={b.onClick} className={`ocr-insp-panel-btn ${b.activeCls}`} title={b.title}>
                    {b.label}
                  </button>
                ))}
              </div>
            )}

            <div className="ocr-insp-pill-group">
              {FIT_MODES.map((m) => (
                <button key={m.mode} type="button" onClick={() => { setFitMode(m.mode); setZoom(1.0); }} className={`ocr-insp-seg-btn ${fitMode === m.mode && zoom === 1.0 ? 'active' : ''}`} style={{ padding: '3px 7px' }} title={m.title}>
                  {m.label}
                </button>
              ))}
            </div>

            <div className="ocr-insp-pill-group">
              <button type="button" className="ocr-insp-zoom-btn" onClick={() => setZoom((z) => Math.max(0.3, Number((z - 0.15).toFixed(2))))} title="Zoom Out Image (Ctrl+Scroll also supported)"><ZoomOut size={12} /></button>
              <span style={{ fontSize: '10px', color: '#58a6ff', fontWeight: 800, padding: '0 4px', minWidth: '36px', textAlign: 'center' }}>
                {zoom === 1.0 ? (fitMode === 'contain' ? 'Fit' : 'Width') : `${(zoom * 100).toFixed(0)}%`}
              </span>
              <button type="button" className="ocr-insp-zoom-btn" onClick={() => setZoom((z) => Math.min(3.5, Number((z + 0.15).toFixed(2))))} title="Zoom In Image (Ctrl+Scroll also supported)"><ZoomIn size={12} /></button>
              <button type="button" className="ocr-insp-zoom-btn" style={{ borderLeft: '1px solid #30363d' }} onClick={handleResetZoom} title="Reset View to Fit Container Aspect Ratio"><Maximize2 size={11} /></button>
            </div>

            <button
              type="button"
              onClick={handleCopyAll}
              className={`ocr-insp-toggle-btn ${copiedAll ? 'active-green' : ''}`}
              style={!copiedAll ? { background: '#21262d', color: '#e6edf3' } : undefined}
              title="Copy complete verbatim extracted text"
            >
              {copiedAll ? <Check size={11} color="#00ff9d" /> : <Copy size={11} />}
              <span>{copiedAll ? 'Copied All!' : 'Copy Text'}</span>
            </button>
          </div>
        </div>

        {/* MAIN SPLIT WORKSPACE */}
        <div ref={modalBodyRef} className="ocr-insp-body" style={{ gridTemplateColumns: `${splitPercent}% 6px calc(${100 - splitPercent}% - 6px)` }}>
          {/* LEFT PANE: Source Image + Bounding Boxes + Gutter Checkboxes */}
          <div
            ref={imageViewportRef}
            className={`ocr-insp-viewport ${isPanning ? 'panning' : ''}`}
            onMouseDown={handleMouseDownImage}
            onMouseMove={handleMouseMoveImage}
            onMouseUp={() => setIsPanning(false)}
            onMouseLeave={() => setIsPanning(false)}
            onWheel={handleWheelImage}
          >
            {isLoading ? (
              <div className="ocr-insp-empty" style={{ color: '#58a6ff' }}>
                <RotateCw size={24} className="spin" />
                <span style={{ fontSize: '12px', fontWeight: 700 }}>Loading Source Image & Gutter Line Coordinates...</span>
              </div>
            ) : error ? (
              <div className="ocr-insp-empty" style={{ color: '#f85149', gap: '8px' }}>
                <AlertCircle size={24} />
                <span style={{ fontSize: '12px', fontWeight: 700 }}>Inspection Error</span>
                <span style={{ fontSize: '11px', color: '#8b949e', maxWidth: '340px' }}>{error}</span>
                {selectedImageId && (
                  <button type="button" onClick={() => fetchInspectData(selectedImageId)} className="ocr-insp-toggle-btn" style={{ marginTop: '8px', background: '#21262d', color: '#e6edf3' }}>
                    Retry Inspection
                  </button>
                )}
              </div>
            ) : (!inspectData || !selectedImageId) ? (
              <div className="ocr-insp-empty" style={{ color: '#8b949e' }}>
                <ImageIcon size={32} color="#30363d" />
                <span style={{ fontSize: '13px', fontWeight: 700, color: '#c9d1d9' }}>No Active Project Frames Available</span>
                <span style={{ fontSize: '11px', maxWidth: '360px', lineHeight: 1.45 }}>
                  This project does not have any captured frames yet. Run the DAG pipeline or double-click a frame in the sidebar to inspect OCR text and bounding boxes.
                </span>
              </div>
            ) : (
              <div
                style={{
                  position: 'relative',
                  width: `${Math.round(imgNaturalWidth * effectiveScale)}px`,
                  height: `${Math.round(imgNaturalHeight * effectiveScale)}px`,
                  flexShrink: 0,
                  margin: '0 auto',
                  transform: `translate(${pan.x}px, ${pan.y}px)`,
                  transition: isPanning ? 'none' : 'transform 0.1s ease, width 0.15s ease, height 0.15s ease',
                  boxShadow: '0 8px 30px rgba(0, 0, 0, 0.6)',
                  borderRadius: '6px',
                  userSelect: 'none',
                }}
              >
                <div style={{ position: 'absolute', top: 0, left: 0, width: `${imgNaturalWidth}px`, height: `${imgNaturalHeight}px`, transform: `scale(${effectiveScale})`, transformOrigin: 'top left' }}>
                  <img
                    ref={imageElementRef}
                    src={inspectData.image_url || `${apiBase}/api/frames/${selectedImageId}/image`}
                    alt="Source OCR Frame"
                    draggable={false}
                    onLoad={() => requestAnimationFrame(updateConnectors)}
                    onError={(e) => {
                      const imgEl = e.currentTarget;
                      if (imgEl.dataset.thumbFallbackApplied === '1' || !selectedImageId) return;
                      imgEl.dataset.thumbFallbackApplied = '1';
                      imgEl.src = buildFrameThumbnailUrl(apiBase, selectedImageId);
                    }}
                    style={{ display: 'block', width: '100%', height: '100%', borderRadius: '6px', pointerEvents: 'none' }}
                  />

                  <svg viewBox={`0 0 ${imgNaturalWidth} ${imgNaturalHeight}`} style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none' }}>
                    <defs>
                      <filter id="neonGlowCyan" x="-15%" y="-15%" width="130%" height="130%"><feDropShadow dx="0" dy="0" stdDeviation="1.2" floodColor="#34d399" floodOpacity="0.45" /></filter>
                      <filter id="neonGlowBlue" x="-15%" y="-15%" width="130%" height="130%"><feDropShadow dx="0" dy="0" stdDeviation="1.2" floodColor="#60a5fa" floodOpacity="0.4" /></filter>
                      <filter id="neonGlowAmber" x="-15%" y="-15%" width="130%" height="130%"><feDropShadow dx="0" dy="0" stdDeviation="1.2" floodColor="#eab308" floodOpacity="0.5" /></filter>
                    </defs>

                    {showGutterBoxes && rawLines.map((line) => {
                      const ln = line.line_number;
                      const gRect = getGutterRect(line, inspectData.bounding_boxes?.gutter_boxes);
                      if (!gRect) return null;
                      const isFlagged = selectedLinesToOverwrite.has(ln);
                      const isHovered = ln === (hoveredLineNumber ?? selectedLineNumber);
                      const isSelected = ln === selectedLineNumber;
                      const p = getLinePalette(isFlagged, isSelected, isHovered);
                      return (
                        <g key={`svg_gutter_box_${ln}`} style={{ pointerEvents: 'auto', cursor: 'pointer' }} onMouseEnter={() => setHoveredLineNumber(ln)} onMouseLeave={() => setHoveredLineNumber(null)} onClick={() => toggleLineOverwrite(ln)}>
                          <rect x={gRect.x} y={gRect.y} width={gRect.width} height={gRect.height} rx={3} fill={p.gutterFill} stroke={p.gutterStroke} strokeWidth={isFlagged ? 2.2 : (isHovered || isSelected ? 2.0 : 1.2)} strokeDasharray={gRect.interpolated ? '3 2' : undefined} filter={p.glowFilter} />
                        </g>
                      );
                    })}

                    {showContentBoxes && rawLines.map((line) => {
                      const ln = line.line_number;
                      const box = line.bbox || inspectData.bounding_boxes?.line_boxes?.[ln];
                      if (!box) return null;
                      const isFlagged = selectedLinesToOverwrite.has(ln);
                      const isHovered = ln === (hoveredLineNumber ?? selectedLineNumber);
                      const isSelected = ln === selectedLineNumber;
                      const p = getLinePalette(isFlagged, isSelected, isHovered);
                      const badgeW = Math.max(28, String(ln).length * 7 + 8);
                      return (
                        <g key={`svg_content_box_${ln}`} style={{ pointerEvents: 'auto', cursor: 'pointer' }} onMouseEnter={() => setHoveredLineNumber(ln)} onMouseLeave={() => setHoveredLineNumber(null)} onClick={() => scrollMappedElement(ln, 'row')}>
                          <rect x={box.x} y={box.y} width={box.width} height={box.height} rx={3} fill={p.contentFill} stroke={p.contentStroke} strokeWidth={isHovered || isSelected ? 2.5 : 1.2} strokeDasharray={box.interpolated ? '4 3' : undefined} filter={isHovered || isSelected ? 'url(#neonGlowCyan)' : undefined} />
                          {showGutterBadges && !showGutterBoxes && (
                            <g transform={`translate(${Math.max(4, box.x - badgeW - 6)}, ${box.y + box.height / 2})`}>
                              <rect x={0} y={-9} width={badgeW} height={18} rx={3} fill={isFlagged ? '#ffa657' : (isHovered || isSelected ? '#00ff9d' : '#161b22')} stroke={isFlagged ? '#ffa657' : (isHovered || isSelected ? '#00ff9d' : '#38bdf8')} strokeWidth={1} />
                              <text x={badgeW / 2} y={3} fill={isFlagged || isHovered || isSelected ? '#0d1117' : '#e6edf3'} fontSize={10} fontWeight={900} textAnchor="middle" fontFamily="monospace">{ln}</text>
                            </g>
                          )}
                        </g>
                      );
                    })}
                  </svg>

                  {showGutterBoxes && (
                    <div style={{ position: 'absolute', inset: 0, width: `${imgNaturalWidth}px`, height: `${imgNaturalHeight}px`, pointerEvents: 'none' }}>
                      {rawLines.map((line) => {
                        const ln = line.line_number;
                        const gRect = getGutterRect(line, inspectData.bounding_boxes?.gutter_boxes);
                        if (!gRect) return null;
                        const isFlagged = selectedLinesToOverwrite.has(ln);
                        const isHovered = ln === (hoveredLineNumber ?? selectedLineNumber);
                        return (
                          <div
                            key={`gutter_chk_overlay_${ln}`}
                            className={`ocr-insp-gutter-chk ${isFlagged ? 'flagged' : (isHovered ? 'hovered' : '')}`}
                            onClick={(e) => { e.stopPropagation(); toggleLineOverwrite(ln); }}
                            onMouseEnter={() => setHoveredLineNumber(ln)}
                            onMouseLeave={() => setHoveredLineNumber(null)}
                            style={{ left: `${gRect.x}px`, top: `${gRect.y}px`, width: `${gRect.width}px`, height: `${gRect.height}px` }}
                            title={`Line ${ln}: Click to ${isFlagged ? 'unflag' : 'flag for selective OCR rescan and overwrite'}`}
                          >
                            <input type="checkbox" checked={isFlagged} onChange={(e) => { e.stopPropagation(); toggleLineOverwrite(ln); }} style={{ cursor: 'pointer', accentColor: '#ffa657', width: '12px', height: '12px', margin: 0 }} />
                            <span style={{ fontFamily: 'monospace', fontSize: '10px', fontWeight: 900, color: isFlagged ? '#ffffff' : (isHovered ? '#38bdf8' : '#e6edf3') }}>{ln}</span>
                          </div>
                        );
                      })}
                    </div>
                  )}

                  {rawLines.map((line) => {
                    const ln = line.line_number;
                    const gRect = getGutterRect(line, inspectData.bounding_boxes?.gutter_boxes);
                    const cBox = line.bbox || inspectData.bounding_boxes?.line_boxes?.[ln];
                    const width = gRect?.width ?? 74;
                    const height = gRect?.height ?? 22;
                    const left = gRect ? gRect.x : (cBox ? Math.max(0, cBox.x - width - 10) : 10);
                    const top = gRect ? gRect.y : (cBox ? cBox.y : 40);
                    return (
                      <div
                        key={`gutter_anchor_${ln}`}
                        ref={(el) => { if (el) boxAnchorRefs.current.set(ln, el); else boxAnchorRefs.current.delete(ln); }}
                        style={{ position: 'absolute', left: `${left}px`, top: `${top}px`, width: `${width}px`, height: `${height}px`, pointerEvents: 'none' }}
                      />
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          {/* DRAGGABLE VERTICAL SPLITTER */}
          <div
            className={`ocr-insp-splitter ${isDraggingSplitter ? 'dragging' : ''}`}
            onMouseDown={handleSplitterMouseDown}
            onDoubleClick={() => applySplitPercent(50)}
            title="Drag to adjust Image vs OCR text pane width (Double-click to reset 50/50)"
          >
            <div className="ocr-insp-splitter-grip" />
          </div>

          {/* DYNAMIC CONNECTOR SVG LAYER */}
          <svg style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none', zIndex: 15 }}>
            <defs>
              <filter id="connectorGlowCyan" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0" dy="0" stdDeviation="1.2" floodColor="#34d399" floodOpacity="0.45" /></filter>
              <filter id="connectorGlowAmber" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0" dy="0" stdDeviation="1.2" floodColor="#eab308" floodOpacity="0.5" /></filter>
            </defs>

            {connectorPaths.map((conn) => {
              const p = getLinePalette(conn.isFlagged, conn.isSelected, conn.isHovered);
              const active = conn.isFlagged || conn.isSelected || conn.isHovered;
              return (
                <g key={`conn_${conn.lineNumber}`}>
                  {conn.ribbonD && <path d={conn.ribbonD} fill={p.connRibbonFill} style={{ pointerEvents: 'none' }} />}
                  {active && conn.gutterBox.width > 0 && (
                    <>
                      <rect x={conn.gutterBox.left} y={conn.gutterBox.top} width={conn.gutterBox.width} height={conn.gutterBox.height} rx="4" fill={p.connBoxFill} stroke={p.connStroke} strokeWidth={1.5} filter={p.connFilter} />
                      <path d={`M ${conn.gutterBox.right - 4} ${conn.gutterBox.top} L ${conn.gutterBox.right} ${conn.gutterBox.top} L ${conn.gutterBox.right} ${conn.gutterBox.bottom} L ${conn.gutterBox.right - 4} ${conn.gutterBox.bottom}`} fill="none" stroke={p.connStroke} strokeWidth={2} />
                    </>
                  )}
                  <path d={conn.d} fill="none" stroke={p.connStroke} strokeWidth={active ? 2.5 : 1.0} strokeDasharray={active ? undefined : '3 3'} filter={p.connFilter} />
                  <circle cx={conn.x1} cy={conn.y1} r={active ? 4 : 2} fill={p.connStroke} />
                  <circle cx={conn.x2} cy={conn.y2} r={active ? 4 : 2} fill={p.connStroke} />
                  {active && conn.rowBox.height > 0 && (
                    <path d={`M ${conn.rowBox.left + 4} ${conn.rowBox.top} L ${conn.rowBox.left} ${conn.rowBox.top} L ${conn.rowBox.left} ${conn.rowBox.bottom} L ${conn.rowBox.left + 4} ${conn.rowBox.bottom}`} fill="none" stroke={p.connStroke} strokeWidth={2} />
                  )}
                </g>
              );
            })}
          </svg>

          {/* RIGHT PANE: Verbatim OCR Text Lines */}
          <div ref={textPanelRef} className="ocr-insp-text-pane">
            <div className="ocr-insp-search-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <div className="ocr-insp-search-box">
                  <Search size={12} color="#8b949e" />
                  <input type="text" placeholder="Search verbatim lines or numbers..." value={searchFilter} onChange={(e) => setSearchFilter(e.target.value)} />
                </div>
                <span style={{ fontSize: '10.5px', color: '#8b949e', whiteSpace: 'nowrap' }}>{filteredLines.length} of {rawLines.length} lines</span>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '10.5px', color: '#8b949e' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <button type="button" onClick={selectAllLinesToOverwrite} style={{ background: 'none', border: 'none', color: '#58a6ff', cursor: 'pointer', padding: 0, fontWeight: 700 }}>Select All Lines</button>
                  <span>•</span>
                  <button type="button" onClick={clearAllSelectedLines} style={{ background: 'none', border: 'none', color: '#8b949e', cursor: 'pointer', padding: 0 }}>Deselect All</button>
                </div>
                {selectedLinesToOverwrite.size > 0 && <span style={{ color: '#ffa657', fontWeight: 800 }}>⚡ {selectedLinesToOverwrite.size} line(s) flagged to overwrite</span>}
              </div>
            </div>

            <div style={{ padding: '8px', display: 'flex', flexDirection: 'column', gap: '3px' }}>
              {filteredLines.length === 0 ? (
                <div style={{ padding: '30px', textAlign: 'center', color: '#8b949e', fontSize: '12px' }}>
                  {searchFilter ? `No matching OCR lines found for "${searchFilter}"` : 'No OCR lines mapped for this image yet.'}
                </div>
              ) : filteredLines.map((line) => {
                const ln = line.line_number;
                const isFlagged = selectedLinesToOverwrite.has(ln);
                const isHovered = ln === (hoveredLineNumber ?? selectedLineNumber);
                const isSelected = ln === selectedLineNumber;
                const p = getLinePalette(isFlagged, isSelected, isHovered);

                return (
                  <div
                    key={`text_row_${ln}`}
                    ref={(el) => { if (el) lineRowRefs.current.set(ln, el); else lineRowRefs.current.delete(ln); }}
                    className={`ocr-insp-row ${p.stateClass}`}
                    onMouseEnter={() => setHoveredLineNumber(ln)}
                    onMouseLeave={() => setHoveredLineNumber(null)}
                    onClick={() => scrollMappedElement(ln, 'anchor')}
                  >
                    <div className="ocr-insp-row-dot" style={{ background: p.dotColor }} />
                    <input
                      type="checkbox"
                      checked={isFlagged}
                      onChange={(e) => { e.stopPropagation(); toggleLineOverwrite(ln); }}
                      style={{ cursor: 'pointer', accentColor: '#ffa657', width: '13px', height: '13px', marginTop: '2px' }}
                      title={`Flag Line ${ln} to be overwritten by selective OCR rescan`}
                    />
                    <span className="ocr-insp-row-num" style={{ color: p.numColor }}>{ln}</span>
                    <div className={`ocr-insp-row-text ${line.is_blank ? 'blank' : (isSelected || isFlagged ? 'bright' : '')}`}>
                      {line.text || '(empty line)'}
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px', opacity: isHovered || isSelected || isFlagged ? 1 : 0.6 }}>
                      {isFlagged && <span className="ocr-insp-badge flagged" title="Flagged to be overwritten on selective OCR rescan">FLAGGED</span>}
                      {line.shift_repaired && (
                        <span className="ocr-insp-badge pos-fixed" title={`Row shift auto-repaired from physical horizontal row slice ${ln}${line.shifted_from_line ? ` (was shifted from Ln ${line.shifted_from_line})` : ''}`}>
                          Pos Fixed
                        </span>
                      )}
                      {line.overwritten && (
                        <span className="ocr-insp-badge rescanned" title={`Line was successfully rescanned and overwritten${line.rescanned_at ? ` at ${line.rescanned_at}` : ''}`}>
                          Rescanned
                        </span>
                      )}
                      {line.is_wrapped && <span className="ocr-insp-badge wrap" title="Line is wrapped across multiple visual rows">wrap</span>}
                      <button type="button" onClick={(e) => handleCopySingleLine(e, line)} style={{ background: 'none', border: 'none', padding: '2px 4px', color: copiedLine === ln ? 'var(--color-primary)' : 'var(--text-muted)', cursor: 'pointer' }} title="Copy line text">
                        {copiedLine === ln ? <Check size={11} color="var(--color-primary)" /> : <Copy size={11} />}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* BOTTOM STATUS FOOTER */}
        <div className="ocr-insp-footer">
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span style={{ width: '7px', height: '7px', borderRadius: '50%', background: 'var(--color-primary)', display: 'inline-block' }} />
            <span>{activeCount} lines · Click gutter or row checkbox to select for rescan</span>
          </div>
          <button type="button" className="btn btn-sm btn-outline" onClick={onClose} style={{ padding: '4px 12px', fontSize: '11px' }}>Done</button>
        </div>
      </div>
    </>
  );
};
