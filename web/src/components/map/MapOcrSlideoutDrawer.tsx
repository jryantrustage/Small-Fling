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
  Copy,
  Cpu,
  Download,
  FileJson,
  FileText,
  Layers,
  Maximize2,
  Minimize2,
  RefreshCw,
  Search,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import type { BundleMapArtifact, BundleMapFrame, BundleMapOcrLine } from '../../types';
import { formatBytesCompact } from '../../utils/formatters';
import { startDrag } from '../../utils/apiClient';
import {
  classifyMapOcrLineKind,
  computeFrameGapIndices,
  isOcrLineInFrame,
  resolveImageSrc,
  triggerTextDownload,
  type MapDrawerViewMode,
} from './mapArtifactUtils';

const DRAWER_WIDTH_STORAGE_KEY = 'rehydrate_map_slideout_width_v1';
const MAX_RENDER_OCR_LINES = 800;

export interface MapOcrSlideoutDrawerProps {
  apiBase: string;
  bundleId: string;
  bundleName: string;
  mapFileName: string;
  /** Shared cached artifact (if already fetched by SidebarBundleMapSection) */
  artifact: BundleMapArtifact | null;
  selectedFrameIndex: number;
  targetPageIndex?: number;
  targetLineNumber?: number;
  navigationNonce?: number;
  viewMode: MapDrawerViewMode;
  leftOffsetPx: number;
  onChangeFrameIndex: (nextIdx: number) => void;
  onChangeViewMode: (mode: MapDrawerViewMode) => void;
  onArtifactChange: (bundleId: string, artifact: BundleMapArtifact) => void;
  onClose: () => void;
}

export const MapOcrSlideoutDrawer: React.FC<MapOcrSlideoutDrawerProps> = ({
  apiBase,
  bundleId,
  bundleName,
  mapFileName,
  artifact,
  selectedFrameIndex,
  targetPageIndex,
  targetLineNumber,
  navigationNonce,
  viewMode,
  leftOffsetPx,
  onChangeFrameIndex,
  onChangeViewMode,
  onArtifactChange,
  onClose,
}) => {
  const [loading, setLoading] = useState(!artifact);
  const [error, setError] = useState<string | null>(null);
  const [reocring, setReocring] = useState(false);

  const [isMaximized, setIsMaximized] = useState(false);
  const [drawerWidth, setDrawerWidth] = useState<number>(() => {
    try {
      const saved = Number(localStorage.getItem(DRAWER_WIDTH_STORAGE_KEY));
      if (Number.isFinite(saved) && saved >= 460 && saved <= 1400) return saved;
    } catch {}
    return 780;
  });
  const [isResizing, setIsResizing] = useState(false);

  const [zoomed, setZoomed] = useState(false);
  const [imgStage, setImgStage] = useState<'full' | 'thumb' | 'error'>('full');
  const [imgRetryNonce, setImgRetryNonce] = useState(0);
  const [onlySelectedFrameLines, setOnlySelectedFrameLines] = useState(false);
  const [ocrSearch, setOcrSearch] = useState('');
  const [ocrWindowStart, setOcrWindowStart] = useState(0);
  const [jsonSearch, setJsonSearch] = useState('');
  const [copiedJson, setCopiedJson] = useState(false);

  const ocrListRef = useRef<HTMLDivElement | null>(null);
  const refetchedEmptyFramesRef = useRef<string>('');
  const refetchedEmptyJsonKeyRef = useRef<string>('');
  const viewModeRef = useRef<MapDrawerViewMode>(viewMode);
  const lastNavAppliedRef = useRef<string>('');
  const [highlightedLineNumber, setHighlightedLineNumber] = useState<number | null>(null);

  useEffect(() => {
    viewModeRef.current = viewMode;
  }, [viewMode]);

  const fetchMapArtifact = useCallback(async (viewBucketOverride?: 'json' | 'other') => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams();
      if (bundleName) qs.set('bundle_name', bundleName);
      if (mapFileName) qs.set('map_file_name', mapFileName);
      const url = `${apiBase}/api/projects/bundle/${encodeURIComponent(bundleId)}/map${qs.toString() ? `?${qs.toString()}` : ''}`;
      const res = await fetch(url);
      if (!res.ok) throw new Error(`HTTP ${res.status}: Failed to load bundle map`);
      const data: BundleMapArtifact = await res.json();
      const respHasJson = Boolean(
        data?.recreated_map_json && Object.keys(data.recreated_map_json).length > 0
      );
      const respParseMode = String(data?.parse_mode || '').toLowerCase();
      const respStitchedLines = Number(
        data?.totals?.stitched_lines_count ?? data?.ocr_map_lines?.length ?? 0
      );
      const viewBucket = viewBucketOverride ?? (viewModeRef.current === 'image_json' ? 'json' : 'other');
      if (!respHasJson) {
        refetchedEmptyJsonKeyRef.current = `${bundleId}:${respParseMode}:${respStitchedLines}:${viewBucket}`;
      } else {
        refetchedEmptyJsonKeyRef.current = '';
      }
      if (!data?.map_frames || data.map_frames.length === 0) {
        refetchedEmptyFramesRef.current = bundleId;
      }
      onArtifactChange(bundleId, data);
    } catch (e: any) {
      setError(e?.message || 'Failed to load bundle map');
    } finally {
      setLoading(false);
    }
  }, [apiBase, bundleId, bundleName, mapFileName, onArtifactChange]);

  useEffect(() => {
    const emptyFrames = !artifact?.map_frames || artifact.map_frames.length === 0;
    const hasJson = Boolean(
      artifact?.recreated_map_json && Object.keys(artifact.recreated_map_json).length > 0
    );
    const parseModeNorm = String(artifact?.parse_mode || '').toLowerCase();
    const isPendingParseMode =
      parseModeNorm === 'capturing_live' ||
      parseModeNorm === 'captured_pending_ocr' ||
      parseModeNorm === 'frames_only';
    const stitchedLinesCount = Number(
      artifact?.totals?.stitched_lines_count ?? artifact?.ocr_map_lines?.length ?? 0
    );
    const viewBucket: 'json' | 'other' = viewMode === 'image_json' ? 'json' : 'other';
    const emptyJsonKey = `${bundleId}:${parseModeNorm}:${stitchedLinesCount}:${viewBucket}`;

    if (!artifact || artifact.bundle_id !== bundleId) {
      void fetchMapArtifact(viewBucket);
    } else if (emptyFrames && refetchedEmptyFramesRef.current !== bundleId) {
      refetchedEmptyFramesRef.current = bundleId;
      if (!hasJson) {
        refetchedEmptyJsonKeyRef.current = emptyJsonKey;
      }
      void fetchMapArtifact(viewBucket);
    } else if (
      !hasJson &&
      (!isPendingParseMode || viewMode === 'image_json') &&
      refetchedEmptyJsonKeyRef.current !== emptyJsonKey
    ) {
      refetchedEmptyJsonKeyRef.current = emptyJsonKey;
      void fetchMapArtifact(viewBucket);
    } else {
      if (hasJson) {
        refetchedEmptyJsonKeyRef.current = '';
      }
      setLoading(false);
    }
  }, [artifact, bundleId, viewMode, fetchMapArtifact]);

  // Escape exits maximize first, then closes the slide-out drawer cleanly
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        if (isMaximized) setIsMaximized(false);
        else onClose();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isMaximized, onClose]);

  const handleResizeMouseDown = (e: React.MouseEvent) => {
    if (isMaximized) return;
    e.preventDefault();
    setIsResizing(true);
    const startX = e.clientX;
    const startW = drawerWidth;
    let latestW = startW;
    const maxW = Math.max(540, window.innerWidth - leftOffsetPx - 48);
    startDrag(
      (m) => {
        latestW = Math.max(460, Math.min(maxW, Math.round(startW + (m.clientX - startX))));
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

  const handleReocrFromDrawer = async () => {
    if (reocring) return;
    setReocring(true);
    setError(null);
    try {
      const res = await fetch(`${apiBase}/api/projects/bundle/${encodeURIComponent(bundleId)}/map/reocr`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          bundle_name: bundleName || artifact?.bundle_name || '',
          map_file_name: mapFileName || artifact?.map_file_name || '',
          hydrate_sqlite: true,
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}: Re-OCR failed`);
      const data = await res.json();
      if (data?.artifact) onArtifactChange(bundleId, data.artifact as BundleMapArtifact);
      else await fetchMapArtifact();
    } catch (e: any) {
      setError(e?.message || 'Re-OCR failed');
    } finally {
      setReocring(false);
    }
  };

  const mapFrames: BundleMapFrame[] = artifact?.map_frames || [];
  const clampedIdx = mapFrames.length > 0 ? Math.max(0, Math.min(selectedFrameIndex, mapFrames.length - 1)) : 0;
  const activeFrame: BundleMapFrame | null = mapFrames.length > 0 ? mapFrames[clampedIdx] : null;
  useEffect(() => {
    setImgStage('full');
  }, [activeFrame?.frame_id, activeFrame?.captured_at]);
  const frameGapIndices = useMemo(() => computeFrameGapIndices(mapFrames), [mapFrames]);

  const ocrLines: BundleMapOcrLine[] = artifact?.ocr_map_lines || [];
  const filteredOcrLines = useMemo(() => {
    const q = ocrSearch.trim().toLowerCase();
    return ocrLines.filter((ln) => {
      if (onlySelectedFrameLines && activeFrame && !isOcrLineInFrame(ln, activeFrame)) {
        return false;
      }
      if (!q) return true;
      return String(ln.line_number).includes(q) || (ln.text || '').toLowerCase().includes(q);
    });
  }, [ocrLines, ocrSearch, onlySelectedFrameLines, activeFrame]);

  // Auto-select frame matching targetLineNumber (preferred) or targetPageIndex when opened from a stall alert
  useEffect(() => {
    if (!targetLineNumber && !targetPageIndex) {
      return;
    }
    if (!mapFrames.length) return;
    const navKey = `${bundleId}:${navigationNonce || 0}:${targetLineNumber || 0}:${targetPageIndex || 0}`;
    if (lastNavAppliedRef.current === navKey) return;

    let bestIdx = -1;
    if (targetLineNumber && targetLineNumber > 0) {
      const exactIdx = mapFrames.findIndex(
        (f) => f.top_line > 0 && f.bottom_line >= f.top_line && targetLineNumber >= f.top_line && targetLineNumber <= f.bottom_line
      );
      if (exactIdx >= 0) {
        bestIdx = exactIdx;
      } else {
        let bestDist = Number.POSITIVE_INFINITY;
        mapFrames.forEach((f, i) => {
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
    }
    if (bestIdx < 0 && targetPageIndex && targetPageIndex > 0) {
      const pgIdx = mapFrames.findIndex((f) => f.page_index === targetPageIndex);
      bestIdx = pgIdx >= 0 ? pgIdx : Math.max(0, Math.min(mapFrames.length - 1, targetPageIndex - 1));
    }
    if (bestIdx >= 0) {
      lastNavAppliedRef.current = navKey;
      setOnlySelectedFrameLines(false);
      setOcrSearch('');
      if (bestIdx !== clampedIdx) {
        onChangeFrameIndex(bestIdx);
      }
      setHighlightedLineNumber(targetLineNumber && targetLineNumber > 0 ? targetLineNumber : mapFrames[bestIdx]?.top_line || null);
    }
  }, [bundleId, mapFrames, targetLineNumber, targetPageIndex, navigationNonce, clampedIdx, onChangeFrameIndex]);

  // Auto-sync OCR line window whenever the selected map image or highlighted alert line changes
  useEffect(() => {
    if (onlySelectedFrameLines || ocrSearch.trim()) {
      setOcrWindowStart(0);
      return;
    }
    const targetIdx = highlightedLineNumber
      ? filteredOcrLines.findIndex((ln) => ln.line_number >= highlightedLineNumber)
      : activeFrame
      ? filteredOcrLines.findIndex(
          (ln) =>
            (activeFrame.frame_id && ln.frame_id === activeFrame.frame_id) ||
            (activeFrame.top_line > 0 && ln.line_number >= activeFrame.top_line)
        )
      : -1;
    if (targetIdx >= 0) {
      setOcrWindowStart(Math.max(0, targetIdx - 12));
      requestAnimationFrame(() => {
        if (ocrListRef.current && highlightedLineNumber) {
          const el = ocrListRef.current.querySelector(`[data-line-number="${highlightedLineNumber}"]`);
          if (el && typeof (el as HTMLElement).scrollIntoView === 'function') {
            (el as HTMLElement).scrollIntoView({ block: 'center', behavior: 'auto' });
          } else {
            ocrListRef.current.scrollTop = 0;
          }
        } else if (ocrListRef.current) {
          ocrListRef.current.scrollTop = 0;
        }
      });
    }
  }, [activeFrame?.frame_id, activeFrame?.top_line, highlightedLineNumber, onlySelectedFrameLines, ocrSearch, filteredOcrLines]);

  const visibleOcrLines = useMemo(
    () => filteredOcrLines.slice(ocrWindowStart, ocrWindowStart + MAX_RENDER_OCR_LINES),
    [filteredOcrLines, ocrWindowStart]
  );

  const recreatedMapJson = artifact?.recreated_map_json;
  const hasRecreatedJson = useMemo(
    () => Boolean(recreatedMapJson && Object.keys(recreatedMapJson).length > 0),
    [recreatedMapJson]
  );

  const recreatedJsonString = useMemo(() => {
    if (!hasRecreatedJson || !recreatedMapJson) return '{}';
    try {
      return JSON.stringify(recreatedMapJson, null, 2);
    } catch {
      return '{}';
    }
  }, [hasRecreatedJson, recreatedMapJson]);

  const jsonViewData = useMemo(() => {
    if (!hasRecreatedJson || recreatedJsonString === '{}') {
      return {
        lines: [] as Array<{ num: number; text: string }>,
        totalLines: 0,
        totalMatches: 0,
        truncated: false,
        isFiltered: false,
      };
    }
    const all = recreatedJsonString.split('\n');
    const totalLines = all.length;
    const q = jsonSearch.trim().toLowerCase();
    if (!q) {
      const limit = 1400;
      return {
        lines: all.slice(0, limit).map((text, idx) => ({ num: idx + 1, text })),
        totalLines,
        totalMatches: totalLines,
        truncated: totalLines > limit,
        isFiltered: false,
      };
    }
    const matched: Array<{ num: number; text: string }> = [];
    let totalMatches = 0;
    const limit = 700;
    for (let i = 0; i < all.length; i++) {
      if (all[i].toLowerCase().includes(q)) {
        totalMatches += 1;
        if (matched.length < limit) {
          matched.push({ num: i + 1, text: all[i] });
        }
      }
    }
    return {
      lines: matched,
      totalLines,
      totalMatches,
      truncated: totalMatches > limit,
      isFiltered: true,
    };
  }, [hasRecreatedJson, recreatedJsonString, jsonSearch]);
  const rawJsonLines = jsonViewData.lines;
  const isJsonEmpty = !hasRecreatedJson || recreatedJsonString === '{}';
  const parseModeLabel = artifact?.parse_mode || 'not_parsed';
  const isWaitingForPhase2Json =
    Boolean((artifact as any)?.live_capturing) ||
    artifact?.ocr_lines_source === 'pending_ocr' ||
    parseModeLabel === 'capturing_live' ||
    parseModeLabel === 'captured_pending_ocr';

  const handleClickOcrLine = (ln: BundleMapOcrLine) => {
    if (mapFrames.length === 0) return;
    let idx = -1;
    if (ln.frame_id) idx = mapFrames.findIndex((f) => f.frame_id === ln.frame_id);
    if (idx < 0 && ln.page_index && ln.page_index > 0) idx = mapFrames.findIndex((f) => f.page_index === ln.page_index);
    if (idx < 0 && ln.line_number > 0) {
      idx = mapFrames.findIndex(
        (f) => f.top_line > 0 && f.bottom_line >= f.top_line && ln.line_number >= f.top_line && ln.line_number <= f.bottom_line
      );
    }
    if (idx >= 0) onChangeFrameIndex(idx);
  };

  const displayMapName = artifact?.map_file_name || mapFileName || `${bundleName}_map.md`;
  const needsReocr = Boolean(artifact?.needs_reocr || artifact?.ocr_lines_source === 'unscanned_captures');

  const drawerStyle: React.CSSProperties = isMaximized
    ? { left: `${leftOffsetPx}px`, right: 0 }
    : {
        left: `${leftOffsetPx}px`,
        width: `min(${drawerWidth}px, calc(100% - ${leftOffsetPx + 12}px))`,
      };

  return (
    <section
      className={`map-ocr-slideout-drawer ${isMaximized ? 'is-maximized' : ''} ${isResizing ? 'is-resizing' : ''}`}
      data-testid="map-ocr-slideout-drawer"
      data-bundle-id={bundleId}
      data-maximized={isMaximized ? 'true' : 'false'}
      style={drawerStyle}
      aria-label={`Map Image & OCR Stitched Drawer for ${displayMapName}`}
    >
      {/* Top Drawer Bar */}
      <header className="map-drawer-header">
        <div className="map-drawer-title-group">
          <Layers size={14} color="#f59e0b" style={{ flexShrink: 0 }} />
          <span className="sidebar-map-badge">MAP</span>
          <span className="map-drawer-filename" data-testid="map-drawer-title" title={displayMapName}>
            {displayMapName}
          </span>
          {activeFrame && (
            <span className="map-drawer-page-pill" data-testid="map-drawer-page-pill">
              Pg {activeFrame.page_index}/{mapFrames.length}
              {activeFrame.top_line > 0 ? ` · L${activeFrame.top_line}–${activeFrame.bottom_line}` : ''}
            </span>
          )}
        </div>

        <div className="map-drawer-controls">
          <div className="map-drawer-mode-toggle" role="group" aria-label="Map drawer view">
            <button
              type="button"
              className={viewMode === 'image_ocr' ? 'active' : ''}
              data-testid="map-drawer-mode-image-ocr"
              onClick={() => onChangeViewMode('image_ocr')}
              title="Show Selected Map Image alongside OCR Stitched _map.md"
            >
              <Camera size={11} />
              <span>Image + OCR</span>
            </button>
            <button
              type="button"
              className={viewMode === 'image_json' ? 'active' : ''}
              data-testid="map-drawer-mode-image-json"
              onClick={() => onChangeViewMode('image_json')}
              title="Show Selected Map Image alongside Raw recreated map.json"
            >
              <FileJson size={11} />
              <span>Image + map.json</span>
            </button>
            <button
              type="button"
              className={viewMode === 'ocr_only' ? 'active' : ''}
              data-testid="map-drawer-mode-ocr-only"
              onClick={() => onChangeViewMode('ocr_only')}
              title="Show full-width Stitched OCR _map.md"
            >
              <Code2 size={11} />
              <span>OCR Only</span>
            </button>
          </div>

          <button
            type="button"
            className={`sw-tile-btn ${isMaximized ? 'active' : ''}`}
            data-testid="map-drawer-maximize-btn"
            onClick={() => setIsMaximized((m) => !m)}
            title={isMaximized ? 'Restore to slide-out drawer (Esc)' : 'Maximize drawer across workspace'}
            aria-label={isMaximized ? 'Restore slide-out drawer' : 'Maximize slide-out drawer'}
          >
            {isMaximized ? <Minimize2 size={12} /> : <Maximize2 size={12} />}
          </button>

          <button
            type="button"
            className="sw-tile-btn close"
            data-testid="map-drawer-close-btn"
            onClick={onClose}
            title="Close Map OCR Slide-Out Drawer (Esc)"
            aria-label="Close Map OCR Drawer"
          >
            <X size={12} />
          </button>
        </div>
      </header>

      {/* Drawer Content */}
      {loading && !artifact ? (
        <div className="bundle-map-loading-state">
          <RefreshCw size={16} className="spin" color="#f59e0b" />
          <span>Loading captured image &amp; stitched OCR for {displayMapName}...</span>
        </div>
      ) : error ? (
        <div className="bundle-map-error-state">
          <span>{error}</span>
          <button type="button" className="bundle-map-action-btn" onClick={() => void fetchMapArtifact()}>
            Retry
          </button>
        </div>
      ) : (
        <div className={`map-drawer-body mode-${viewMode}`}>
          {/* LEFT PANE: Selected Captured Map Image */}
          {viewMode !== 'ocr_only' && (
            <section className="map-drawer-pane pane-image" data-testid="map-drawer-image-pane">
              <div className="bundle-map-pane-header">
                <div className="bundle-map-pane-title">
                  <Camera size={13} color="#f59e0b" />
                  <span>Selected Map Capture ({mapFrames.length})</span>
                  {frameGapIndices.length > 0 && (
                    <button
                      type="button"
                      className="bundle-map-next-gap-btn"
                      onClick={() => {
                        const next = frameGapIndices.find((i) => i > clampedIdx) ?? frameGapIndices[0];
                        onChangeFrameIndex(next);
                      }}
                      title="Jump to next transition gap"
                    >
                      Next Gap →
                    </button>
                  )}
                </div>

                {mapFrames.length > 0 && (
                  <div className="bundle-map-frame-nav">
                    <button
                      type="button"
                      disabled={clampedIdx <= 0}
                      onClick={() => onChangeFrameIndex(0)}
                      title="First page"
                    >
                      <ChevronsLeft size={12} />
                    </button>
                    <button
                      type="button"
                      data-testid="map-drawer-prev-frame-btn"
                      disabled={clampedIdx <= 0}
                      onClick={() => onChangeFrameIndex(clampedIdx - 1)}
                      title="Previous page"
                    >
                      <ChevronLeft size={12} />
                    </button>
                    <span>
                      Pg {activeFrame?.page_index ?? clampedIdx + 1} / {mapFrames.length}
                    </span>
                    <button
                      type="button"
                      data-testid="map-drawer-next-frame-btn"
                      disabled={clampedIdx >= mapFrames.length - 1}
                      onClick={() => onChangeFrameIndex(clampedIdx + 1)}
                      title="Next page"
                    >
                      <ChevronRight size={12} />
                    </button>
                    <button
                      type="button"
                      disabled={clampedIdx >= mapFrames.length - 1}
                      onClick={() => onChangeFrameIndex(mapFrames.length - 1)}
                      title="Last page"
                    >
                      <ChevronsRight size={12} />
                    </button>
                    <button
                      type="button"
                      data-testid="map-drawer-zoom-btn"
                      onClick={() => setZoomed((z) => !z)}
                      title={zoomed ? 'Fit image' : 'Zoom image'}
                    >
                      {zoomed ? <ZoomOut size={12} /> : <ZoomIn size={12} />}
                    </button>
                  </div>
                )}
              </div>

              {!activeFrame ? (
                <div className="bundle-map-pane-empty">
                  <Camera size={22} color="#64748b" />
                  <p>No PNG screen captures recorded for this map snapshot yet.</p>
                </div>
              ) : (
                <div className="map-drawer-active-stage">
                  <div className="bundle-map-stage-meta">
                    <span className="stage-fid" title={activeFrame.filename}>
                      {activeFrame.filename}
                    </span>
                    <div className="stage-badges">
                      {activeFrame.top_line > 0 && (
                        <span className="stage-badge badge-lines">
                          L{activeFrame.top_line}–L{activeFrame.bottom_line}
                        </span>
                      )}
                      {activeFrame.has_codescan_map_start && <span className="stage-badge badge-start">MAP_START</span>}
                      {activeFrame.has_codescan_map_end && <span className="stage-badge badge-end">MAP_END</span>}
                      {activeFrame.file_size ? (
                        <span className="stage-badge">{formatBytesCompact(activeFrame.file_size)}</span>
                      ) : null}
                    </div>
                  </div>
                  <div className={`bundle-map-stage-img-wrap map-drawer-img-wrap ${zoomed ? 'zoomed' : ''}`}>
                    {imgStage === 'error' ? (
                      <div className="bundle-map-pane-empty" data-testid="map-drawer-image-error">
                        <Camera size={22} color="#f59e0b" />
                        <p>Map capture image could not be loaded.</p>
                        <button
                          type="button"
                          className="bundle-map-action-btn"
                          onClick={() => {
                            setImgStage('full');
                            setImgRetryNonce((n) => n + 1);
                          }}
                        >
                          Retry Image
                        </button>
                      </div>
                    ) : (
                      <img
                        key={`${activeFrame.frame_id}:${activeFrame.captured_at || activeFrame.file_size || ''}:${imgStage}:${imgRetryNonce}`}
                        src={resolveImageSrc(
                          apiBase,
                          imgStage === 'thumb' ? activeFrame.thumbnail_url || activeFrame.image_url : activeFrame.image_url,
                          activeFrame.captured_at || String(imgRetryNonce || '')
                        )}
                        alt={`Map capture page ${activeFrame.page_index}`}
                        data-testid="map-drawer-active-image"
                        className="bundle-map-stage-img"
                        onError={() => {
                          if (imgStage === 'full' && activeFrame.thumbnail_url) {
                            setImgStage('thumb');
                          } else {
                            setImgStage('error');
                          }
                        }}
                      />
                    )}
                  </div>
                </div>
              )}
            </section>
          )}

          {/* RIGHT PANE: Stitched OCR `_map.md` OR Raw `map.json` */}
          {viewMode === 'image_json' ? (
            <section className="map-drawer-pane pane-json" data-testid="map-drawer-raw-json-pane">
              <div className="bundle-map-pane-header">
                <div className="bundle-map-pane-title">
                  <FileJson size={13} color="#34d399" />
                  <span>
                    Recreated map.json
                    {!isJsonEmpty ? ` (${jsonViewData.totalLines.toLocaleString()} ln)` : ''}
                  </span>
                </div>
                <div className="map-drawer-json-actions">
                  <button
                    type="button"
                    className="smap-action-btn icon-only"
                    data-testid="map-drawer-json-refresh-btn"
                    onClick={() => void fetchMapArtifact()}
                    disabled={loading}
                    title="Refresh recreated map.json from server"
                    aria-label="Refresh recreated map.json"
                  >
                    <RefreshCw size={10} className={loading ? 'spin' : ''} />
                  </button>
                  <button
                    type="button"
                    className="smap-action-btn"
                    disabled={isJsonEmpty}
                    onClick={async () => {
                      if (isJsonEmpty) return;
                      try {
                        await navigator.clipboard.writeText(recreatedJsonString);
                        setCopiedJson(true);
                        window.setTimeout(() => setCopiedJson(false), 1800);
                      } catch {}
                    }}
                    title={isJsonEmpty ? 'map.json is not recreated yet' : 'Copy recreated map.json'}
                  >
                    {copiedJson ? <Check size={10} color="#34d399" /> : <Copy size={10} />}
                    <span>{copiedJson ? 'Copied' : 'Copy'}</span>
                  </button>
                  <button
                    type="button"
                    className="smap-action-btn"
                    disabled={isJsonEmpty}
                    onClick={() => {
                      if (isJsonEmpty) return;
                      triggerTextDownload(`${displayMapName.replace(/\.md$/i, '')}.json`, recreatedJsonString, 'application/json');
                    }}
                    title={isJsonEmpty ? 'map.json is not recreated yet' : 'Download map.json'}
                  >
                    <Download size={10} />
                    <span>Save</span>
                  </button>
                </div>
              </div>
              <div className="bundle-map-pane-search">
                <Search size={12} color="#64748b" />
                <input
                  type="text"
                  value={jsonSearch}
                  onChange={(e) => setJsonSearch(e.target.value)}
                  placeholder="Filter recreated map.json lines..."
                  data-testid="map-drawer-json-search"
                />
              </div>
              <div className="bundle-map-raw-json" data-testid="map-drawer-raw-json">
                {isJsonEmpty && loading ? (
                  <div className="bundle-map-reocr-banner" data-testid="map-drawer-json-loading-card">
                    <RefreshCw size={20} color="#38bdf8" className="spin" />
                    <strong>Loading recreated map.json...</strong>
                    <p>
                      Fetching the latest parsed <code>map.json</code> and stitched <code>_map.md</code> snapshot for{' '}
                      <code>{displayMapName}</code>.
                    </p>
                  </div>
                ) : isJsonEmpty && isWaitingForPhase2Json ? (
                  <div className="bundle-map-reocr-banner" data-testid="map-drawer-json-pending-card">
                    <RefreshCw size={20} color="#38bdf8" className="spin" />
                    <strong>Waiting for Phase 2 OCR &amp; JSON parse...</strong>
                    <p>
                      {(artifact as any)?.live_capturing || parseModeLabel === 'capturing_live'
                        ? `Capturing _map.md screenshots (${mapFrames.length} frames so far). `
                        : `${mapFrames.length} captured _map.md frames are queued for parallel OCR. `}
                      Recreated <code>map.json</code> will populate automatically once Phase 2 OCR &amp; JSON parsing
                      completes.
                    </p>
                    <button
                      type="button"
                      className="bundle-map-action-btn"
                      data-testid="map-drawer-json-recovery-refresh-btn"
                      onClick={() => void fetchMapArtifact()}
                      disabled={loading}
                    >
                      <RefreshCw size={12} className={loading ? 'spin' : ''} />
                      <span>Refresh map.json</span>
                    </button>
                  </div>
                ) : isJsonEmpty ? (
                  <div className="bundle-map-reocr-banner" data-testid="map-drawer-json-empty-card">
                    <AlertTriangle size={20} color="#f59e0b" />
                    <strong>
                      map.json has not been recreated yet (parse mode: {parseModeLabel})
                    </strong>
                    <p>
                      {artifact?.ocr_lines_source ? (
                        <>
                          OCR source: <code>{artifact.ocr_lines_source}</code>.{' '}
                        </>
                      ) : null}
                      Click refresh to pull the latest server snapshot
                      {mapFrames.length > 0 ? ', or run Re-OCR to rebuild map.json from captured screenshots.' : '.'}
                    </p>
                    <div
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        flexWrap: 'wrap',
                        gap: '8px',
                        marginTop: '4px',
                      }}
                    >
                      <button
                        type="button"
                        className="bundle-map-action-btn reocr-highlight"
                        data-testid="map-drawer-json-recovery-refresh-btn"
                        onClick={() => void fetchMapArtifact()}
                        disabled={loading}
                      >
                        <RefreshCw size={12} className={loading ? 'spin' : ''} />
                        <span>Refresh map.json</span>
                      </button>
                      {needsReocr && mapFrames.length > 0 && (
                        <button
                          type="button"
                          className="bundle-map-action-btn"
                          onClick={() => void handleReocrFromDrawer()}
                          disabled={reocring}
                        >
                          {reocring ? <RefreshCw size={12} className="spin" /> : <Cpu size={12} />}
                          <span>{reocring ? 'Re-OCR Running...' : 'Run Re-OCR'}</span>
                        </button>
                      )}
                    </div>
                  </div>
                ) : rawJsonLines.length === 0 ? (
                  <div className="bundle-map-pane-empty">
                    <Search size={18} color="#64748b" />
                    <p>No lines in map.json match &ldquo;{jsonSearch.trim()}&rdquo;.</p>
                  </div>
                ) : (
                  rawJsonLines.map((item) => (
                    <div key={`md_jln_${item.num}`} className="bundle-map-json-line">
                      <span className="ocr-ln-gutter">{item.num}</span>
                      <span className="ocr-ln-text">{item.text}</span>
                    </div>
                  ))
                )}
              </div>
              {!isJsonEmpty && jsonViewData.truncated && (
                <div
                  className="bundle-map-window-bar"
                  data-testid="map-drawer-json-truncated-footer"
                  style={{ borderBottom: 'none', borderTop: '1px solid #1b233c' }}
                >
                  <span>
                    {jsonViewData.isFiltered
                      ? `Showing first ${rawJsonLines.length.toLocaleString()} of ${jsonViewData.totalMatches.toLocaleString()} matching lines (${jsonViewData.totalLines.toLocaleString()} total JSON lines). Refine search or click Copy / Save for the complete file.`
                      : `Showing first ${rawJsonLines.length.toLocaleString()} of ${jsonViewData.totalLines.toLocaleString()} total JSON lines. Use search to filter or click Copy / Save for the complete file.`}
                  </span>
                </div>
              )}
            </section>
          ) : (
            <section className="map-drawer-pane pane-ocr" data-testid="map-drawer-ocr-pane">
              <div className="bundle-map-pane-header">
                <div className="bundle-map-pane-title">
                  <Code2 size={13} color="#38bdf8" />
                  <span>OCR Map &amp; Stitched _map.md ({filteredOcrLines.length.toLocaleString()} ln)</span>
                </div>
                <div className="bundle-map-ocr-tools">
                  {activeFrame && (
                    <label
                      className="bundle-map-checkbox-pill"
                      title="Filter stitched OCR lines to the currently selected map capture image"
                    >
                      <input
                        type="checkbox"
                        data-testid="map-drawer-only-active-page"
                        checked={onlySelectedFrameLines}
                        onChange={(e) => setOnlySelectedFrameLines(e.target.checked)}
                      />
                      <span>Pg {activeFrame.page_index} only</span>
                    </label>
                  )}
                </div>
              </div>

              <div className="bundle-map-pane-search">
                <Search size={12} color="#64748b" />
                <input
                  type="text"
                  value={ocrSearch}
                  onChange={(e) => {
                    setOcrSearch(e.target.value);
                    setOcrWindowStart(0);
                  }}
                  placeholder="Search stitched OCR _map.md lines..."
                  data-testid="map-drawer-ocr-search"
                />
                {artifact?.ocr_lines_source && (
                  <span className="ocr-source-pill" title="Source of stitched OCR lines">
                    {artifact.ocr_lines_source === 'captured_ocr'
                      ? 'LIVE OCR'
                      : artifact.ocr_lines_source === 'pending_ocr'
                      ? 'OCR PENDING'
                      : artifact.ocr_lines_source === 'blocked_by_gaps'
                      ? 'GAPS BLOCKED'
                      : artifact.ocr_lines_source === 'reconstructed_from_snapshot'
                      ? 'SNAPSHOT'
                      : artifact.ocr_lines_source.toUpperCase()}
                  </span>
                )}
              </div>

              {filteredOcrLines.length > MAX_RENDER_OCR_LINES && (
                <div className="bundle-map-window-bar">
                  <span>
                    Showing lines {ocrWindowStart + 1}–{Math.min(filteredOcrLines.length, ocrWindowStart + MAX_RENDER_OCR_LINES)} of{' '}
                    {filteredOcrLines.length.toLocaleString()}
                  </span>
                  <div style={{ display: 'inline-flex', gap: '4px' }}>
                    <button
                      type="button"
                      disabled={ocrWindowStart <= 0}
                      onClick={() => setOcrWindowStart((s) => Math.max(0, s - MAX_RENDER_OCR_LINES))}
                    >
                      Prev
                    </button>
                    <button
                      type="button"
                      disabled={ocrWindowStart + MAX_RENDER_OCR_LINES >= filteredOcrLines.length}
                      onClick={() => setOcrWindowStart((s) => s + MAX_RENDER_OCR_LINES)}
                    >
                      Next
                    </button>
                  </div>
                </div>
              )}

              <div className="bundle-map-ocr-lines" ref={ocrListRef} data-testid="map-drawer-ocr-lines">
                {visibleOcrLines.length === 0 && (artifact?.ocr_lines_source === 'pending_ocr' || (artifact as any)?.live_capturing) ? (
                  <div className="bundle-map-reocr-banner">
                    <RefreshCw size={20} color="#38bdf8" className="spin" />
                    <strong>
                      {(artifact as any)?.live_capturing
                        ? `Capturing _map.md Screenshots (${mapFrames.length} frames so far)...`
                        : `${mapFrames.length} Captured _map.md Frames — Parallel OCR Running...`}
                    </strong>
                    <p>
                      Real <code>_map.md</code> OCR lines and full <code>map.json</code> (including{' '}
                      <code>directoryStructure</code>, <code>totalLines</code>, and <code>totalChars</code>) will appear
                      here as soon as Phase 2 Parallel OCR completes.
                    </p>
                  </div>
                ) : needsReocr && visibleOcrLines.length === 0 ? (
                  <div className="bundle-map-reocr-banner">
                    <AlertTriangle size={20} color="#f59e0b" />
                    <strong>{mapFrames.length} Captured _map.md Screenshots Not Yet OCR-Stitched</strong>
                    <p>
                      Run the tuned precision <code>_map.md</code> OCR engine to extract all lines and rebuild{' '}
                      <code>map.json</code>.
                    </p>
                    <button
                      type="button"
                      className="bundle-map-action-btn reocr-highlight"
                      onClick={() => void handleReocrFromDrawer()}
                      disabled={reocring}
                    >
                      {reocring ? <RefreshCw size={12} className="spin" /> : <Cpu size={12} />}
                      <span>{reocring ? 'Re-OCR Running...' : 'Run Tuned _map.md Re-OCR'}</span>
                    </button>
                  </div>
                ) : visibleOcrLines.length === 0 ? (
                  <div className="bundle-map-pane-empty">
                    <FileText size={20} color="#64748b" />
                    <p>No stitched OCR lines available.</p>
                  </div>
                ) : (
                  visibleOcrLines.map((ln) => {
                    const inFrame = isOcrLineInFrame(ln, activeFrame);
                    const isAlertTargetLine = highlightedLineNumber != null && ln.line_number === highlightedLineNumber;
                    const kind = classifyMapOcrLineKind(ln.text);
                    return (
                      <div
                        key={`drawer_ocr_ln_${ln.line_number}`}
                        className={`bundle-map-ocr-row kind-${kind} ${inFrame ? 'in-active-frame' : ''} ${isAlertTargetLine ? 'alert-target-line' : ''}`}
                        data-testid="map-drawer-ocr-row"
                        data-line-number={ln.line_number}
                        data-in-active-frame={inFrame ? 'true' : 'false'}
                        data-alert-target={isAlertTargetLine ? 'true' : 'false'}
                        onClick={() => handleClickOcrLine(ln)}
                        style={
                          isAlertTargetLine
                            ? {
                                background: 'rgba(245, 158, 11, 0.22)',
                                borderLeft: '3px solid #f59e0b',
                                boxShadow: 'inset 0 0 0 1px rgba(245, 158, 11, 0.4)',
                              }
                            : undefined
                        }
                        title={
                          ln.frame_id
                            ? `Line ${ln.line_number} • Captured on Pg ${ln.page_index || '?'} (${ln.frame_id}) • Click to jump to image`
                            : `Line ${ln.line_number}`
                        }
                      >
                        <span className="ocr-ln-gutter">{ln.line_number}</span>
                        {ln.page_index ? (
                          <span className="ocr-ln-pg-pill">P{ln.page_index}</span>
                        ) : (
                          <span className="ocr-ln-pg-spacer" />
                        )}
                        <span className="ocr-ln-text">{ln.text || ' '}</span>
                      </div>
                    );
                  })
                )}
              </div>
            </section>
          )}
        </div>
      )}

      {/* Draggable Right Edge Width Resizer */}
      {!isMaximized && (
        <div
          className={`map-drawer-resizer ${isResizing ? 'dragging' : ''}`}
          data-testid="map-drawer-resizer"
          onMouseDown={handleResizeMouseDown}
          onDoubleClick={() => setDrawerWidth(780)}
          role="separator"
          aria-orientation="vertical"
          title="Drag to resize Map OCR Slide-Out Drawer · Double-click to reset"
        />
      )}
    </section>
  );
};
