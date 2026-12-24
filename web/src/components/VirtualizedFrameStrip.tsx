import React, { useState, useRef, useEffect, useCallback, useMemo } from 'react';
import { AlertCircle, ChevronsUp, ChevronsDown, List, LayoutGrid, CornerDownLeft, Clock } from 'lucide-react';
import {
  LazyFrameCard,
  buildFrameThumbnailUrl,
  prefetchFrameThumbnails,
  parseFrameTimestampMs,
  formatFrameClockTime,
  FRAME_DELAY_GAP_MS,
  type FrameItem,
} from './frames/LazyFrameCard';

export interface VirtualizedFrameStripProps {
  frames: FrameItem[];
  totalLines?: number;
  selectedFrameId: string | null;
  selectedFrameIds: Set<string>;
  apiBase: string;
  devDisplayName?: string;
  persistenceKey?: string;
  isActive?: boolean;
  reprocessingFrameId: string | null;
  deletingFrameId: string | null;
  rowHeight?: number;
  overscan?: number;
  onSelectFrame: (frame: FrameItem) => void;
  onDoubleClickFrame: (frame: FrameItem, e: React.MouseEvent) => void;
  onToggleSelectFrame: (frameId: string, e: React.ChangeEvent<HTMLInputElement>) => void;
  onReprocessFrame: (frameId: string, e: React.MouseEvent) => void;
  onUpdateFramePosition: (frameId: string, delta: number) => void;
  onOpenTrace: (frameId: string, e: React.MouseEvent) => void;
  onDeleteFrame: (frameId: string, e: React.MouseEvent) => void;
}

// Cap virtual scroll container height well below Chromium's ~16.7M px layout limit
const MAX_VIRTUAL_SCROLL_HEIGHT_PX = 12_000_000;
const COMPACT_ROW_HEIGHT = 54;

interface PersistedStripState {
  scrollTop: number;
  compact: boolean;
  lastScrolledFrameId: string | null;
}

const persistedStripStateMap = new Map<string, PersistedStripState>();

function readPersistedStripState(key: string): PersistedStripState {
  const existing = persistedStripStateMap.get(key);
  if (existing) return existing;
  try {
    const raw = window.sessionStorage.getItem(`sf_filmstrip_${key}`);
    if (raw) {
      const parsed = JSON.parse(raw);
      const state: PersistedStripState = {
        scrollTop: Number.isFinite(parsed?.scrollTop) ? Math.max(0, Number(parsed.scrollTop)) : 0,
        compact: Boolean(parsed?.compact),
        lastScrolledFrameId: typeof parsed?.lastScrolledFrameId === 'string' ? parsed.lastScrolledFrameId : null,
      };
      persistedStripStateMap.set(key, state);
      return state;
    }
  } catch {
    // Ignore storage errors
  }
  const initial: PersistedStripState = { scrollTop: 0, compact: false, lastScrolledFrameId: null };
  persistedStripStateMap.set(key, initial);
  return initial;
}

function writePersistedStripState(key: string, patch: Partial<PersistedStripState>): PersistedStripState {
  const next: PersistedStripState = {
    ...readPersistedStripState(key),
    ...patch,
  };
  persistedStripStateMap.set(key, next);
  try {
    window.sessionStorage.setItem(`sf_filmstrip_${key}`, JSON.stringify(next));
  } catch {
    // Ignore quota/private mode errors
  }
  return next;
}

export const VirtualizedFrameStrip: React.FC<VirtualizedFrameStripProps> = ({
  frames,
  totalLines = 0,
  selectedFrameId,
  selectedFrameIds,
  apiBase,
  devDisplayName = 'DEVICE',
  persistenceKey = 'default',
  isActive = true,
  reprocessingFrameId,
  deletingFrameId,
  rowHeight = 206,
  overscan = 10,
  onSelectFrame,
  onDoubleClickFrame,
  onToggleSelectFrame,
  onReprocessFrame,
  onUpdateFramePosition,
  onOpenTrace,
  onDeleteFrame,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const initialPersisted = readPersistedStripState(persistenceKey);
  const [scrollTop, setScrollTop] = useState<number>(initialPersisted.scrollTop);
  const [viewportHeight, setViewportHeight] = useState(640);
  const [isFastScrolling, setIsFastScrolling] = useState(false);
  const [isThumbDragging, setIsThumbDragging] = useState(false);
  const [isSliderDragging, setIsSliderDragging] = useState(false);
  const [isCompactMode, setIsCompactMode] = useState<boolean>(initialPersisted.compact);
  const [jumpInput, setJumpInput] = useState('');

  const scrollHideTimerRef = useRef<number | null>(null);
  const lastScrollTimeRef = useRef<number>(0);
  const lastScrollTopRef = useRef<number>(initialPersisted.scrollTop);
  const desiredScrollTopRef = useRef<number>(initialPersisted.scrollTop);
  const didRestoreMountScrollRef = useRef<boolean>(false);
  const prevPersistenceKeyRef = useRef<string>(persistenceKey);
  const wasActiveRef = useRef<boolean>(isActive);

  const totalCount = frames.length;
  const activeRowHeight = isCompactMode ? COMPACT_ROW_HEIGHT : rowHeight;

  const hasPage1InSet = useMemo(() => frames.some((sf) => sf.page_index === 1), [frames]);

  // Precompute parsed capture timestamps and inter-frame delay indices so scrolling stays O(1)
  const { frameTimestampsMs, delayFrameIndices } = useMemo(() => {
    const tsList: (number | null)[] = new Array(frames.length);
    const delays: number[] = [];
    for (let i = 0; i < frames.length; i++) {
      const ts = parseFrameTimestampMs(frames[i]);
      tsList[i] = ts;
      if (i > 0 && ts !== null && tsList[i - 1] !== null) {
        const delta = ts - (tsList[i - 1] as number);
        if (delta >= FRAME_DELAY_GAP_MS) {
          delays.push(i);
        }
      }
    }
    return { frameTimestampsMs: tsList, delayFrameIndices: delays };
  }, [frames]);
  const [delayCursor, setDelayCursor] = useState(0);
  const [gapCursor, setGapCursor] = useState(0);

  // Compute virtual height & scaling factor so even 50,000+ frames map 0..100% across a single scrollbar drag
  const rawTotalHeight = totalCount * activeRowHeight;
  const totalVirtualHeight = Math.max(
    viewportHeight,
    Math.min(MAX_VIRTUAL_SCROLL_HEIGHT_PX, rawTotalHeight)
  );
  const maxRawScroll = Math.max(0, rawTotalHeight - viewportHeight);
  const maxVirtualScroll = Math.max(0, totalVirtualHeight - viewportHeight);
  const scrollScale =
    rawTotalHeight > MAX_VIRTUAL_SCROLL_HEIGHT_PX && maxVirtualScroll > 0
      ? maxRawScroll / maxVirtualScroll
      : 1;

  // Always clamp physical scrollTop so visibleSlice can NEVER go empty when frames shrink or switch projects
  const clampedScrollTop = Math.max(0, Math.min(scrollTop, maxVirtualScroll));
  const logicalScrollTop = clampedScrollTop * scrollScale;

  // Restore saved state when persistenceKey changes (e.g. switching projects)
  useEffect(() => {
    if (prevPersistenceKeyRef.current === persistenceKey) return;
    prevPersistenceKeyRef.current = persistenceKey;
    didRestoreMountScrollRef.current = false;
    const saved = readPersistedStripState(persistenceKey);
    desiredScrollTopRef.current = saved.scrollTop;
    lastScrollTopRef.current = saved.scrollTop;
    setScrollTop(saved.scrollTop);
    setIsCompactMode(saved.compact);
  }, [persistenceKey]);

  // Measure viewport height with ResizeObserver
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const updateSize = () => {
      if (el.clientHeight > 0) {
        setViewportHeight(el.clientHeight);
      }
    };
    updateSize();
    const ro = new ResizeObserver(updateSize);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // Clamp DOM & state scrollTop if totalVirtualHeight shrinks below current scrollTop
  useEffect(() => {
    if (scrollTop > maxVirtualScroll) {
      const nextTop = maxVirtualScroll;
      desiredScrollTopRef.current = nextTop;
      setScrollTop(nextTop);
      writePersistedStripState(persistenceKey, { scrollTop: nextTop });
      const el = containerRef.current;
      if (el && el.clientHeight > 0) {
        el.scrollTop = nextTop;
      }
    }
  }, [scrollTop, maxVirtualScroll, persistenceKey]);

  // Clean up timers on unmount
  useEffect(() => {
    return () => {
      if (scrollHideTimerRef.current) window.clearTimeout(scrollHideTimerRef.current);
    };
  }, []);

  // Track pointer/mouse release after scrollbar thumb drag OR horizontal range fader drag
  useEffect(() => {
    if (!isThumbDragging && !isSliderDragging) return;
    const handleWindowUp = () => {
      setIsThumbDragging(false);
      setIsSliderDragging(false);
      if (scrollHideTimerRef.current) window.clearTimeout(scrollHideTimerRef.current);
      scrollHideTimerRef.current = window.setTimeout(() => {
        setIsFastScrolling(false);
      }, 220);
    };
    window.addEventListener('mouseup', handleWindowUp);
    window.addEventListener('pointerup', handleWindowUp);
    return () => {
      window.removeEventListener('mouseup', handleWindowUp);
      window.removeEventListener('pointerup', handleWindowUp);
    };
  }, [isThumbDragging, isSliderDragging]);

  const applyScrollTop = useCallback(
    (rawPhysicalTop: number, markFast = false) => {
      const clampedTop = Math.max(0, Math.min(maxVirtualScroll, Math.round(rawPhysicalTop)));
      desiredScrollTopRef.current = clampedTop;
      const el = containerRef.current;
      let appliedTop = clampedTop;
      if (el && el.clientHeight > 0 && el.scrollHeight > el.clientHeight) {
        const domMax = Math.max(0, el.scrollHeight - el.clientHeight);
        const targetDomTop = Math.max(0, Math.min(domMax, clampedTop));
        el.scrollTop = targetDomTop;
        appliedTop = el.scrollTop;
        desiredScrollTopRef.current = appliedTop;
      }
      if (markFast) {
        setIsFastScrolling(true);
        if (scrollHideTimerRef.current) window.clearTimeout(scrollHideTimerRef.current);
        scrollHideTimerRef.current = window.setTimeout(() => {
          setIsFastScrolling(false);
        }, 260);
      }
      lastScrollTopRef.current = appliedTop;
      setScrollTop(appliedTop);
      writePersistedStripState(persistenceKey, { scrollTop: appliedTop });
    },
    [maxVirtualScroll, persistenceKey]
  );

  const scrollToFrameIndex = useCallback(
    (targetIdx: number, markFast = false, align: 'top' | 'center' | 'proportional' = 'top') => {
      if (totalCount === 0) return;
      const clampedIdx = Math.max(0, Math.min(totalCount - 1, targetIdx));
      const el = containerRef.current;
      const vpH = el && el.clientHeight > 0 ? el.clientHeight : viewportHeight;
      let targetLogicalTop = 0;
      if (align === 'proportional') {
        const ratio = totalCount <= 1 ? 0 : clampedIdx / (totalCount - 1);
        targetLogicalTop = ratio * maxRawScroll;
      } else if (align === 'center') {
        targetLogicalTop = Math.max(
          0,
          Math.min(maxRawScroll, clampedIdx * activeRowHeight - Math.max(0, (vpH - activeRowHeight) * 0.35))
        );
      } else {
        targetLogicalTop = Math.max(0, Math.min(maxRawScroll, clampedIdx * activeRowHeight));
      }
      const targetPhysicalTop = scrollScale > 1 ? targetLogicalTop / scrollScale : targetLogicalTop;
      applyScrollTop(targetPhysicalTop, markFast);
    },
    [totalCount, activeRowHeight, viewportHeight, maxRawScroll, scrollScale, applyScrollTop]
  );

  // Selected frame lookup for persistent restoration & header badge
  const selectedFrameInfo = useMemo(() => {
    if (!selectedFrameId || totalCount === 0) return null;
    const idx = frames.findIndex((f) => f.frame_id === selectedFrameId);
    if (idx < 0) return null;
    const f = frames[idx];
    const isVeryFirst = idx === 0;
    const pageNum =
      isVeryFirst && (!f?.page_index || f.page_index > 1) && !hasPage1InSet
        ? 1
        : f?.page_index || idx + 1;
    return {
      index: idx,
      frame: f,
      pageNum,
    };
  }, [selectedFrameId, frames, totalCount, hasPage1InSet]);

  // Restore scrollTop & re-measure viewport whenever keep-alive tab becomes visible again
  useEffect(() => {
    const becameActive = isActive && !wasActiveRef.current;
    wasActiveRef.current = isActive;
    if (!becameActive) return;

    const raf = window.requestAnimationFrame(() => {
      const el = containerRef.current;
      if (!el) return;
      if (el.clientHeight > 0) {
        setViewportHeight(el.clientHeight);
      }
      const persisted = readPersistedStripState(persistenceKey);
      // If selected frame changed while this tab was hidden, ensure it is brought cleanly into view
      if (selectedFrameInfo && selectedFrameId && selectedFrameId !== persisted.lastScrolledFrameId) {
        writePersistedStripState(persistenceKey, { lastScrolledFrameId: selectedFrameId });
        const vpH = el.clientHeight > 0 ? el.clientHeight : viewportHeight;
        const selLogicalTop = selectedFrameInfo.index * activeRowHeight;
        const curLogicalTop = desiredScrollTopRef.current * scrollScale;
        const alreadyVisible =
          selLogicalTop >= curLogicalTop &&
          selLogicalTop + activeRowHeight <= curLogicalTop + vpH;
        if (!alreadyVisible) {
          scrollToFrameIndex(selectedFrameInfo.index, false, 'center');
          return;
        }
      }
      const domMax = Math.max(0, el.scrollHeight - el.clientHeight);
      const restoreTop = Math.max(0, Math.min(domMax, desiredScrollTopRef.current));
      el.scrollTop = restoreTop;
      setScrollTop(restoreTop);
    });
    return () => window.cancelAnimationFrame(raf);
  }, [
    isActive,
    persistenceKey,
    selectedFrameId,
    selectedFrameInfo,
    activeRowHeight,
    scrollScale,
    viewportHeight,
    scrollToFrameIndex,
  ]);

  // Restore scroll position & ensure the selected frame is visible when opened or selection changes
  useEffect(() => {
    const el = containerRef.current;
    if (!el || totalCount === 0) return;

    const currentVpHeight = el.clientHeight > 0 ? el.clientHeight : viewportHeight;
    const persisted = readPersistedStripState(persistenceKey);

    // 1. On initial mount (or project switch), restore saved scrollTop or center the selected frame
    if (!didRestoreMountScrollRef.current) {
      didRestoreMountScrollRef.current = true;
      const savedTop = Math.max(0, Math.min(maxVirtualScroll, persisted.scrollTop));
      if (selectedFrameInfo) {
        const selLogicalTop = selectedFrameInfo.index * activeRowHeight;
        const savedLogicalTop = savedTop * scrollScale;
        const isSelectedInSavedView =
          savedTop > 0 &&
          selLogicalTop >= savedLogicalTop - activeRowHeight * 0.5 &&
          selLogicalTop + activeRowHeight <= savedLogicalTop + currentVpHeight + activeRowHeight * 0.5;

        if (isSelectedInSavedView) {
          applyScrollTop(savedTop, false);
        } else {
          scrollToFrameIndex(selectedFrameInfo.index, false, 'center');
        }
        writePersistedStripState(persistenceKey, { lastScrolledFrameId: selectedFrameId });
        return;
      }

      if (savedTop > 0) {
        applyScrollTop(savedTop, false);
      }
      return;
    }

    // 2. When selectedFrameId changes while active (or synced), keep it in view if outside current viewport
    if (
      selectedFrameInfo &&
      selectedFrameId !== persisted.lastScrolledFrameId &&
      !isThumbDragging &&
      !isSliderDragging
    ) {
      if (!isActive) {
        // Defer DOM scroll until tab becomes visible (keep persisted.lastScrolledFrameId stale so becameActive centers it)
        return;
      }
      writePersistedStripState(persistenceKey, { lastScrolledFrameId: selectedFrameId });
      const selLogicalTop = selectedFrameInfo.index * activeRowHeight;
      const currentLogicalTop = (el.clientHeight > 0 ? el.scrollTop : desiredScrollTopRef.current) * scrollScale;
      const isVisibleNow =
        selLogicalTop >= currentLogicalTop &&
        selLogicalTop + activeRowHeight <= currentLogicalTop + currentVpHeight;

      if (!isVisibleNow) {
        scrollToFrameIndex(selectedFrameInfo.index, false, 'center');
      }
    }
  }, [
    totalCount,
    selectedFrameId,
    selectedFrameInfo,
    activeRowHeight,
    scrollScale,
    viewportHeight,
    maxVirtualScroll,
    isThumbDragging,
    isSliderDragging,
    isActive,
    persistenceKey,
    applyScrollTop,
    scrollToFrameIndex,
  ]);

  const handleScroll = useCallback(
    (e: React.UIEvent<HTMLDivElement>) => {
      const nextTop = e.currentTarget.scrollTop;
      const now = performance.now();
      const dt = Math.max(1, now - lastScrollTimeRef.current);
      const dy = Math.abs(nextTop - lastScrollTopRef.current);
      const velocityPxPerMs = dy / dt;

      lastScrollTimeRef.current = now;
      lastScrollTopRef.current = nextTop;
      desiredScrollTopRef.current = nextTop;

      setScrollTop(nextTop);
      writePersistedStripState(persistenceKey, { scrollTop: nextTop });

      // Mark as fast scrolling when velocity > 1.8px/ms or thumb/slider is being dragged
      if (velocityPxPerMs > 1.8 || isThumbDragging || isSliderDragging) {
        setIsFastScrolling(true);
      }
      if (scrollHideTimerRef.current) window.clearTimeout(scrollHideTimerRef.current);
      scrollHideTimerRef.current = window.setTimeout(() => {
        if (!isThumbDragging && !isSliderDragging) {
          setIsFastScrolling(false);
        }
      }, 220);
    },
    [isThumbDragging, isSliderDragging, persistenceKey]
  );

  const handleMouseDown = useCallback((e: React.MouseEvent<HTMLDivElement>) => {
    const el = containerRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    // Detect click on the 14px vertical scrollbar track/thumb along the right edge
    if (e.clientX >= rect.right - 20) {
      setIsThumbDragging(true);
      setIsFastScrolling(true);
    }
  }, []);

  // Shift+Wheel or Alt+Wheel accelerates scrolling by 12x for rapid traversal of 10,000+ pages
  const handleWheel = useCallback(
    (e: React.WheelEvent<HTMLDivElement>) => {
      if (e.shiftKey || e.altKey) {
        const el = containerRef.current;
        if (!el) return;
        e.preventDefault();
        const multiplier = e.altKey && e.shiftKey ? 30 : 12;
        const nextTop = Math.max(
          0,
          Math.min(el.scrollHeight - el.clientHeight, el.scrollTop + e.deltaY * multiplier)
        );
        applyScrollTop(nextTop, true);
      }
    },
    [applyScrollTop]
  );

  // Windowed virtual scroller indices (endless scrolling window)
  const isActivelyFastScrolling = isFastScrolling || isThumbDragging || isSliderDragging;
  const effectiveOverscan = isActivelyFastScrolling ? 4 : overscan;
  const startIndex = Math.max(0, Math.floor(logicalScrollTop / activeRowHeight) - effectiveOverscan);
  const endIndex = Math.min(
    Math.max(0, totalCount - 1),
    Math.ceil((logicalScrollTop + viewportHeight) / activeRowHeight) + effectiveOverscan
  );

  // Offset applied so items in visibleSlice always align with the physical scroll position
  const sliceAnchorOffsetPx = clampedScrollTop - logicalScrollTop;

  const visibleSlice = useMemo(() => {
    if (totalCount === 0 || endIndex < startIndex) return [];
    const items: Array<{ frame: FrameItem; index: number }> = [];
    for (let i = startIndex; i <= endIndex; i++) {
      const f = frames[i];
      if (f) items.push({ frame: f, index: i });
    }
    return items;
  }, [frames, totalCount, startIndex, endIndex]);

  // Warm the decoded thumbnail LRU cache around the current viewport during idle moments
  useEffect(() => {
    if (!isActive || isCompactMode || isActivelyFastScrolling || totalCount === 0) return;
    const timer = window.setTimeout(() => {
      const urls: string[] = [];
      const aheadStart = Math.max(0, startIndex - 6);
      const aheadEnd = Math.min(totalCount - 1, endIndex + 10);
      for (let i = aheadStart; i <= aheadEnd; i++) {
        const f = frames[i];
        if (f?.frame_id) {
          urls.push(buildFrameThumbnailUrl(apiBase, f.frame_id));
        }
      }
      if (urls.length > 0) {
        prefetchFrameThumbnails(urls);
      }
    }, 110);
    return () => window.clearTimeout(timer);
  }, [isActive, isCompactMode, isActivelyFastScrolling, totalCount, startIndex, endIndex, frames, apiBase]);

  // Precompute merged covered line intervals across ALL frames so surgical gap-fill frames
  // appended at the end NEVER display misleading "Gap: missing Ln" banners for lines already captured!
  const mergedCoveredIntervals = useMemo<[number, number][]>(() => {
    const raw: [number, number][] = [];
    for (let i = 0; i < frames.length; i++) {
      const tl = Number(frames[i]?.top_line || 0);
      const bl = Number(frames[i]?.bottom_line || tl || 0);
      if (tl > 0 && bl >= tl) {
        raw.push([tl, bl]);
      }
    }
    if (raw.length === 0) return [];
    raw.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const merged: [number, number][] = [raw[0]];
    for (let i = 1; i < raw.length; i++) {
      const last = merged[merged.length - 1];
      if (raw[i][0] <= last[1] + 1) {
        if (raw[i][1] > last[1]) last[1] = raw[i][1];
      } else {
        merged.push([raw[i][0], raw[i][1]]);
      }
    }
    return merged;
  }, [frames]);

  const { trueGapsList, totalMissingGapLines } = useMemo(() => {
    const gaps: Array<{ lo: number; hi: number; frameIdx: number }> = [];
    if (mergedCoveredIntervals.length === 0) {
      return { trueGapsList: gaps, totalMissingGapLines: 0 };
    }
    const findAnchorFrameIdx = (afterLine: number): number => {
      let bestIdx = 0;
      let bestDist = Number.MAX_SAFE_INTEGER;
      for (let i = 0; i < frames.length; i++) {
        const tl = Number(frames[i]?.top_line || 0);
        if (tl >= afterLine) {
          const d = tl - afterLine;
          if (d < bestDist) {
            bestDist = d;
            bestIdx = i;
          }
        }
      }
      return bestIdx;
    };
    if (mergedCoveredIntervals[0][0] > 1) {
      gaps.push({ lo: 1, hi: mergedCoveredIntervals[0][0] - 1, frameIdx: 0 });
    }
    for (let i = 1; i < mergedCoveredIntervals.length; i++) {
      const prevEnd = mergedCoveredIntervals[i - 1][1];
      const nextStart = mergedCoveredIntervals[i][0];
      if (nextStart > prevEnd + 1) {
        gaps.push({ lo: prevEnd + 1, hi: nextStart - 1, frameIdx: findAnchorFrameIdx(nextStart) });
      }
    }
    const missingTotal = gaps.reduce((acc, g) => acc + (g.hi - g.lo + 1), 0);
    return { trueGapsList: gaps, totalMissingGapLines: missingTotal };
  }, [mergedCoveredIntervals, frames]);

  const findUncoveredRange = useCallback(
    (lo: number, hi: number): [number, number] | null => {
      if (lo > hi || mergedCoveredIntervals.length === 0) return lo <= hi ? [lo, hi] : null;
      let cursor = lo;
      for (let i = 0; i < mergedCoveredIntervals.length; i++) {
        const [ivLo, ivHi] = mergedCoveredIntervals[i];
        if (ivHi < cursor) continue;
        if (ivLo > hi) break;
        if (ivLo > cursor) {
          return [cursor, Math.min(hi, ivLo - 1)];
        }
        cursor = ivHi + 1;
        if (cursor > hi) return null;
      }
      return cursor <= hi ? [cursor, hi] : null;
    },
    [mergedCoveredIntervals]
  );

  // Compute current indicator frame & line for floating badge and horizontal fader bar
  const indicatorInfo = useMemo(() => {
    if (totalCount === 0) {
      return { focusIdx: 0, pageNum: 1, lineNum: 1, totalLinesCount: totalLines || 0, ratio: 0 };
    }
    const ratio =
      maxVirtualScroll > 0
        ? Math.max(0, Math.min(1, clampedScrollTop / maxVirtualScroll))
        : 0;
    // Proportional focusIdx aligns 1:1 with the horizontal range fader across 0..totalCount-1 with zero bounce-back
    const focusIdx =
      totalCount <= 1
        ? 0
        : Math.min(totalCount - 1, Math.max(0, Math.round(ratio * (totalCount - 1))));
    const currentFrame = frames[focusIdx] || frames[0];
    const isVeryFirst = focusIdx === 0;
    const pageNum =
      isVeryFirst && (!currentFrame?.page_index || currentFrame.page_index > 1) && !hasPage1InSet
        ? 1
        : currentFrame?.page_index || focusIdx + 1;
    const lineNum = currentFrame?.top_line || 1;
    const lastFrame = frames[totalCount - 1];
    const effectiveTotalLines = Math.max(
      totalLines || 0,
      lastFrame?.bottom_line || 0,
      lineNum
    );
    return {
      focusIdx,
      pageNum,
      lineNum,
      wrapBadge: currentFrame?.wrap_telemetry?.is_zero_gutter
        ? `${currentFrame.wrap_telemetry.gutter_badge} (${currentFrame.wrap_telemetry.top_pd_badge})`
        : '',
      totalLinesCount: effectiveTotalLines,
      clockLabel: formatFrameClockTime(frameTimestampsMs[focusIdx] ?? null),
      ratio,
    };
  }, [
    frames,
    frameTimestampsMs,
    totalCount,
    clampedScrollTop,
    maxVirtualScroll,
    totalLines,
    hasPage1InSet,
  ]);

  // Handle direct Page#, Line#, or zero-gutter PageDown query (e.g. "100", "L5000", "PD589", "L631+PD48")
  const handleJumpSubmit = useCallback(
    (e?: React.FormEvent) => {
      if (e) e.preventDefault();
      const raw = jumpInput.trim();
      if (!raw || totalCount === 0) return;

      const anchorPdMatch = raw.match(/^l(?:n|ine)?\s*(\d+)\s*[+\s]\s*pd\s*(\d+)/i);
      const topPdMatch = raw.match(/^pd\s*(\d+)$/i);
      const isLineQuery = /^l(n|ine)?\s*\d+/i.test(raw);
      const numericVal = parseInt(raw.replace(/[^0-9]/g, ''), 10);

      let targetIdx = -1;
      if (anchorPdMatch) {
        const qParent = parseInt(anchorPdMatch[1], 10);
        const qPd = parseInt(anchorPdMatch[2], 10);
        targetIdx = frames.findIndex(
          (f) =>
            f.wrap_telemetry?.is_zero_gutter &&
            f.wrap_telemetry.parent_line === qParent &&
            f.wrap_telemetry.pd_from_parent >= qPd
        );
        if (targetIdx === -1) {
          targetIdx = frames.findIndex(
            (f) => f.wrap_telemetry?.is_zero_gutter && f.wrap_telemetry.parent_line === qParent
          );
        }
      } else if (topPdMatch) {
        const qTopPd = parseInt(topPdMatch[1], 10);
        targetIdx = frames.findIndex(
          (f) => f.wrap_telemetry?.is_zero_gutter && f.wrap_telemetry.pd_from_top >= qTopPd
        );
        if (targetIdx === -1 && qTopPd > 0 && qTopPd < totalCount) {
          targetIdx = qTopPd;
        }
      } else {
        if (isNaN(numericVal) || numericVal <= 0) return;
        if (isLineQuery) {
          // Find frame covering this line number
          targetIdx = frames.findIndex(
            (f) => f.top_line <= numericVal && f.bottom_line >= numericVal
          );
          if (targetIdx === -1) {
            targetIdx = frames.findIndex((f) => f.top_line >= numericVal);
          }
        } else {
          // Try matching by page_index first
          targetIdx = frames.findIndex((f) => f.page_index === numericVal);
          if (targetIdx === -1) {
            if (numericVal <= totalCount) {
              targetIdx = numericVal - 1;
            } else {
              // Fallback: user typed a line number larger than page count
              targetIdx = frames.findIndex(
                (f) => f.top_line <= numericVal && f.bottom_line >= numericVal
              );
            }
          }
        }
      }

      if (targetIdx < 0) targetIdx = totalCount - 1;
      scrollToFrameIndex(targetIdx, false, 'center');
      const targetFrame = frames[targetIdx];
      if (targetFrame) {
        onSelectFrame(targetFrame);
      }
      setJumpInput('');
    },
    [jumpInput, totalCount, frames, scrollToFrameIndex, onSelectFrame]
  );

  // Toggle between Thumbnail mode (206px) and Compact mode (54px) while keeping the same focused frame in view
  const handleToggleCompactMode = useCallback(() => {
    const currentIdx = selectedFrameInfo ? selectedFrameInfo.index : indicatorInfo.focusIdx;
    const nextCompact = !isCompactMode;
    setIsCompactMode(nextCompact);
    writePersistedStripState(persistenceKey, { compact: nextCompact });
    window.requestAnimationFrame(() => {
      const el = containerRef.current;
      if (!el) return;
      const vpH = el.clientHeight > 0 ? el.clientHeight : viewportHeight;
      const nextRowH = nextCompact ? COMPACT_ROW_HEIGHT : rowHeight;
      const nextRawTotal = totalCount * nextRowH;
      const nextVirtTotal = Math.max(vpH, Math.min(MAX_VIRTUAL_SCROLL_HEIGHT_PX, nextRawTotal));
      const nextMaxRaw = Math.max(0, nextRawTotal - vpH);
      const nextMaxVirt = Math.max(0, nextVirtTotal - vpH);
      const nextScale =
        nextRawTotal > MAX_VIRTUAL_SCROLL_HEIGHT_PX && nextMaxVirt > 0
          ? nextMaxRaw / nextMaxVirt
          : 1;
      const nextLogical = Math.max(0, Math.min(nextMaxRaw, currentIdx * nextRowH));
      const nextTop = Math.max(0, Math.min(nextMaxVirt, Math.round(nextLogical / nextScale)));
      el.scrollTop = nextTop;
      desiredScrollTopRef.current = el.scrollTop;
      setScrollTop(el.scrollTop);
      writePersistedStripState(persistenceKey, { scrollTop: el.scrollTop });
    });
  }, [selectedFrameInfo, indicatorInfo.focusIdx, isCompactMode, rowHeight, totalCount, viewportHeight, persistenceKey]);

  const badgeTopPx = Math.max(
    64,
    Math.min(viewportHeight - 44, Math.round(indicatorInfo.ratio * (viewportHeight - 96)) + 64)
  );

  return (
    <div
      className="virtualized-strip-wrapper"
      style={{
        position: 'relative',
        flex: '1 1 0%',
        minHeight: 0,
        height: 0,
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
      }}
    >
      {/* Fast Page Scrubber, Step Controls, Direct Jump & Compact Density Bar */}
      {totalCount > 0 && (
        <div className="frame-strip-scrubber-bar" data-testid="frame-strip-scrubber-bar">
          <div className="frame-strip-scrubber-row">
            <button
              type="button"
              className="scrubber-step-btn"
              title="Jump to Page 1 (Top)"
              onClick={() => scrollToFrameIndex(0, false, 'top')}
            >
              <ChevronsUp size={11} />
              <span>1</span>
            </button>
            <button
              type="button"
              className="scrubber-step-btn"
              title="Back 100 Pages"
              onClick={() => scrollToFrameIndex(indicatorInfo.focusIdx - 100, true, 'proportional')}
            >
              -100
            </button>
            <input
              type="range"
              className="frame-strip-range-slider"
              data-testid="frame-strip-range-slider"
              min={0}
              max={Math.max(0, totalCount - 1)}
              value={indicatorInfo.focusIdx}
              title={`Scrub Pages 1 .. ${totalCount} (Current: Page ${indicatorInfo.pageNum}, Line ${indicatorInfo.lineNum})`}
              onPointerDown={() => {
                setIsSliderDragging(true);
                setIsFastScrolling(true);
              }}
              onMouseDown={() => {
                setIsSliderDragging(true);
                setIsFastScrolling(true);
              }}
              onChange={(e) => {
                const idx = parseInt(e.target.value, 10);
                if (!isNaN(idx)) {
                  scrollToFrameIndex(idx, true, 'proportional');
                }
              }}
            />
            <button
              type="button"
              className="scrubber-step-btn"
              title="Forward 100 Pages"
              onClick={() => scrollToFrameIndex(indicatorInfo.focusIdx + 100, true, 'proportional')}
            >
              +100
            </button>
            <button
              type="button"
              className="scrubber-step-btn"
              title={`Jump to Last Page (${totalCount})`}
              onClick={() => scrollToFrameIndex(totalCount - 1, false, 'proportional')}
            >
              <span>{totalCount}</span>
              <ChevronsDown size={11} />
            </button>
          </div>

          <div className="frame-strip-jump-row">
            <span
              className="scrubber-position-readout"
              data-testid="frame-strip-position-readout"
              title="Hold Shift+Wheel or Alt+Wheel for 12x turbo scroll"
            >
              Pg <strong>{indicatorInfo.pageNum}</strong>/{totalCount} •{' '}
              {indicatorInfo.wrapBadge ? (
                <strong style={{ color: '#f472b6' }}>{indicatorInfo.wrapBadge}</strong>
              ) : (
                <>
                  Ln <strong>{indicatorInfo.lineNum}</strong>
                </>
              )}
            </span>

            <form className="scrubber-jump-form" onSubmit={handleJumpSubmit}>
              <input
                type="text"
                className="scrubber-jump-input"
                placeholder="Pg#, L#, PD#"
                value={jumpInput}
                onChange={(e) => setJumpInput(e.target.value)}
                title="Enter Page# (100), Line# (L631), Top PD# (PD589), or Anchor PD (L631+PD48)"
                data-testid="frame-strip-jump-input"
              />
              <button
                type="submit"
                className="scrubber-jump-go-btn"
                title="Jump to Page or Line"
              >
                <CornerDownLeft size={10} />
              </button>
            </form>

            <button
              type="button"
              className={`scrubber-density-btn ${isCompactMode ? 'active' : ''}`}
              onClick={handleToggleCompactMode}
              title={
                isCompactMode
                  ? 'Switch to Thumbnail Cards (206px)'
                  : 'Switch to Compact List Mode (54px — 3.8x faster scrolling)'
              }
              data-testid="frame-strip-density-toggle"
            >
              {isCompactMode ? <LayoutGrid size={11} /> : <List size={11} />}
              <span>{isCompactMode ? 'Thumb' : 'Compact'}</span>
            </button>
          </div>

          {totalCount > 0 && frames.some((f) => f.image_available === false) && (() => {
            const missingPngs = frames.filter((f) => f.image_available === false).length;
            return (
              <div
                data-testid="frame-missing-png-banner"
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: '6px',
                  padding: '2px 7px',
                  borderRadius: '4px',
                  background: 'rgba(248, 81, 73, 0.14)',
                  border: '1px solid rgba(248, 81, 73, 0.45)',
                  fontSize: '9.5px',
                  fontFamily: 'var(--font-mono, monospace)',
                  color: '#fca5a5',
                }}
                title="These frame records exist in SQLite, but their full-resolution PNGs are missing from server/storage/frames/. Clicking a cached thumbnail shows its cached preview; run G3 to recapture HD PNGs."
              >
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', fontWeight: 700, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  <AlertCircle size={10} color="#f87171" />
                  <span>{missingPngs}/{totalCount} HD PNGs missing on disk</span>
                </span>
              </div>
            );
          })()}

          {totalCount > 0 && (
            trueGapsList.length > 0 ? (
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: '6px',
                  padding: '2px 7px',
                  borderRadius: '4px',
                  background: 'rgba(245, 158, 11, 0.16)',
                  border: '1px solid rgba(245, 158, 11, 0.5)',
                  fontSize: '9.5px',
                  fontFamily: 'var(--font-mono, monospace)',
                  color: '#fde68a',
                  cursor: 'pointer',
                }}
                data-testid="frame-gap-jumper"
                title="Click to jump directly to each missing line gap across all captured frames"
                onClick={() => {
                  const nextPos = gapCursor % trueGapsList.length;
                  const target = trueGapsList[nextPos];
                  setGapCursor((nextPos + 1) % trueGapsList.length);
                  scrollToFrameIndex(target.frameIdx, false, 'center');
                  const fTarget = frames[target.frameIdx];
                  if (fTarget) onSelectFrame(fTarget);
                }}
              >
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', fontWeight: 700, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  <AlertCircle size={10} color="#fbbf24" />
                  <span>
                    {trueGapsList.length} Gap{trueGapsList.length === 1 ? '' : 's'} ({totalMissingGapLines}L · L{trueGapsList[0].lo}–{trueGapsList[0].hi})
                  </span>
                </span>
                <span style={{ fontSize: '9px', color: '#fef3c7', fontWeight: 700, flexShrink: 0 }}>
                  Jump →
                </span>
              </div>
            ) : (
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: '6px',
                  padding: '2px 7px',
                  borderRadius: '4px',
                  background: 'rgba(16, 185, 129, 0.12)',
                  border: '1px solid rgba(16, 185, 129, 0.35)',
                  fontSize: '9.5px',
                  fontFamily: 'var(--font-mono, monospace)',
                  color: '#6ee7b7',
                }}
                data-testid="frame-zero-gap-badge"
                title="All captured line ranges are 100% contiguous with zero missing lines"
              >
                <span style={{ fontWeight: 700 }}>✓ 0 Line Gaps (100% Contiguous)</span>
              </div>
            )
          )}

          {delayFrameIndices.length > 0 && (
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '6px',
                padding: '2px 7px',
                borderRadius: '4px',
                background: 'rgba(248, 81, 73, 0.12)',
                border: '1px solid rgba(248, 81, 73, 0.35)',
                fontSize: '9.5px',
                fontFamily: 'var(--font-mono, monospace)',
                color: '#fca5a5',
                cursor: 'pointer',
              }}
              data-testid="frame-delay-jumper"
              title="Click to cycle through frames with >= 45s capture delays/gaps"
              onClick={() => {
                const nextPos = delayCursor % delayFrameIndices.length;
                const targetIdx = delayFrameIndices[nextPos];
                setDelayCursor((nextPos + 1) % delayFrameIndices.length);
                scrollToFrameIndex(targetIdx, false, 'center');
                const fTarget = frames[targetIdx];
                if (fTarget) onSelectFrame(fTarget);
              }}
            >
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', fontWeight: 700 }}>
                <Clock size={10} color="#f87171" />
                <span>{delayFrameIndices.length} Capture Delay{delayFrameIndices.length === 1 ? '' : 's'} (≥45s)</span>
              </span>
              <span style={{ fontSize: '9px', color: '#fecaca', fontWeight: 600 }}>
                Jump →
              </span>
            </div>
          )}

          {selectedFrameInfo && (
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '6px',
                marginTop: '2px',
                padding: '2px 7px',
                borderRadius: '4px',
                background: 'var(--color-primary-soft)',
                border: '1px solid var(--color-primary-border)',
                fontSize: '9.5px',
                fontFamily: 'var(--font-mono, monospace)',
                color: 'var(--color-primary)',
                cursor: 'pointer',
              }}
              onClick={() => {
                scrollToFrameIndex(selectedFrameInfo.index, false, 'center');
              }}
              title="Click to center the currently selected frame in the Captured Frames list"
              data-testid="selected-frame-status-pill"
            >
              <span style={{ fontWeight: 700, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                Pg {selectedFrameInfo.pageNum}/{totalCount} &middot;{' '}
                {selectedFrameInfo.frame.wrap_telemetry?.is_zero_gutter
                  ? `${selectedFrameInfo.frame.wrap_telemetry.gutter_badge} (${selectedFrameInfo.frame.wrap_telemetry.top_pd_badge})`
                  : `Ln ${selectedFrameInfo.frame.top_line}→${selectedFrameInfo.frame.bottom_line}`}
              </span>
              <span
                style={{
                  fontSize: '9px',
                  fontWeight: 600,
                  padding: '0 4px',
                  borderRadius: '3px',
                  background: 'rgba(11, 14, 20, 0.5)',
                  color: 'var(--text-main)',
                  flexShrink: 0,
                }}
              >
                Center
              </span>
            </div>
          )}
        </div>
      )}

      <div
        ref={containerRef}
        className="frames-list virtualized-frame-strip pane-scrollable-with-buffer"
        onScroll={handleScroll}
        onMouseDown={handleMouseDown}
        onWheel={handleWheel}
        data-testid="virtualized-frame-strip"
      >
        {totalCount === 0 ? (
          <div className="drop-zone-placeholder" style={{ cursor: 'default' }}>
            <span style={{ fontWeight: 600, color: '#e6edf3' }}>Captured Frames</span>
            <span style={{ fontSize: '11px', color: '#8b949e' }}>
              Settled {devDisplayName} frames appear here automatically
            </span>
          </div>
        ) : (
          <div
            className="virtualized-frame-inner"
            style={{
              position: 'relative',
              width: '100%',
              height: `${totalVirtualHeight}px`,
              minHeight: `${totalVirtualHeight}px`,
              flexShrink: 0,
            }}
          >
            {visibleSlice.map(({ frame: f, index: idx }) => {
              const prevFrame = idx > 0 ? frames[idx - 1] : null;
              const isSurgicalGapFill = Boolean(
                String(f.model_used || '').toLowerCase().includes('gap-fill')
              );
              const leadingStartGap: [number, number] | null =
                idx === 0 && f.top_line > 1 ? findUncoveredRange(1, f.top_line - 1) : null;
              const uncoveredGap =
                leadingStartGap ||
                (prevFrame &&
                prevFrame.bottom_line > 0 &&
                f.top_line > prevFrame.bottom_line + 1
                  ? findUncoveredRange(prevFrame.bottom_line + 1, f.top_line - 1)
                  : null);
              const hasGap = uncoveredGap !== null;
              const nonSeqJumpLines =
                !hasGap &&
                isSurgicalGapFill &&
                prevFrame &&
                prevFrame.bottom_line > 0 &&
                f.top_line > prevFrame.bottom_line + 1
                  ? f.top_line - prevFrame.bottom_line - 1
                  : 0;
              const isSelected = selectedFrameIds.has(f.frame_id);
              const isVeryFirstFrame = idx === 0;
              const displayPageNum =
                isVeryFirstFrame && (!f.page_index || f.page_index > 1) && !hasPage1InSet
                  ? 1
                  : f.page_index || idx + 1;

              const curTsMs = frameTimestampsMs[idx] ?? null;
              const prevTsMs = idx > 0 ? (frameTimestampsMs[idx - 1] ?? null) : null;
              const deltaFromPrevMs =
                curTsMs !== null && prevTsMs !== null && curTsMs >= prevTsMs
                  ? curTsMs - prevTsMs
                  : null;

              const itemTopPx = Math.round(idx * activeRowHeight + sliceAnchorOffsetPx);

              return (
                <div
                  key={f.frame_id}
                  className="virtualized-frame-row"
                  style={{
                    position: 'absolute',
                    top: 0,
                    left: 0,
                    right: 0,
                    height: `${activeRowHeight}px`,
                    transform: `translateY(${itemTopPx}px)`,
                    paddingBottom: isCompactMode ? '4px' : '8px',
                    display: 'flex',
                    flexDirection: 'column',
                    justifyContent: 'flex-start',
                    gap: '4px',
                    boxSizing: 'border-box',
                  }}
                >
                  {!isCompactMode && hasGap && uncoveredGap && (
                    <div className="gap-alert-tag" style={{ padding: '1px 6px', fontSize: '9.5px' }}>
                      <AlertCircle size={10} />
                      <span>
                        Gap: missing Ln {uncoveredGap[0]} → {uncoveredGap[1]}
                      </span>
                    </div>
                  )}
                  {!isCompactMode && !hasGap && isSurgicalGapFill && (
                    <div
                      className="gap-alert-tag"
                      style={{
                        padding: '1px 6px',
                        fontSize: '9.5px',
                        background: 'rgba(56, 189, 248, 0.12)',
                        borderColor: 'rgba(56, 189, 248, 0.4)',
                        color: '#7dd3fc',
                      }}
                      title="Out-of-order surgical gap-fill capture (lines between adjacent gap-fill cards were captured on earlier pages)"
                    >
                      <span>
                        Gap-Fill Ln {f.top_line}–{f.bottom_line}
                        {nonSeqJumpLines > 0 ? ` (out-of-order +${nonSeqJumpLines}L)` : ''}
                      </span>
                    </div>
                  )}
                  <LazyFrameCard
                    frame={f}
                    isSelected={isSelected}
                    isActive={selectedFrameId === f.frame_id}
                    displayPageNum={displayPageNum}
                    capturedAtMs={curTsMs}
                    deltaFromPrevMs={deltaFromPrevMs}
                    apiBase={apiBase}
                    reprocessingFrameId={reprocessingFrameId}
                    deletingFrameId={deletingFrameId}
                    defaultVisible={true}
                    isFastScrolling={isActivelyFastScrolling}
                    compact={isCompactMode}
                    onClick={() => onSelectFrame(f)}
                    onDoubleClick={(e) => onDoubleClickFrame(f, e)}
                    onToggleSelect={(e) => onToggleSelectFrame(f.frame_id, e)}
                    onReprocess={(e) => onReprocessFrame(f.frame_id, e)}
                    onUpdatePosition={(delta) => onUpdateFramePosition(f.frame_id, delta)}
                    onOpenTrace={(e) => onOpenTrace(f.frame_id, e)}
                    onDelete={(e) => onDeleteFrame(f.frame_id, e)}
                  />
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Fast-scroll floating indicator badge */}
      {totalCount > 0 && isActivelyFastScrolling && (
        <div
          className={`fast-scroll-indicator-badge ${isThumbDragging || isSliderDragging ? 'thumb-dragging' : ''}`}
          style={{ top: `${badgeTopPx}px` }}
          data-testid="frame-strip-scroll-badge"
        >
          <span className="fast-scroll-badge-dot" />
          <span>
            Page {indicatorInfo.pageNum} / {totalCount} • Line {indicatorInfo.lineNum} /{' '}
            {indicatorInfo.totalLinesCount}
            {indicatorInfo.clockLabel ? ` • ${indicatorInfo.clockLabel}` : ''}
          </span>
        </div>
      )}
    </div>
  );
};

export default VirtualizedFrameStrip;
