import React, { useState, useEffect, useRef, useMemo, useCallback } from 'react';
import {
  Eye, FileText, ScanLine, ZoomIn, ZoomOut, RotateCw, Sparkles, Maximize2, Minimize2, X, Lock
} from 'lucide-react';
import { SurfaceFlowConnector } from '../dag/SurfaceFlowConnector';

export interface InlineInspectLine {
  line_number: number;
  gutter_number?: number;
  text: string;
  confidence?: number;
  is_blank?: boolean;
  blank_locked?: boolean;
  ink_px?: number;
  status?: string;
  bbox?: { x: number; y: number; width: number; height: number } | number[];
  gutter_bbox?: { x: number; y: number; width: number; height: number } | number[];
}

export interface InlineInspectFrameData {
  image_id: string;
  project_id?: string;
  page_index?: number;
  is_cross_part?: boolean;
  image_url: string;
  image_width: number;
  image_height: number;
  top_line: number;
  bottom_line: number;
  lines: InlineInspectLine[];
  bounding_boxes?: any;
}

export interface InlineLoupeSnippet {
  frame_id?: string;
  global_md_line?: number;
  ink_pixels?: number;
  blank_locked?: boolean;
  current_ocr_text?: string;
  rapidocr_text?: string;
  re_transcribed_text?: string;
  cropped_data_url?: string;
}

export interface InlineMdAndScanSplitPanelProps {
  apiBase: string;
  projectId: string;
  isActive?: boolean;
  frameId: string;
  gutterLine: number;
  bundleLine: number;
  partNumber?: number;
  filePath?: string;
  fileLine?: number | null;
  /** Optional current VFS line text for instant inline raw-MD vs VFS comparison */
  vfsLineText?: string | null;
  /** Optional mapping from gutter/part line number -> VFS file line number for row badges */
  gutterToFileLineMap?: Map<number, number>;
  /** Optional pre-fetched loupe crop data from parent AnalyzerSandbox */
  loupeData?: InlineLoupeSnippet | null;
  isLoadingLoupe?: boolean;
  /** Height in pixels (resizable) */
  heightPx: number;
  onChangeHeightPx: (nextH: number) => void;
  scanViewMode: 'context' | 'full';
  onChangeScanViewMode: (mode: 'context' | 'full') => void;
  onSelectGutterLine?: (gutterLine: number, frameId: string) => void;
  onReOcrCrop?: () => void;
  onApplyReOcrPatch?: () => void;
  canApplyReOcrPatch?: boolean;
  onJumpToOcrInspector?: () => void;
  onClose: () => void;
}

const MAX_INSPECT_CACHE = 40;
const inspectFrameMemoryCache = new Map<string, InlineInspectFrameData>();

function getCachedFrameInspect(key: string): InlineInspectFrameData | null {
  const hit = inspectFrameMemoryCache.get(key);
  if (!hit) return null;
  inspectFrameMemoryCache.delete(key);
  inspectFrameMemoryCache.set(key, hit);
  return hit;
}

function setCachedFrameInspect(key: string, data: InlineInspectFrameData): void {
  inspectFrameMemoryCache.delete(key);
  inspectFrameMemoryCache.set(key, data);
  while (inspectFrameMemoryCache.size > MAX_INSPECT_CACHE) {
    const oldest = inspectFrameMemoryCache.keys().next().value;
    if (!oldest) break;
    inspectFrameMemoryCache.delete(oldest);
  }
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

export const InlineMdAndScanSplitPanel: React.FC<InlineMdAndScanSplitPanelProps> = React.memo(({
  apiBase,
  projectId,
  isActive = true,
  frameId,
  gutterLine,
  bundleLine,
  partNumber = 1,
  filePath = '',
  fileLine = null,
  vfsLineText = null,
  gutterToFileLineMap,
  loupeData = null,
  isLoadingLoupe = false,
  heightPx,
  onChangeHeightPx,
  scanViewMode,
  onChangeScanViewMode,
  onSelectGutterLine,
  onReOcrCrop,
  onApplyReOcrPatch,
  canApplyReOcrPatch = false,
  onJumpToOcrInspector,
  onClose,
}) => {
  const effectiveFrameId = frameId || loupeData?.frame_id || '';
  const cacheKey = effectiveFrameId ? `${apiBase}::${effectiveFrameId}` : '';

  const [inspectData, setInspectData] = useState<InlineInspectFrameData | null>(() =>
    cacheKey ? getCachedFrameInspect(cacheKey) : null
  );
  const [fallbackMdLines, setFallbackMdLines] = useState<InlineInspectLine[]>([]);
  const [isLoadingFrame, setIsLoadingFrame] = useState(false);
  const [scanZoom, setScanZoom] = useState<number>(1.35);
  const [isDraggingResize, setIsDraggingResize] = useState(false);

  const stageRef = useRef<HTMLDivElement>(null);
  const mdScrollRef = useRef<HTMLDivElement>(null);
  const scanScrollRef = useRef<HTMLDivElement>(null);

  const [beamCoords, setBeamCoords] = useState<{
    x1: number;
    y1: number;
    x2: number;
    y2: number;
    width: number;
    height: number;
  } | null>(null);

  // Fetch /api/ocr/inspect for the active frame (cached in LRU memory so intra-frame clicks are 0ms)
  useEffect(() => {
    if (!isActive) return;
    if (!effectiveFrameId) {
      setInspectData(null);
      return;
    }
    const cached = getCachedFrameInspect(cacheKey);
    if (cached) {
      setInspectData(cached);
      setIsLoadingFrame(false);
      return;
    }

    const controller = new AbortController();
    setIsLoadingFrame(true);
    fetch(`${apiBase}/api/ocr/inspect?image_id=${encodeURIComponent(effectiveFrameId)}`, {
      signal: controller.signal,
    })
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (controller.signal.aborted || !data) return;
        const parsed: InlineInspectFrameData = {
          image_id: data.image_id || effectiveFrameId,
          project_id: data.project_id || projectId,
          page_index: data.page_index,
          is_cross_part: Boolean(data.is_cross_part),
          image_url: data.image_url || `/api/frames/${encodeURIComponent(effectiveFrameId)}/image`,
          image_width: data.image_width || 1920,
          image_height: data.image_height || 1080,
          top_line: data.top_line || 1,
          bottom_line: data.bottom_line || 1,
          lines: Array.isArray(data.lines) ? data.lines : [],
          bounding_boxes: data.bounding_boxes || {},
        };
        setCachedFrameInspect(cacheKey, parsed);
        setInspectData(parsed);
      })
      .catch(() => {})
      .finally(() => {
        if (!controller.signal.aborted) setIsLoadingFrame(false);
      });

    return () => controller.abort();
  }, [apiBase, projectId, isActive, effectiveFrameId, cacheKey]);

  // Fallback: if we have a gutterLine/bundleLine without frame lines, fetch surrounding /api/document/lines
  useEffect(() => {
    if (!isActive || (inspectData && inspectData.lines.length > 0)) {
      setFallbackMdLines([]);
      return;
    }
    const anchor = gutterLine || bundleLine;
    if (!anchor || anchor <= 0) return;
    const fromLn = Math.max(1, anchor - 10);
    const toLn = anchor + 10;
    const controller = new AbortController();
    fetch(
      `${apiBase}/api/document/lines?from_line=${fromLn}&to_line=${toLn}&limit=30`,
      { signal: controller.signal }
    )
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!controller.signal.aborted && Array.isArray(data?.lines)) {
          setFallbackMdLines(
            data.lines.map((l: any) => ({
              line_number: Number(l.line_number),
              gutter_number: Number(l.gutter_number || l.line_number),
              text: String(l.text ?? ''),
              is_blank: Boolean(l.is_blank),
              status: l.status,
            }))
          );
        }
      })
      .catch(() => {});
    return () => controller.abort();
  }, [apiBase, isActive, inspectData, gutterLine, bundleLine]);

  const frameLines = useMemo<InlineInspectLine[]>(() => {
    const raw = inspectData?.lines?.length ? inspectData.lines : fallbackMdLines;
    const gBoxes = inspectData?.bounding_boxes?.gutter_boxes || {};
    const cBoxes = inspectData?.bounding_boxes?.code_boxes || {};
    return raw.map((l) => ({
      ...l,
      gutter_bbox: l.gutter_bbox || gBoxes[l.line_number] || gBoxes[String(l.line_number)],
      bbox: l.bbox || cBoxes[l.line_number] || cBoxes[String(l.line_number)],
    }));
  }, [inspectData, fallbackMdLines]);

  const imgW = inspectData?.image_width || 1920;
  const imgH = inspectData?.image_height || 1080;
  const frameImgUrl = effectiveFrameId
    ? `${apiBase}/api/frames/${encodeURIComponent(effectiveFrameId)}/image`
    : '';

  const activeLineIndex = useMemo(() => {
    if (frameLines.length === 0) return -1;
    const exact = frameLines.findIndex((l) => l.line_number === gutterLine);
    if (exact >= 0) return exact;
    const byBundle = frameLines.findIndex((l) => l.line_number === bundleLine);
    return byBundle;
  }, [frameLines, gutterLine, bundleLine]);

  const activeInspectLine = activeLineIndex >= 0 ? frameLines[activeLineIndex] : null;
  const activeBox = useMemo(() => {
    if (!activeInspectLine) return null;
    return normalizeBox(activeInspectLine.bbox, Math.max(0, activeLineIndex), imgW, imgH);
  }, [activeInspectLine, activeLineIndex, imgW, imgH]);

  // Compute live SVG connector beam from active Reproduced Markdown row -> active Scanned Line Y-band
  const recomputeBeam = useCallback(() => {
    if (!isActive) return;
    const stage = stageRef.current;
    const targetLn = activeInspectLine?.line_number ?? gutterLine;
    if (!stage || !targetLn) {
      setBeamCoords(null);
      return;
    }
    const mdRow = stage.querySelector(`[data-inline-md-line="${targetLn}"]`) as HTMLElement | null;
    const scanTarget = (
      stage.querySelector(`[data-inline-yband-line="${targetLn}"]`) ||
      stage.querySelector('[data-testid="inline-scanned-crop-strip"]')
    ) as Element | null;
    if (!mdRow || !scanTarget) {
      setBeamCoords(null);
      return;
    }
    const sRect = stage.getBoundingClientRect();
    const lRect = mdRow.getBoundingClientRect();
    const rRect = scanTarget.getBoundingClientRect();
    if (sRect.width <= 0 || lRect.height <= 0 || rRect.height <= 0) {
      setBeamCoords(null);
      return;
    }
    const lPane = mdScrollRef.current?.getBoundingClientRect();
    const rPane = scanScrollRef.current?.getBoundingClientRect();
    if (lPane && (lRect.bottom < lPane.top || lRect.top > lPane.bottom)) {
      setBeamCoords(null);
      return;
    }
    if (
      scanTarget.hasAttribute('data-inline-yband-line') &&
      rPane &&
      (rRect.bottom < rPane.top || rRect.top > rPane.bottom)
    ) {
      setBeamCoords(null);
      return;
    }
    setBeamCoords({
      x1: lRect.right - sRect.left - 2,
      y1: lRect.top + lRect.height * 0.5 - sRect.top,
      x2: rRect.left - sRect.left + 2,
      y2: rRect.top + rRect.height * 0.5 - sRect.top,
      width: sRect.width,
      height: sRect.height,
    });
  }, [isActive, activeInspectLine?.line_number, gutterLine]);

  // Center the active Reproduced Markdown row AND the active Scanned Line Y-band whenever selection changes
  useEffect(() => {
    if (!isActive) return;
    const targetLn = activeInspectLine?.line_number ?? gutterLine;
    if (!targetLn) return;

    const raf = window.requestAnimationFrame(() => {
      const mdContainer = mdScrollRef.current;
      if (mdContainer) {
        const mdRow = mdContainer.querySelector(`[data-inline-md-line="${targetLn}"]`) as HTMLElement | null;
        if (mdRow) {
          const cRect = mdContainer.getBoundingClientRect();
          const rRect = mdRow.getBoundingClientRect();
          const delta = rRect.top - cRect.top - (cRect.height - rRect.height) * 0.42;
          mdContainer.scrollTop = Math.max(0, mdContainer.scrollTop + delta);
        }
      }

      const scanContainer = scanScrollRef.current;
      if (scanContainer && activeBox && scanViewMode === 'context') {
        const yband = scanContainer.querySelector(`[data-inline-yband-line="${targetLn}"]`) as Element | null;
        if (yband) {
          const cRect = scanContainer.getBoundingClientRect();
          const bRect = yband.getBoundingClientRect();
          if (bRect.height > 0) {
            const deltaY = bRect.top - cRect.top - (cRect.height - bRect.height) * 0.45;
            scanContainer.scrollTop = Math.max(0, scanContainer.scrollTop + deltaY);
          }
        }
      }
      window.requestAnimationFrame(recomputeBeam);
    });
    return () => window.cancelAnimationFrame(raf);
  }, [isActive, activeInspectLine?.line_number, gutterLine, activeBox, scanViewMode, scanZoom, inspectData, recomputeBeam]);

  useEffect(() => {
    if (!isActive) return;
    const raf = window.requestAnimationFrame(recomputeBeam);
    const onResize = () => window.requestAnimationFrame(recomputeBeam);
    window.addEventListener('resize', onResize);
    return () => {
      window.cancelAnimationFrame(raf);
      window.removeEventListener('resize', onResize);
    };
  }, [isActive, recomputeBeam, heightPx, scanZoom, scanViewMode, loupeData?.cropped_data_url]);

  // Top edge vertical resize handle
  const handleResizeMouseDown = (e: React.MouseEvent) => {
    e.preventDefault();
    setIsDraggingResize(true);
    const startY = e.clientY;
    const startH = heightPx;
    const onMove = (m: MouseEvent) => {
      const deltaY = startY - m.clientY;
      onChangeHeightPx(Math.max(170, Math.min(480, Math.round(startH + deltaY))));
    };
    const onUp = () => {
      setIsDraggingResize(false);
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
    };
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
  };

  const shortFile = filePath ? filePath.split('/').pop() || filePath : '';
  const rawMdActiveText = activeInspectLine?.text ?? loupeData?.current_ocr_text ?? '';
  const hasVfsDiff =
    vfsLineText !== null &&
    vfsLineText !== undefined &&
    rawMdActiveText !== '' &&
    vfsLineText !== rawMdActiveText;

  const spriteBgPosY = activeBox
    ? Math.max(0, Math.min(100, (activeBox.y / Math.max(1, imgH - activeBox.height)) * 100))
    : 50;

  return (
    <section
      className="inline-md-scan-dock"
      data-testid="inline-md-scan-panel"
      style={{ height: `${heightPx}px`, flexShrink: 0 }}
    >
      {/* Top Drag Resize Bar */}
      <div
        className={`inline-md-scan-resizer ${isDraggingResize ? 'dragging' : ''}`}
        onMouseDown={handleResizeMouseDown}
        title="Drag to resize Reproduced Markdown & Scanned Line viewer"
      >
        <div className="inline-md-scan-resizer-pill" />
      </div>

      {/* Compact Unified Header */}
      <div className="inline-md-scan-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0, flexWrap: 'wrap' }}>
          <span className="inline-md-scan-title">
            <FileText size={11} color="#38bdf8" />
            <span>Reproduced MD</span>
            <span style={{ color: '#00ff9d' }}>↔</span>
            <ScanLine size={11} color="#00ff9d" />
            <span>Scanned Line</span>
          </span>
          <span className="ocr-lineage-pill bundle">
            P{partNumber}:G{gutterLine || bundleLine}
            {shortFile && fileLine ? ` · ${shortFile}:${fileLine}` : ''}
            {bundleLine > 0 && bundleLine !== gutterLine ? ` · Bundle L${bundleLine}` : ''}
          </span>
          {effectiveFrameId && (
            <span
              style={{
                fontSize: '10px',
                fontFamily: 'var(--font-mono)',
                color: '#8b949e',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}
              title={effectiveFrameId}
            >
              {inspectData?.page_index ? `Pg ${inspectData.page_index} · ` : ''}
              <strong style={{ color: '#58a6ff' }}>{effectiveFrameId}</strong>
              {inspectData ? ` (Ln ${inspectData.top_line}–${inspectData.bottom_line})` : ''}
            </span>
          )}
          {(isLoadingFrame || isLoadingLoupe) && <RotateCw size={11} className="spin" color="#38bdf8" />}
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '5px', flexShrink: 0 }}>
          <div className="ocr-seg-control" style={{ height: '21px' }}>
            <button
              type="button"
              className={`ocr-seg-btn ${scanViewMode === 'context' ? 'active' : ''}`}
              onClick={() => onChangeScanViewMode('context')}
              style={{ padding: '1px 6px', fontSize: '9.5px' }}
              title="Zoomed focus around the active scanned line Y-band"
              data-testid="inline-scan-mode-context"
            >
              <Maximize2 size={9} />
              <span>Focused Line</span>
            </button>
            <button
              type="button"
              className={`ocr-seg-btn ${scanViewMode === 'full' ? 'active' : ''}`}
              onClick={() => onChangeScanViewMode('full')}
              style={{ padding: '1px 6px', fontSize: '9.5px' }}
              title="Fit full scanned screenshot frame"
              data-testid="inline-scan-mode-full"
            >
              <Minimize2 size={9} />
              <span>Full Frame</span>
            </button>
          </div>

          {scanViewMode === 'context' && (
            <div style={{ display: 'inline-flex', alignItems: 'center', gap: '2px' }}>
              <button
                type="button"
                className="btn btn-sm btn-outline"
                style={{ padding: '1px 4px' }}
                onClick={() => setScanZoom((z) => Math.max(0.85, Number((z - 0.25).toFixed(2))))}
                title="Zoom Out Scanned Frame"
              >
                <ZoomOut size={10} />
              </button>
              <span style={{ fontSize: '9.5px', fontFamily: 'var(--font-mono)', color: '#8b949e', minWidth: '32px', textAlign: 'center' }}>
                {Math.round(scanZoom * 100)}%
              </span>
              <button
                type="button"
                className="btn btn-sm btn-outline"
                style={{ padding: '1px 4px' }}
                onClick={() => setScanZoom((z) => Math.min(2.6, Number((z + 0.25).toFixed(2))))}
                title="Zoom In Scanned Frame"
              >
                <ZoomIn size={10} />
              </button>
            </div>
          )}

          {onReOcrCrop && (
            <button
              type="button"
              className="btn btn-sm btn-outline"
              onClick={onReOcrCrop}
              disabled={isLoadingLoupe}
              style={{ padding: '1px 6px', fontSize: '9.5px', color: '#58a6ff', borderColor: '#58a6ff44' }}
              title="Re-OCR cropped scanned line strip"
            >
              <RotateCw size={9} className={isLoadingLoupe ? 'spin' : ''} />
              <span>Re-OCR</span>
            </button>
          )}

          {canApplyReOcrPatch && onApplyReOcrPatch && (
            <button
              type="button"
              className="btn btn-sm btn-primary"
              onClick={onApplyReOcrPatch}
              style={{ padding: '1px 6px', fontSize: '9.5px' }}
              title="Apply Re-OCR patch to VFS line"
            >
              <Sparkles size={9} />
              <span>Apply Patch</span>
            </button>
          )}

          {onJumpToOcrInspector && (
            <SurfaceFlowConnector
              variant="surface-jump"
              fromLabel={`G${gutterLine || bundleLine}`}
              toLabel="Full OCR"
              accentColor="#00ff9d"
              isActive={true}
              onClick={onJumpToOcrInspector}
              title="Open this exact frame & line in full OCR Line Inspector tab"
            />
          )}

          <button
            type="button"
            className="btn btn-sm btn-outline"
            onClick={onClose}
            style={{ padding: '1px 4px' }}
            title="Hide inline Reproduced MD & Scanned Line viewer"
            data-testid="inline-md-scan-close-btn"
          >
            <X size={11} />
          </button>
        </div>
      </div>

      {/* Split Stage: Left = Reproduced Markdown Window | Right = Magnified Scanned Strip + Source Frame Y-Band */}
      <div ref={stageRef} className="inline-md-scan-stage">
        {/* LEFT COLUMN: Reproduced Markdown Lines */}
        <div className="inline-md-scan-col left">
          <div className="inline-md-scan-subhead">
            <span>Reproduced Markdown (Raw Captured Lines {inspectData ? `G${inspectData.top_line}–G${inspectData.bottom_line}` : ''})</span>
            {hasVfsDiff && (
              <span className="dag-phase-telemetry-chip amber" style={{ fontSize: '8.5px', padding: '0 4px' }}>
                DIFF VS VFS
              </span>
            )}
          </div>

          <div
            ref={mdScrollRef}
            className="inline-md-scan-scroll"
            onScroll={() => window.requestAnimationFrame(recomputeBeam)}
            data-testid="inline-reproduced-md-list"
          >
            {frameLines.length === 0 ? (
              <div className="inline-md-scan-empty">
                {isLoadingFrame ? 'Loading reproduced markdown lines...' : 'Select a line to inspect reproduced markdown.'}
              </div>
            ) : (
              frameLines.map((lnItem) => {
                const ln = lnItem.line_number;
                const isSelected = ln === (activeInspectLine?.line_number ?? gutterLine);
                const mappedFileLn = gutterToFileLineMap?.get(ln);
                const isTag =
                  (lnItem.text || '').includes('CODESCAN_FILE_START') ||
                  (lnItem.text || '').includes('CODESCAN_FILE_END');
                const isFence = (lnItem.text || '').trim().startsWith('```');

                return (
                  <div
                    key={ln}
                    data-inline-md-line={ln}
                    className={`inline-md-row ${isSelected ? 'selected' : ''} ${isTag ? 'is-tag' : isFence ? 'is-fence' : ''}`}
                    onClick={() => onSelectGutterLine?.(ln, effectiveFrameId)}
                    title={`Click to focus Scanned Line G${ln}${mappedFileLn ? ` (File Ln ${mappedFileLn})` : ''}`}
                  >
                    <span className="inline-md-gutter">G{lnItem.gutter_number || ln}</span>
                    <span className="inline-md-fileln">
                      {mappedFileLn ? `F${mappedFileLn}` : isTag ? 'TAG' : '—'}
                    </span>
                    <span className="inline-md-code">
                      {lnItem.text || (
                        <span style={{ color: '#484f58', fontStyle: 'italic' }}>
                          {lnItem.blank_locked ? '(blank-locked)' : '(blank)'}
                        </span>
                      )}
                    </span>
                    {lnItem.blank_locked && <Lock size={9} color="#58a6ff" style={{ flexShrink: 0 }} />}
                  </div>
                );
              })
            )}
          </div>

          {hasVfsDiff && (
            <div className="inline-md-vfs-compare-bar" data-testid="inline-md-vfs-diff-bar">
              <div>
                <span className="diff-tag raw">MD RAW</span>
                <code>{rawMdActiveText}</code>
              </div>
              <div>
                <span className="diff-tag vfs">VFS</span>
                <code>{vfsLineText}</code>
              </div>
            </div>
          )}
        </div>

        {/* Center Beam Gap */}
        <div className="inline-md-scan-gap" aria-hidden="true" />

        {/* RIGHT COLUMN: Magnified Scanned Line Strip + Interactive Source Frame with Y-Bands */}
        <div className="inline-md-scan-col right">
          {/* Top Magnified Scanned Line Strip */}
          <div className="inline-scanned-strip-bar" data-testid="inline-scanned-crop-strip">
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0, flex: 1 }}>
              <span className="inline-scan-pill">
                <Eye size={9} />
                <span>SCANNED G{gutterLine || bundleLine}</span>
              </span>
              {loupeData?.cropped_data_url ? (
                <img
                  src={loupeData.cropped_data_url}
                  alt={`Scanned line G${gutterLine || bundleLine}`}
                  className="inline-scanned-crop-img"
                />
              ) : frameImgUrl && activeBox ? (
                <div
                  className="inline-scanned-crop-sprite"
                  style={{
                    backgroundImage: `url("${frameImgUrl}")`,
                    backgroundSize: '900px auto',
                    backgroundPosition: `2% ${spriteBgPosY.toFixed(2)}%`,
                  }}
                  title={`Source frame Y-band [${activeBox.y}..${activeBox.y + activeBox.height}px]`}
                />
              ) : (
                <span style={{ fontSize: '10px', color: '#8b949e', fontFamily: 'var(--font-mono)' }}>
                  No frame image available for this line
                </span>
              )}
            </div>
            {(loupeData?.rapidocr_text || loupeData?.ink_pixels !== undefined) && (
              <div className="inline-scan-ocr-meta">
                {loupeData?.ink_pixels !== undefined && <span>Ink {loupeData.ink_pixels}px</span>}
                {loupeData?.rapidocr_text && (
                  <code title={`RapidOCR 2x: ${loupeData.rapidocr_text}`}>
                    2x: {loupeData.rapidocr_text}
                  </code>
                )}
              </div>
            )}
          </div>

          {/* Interactive Scanned Frame Canvas with Y-Band Overlays */}
          <div
            ref={scanScrollRef}
            className="inline-scanned-frame-scroll"
            onScroll={() => window.requestAnimationFrame(recomputeBeam)}
            data-testid="inline-scanned-frame-canvas"
          >
            {!frameImgUrl ? (
              <div className="inline-md-scan-empty">No scanned frame linked to this line.</div>
            ) : (
              <div
                className="inline-scanned-img-wrap"
                style={{
                  width: scanViewMode === 'full' ? '100%' : `${Math.round(100 * scanZoom)}%`,
                  maxWidth: scanViewMode === 'full' ? '100%' : 'none',
                }}
              >
                <img
                  src={frameImgUrl}
                  alt={effectiveFrameId}
                  onLoad={() => window.requestAnimationFrame(recomputeBeam)}
                  style={{ width: '100%', height: 'auto', display: 'block' }}
                />
                {frameLines.length > 0 && (
                  <svg
                    className="bbox-svg-overlay"
                    viewBox={`0 0 ${imgW} ${imgH}`}
                    preserveAspectRatio="none"
                    style={{ pointerEvents: 'auto' }}
                  >
                    {frameLines.map((lnItem, idx) => {
                      const cbox = normalizeBox(lnItem.bbox, idx, imgW, imgH);
                      const gbox = normalizeBox(
                        lnItem.gutter_bbox || { x: 8, y: cbox.y, width: 78, height: cbox.height },
                        idx,
                        imgW,
                        imgH
                      );
                      const isSel = lnItem.line_number === (activeInspectLine?.line_number ?? gutterLine);
                      return (
                        <g
                          key={lnItem.line_number}
                          style={{ cursor: 'pointer' }}
                          onClick={() => onSelectGutterLine?.(lnItem.line_number, effectiveFrameId)}
                        >
                          <rect
                            x={gbox.x}
                            y={cbox.y}
                            width={gbox.width}
                            height={cbox.height}
                            fill={isSel ? 'rgba(0, 255, 157, 0.28)' : 'rgba(88, 166, 255, 0.08)'}
                            stroke={isSel ? '#00ff9d' : 'rgba(88, 166, 255, 0.3)'}
                            strokeWidth={isSel ? 2.5 : 1}
                          />
                          <rect
                            data-inline-yband-line={lnItem.line_number}
                            x={cbox.x}
                            y={cbox.y}
                            width={cbox.width}
                            height={cbox.height}
                            fill={isSel ? 'rgba(0, 255, 157, 0.2)' : 'rgba(0, 255, 157, 0.025)'}
                            stroke={isSel ? '#00ff9d' : 'rgba(0, 255, 157, 0.28)'}
                            strokeWidth={isSel ? 2.5 : 1}
                          />
                          {isSel && (
                            <text
                              x={Math.max(4, gbox.x + 4)}
                              y={cbox.y + Math.min(16, cbox.height - 3)}
                              fill="#00ff9d"
                              fontSize="13"
                              fontFamily="JetBrains Mono, monospace"
                              fontWeight="bold"
                            >
                              L{lnItem.line_number}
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
        </div>

        {/* Glowing SVG Overlay Beam connecting Reproduced MD Row <-> Scanned Line Y-Band */}
        {beamCoords && beamCoords.width > 0 && beamCoords.height > 0 && (
          <svg
            className="ocr-overlay-beam-svg"
            data-testid="inline-md-to-scan-beam"
            width={beamCoords.width}
            height={beamCoords.height}
            viewBox={`0 0 ${beamCoords.width} ${beamCoords.height}`}
          >
            <path
              d={`M ${beamCoords.x1} ${beamCoords.y1} C ${beamCoords.x1 + 22} ${beamCoords.y1}, ${beamCoords.x2 - 22} ${beamCoords.y2}, ${beamCoords.x2} ${beamCoords.y2}`}
              fill="none"
              stroke="#00ff9d"
              strokeWidth="5"
              strokeOpacity="0.24"
            />
            <path
              d={`M ${beamCoords.x1} ${beamCoords.y1} C ${beamCoords.x1 + 22} ${beamCoords.y1}, ${beamCoords.x2 - 22} ${beamCoords.y2}, ${beamCoords.x2} ${beamCoords.y2}`}
              fill="none"
              stroke="#22ff88"
              strokeWidth="2"
            />
            <circle cx={beamCoords.x1} cy={beamCoords.y1} r="3.5" fill="#0d1117" stroke="#22ff88" strokeWidth="2" />
            <circle cx={beamCoords.x2} cy={beamCoords.y2} r="3.5" fill="#22ff88" stroke="#0d1117" strokeWidth="1.5" />
          </svg>
        )}
      </div>
    </section>
  );
});
InlineMdAndScanSplitPanel.displayName = 'InlineMdAndScanSplitPanel';

export default InlineMdAndScanSplitPanel;
