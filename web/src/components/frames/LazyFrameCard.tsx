import React, { useState, useEffect, useRef } from 'react';
import { Coins, ArrowDown, RotateCw, MoveVertical, ListTree, Trash2, Image as ImageIcon, Clock, AlertTriangle } from 'lucide-react';
import type { WrapTelemetry } from '../../types';
import { ZeroGutterTelemetryOverlay, formatWrapCharShort } from './ZeroGutterTelemetryOverlay';

export const FRAME_DELAY_WARN_MS = 15_000;
export const FRAME_DELAY_GAP_MS = 45_000;

export function parseFrameTimestampMs(frame?: FrameItem | null): number | null {
  if (!frame) return null;
  if (frame.created_at) {
    const parsed = Date.parse(frame.created_at);
    if (Number.isFinite(parsed) && parsed > 0) return parsed;
  }
  const fid = frame.frame_id || frame.filename || '';
  const m = fid.match(/(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})(?:_(\d{1,3}))?/);
  if (m) {
    const [, y, mo, d, h, mi, s, msRaw] = m;
    const ms = msRaw ? parseInt(msRaw.padEnd(3, '0'), 10) : 0;
    const dt = new Date(
      parseInt(y, 10),
      parseInt(mo, 10) - 1,
      parseInt(d, 10),
      parseInt(h, 10),
      parseInt(mi, 10),
      parseInt(s, 10),
      ms
    );
    const ts = dt.getTime();
    if (Number.isFinite(ts) && ts > 0) return ts;
  }
  return null;
}

export function formatFrameClockTime(tsMs: number | null): string {
  if (tsMs === null || !Number.isFinite(tsMs)) return '';
  const dt = new Date(tsMs);
  const hh = String(dt.getHours()).padStart(2, '0');
  const mm = String(dt.getMinutes()).padStart(2, '0');
  const ss = String(dt.getSeconds()).padStart(2, '0');
  return `${hh}:${mm}:${ss}`;
}

export function formatFrameDeltaMs(deltaMs: number | null): string {
  if (deltaMs === null || !Number.isFinite(deltaMs) || deltaMs < 0) return '';
  const sec = deltaMs / 1000;
  if (sec < 10) return `+${sec.toFixed(1)}s`;
  if (sec < 60) return `+${Math.round(sec)}s`;
  const totalSec = Math.round(sec);
  const mins = Math.floor(totalSec / 60);
  const remSec = totalSec % 60;
  if (mins < 60) return remSec > 0 ? `+${mins}m ${remSec}s` : `+${mins}m`;
  const hrs = Math.floor(mins / 60);
  const remMin = mins % 60;
  return remMin > 0 ? `+${hrs}h ${remMin}m` : `+${hrs}h`;
}

// Bounded LRU decoded-image cache so Chromium retains recently viewed WebP thumbnails
// hot in memory during fast fader scrubbing and endless virtualized scrolling.
const MAX_DECODED_THUMB_CACHE = 512;
const MAX_CONCURRENT_PREFETCHES = 4;

const decodedThumbnailCache = new Map<string, HTMLImageElement>();
const failedThumbnailCache = new Set<string>();
const prefetchQueue: string[] = [];
const prefetchQueuedSet = new Set<string>();
let activePrefetches = 0;

export function buildFrameThumbnailUrl(apiBase: string, frameId: string): string {
  return `${apiBase}/api/frames/${encodeURIComponent(frameId)}/thumbnail?w=384&h=216&q=80&fmt=webp`;
}

export function isThumbnailCached(url: string): boolean {
  const existing = decodedThumbnailCache.get(url);
  if (!existing) return false;
  // Refresh LRU recency
  decodedThumbnailCache.delete(url);
  decodedThumbnailCache.set(url, existing);
  return true;
}

export function markThumbnailLoaded(url: string, imgEl?: HTMLImageElement | null): void {
  failedThumbnailCache.delete(url);
  let cachedImg = decodedThumbnailCache.get(url);
  if (cachedImg) {
    decodedThumbnailCache.delete(url);
  } else if (imgEl && imgEl.complete && imgEl.naturalWidth > 0) {
    cachedImg = imgEl;
  } else {
    const holder = new Image();
    holder.src = url;
    cachedImg = holder;
  }
  decodedThumbnailCache.set(url, cachedImg);
  while (decodedThumbnailCache.size > MAX_DECODED_THUMB_CACHE) {
    const oldestKey = decodedThumbnailCache.keys().next().value;
    if (!oldestKey) break;
    decodedThumbnailCache.delete(oldestKey);
  }
}

function drainPrefetchQueue(): void {
  while (activePrefetches < MAX_CONCURRENT_PREFETCHES && prefetchQueue.length > 0) {
    const nextUrl = prefetchQueue.shift();
    if (!nextUrl) continue;
    prefetchQueuedSet.delete(nextUrl);
    if (decodedThumbnailCache.has(nextUrl) || failedThumbnailCache.has(nextUrl)) {
      continue;
    }
    activePrefetches += 1;
    const img = new Image();
    img.decoding = 'async';
    const done = (ok: boolean) => {
      activePrefetches = Math.max(0, activePrefetches - 1);
      if (ok) {
        markThumbnailLoaded(nextUrl, img);
      } else {
        failedThumbnailCache.add(nextUrl);
      }
      drainPrefetchQueue();
    };
    img.onload = () => {
      if (typeof img.decode === 'function') {
        img.decode().catch(() => {}).finally(() => done(true));
      } else {
        done(true);
      }
    };
    img.onerror = () => done(false);
    img.src = nextUrl;
  }
}

export function prefetchFrameThumbnails(urls: string[]): void {
  for (const url of urls) {
    if (!url || decodedThumbnailCache.has(url) || failedThumbnailCache.has(url) || prefetchQueuedSet.has(url)) {
      continue;
    }
    // Keep queue bounded to most recent prefetch batch
    if (prefetchQueue.length >= 24) {
      const dropped = prefetchQueue.shift();
      if (dropped) prefetchQueuedSet.delete(dropped);
    }
    prefetchQueue.push(url);
    prefetchQueuedSet.add(url);
  }
  drainPrefetchQueue();
}

export interface FrameItem {
  frame_id: string;
  project_id?: string;
  filename?: string;
  top_line: number;
  bottom_line: number;
  page_index: number;
  status: string;
  extracted_line_count: number;
  custom_offset_y?: number;
  token_usage?: { total_tokens?: number };
  bounding_boxes?: any;
  model_used?: string;
  arrow_count?: number;
  image_available?: boolean;
  is_map_frame?: boolean;
  thumbnail_url?: string;
  created_at?: string;
  is_wrapped_continuation?: boolean;
  wrap_telemetry?: WrapTelemetry | null;
}

export interface LazyFrameCardProps {
  frame: FrameItem;
  isSelected: boolean;
  isActive: boolean;
  displayPageNum: number;
  capturedAtMs?: number | null;
  deltaFromPrevMs?: number | null;
  apiBase: string;
  reprocessingFrameId: string | null;
  deletingFrameId: string | null;
  defaultVisible?: boolean;
  isFastScrolling?: boolean;
  compact?: boolean;
  onClick: () => void;
  onDoubleClick: (e: React.MouseEvent) => void;
  onToggleSelect: (e: React.ChangeEvent<HTMLInputElement>) => void;
  onReprocess: (e: React.MouseEvent) => void;
  onUpdatePosition: (delta: number) => void;
  onOpenTrace: (e: React.MouseEvent) => void;
  onDelete: (e: React.MouseEvent) => void;
}

export const LazyFrameCard: React.FC<LazyFrameCardProps> = React.memo(({
  frame,
  isSelected,
  isActive,
  displayPageNum,
  capturedAtMs,
  deltaFromPrevMs = null,
  apiBase,
  reprocessingFrameId,
  deletingFrameId,
  defaultVisible = false,
  isFastScrolling = false,
  compact = false,
  onClick,
  onDoubleClick,
  onToggleSelect,
  onReprocess,
  onUpdatePosition,
  onOpenTrace,
  onDelete,
}) => {
  // Always use JIT WebP thumbnail endpoint in list views; never transmit full-resolution PNGs.
  // Prefer explicit frame.thumbnail_url when provided (carries `&v=<mtime>_<size>` cache-buster for live map captures).
  const thumbUrl = frame.thumbnail_url
    ? (frame.thumbnail_url.startsWith('http') ? frame.thumbnail_url : `${apiBase}${frame.thumbnail_url}`)
    : buildFrameThumbnailUrl(apiBase, frame.frame_id);
  const isMapFrame = Boolean(frame.is_map_frame);
  const isAlreadyCached = isThumbnailCached(thumbUrl);
  const resolvedTsMs = capturedAtMs !== undefined ? capturedAtMs : parseFrameTimestampMs(frame);
  const clockLabel = formatFrameClockTime(resolvedTsMs);
  const deltaLabel = formatFrameDeltaMs(deltaFromPrevMs);
  const isDelayGap = deltaFromPrevMs !== null && deltaFromPrevMs >= FRAME_DELAY_GAP_MS;
  const isDelayWarn = deltaFromPrevMs !== null && !isDelayGap && deltaFromPrevMs >= FRAME_DELAY_WARN_MS;
  const wrapTel = frame.wrap_telemetry?.is_zero_gutter ? frame.wrap_telemetry : null;
  const wrapCharHint = wrapTel ? formatWrapCharShort(wrapTel.est_chars_offset, wrapTel.declared_part_chars) : '';
  const fullTimestampTitle = resolvedTsMs !== null
    ? `Captured ${new Date(resolvedTsMs).toLocaleString()}${deltaLabel ? ` (${deltaLabel} after previous frame)` : ''}${wrapTel ? ` • 0-Gutter Wrap ${wrapTel.gutter_badge} (Top ${wrapTel.top_pd_badge}${wrapCharHint ? `, ${wrapCharHint}` : ''})` : ''}`
    : (wrapTel ? `0-Gutter Wrap ${wrapTel.gutter_badge} (Top ${wrapTel.top_pd_badge})` : 'Capture timestamp unavailable');

  const [isVisible, setIsVisible] = useState<boolean>(() => isAlreadyCached || (defaultVisible && !isFastScrolling));
  const [imgError, setImgError] = useState(false);
  const cardRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setImgError(false);
  }, [thumbUrl]);

  useEffect(() => {
    if (compact) return;
    if (isThumbnailCached(thumbUrl)) {
      setIsVisible(true);
      return;
    }
    if (defaultVisible) {
      if (!isFastScrolling) {
        setIsVisible(true);
        return;
      }
      // Defer uncached image fetches during high-velocity scrubbing so intermediate frames don't flood HTTP pool
      const timer = window.setTimeout(() => {
        setIsVisible(true);
      }, 65);
      return () => window.clearTimeout(timer);
    }

    const el = cardRef.current;
    if (!el) return;

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            setIsVisible(true);
          } else {
            setIsVisible(false);
          }
        });
      },
      {
        rootMargin: '500px 0px 500px 0px',
        threshold: 0.01,
      }
    );

    observer.observe(el);
    return () => {
      observer.disconnect();
    };
  }, [defaultVisible, isFastScrolling, compact, thumbUrl]);

  if (compact) {
    return (
      <div
        ref={cardRef}
        id={`frame-card-${frame.frame_id}`}
        className={`frame-card frame-card-compact ${isActive ? 'active' : ''}`}
        onClick={onClick}
        onDoubleClick={onDoubleClick}
        style={{
          cursor: 'pointer',
          padding: '6px 8px',
          display: 'flex',
          flexDirection: 'row',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '6px',
          height: '48px',
          minHeight: '48px',
          borderColor: isDelayGap ? 'rgba(248, 81, 73, 0.5)' : isDelayWarn ? 'rgba(245, 158, 11, 0.35)' : undefined,
        }}
        title={`${fullTimestampTitle} • Click to select • Double-click to inspect in OCR Inspector`}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '5px', minWidth: 0, flex: 1 }}>
          {!isMapFrame && (
            <input
              type="checkbox"
              checked={isSelected}
              onChange={onToggleSelect}
              onClick={(e) => e.stopPropagation()}
              style={{ width: '13px', height: '13px', accentColor: '#1f6feb', cursor: 'pointer', flexShrink: 0 }}
              title="Select frame"
            />
          )}
          {isMapFrame && (
            <span
              style={{
                fontFamily: 'var(--font-mono)',
                fontSize: '8.5px',
                fontWeight: 800,
                padding: '1px 4px',
                borderRadius: '3px',
                background: 'rgba(245, 158, 11, 0.2)',
                color: '#fbbf24',
                border: '1px solid rgba(245, 158, 11, 0.45)',
                flexShrink: 0,
              }}
            >
              MAP
            </span>
          )}
          <span
            style={{
              fontFamily: 'var(--font-mono)',
              fontSize: '10px',
              fontWeight: 700,
              padding: '1px 5px',
              borderRadius: '4px',
              background: isActive ? 'rgba(0, 255, 157, 0.18)' : 'rgba(255, 255, 255, 0.06)',
              color: isActive ? '#00ff9d' : '#f0f6fc',
              border: '1px solid rgba(255, 255, 255, 0.12)',
              flexShrink: 0,
            }}
          >
            Pg {displayPageNum}
          </span>
          <span
            className="frame-lines-badge"
            style={{
              fontSize: '10px',
              whiteSpace: 'nowrap',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
              color: wrapTel ? '#f472b6' : undefined,
            }}
            title={
              wrapTel
                ? `0-Gutter Wrap: ${wrapTel.gutter_badge} · Top ${wrapTel.top_pd_badge} (Sub-page W${wrapTel.wrap_subpage})`
                : undefined
            }
          >
            {wrapTel ? `${wrapTel.gutter_badge} (${wrapTel.top_pd_badge})` : `Ln ${frame.top_line}→${frame.bottom_line}`}
          </span>
          {clockLabel && (
            <span
              data-testid={`frame-timestamp-${frame.frame_id}`}
              style={{
                fontFamily: 'var(--font-mono)',
                fontSize: '9.5px',
                color: '#94a3b8',
                whiteSpace: 'nowrap',
                flexShrink: 0,
              }}
              title={fullTimestampTitle}
            >
              {clockLabel}
            </span>
          )}
          {deltaLabel && (
            <span
              data-testid={`frame-delta-${frame.frame_id}`}
              style={{
                fontFamily: 'var(--font-mono)',
                fontSize: '9px',
                fontWeight: isDelayGap || isDelayWarn ? 700 : 500,
                padding: '0 4px',
                borderRadius: '3px',
                whiteSpace: 'nowrap',
                flexShrink: 0,
                color: isDelayGap ? '#fca5a5' : isDelayWarn ? '#fcd34d' : '#8b949e',
                background: isDelayGap
                  ? 'rgba(248, 81, 73, 0.2)'
                  : isDelayWarn
                  ? 'rgba(245, 158, 11, 0.16)'
                  : 'rgba(148, 163, 184, 0.1)',
                border: `1px solid ${
                  isDelayGap
                    ? 'rgba(248, 81, 73, 0.48)'
                    : isDelayWarn
                    ? 'rgba(245, 158, 11, 0.38)'
                    : 'rgba(148, 163, 184, 0.18)'
                }`,
              }}
              title={fullTimestampTitle}
            >
              {isDelayGap ? `⚠ ${deltaLabel}` : deltaLabel}
            </span>
          )}
          <span
            className={`frame-status-dot ${
              frame.status === 'processed' ? 'processed' : frame.status === 'queued' ? 'queued' : 'error'
            }`}
            style={{ margin: 0, flexShrink: 0 }}
          />
          <span style={{ fontSize: '9.5px', color: '#8b949e', fontFamily: 'var(--font-mono)', flexShrink: 0 }}>
            {frame.extracted_line_count > 0 ? `${frame.extracted_line_count}ln` : frame.status}
          </span>
        </div>

        {!isMapFrame && (
          <div className="frame-card-actions-group" style={{ marginTop: 0, flexShrink: 0 }} onClick={(e) => e.stopPropagation()}>
            <button
              type="button"
              className="frame-card-action-btn frame-card-trace-btn"
              onClick={onOpenTrace}
              title="View frame trace"
              style={{ width: '20px', height: '20px' }}
            >
              <ListTree size={11} />
            </button>
            <button
              type="button"
              className="frame-card-action-btn frame-card-delete-btn"
              onClick={onDelete}
              disabled={deletingFrameId === frame.frame_id}
              title="Delete frame"
              style={{ width: '20px', height: '20px' }}
            >
              <Trash2 size={11} />
            </button>
          </div>
        )}
      </div>
    );
  }

  return (
    <div
      ref={cardRef}
      id={`frame-card-${frame.frame_id}`}
      className={`frame-card ${isActive ? 'active' : ''}`}
      onClick={onClick}
      onDoubleClick={onDoubleClick}
      style={{
        cursor: 'pointer',
        borderColor: !isActive && isDelayGap ? 'rgba(248, 81, 73, 0.55)' : !isActive && isDelayWarn ? 'rgba(245, 158, 11, 0.4)' : undefined,
      }}
      title={`${fullTimestampTitle} • Click to select • Double-click to inspect in OCR Inspector`}
    >
      <div className="frame-card-preview">
        {!isMapFrame && (
          <input
            type="checkbox"
            className="frame-card-checkbox"
            checked={isSelected}
            onChange={onToggleSelect}
            onClick={(e) => e.stopPropagation()}
            title="Select frame for group operations"
          />
        )}

        {isVisible && !imgError ? (
          <img
            key={`thumb_${frame.frame_id}`}
            src={thumbUrl}
            alt={frame.frame_id}
            width={384}
            height={216}
            loading={defaultVisible ? 'eager' : 'lazy'}
            decoding="async"
            onLoad={(e) => {
              markThumbnailLoaded(thumbUrl, e.currentTarget);
            }}
            onError={() => {
              failedThumbnailCache.add(thumbUrl);
              setImgError(true);
            }}
          />
        ) : (
          <div className="frame-card-placeholder">
            <div className="placeholder-shimmer">
              <ImageIcon size={14} color="var(--text-faint)" />
            </div>
            <span style={{ fontSize: '9px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
              Pg {displayPageNum} &middot; Ln {frame.top_line}&rarr;{frame.bottom_line}
            </span>
          </div>
        )}

        <span
          className="frame-badge"
          style={
            isActive
              ? {
                  background: isMapFrame ? '#f59e0b' : 'var(--color-primary)',
                  color: '#041d15',
                  fontWeight: 800,
                  border: `1px solid ${isMapFrame ? '#f59e0b' : 'var(--color-primary)'}`,
                }
              : isMapFrame
              ? {
                  background: 'rgba(245, 158, 11, 0.22)',
                  color: '#fcd34d',
                  border: '1px solid rgba(245, 158, 11, 0.5)',
                }
              : undefined
          }
        >
          {isMapFrame ? `MAP Pg ${displayPageNum}` : `Pg ${displayPageNum}`}
        </span>
        {wrapTel && <ZeroGutterTelemetryOverlay wrapTelemetry={wrapTel} compact={true} />}
        {frame.token_usage && frame.token_usage.total_tokens ? (
          <span className="frame-token-badge">
            <Coins size={9} /> {frame.token_usage.total_tokens}
          </span>
        ) : null}
        {clockLabel && (
          <span
            data-testid={`frame-timestamp-${frame.frame_id}`}
            title={fullTimestampTitle}
            style={{
              position: 'absolute',
              bottom: '5px',
              left: '6px',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '3px',
              fontFamily: 'var(--font-mono)',
              fontSize: '9px',
              fontWeight: 600,
              padding: '1px 5px',
              borderRadius: '4px',
              background: 'rgba(11, 14, 20, 0.86)',
              color: '#e6edf3',
              border: '1px solid rgba(255, 255, 255, 0.14)',
              backdropFilter: 'blur(4px)',
              pointerEvents: 'none',
            }}
          >
            <Clock size={8} color="#94a3b8" />
            <span>{clockLabel}</span>
          </span>
        )}
        {deltaLabel && (
          <span
            data-testid={`frame-delta-${frame.frame_id}`}
            title={fullTimestampTitle}
            style={{
              position: 'absolute',
              bottom: '5px',
              right: '6px',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '3px',
              fontFamily: 'var(--font-mono)',
              fontSize: '9px',
              fontWeight: isDelayGap || isDelayWarn ? 700 : 600,
              padding: '1px 5px',
              borderRadius: '4px',
              background: isDelayGap
                ? 'rgba(185, 28, 28, 0.92)'
                : isDelayWarn
                ? 'rgba(146, 64, 14, 0.92)'
                : 'rgba(11, 14, 20, 0.84)',
              color: isDelayGap ? '#fee2e2' : isDelayWarn ? '#fef3c7' : '#94a3b8',
              border: `1px solid ${
                isDelayGap
                  ? 'rgba(248, 113, 113, 0.7)'
                  : isDelayWarn
                  ? 'rgba(251, 191, 36, 0.55)'
                  : 'rgba(255, 255, 255, 0.14)'
              }`,
              backdropFilter: 'blur(4px)',
              pointerEvents: 'none',
            }}
          >
            {isDelayGap && <AlertTriangle size={8} color="#fecaca" />}
            <span>{deltaLabel}</span>
          </span>
        )}
      </div>

      <div className="frame-card-info">
        <div style={{ display: 'flex', alignItems: 'center', gap: '5px', flexWrap: 'wrap' }}>
          <span
            className="frame-lines-badge"
            style={
              wrapTel
                ? {
                    color: '#f472b6',
                    borderColor: 'rgba(244, 114, 182, 0.45)',
                    background: 'rgba(244, 114, 182, 0.12)',
                  }
                : undefined
            }
            title={
              wrapTel
                ? `Zero-gutter wrap of Line ${wrapTel.parent_line} · +${wrapTel.pd_from_parent} PD past L${wrapTel.parent_line} · Top ${wrapTel.top_pd_badge}${wrapCharHint ? ` · ${wrapCharHint}` : ''}`
                : undefined
            }
          >
            {wrapTel ? `${wrapTel.gutter_badge} · ${wrapTel.top_pd_badge}` : `Ln ${frame.top_line}–${frame.bottom_line}`}
          </span>
          {displayPageNum > 1 && (
            <span
              className="frame-arrows-badge"
              style={{
                fontSize: '9.5px',
                color: 'var(--text-muted)',
                background: 'var(--bg-subtle)',
                border: '1px solid var(--border-color)',
                padding: '0 4px',
                borderRadius: '3px',
                display: 'inline-flex',
                alignItems: 'center',
                gap: '2px',
                fontWeight: 600,
              }}
              title={`${frame.arrow_count ?? 0} down-arrow key presses to reach page`}
            >
              <ArrowDown size={9} /> {frame.arrow_count ?? 0}
            </span>
          )}
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
          <span
            className={`frame-status-dot ${
              frame.status === 'processed' || isMapFrame
                ? 'processed'
                : frame.status === 'queued'
                ? 'queued'
                : 'error'
            }`}
          />
          <span className="frame-status-text" title={frame.status}>
            {frame.extracted_line_count > 0
              ? `${frame.extracted_line_count} ln`
              : frame.status.startsWith('error')
              ? 'Error'
              : frame.status}
          </span>
          {!isMapFrame && (frame.status.startsWith('error') ||
            (frame.status !== 'queued' && frame.extracted_line_count === 0)) && (
            <button
              className="frame-retry-btn"
              onClick={onReprocess}
              disabled={reprocessingFrameId === frame.frame_id || frame.status === 'queued'}
            >
              <RotateCw
                size={11}
                className={reprocessingFrameId === frame.frame_id ? 'spinning' : ''}
              />
            </button>
          )}
        </div>

        {!isMapFrame && (
          <div className="frame-card-actions-group frame-card-secondary-controls" onClick={(e) => e.stopPropagation()}>
            <div className="frame-position-controls" style={{ margin: 0 }} title="Nudge offset (px)">
              <MoveVertical size={10} color="var(--text-muted)" />
              <button className="nudge-btn" onClick={() => onUpdatePosition(-1)}>
                ▲
              </button>
              <span className="nudge-val">{frame.custom_offset_y || 0}px</span>
              <button className="nudge-btn" onClick={() => onUpdatePosition(1)}>
                ▼
              </button>
            </div>
            <button
              type="button"
              id={`frame-trace-btn-${frame.frame_id.slice(0, 8)}`}
              className="frame-card-action-btn frame-card-trace-btn"
              onClick={onOpenTrace}
              title="View detailed event trace (key presses, DAG events) for this capture"
            >
              <ListTree size={12} />
            </button>
            <button
              type="button"
              className="frame-card-action-btn frame-card-delete-btn"
              onClick={onDelete}
              disabled={deletingFrameId === frame.frame_id}
              title="Delete frame"
            >
              <Trash2 size={12} />
            </button>
          </div>
        )}
      </div>
    </div>
  );
});
LazyFrameCard.displayName = 'LazyFrameCard';
