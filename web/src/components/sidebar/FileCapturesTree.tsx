import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Camera,
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
  CornerDownLeft,
  LayoutGrid,
  List,
  RefreshCw,
} from 'lucide-react';
import type { FrameData } from '../../types';
import { formatBytesCompact } from '../../utils/formatters';
import { buildFrameThumbnailUrl } from '../frames/LazyFrameCard';

export interface FileCapturesTreeProps {
  frames: FrameData[];
  scopeKey: string;
  fileNameLabel: string;
  lineRangeLabel?: string;
  apiBase?: string;
  loading?: boolean;
  /** Currently active frame_id in the slide-out drawer or OCR inspector */
  activeFrameId?: string | null;
  /** Whether the slide-out drawer is currently open for this file/scope */
  isDrawerOpenForScope?: boolean;
  reprocessingFrameId?: string | null;
  deletingFrameId?: string | null;
  /** Test ID applied to the outer nested-frames container (defaults to file-nested-frames-list) */
  containerTestId?: string;
  fileNumber?: number;
  onSelectFrameForDrawer: (frame: FrameData, frameIndex: number, frames: FrameData[]) => void;
  onDoubleClickFrame?: (frame: FrameData, e: React.MouseEvent) => void;
  onOpenFrameTrace?: (fid: string, e: React.MouseEvent) => void;
  onReprocessFrame?: (fid: string, e: React.MouseEvent) => void;
  onDeleteFrame?: (fid: string, e: React.MouseEvent) => void;
}

function computePartFrameGapIndices(frames: FrameData[]): number[] {
  const gaps: number[] = [];
  for (let i = 1; i < frames.length; i += 1) {
    const prevBot = Number(frames[i - 1]?.bottom_line || frames[i - 1]?.safe_bottom_line || 0);
    const curTop = Number(frames[i]?.top_line || 0);
    if (prevBot > 0 && curTop > prevBot + 1) {
      gaps.push(i);
    }
  }
  return gaps;
}

export const FileCapturesTree: React.FC<FileCapturesTreeProps> = ({
  frames,
  scopeKey,
  fileNameLabel,
  lineRangeLabel,
  apiBase = '',
  loading = false,
  activeFrameId = null,
  isDrawerOpenForScope = false,
  containerTestId = 'file-nested-frames-list',
  fileNumber,
  onSelectFrameForDrawer,
  onDoubleClickFrame,
}) => {
  const [localIndex, setLocalIndex] = useState(0);
  const [jumpInput, setJumpInput] = useState('');
  const [isCompactThumbs, setIsCompactThumbs] = useState(false);

  const listRef = useRef<HTMLDivElement | null>(null);
  const itemRefs = useRef<Record<number, HTMLDivElement | null>>({});

  // Sync local index if the open drawer switches frames externally (e.g. drawer Prev/Next buttons)
  useEffect(() => {
    if (!activeFrameId || frames.length === 0) return;
    const foundIdx = frames.findIndex((f) => f.frame_id === activeFrameId);
    if (foundIdx >= 0) {
      setLocalIndex(foundIdx);
    }
  }, [activeFrameId, frames]);

  const clampedIdx = frames.length > 0 ? Math.max(0, Math.min(localIndex, frames.length - 1)) : 0;
  const activeFrame = frames.length > 0 ? frames[clampedIdx] : null;
  const gapIndices = useMemo(() => computePartFrameGapIndices(frames), [frames]);
  const stepDelta = frames.length >= 200 ? 50 : frames.length >= 40 ? 10 : 5;

  const centerFrameInList = useCallback((idx: number, behavior: ScrollBehavior = 'smooth') => {
    const el = itemRefs.current[idx];
    if (el && typeof el.scrollIntoView === 'function') {
      el.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior });
    }
  }, []);

  const selectFrameAt = useCallback(
    (rawIdx: number, opts?: { openDrawer?: boolean; behavior?: ScrollBehavior }) => {
      if (frames.length === 0) return;
      const idx = Math.max(0, Math.min(rawIdx, frames.length - 1));
      setLocalIndex(idx);
      const target = frames[idx];
      requestAnimationFrame(() => centerFrameInList(idx, opts?.behavior ?? 'smooth'));
      if (target && opts?.openDrawer !== false) {
        onSelectFrameForDrawer(target, idx, frames);
      }
    },
    [frames, centerFrameInList, onSelectFrameForDrawer]
  );

  const handleJumpSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    e.stopPropagation();
    const raw = jumpInput.trim();
    if (!raw || frames.length === 0) return;
    const upper = raw.toUpperCase();
    const lineMatch = upper.match(/^L\s*(\d+)$/);
    if (lineMatch) {
      const targetLine = parseInt(lineMatch[1], 10);
      let foundIdx = frames.findIndex(
        (f) => f.top_line > 0 && (f.bottom_line || f.safe_bottom_line || 0) >= f.top_line &&
          targetLine >= f.top_line &&
          targetLine <= (f.bottom_line || f.safe_bottom_line || f.top_line)
      );
      if (foundIdx < 0) {
        let bestDist = Infinity;
        frames.forEach((f, i) => {
          const mid = f.top_line > 0 ? (f.top_line + (f.bottom_line || f.top_line)) / 2 : 0;
          const dist = Math.abs(mid - targetLine);
          if (mid > 0 && dist < bestDist) {
            bestDist = dist;
            foundIdx = i;
          }
        });
      }
      if (foundIdx >= 0) {
        selectFrameAt(foundIdx);
        setJumpInput('');
      }
      return;
    }

    const numMatch = upper.match(/^(?:P|PG|PAGE)?\s*(\d+)$/);
    if (numMatch) {
      const targetNum = parseInt(numMatch[1], 10);
      let foundIdx = frames.findIndex((f) => Number(f.page_index) === targetNum);
      if (foundIdx < 0 && targetNum >= 1 && targetNum <= frames.length) {
        foundIdx = targetNum - 1;
      }
      if (foundIdx >= 0) {
        selectFrameAt(foundIdx);
        setJumpInput('');
      }
    }
  };

  const jumpToNextGapFrame = () => {
    if (gapIndices.length === 0) return;
    const nextGap = gapIndices.find((g) => g > clampedIdx) ?? gapIndices[0];
    selectFrameAt(nextGap);
  };

  const handleCapturesKeyDown = (e: React.KeyboardEvent) => {
    if (frames.length === 0) return;
    const targetTag = (e.target as HTMLElement | null)?.tagName?.toLowerCase();
    if (targetTag === 'input' || targetTag === 'textarea') return;
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') {
      e.preventDefault();
      selectFrameAt(clampedIdx + 1);
    } else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') {
      e.preventDefault();
      selectFrameAt(clampedIdx - 1);
    } else if (e.key === 'PageDown') {
      e.preventDefault();
      selectFrameAt(clampedIdx + stepDelta);
    } else if (e.key === 'PageUp') {
      e.preventDefault();
      selectFrameAt(clampedIdx - stepDelta);
    } else if (e.key === 'Home') {
      e.preventDefault();
      selectFrameAt(0);
    } else if (e.key === 'End') {
      e.preventDefault();
      selectFrameAt(frames.length - 1);
    }
  };

  return (
    <div
      className="sidebar-nested-frames-list file-level part-file-captures-tree"
      data-testid={containerTestId}
      data-file-number={fileNumber}
      tabIndex={0}
      onClick={(e) => e.stopPropagation()}
      onKeyDown={handleCapturesKeyDown}
    >
      {loading && frames.length === 0 ? (
        <div className="sidebar-map-captures-empty part-file-captures-empty" data-testid="file-captures-loading">
          <RefreshCw size={11} className="spin" style={{ marginRight: 5, verticalAlign: '-1px' }} />
          <span>Loading captured images for {fileNameLabel}…</span>
        </div>
      ) : frames.length === 0 ? (
        <div className="sidebar-map-captures-empty part-file-captures-empty" data-testid="file-captures-empty">
          No PNG captures recorded for <strong>{fileNameLabel}</strong>
          {lineRangeLabel ? ` (${lineRangeLabel})` : ''} yet.
        </div>
      ) : (
        <>
          {/* Full Scrubber, Slider, Jump Input, Center & Compact/Thumb Navigator matching map.json */}
          <div className="sidebar-map-captures-nav part-file-captures-nav" data-testid="file-captures-navigator">
            <div className="smap-nav-scrubber-row">
              <button
                type="button"
                className="smap-nav-btn"
                data-testid="file-thumb-first"
                disabled={clampedIdx <= 0}
                onClick={() => selectFrameAt(0)}
                title="First captured image (Home)"
              >
                <ChevronsLeft size={10} />
                <span>1</span>
              </button>
              {frames.length > 10 && (
                <button
                  type="button"
                  className="smap-nav-btn"
                  data-testid="file-thumb-step-back"
                  disabled={clampedIdx <= 0}
                  onClick={() => selectFrameAt(clampedIdx - stepDelta)}
                  title={`Back ${stepDelta} images (PageUp)`}
                >
                  -{stepDelta}
                </button>
              )}
              <button
                type="button"
                className="smap-nav-btn icon"
                data-testid="file-thumb-prev"
                disabled={clampedIdx <= 0}
                onClick={() => selectFrameAt(clampedIdx - 1)}
                title="Previous image (Left/Up Arrow)"
              >
                <ChevronLeft size={10} />
              </button>
              <input
                type="range"
                className="sidebar-map-thumb-slider part-file-thumb-slider"
                data-testid="file-thumb-slider"
                min={0}
                max={Math.max(0, frames.length - 1)}
                value={clampedIdx}
                title={`Scrub Captured Images 1..${frames.length}`}
                onChange={(e) => {
                  const nextIdx = parseInt(e.target.value, 10);
                  if (!Number.isNaN(nextIdx)) {
                    selectFrameAt(nextIdx, { openDrawer: true, behavior: 'auto' });
                  }
                }}
              />
              <button
                type="button"
                className="smap-nav-btn icon"
                data-testid="file-thumb-next"
                disabled={clampedIdx >= frames.length - 1}
                onClick={() => selectFrameAt(clampedIdx + 1)}
                title="Next image (Right/Down Arrow)"
              >
                <ChevronRight size={10} />
              </button>
              {frames.length > 10 && (
                <button
                  type="button"
                  className="smap-nav-btn"
                  data-testid="file-thumb-step-fwd"
                  disabled={clampedIdx >= frames.length - 1}
                  onClick={() => selectFrameAt(clampedIdx + stepDelta)}
                  title={`Forward ${stepDelta} images (PageDown)`}
                >
                  +{stepDelta}
                </button>
              )}
              <button
                type="button"
                className="smap-nav-btn"
                data-testid="file-thumb-last"
                disabled={clampedIdx >= frames.length - 1}
                onClick={() => selectFrameAt(frames.length - 1)}
                title={`Last image (${frames.length}, End)`}
              >
                <span>{frames.length}</span>
                <ChevronsRight size={10} />
              </button>
            </div>

            <div className="smap-nav-meta-row">
              <span className="smap-nav-pos" data-testid="file-thumb-position">
                Pg <strong>{activeFrame?.page_index || clampedIdx + 1}</strong>/{frames.length}
                {activeFrame && activeFrame.top_line > 0 ? (
                  <>
                    {' '}
                    · L<strong>{activeFrame.top_line}</strong>–<strong>{activeFrame.bottom_line || activeFrame.safe_bottom_line || activeFrame.top_line}</strong>
                  </>
                ) : null}
              </span>

              {gapIndices.length > 0 && (
                <button
                  type="button"
                  className="smap-nav-btn gap-jump"
                  data-testid="file-next-gap-btn"
                  onClick={jumpToNextGapFrame}
                  title={`Jump to next transition line gap (${gapIndices.length} detected)`}
                >
                  Next Gap →
                </button>
              )}
            </div>

            <div className="smap-nav-tools-row">
              <form className="smap-jump-form" onSubmit={handleJumpSubmit}>
                <input
                  type="text"
                  className="smap-jump-input"
                  data-testid="file-thumb-jump-input"
                  value={jumpInput}
                  onChange={(e) => setJumpInput(e.target.value)}
                  placeholder="Pg# or L#"
                  title="Enter a Page # (e.g. 2) or Line # (e.g. L120) and press Enter"
                />
                <button
                  type="submit"
                  className="smap-jump-go"
                  data-testid="file-thumb-jump-btn"
                  title="Jump to Page or Line"
                >
                  <CornerDownLeft size={9} />
                </button>
              </form>

              <button
                type="button"
                className="smap-nav-btn"
                data-testid="file-thumb-center-btn"
                onClick={() => centerFrameInList(clampedIdx, 'smooth')}
                title="Scroll active capture into view"
              >
                Center
              </button>

              <button
                type="button"
                className={`smap-nav-btn density ${isCompactThumbs ? 'active' : ''}`}
                data-testid="file-thumb-density-toggle"
                onClick={() => setIsCompactThumbs((v) => !v)}
                title={isCompactThumbs ? 'Switch to Thumbnail Cards' : 'Switch to Compact List'}
              >
                {isCompactThumbs ? <LayoutGrid size={9} /> : <List size={9} />}
                <span>{isCompactThumbs ? 'Thumb' : 'Compact'}</span>
              </button>
            </div>
          </div>

          {/* Scrollable Nested List of Captured Images */}
          <div
            ref={listRef}
            className={`sidebar-map-captures-list part-file-captures-list ${isCompactThumbs ? 'compact' : ''}`}
            data-testid="file-nested-frames-scroll"
          >
            {frames.map((f, idx) => {
              const pageNum = f.page_index || idx + 1;
              const botLn = f.bottom_line || f.safe_bottom_line || 0;
              const isSelected = Boolean(
                (activeFrameId && f.frame_id === activeFrameId) ||
                  (isDrawerOpenForScope && idx === clampedIdx)
              );
              const hasGap = gapIndices.includes(idx);
              const isFailed = Boolean(f.status && f.status.startsWith('error'));
              const thumbSrc = apiBase
                ? f.thumbnail_url
                  ? f.thumbnail_url.startsWith('http')
                    ? f.thumbnail_url
                    : `${apiBase}${f.thumbnail_url}`
                  : buildFrameThumbnailUrl(apiBase, f.frame_id)
                : '';

              return (
                <div
                  key={`${scopeKey}_${f.frame_id}`}
                  ref={(el) => {
                    itemRefs.current[idx] = el;
                  }}
                  role="button"
                  tabIndex={0}
                  className={`sidebar-map-capture-item part-file-capture-item ${isSelected ? 'active' : ''} ${
                    hasGap ? 'has-gap' : ''
                  } ${isFailed ? 'is-error' : ''} ${isCompactThumbs ? 'compact' : ''}`}
                  data-testid="sidebar-nested-frame-item"
                  data-frame-id={f.frame_id}
                  data-page-index={pageNum}
                  onClick={(e) => {
                    e.stopPropagation();
                    selectFrameAt(idx, { openDrawer: true });
                  }}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      e.stopPropagation();
                      selectFrameAt(idx, { openDrawer: true });
                    }
                  }}
                  onDoubleClick={(e) => {
                    e.stopPropagation();
                    onDoubleClickFrame?.(f, e);
                  }}
                  title={`Pg ${pageNum}${f.top_line > 0 ? ` · L${f.top_line}–L${botLn}` : ''} (${f.filename || f.frame_id}) — Click to open Image & OCR Inspector`}
                >
                  {!isCompactThumbs && (
                    <div className="sidebar-map-capture-thumb-wrap">
                      {thumbSrc ? (
                        <img
                          src={thumbSrc}
                          alt={`Pg ${pageNum}`}
                          className="sidebar-map-capture-thumb"
                          loading="lazy"
                        />
                      ) : (
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%' }}>
                          <Camera size={12} color="#38bdf8" />
                        </div>
                      )}
                      {hasGap && <span className="map-thumb-corner gap">GAP</span>}
                    </div>
                  )}

                  <div className="sidebar-map-capture-info">
                    <div className="sidebar-map-capture-top">
                      <span className="sidebar-map-capture-pg">Pg {pageNum}</span>
                      {f.top_line > 0 && (
                        <span className="sidebar-map-capture-lines">
                          L{f.top_line}–{botLn}
                        </span>
                      )}
                    </div>
                    <div className="sidebar-map-capture-sub">
                      {f.file_size > 0 && (
                        <span className="sidebar-map-capture-size">{formatBytesCompact(f.file_size)}</span>
                      )}
                      {typeof f.extracted_line_count === 'number' && f.extracted_line_count > 0 && (
                        <span className="sidebar-map-capture-size">· {f.extracted_line_count}L</span>
                      )}
                      <span
                        className={`sidebar-nested-frame-status ${isFailed ? 'err' : 'ok'}`}
                        title={f.status || 'captured'}
                      >
                        {isFailed
                          ? 'err'
                          : String(f.status || '').includes('pending')
                          ? 'pending'
                          : f.status === 'verified'
                          ? 'ok'
                          : f.status || 'cap'}
                      </span>
                      {hasGap && <span className="map-inline-tag gap">GAP</span>}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </>
      )}
    </div>
  );
};
