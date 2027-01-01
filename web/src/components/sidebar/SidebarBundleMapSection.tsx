import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  Braces,
  Camera,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
  Copy,
  CornerDownLeft,
  Cpu,
  Download,
  FileJson,
  Layers,
  LayoutGrid,
  List,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  X,
} from 'lucide-react';
import type {
  BundleMapArtifact,
  BundleMapAuditReport,
  BundleMapFrame,
  BundleMapSummary,
  FrameData,
} from '../../types';
import { formatBytesCompact } from '../../utils/formatters';
import { loadExplorerTreeState, saveExplorerTreeState } from '../../utils/workspaceStateStore';
import {
  computeFrameGapIndices,
  frameDataToBundleMapFrame,
  partitionMapFramesForJson,
  resolveImageSrc,
  triggerTextDownload,
  type MapDrawerViewMode,
} from '../map/mapArtifactUtils';

export interface MapDrawerOpenPayload {
  bundleId: string;
  bundleName: string;
  mapFileName: string;
  frameIndex: number;
  initialView?: MapDrawerViewMode;
  artifact?: BundleMapArtifact | null;
}

export interface SidebarBundleMapSectionProps {
  apiBase?: string;
  bundleId: string;
  bundleName: string;
  mapFileName: string;
  mapSummary?: BundleMapSummary | null;
  totalParts: number;
  totalFiles: number;
  totalLines: number;
  mapSizeLabel: string;
  mapFramesCount?: number;
  liveMapFrames?: FrameData[];
  /** Currently shared/cached BundleMapArtifact from App (if already fetched) */
  sharedArtifact?: BundleMapArtifact | null;
  /** Whether the Left Map Slide-Out Drawer is currently open for this bundle */
  isMapDrawerOpen: boolean;
  /** Currently active frame index in the Left Map Slide-Out Drawer (when open for this bundle) */
  activeDrawerFrameIndex: number;
  /** Callback when artifact is loaded or updated (e.g., fetch, live WS frame, Re-OCR) */
  onArtifactChange?: (bundleId: string, artifact: BundleMapArtifact) => void;
  /** Toggle or open the Left Sidebar Map Slide-Out Drawer (from the pink-box MAP button, image click, or map.json) */
  onToggleMapDrawer: (payload: MapDrawerOpenPayload) => void;
  /** Always open/focus the Left Sidebar Map Slide-Out Drawer synced to a specific image/view */
  onOpenMapDrawer: (payload: MapDrawerOpenPayload) => void;
}

export const SidebarBundleMapSection: React.FC<SidebarBundleMapSectionProps> = ({
  apiBase = '',
  bundleId,
  bundleName,
  mapFileName,
  mapSummary,
  totalParts,
  totalFiles,
  totalLines,
  mapSizeLabel,
  mapFramesCount = 0,
  liveMapFrames = [],
  sharedArtifact,
  isMapDrawerOpen,
  activeDrawerFrameIndex,
  onArtifactChange,
  onToggleMapDrawer,
  onOpenMapDrawer,
}) => {
  const mapScopeKey = `map_${bundleId}`;

  // By default, `_map.md` is expanded so nested `map.json` is immediately visible underneath it
  const [mapChipExpanded, setMapChipExpanded] = useState<boolean>(() => {
    try {
      return !loadExplorerTreeState().collapsedMapChipKeys.includes(mapScopeKey);
    } catch {
      return true;
    }
  });
  const [mapJsonFramesExpanded, setMapJsonFramesExpanded] = useState<boolean>(() => {
    try {
      return loadExplorerTreeState().expandedMapJsonKeys.includes(mapScopeKey);
    } catch {
      return false;
    }
  });
  const [outerFramesExpanded, setOuterFramesExpanded] = useState(false);

  const [localArtifact, setLocalArtifact] = useState<BundleMapArtifact | null>(sharedArtifact || null);
  const localArtifactRef = useRef<BundleMapArtifact | null>(sharedArtifact || null);
  localArtifactRef.current = sharedArtifact || localArtifact;
  const [loading, setLoading] = useState(false);
  const [reocring, setReocring] = useState(false);
  const [reocrNote, setReocrNote] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [auditOpen, setAuditOpen] = useState(false);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  // Embedded Yellow-Box Map Image Captures Navigator state
  const [selectedFrameIndex, setSelectedFrameIndex] = useState<number>(0);
  const [isCompactThumbs, setIsCompactThumbs] = useState<boolean>(false);
  const [jumpInput, setJumpInput] = useState<string>('');

  const capturesScrollRef = useRef<HTMLDivElement | null>(null);
  const frameItemRefs = useRef<Record<number, HTMLButtonElement | null>>({});
  const fetchedOnceRef = useRef<string>('');

  // Keep synced with shared artifact from parent (e.g. if Re-OCR triggered from inside Slide-Out Drawer)
  useEffect(() => {
    if (sharedArtifact && sharedArtifact.bundle_id === bundleId) {
      setLocalArtifact(sharedArtifact);
    }
  }, [sharedArtifact, bundleId]);

  // Keep selectedFrameIndex synced when user navigates Prev/Next or clicks OCR lines inside the Left Slide-Out Drawer
  useEffect(() => {
    if (isMapDrawerOpen && Number.isFinite(activeDrawerFrameIndex) && activeDrawerFrameIndex >= 0) {
      setSelectedFrameIndex(activeDrawerFrameIndex);
    }
  }, [isMapDrawerOpen, activeDrawerFrameIndex]);

  const artifact = sharedArtifact && sharedArtifact.bundle_id === bundleId ? sharedArtifact : localArtifact;

  const fetchMapArtifact = useCallback(async (): Promise<BundleMapArtifact | null> => {
    if (!bundleId) return null;
    setLoading(true);
    setErrorMsg(null);
    try {
      const qs = new URLSearchParams();
      if (bundleName) qs.set('bundle_name', bundleName);
      if (mapFileName) qs.set('map_file_name', mapFileName);
      const url = `${apiBase}/api/projects/bundle/${encodeURIComponent(bundleId)}/map${qs.toString() ? `?${qs.toString()}` : ''}`;
      const res = await fetch(url);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data: BundleMapArtifact = await res.json();
      setLocalArtifact(data);
      onArtifactChange?.(bundleId, data);
      return data;
    } catch (e: any) {
      fetchedOnceRef.current = '';
      setErrorMsg(e?.message || 'Failed to load _map.md artifact');
      return null;
    } finally {
      setLoading(false);
    }
  }, [apiBase, bundleId, bundleName, mapFileName, onArtifactChange]);

  // Auto-fetch map artifact when expanded or when map.json images are expanded.
  // Re-fetch whenever `mapSummary` reports more frames, a newer `captured_at`, a `live_capturing`
  // flip (`true -> false`), or a `parse_mode` / `stitched_lines_count` upgrade.
  const summaryFramesCount = Number(mapSummary?.map_frames_captured || 0);
  const summaryCapturedAt = String(mapSummary?.captured_at || '');
  const summaryParseMode = String(mapSummary?.parse_mode || '');
  const summaryStitchedLines = Number(mapSummary?.stitched_lines_count || 0);
  const summaryLiveCapturing = Boolean(mapSummary?.live_capturing);
  const artifactHasJson = Boolean(
    artifact?.recreated_map_json && Object.keys(artifact.recreated_map_json).length > 0
  );
  useEffect(() => {
    if (!bundleId) return;
    if (!mapChipExpanded && !mapJsonFramesExpanded) return;
    const summaryKey = `${bundleId}:${mapFileName}:${summaryFramesCount}:${summaryCapturedAt}:${summaryParseMode}:${summaryStitchedLines}:${summaryLiveCapturing ? '1' : '0'}`;
    const key = `${summaryKey}:${artifactHasJson ? '1' : '0'}`;
    const artifactFramesCount = artifact?.map_frames?.length || 0;
    const staleFrames = summaryFramesCount > 0 && artifactFramesCount < summaryFramesCount;
    if (
      artifact &&
      !staleFrames &&
      (fetchedOnceRef.current === key ||
        (artifactHasJson && fetchedOnceRef.current === `${summaryKey}:0`))
    ) {
      return;
    }
    fetchedOnceRef.current = key;
    void fetchMapArtifact();
  }, [
    bundleId,
    mapFileName,
    mapChipExpanded,
    mapJsonFramesExpanded,
    artifact,
    artifactHasJson,
    summaryFramesCount,
    summaryCapturedAt,
    summaryParseMode,
    summaryStitchedLines,
    summaryLiveCapturing,
    fetchMapArtifact,
  ]);

  // Subscribe to live WS `_map.md` frame captures during G1 so Explorer updates in real time
  useEffect(() => {
    const onLiveMapFrame = (ev: Event) => {
      const detail = (ev as CustomEvent)?.detail;
      if (!detail || !detail.frame?.frame_id) return;
      const evBid = String(detail.bundle_id || '').trim().toLowerCase();
      if (evBid && evBid !== String(bundleId || '').trim().toLowerCase()) return;
      const incoming = detail.frame;
      const nextFrame: BundleMapFrame = {
        page_index: Number(incoming.page_index || 1),
        frame_id: String(incoming.frame_id),
        filename: String(incoming.filename || `${incoming.frame_id}.png`),
        file_path: incoming.file_path,
        file_size: Number(incoming.file_size || 0),
        image_url: String(incoming.image_url || `/api/frames/${incoming.frame_id}/image`),
        thumbnail_url: String(
          incoming.thumbnail_url || `/api/frames/${incoming.frame_id}/thumbnail?w=320&h=256&q=80&fmt=webp`
        ),
        top_line: Number(incoming.top_line || 0),
        safe_bottom_line: Number(incoming.safe_bottom_line || incoming.bottom_line || 0),
        bottom_line: Number(incoming.bottom_line || 0),
        lines_count: Number(incoming.lines_count || 0),
        has_codescan_map_start: Boolean(incoming.has_codescan_map_start),
        has_codescan_map_end: Boolean(incoming.has_codescan_map_end),
        captured_at: String(incoming.captured_at || ''),
        exists: true,
      };
      const prev = localArtifactRef.current;
      const base: BundleMapArtifact = prev || {
        status: 'ok',
        found: true,
        bundle_id: bundleId,
        bundle_name: String(detail.bundle_name || bundleName || bundleId),
        map_file_name: String(detail.map_file_name || mapFileName || `${bundleName}_map.md`),
        map_files: [String(detail.map_file_name || mapFileName || `${bundleName}_map.md`)],
        parse_mode: 'capturing_live',
        map_eof_total_lines: Number(detail.map_eof_total_lines || 0),
        totals: {
          total_parts: totalParts,
          total_project_files: totalFiles,
          total_lines: totalLines,
          total_chars: 0,
          total_size_bytes: 0,
          total_size_kb: 0,
          map_frames_captured: Number(detail.map_frames_captured || 1),
          stitched_lines_count: 0,
        },
        map_frames: [],
        ocr_map_lines: [],
        stitched_markdown: '',
        recreated_map_json: {},
        parts: [],
      };
      const existingFrames = Array.isArray(base.map_frames) ? base.map_frames : [];
      const idx = existingFrames.findIndex((f) => f.frame_id === nextFrame.frame_id);
      const updatedFrames =
        idx >= 0
          ? existingFrames.map((f, i) => (i === idx ? nextFrame : f))
          : [...existingFrames, nextFrame].sort((a, b) => (a.page_index || 0) - (b.page_index || 0));
      const updated: BundleMapArtifact = {
        ...base,
        found: true,
        map_eof_total_lines: Math.max(
          Number(base.map_eof_total_lines || 0),
          Number(detail.map_eof_total_lines || 0)
        ),
        totals: {
          ...base.totals,
          map_frames_captured: Math.max(updatedFrames.length, Number(detail.map_frames_captured || 0)),
        },
        map_frames: updatedFrames,
      };
      localArtifactRef.current = updated;
      setLocalArtifact(updated);
      onArtifactChange?.(bundleId, updated);
    };
    window.addEventListener('rehydrate:map-frame-captured', onLiveMapFrame);
    return () => window.removeEventListener('rehydrate:map-frame-captured', onLiveMapFrame);
  }, [bundleId, bundleName, mapFileName, totalParts, totalFiles, totalLines, onArtifactChange]);

  // Unified mapFrames list (prefer full artifact.map_frames, fallback to liveMapFrames)
  const mapFrames: BundleMapFrame[] = useMemo(() => {
    if (artifact?.map_frames && artifact.map_frames.length > 0) return artifact.map_frames;
    if (liveMapFrames.length > 0) return liveMapFrames.map((f, idx) => frameDataToBundleMapFrame(f, idx));
    return [];
  }, [artifact?.map_frames, liveMapFrames]);

  const { mapJsonEntries, outerEntries } = useMemo(
    () => partitionMapFramesForJson(mapFrames, artifact),
    [mapFrames, artifact]
  );

  const frameGapIndices = useMemo(() => computeFrameGapIndices(mapFrames), [mapFrames]);

  const clampedFrameIdx = mapFrames.length > 0 ? Math.min(selectedFrameIndex, mapFrames.length - 1) : 0;
  const activeFrame: BundleMapFrame | null = mapFrames.length > 0 ? mapFrames[clampedFrameIdx] : null;
  const stepDelta = mapFrames.length > 250 ? 50 : mapFrames.length > 80 ? 25 : 10;

  // Consolidated Red-Box metadata (artifact overrides summary where available)
  const displayMapName = artifact?.map_file_name || mapSummary?.map_file_name || mapFileName;
  const parseMode = artifact?.parse_mode || mapSummary?.parse_mode || '';
  const stopGateTriggered = Boolean(artifact?.stop_gate_triggered ?? mapSummary?.stop_gate_triggered);
  const mapEndLine = Number(artifact?.map_end_line ?? mapSummary?.map_end_line ?? 0);
  const mapEofTotalLines = Number(artifact?.map_eof_total_lines ?? mapSummary?.map_eof_total_lines ?? 0);
  const offlineOverlayDetected = Boolean(artifact?.offline_overlay_detected ?? mapSummary?.offline_overlay_detected);
  const audit: BundleMapAuditReport | null = artifact?.audit ?? mapSummary?.audit ?? null;
  const needsReocr = Boolean(
    artifact?.needs_reocr ?? mapSummary?.needs_reocr ?? artifact?.ocr_lines_source === 'unscanned_captures'
  );
  const ocrBlockedByGaps = Boolean(artifact?.ocr_blocked_by_gaps ?? mapSummary?.ocr_blocked_by_gaps);

  const totalGapCount = useMemo(() => {
    const reported =
      artifact?.gap_count ??
      artifact?.capture_gap_count ??
      mapSummary?.gap_count ??
      mapSummary?.capture_gap_count ??
      audit?.gap_count ??
      (Array.isArray(audit?.missing_line_ranges) ? audit.missing_line_ranges.length : undefined);
    if (typeof reported === 'number' && Number.isFinite(reported)) {
      return Math.max(0, reported);
    }
    return frameGapIndices.length;
  }, [artifact, mapSummary, audit, frameGapIndices.length]);

  const totalMissingLines = Number(
    artifact?.missing_lines_count ?? mapSummary?.missing_lines_count ?? audit?.missing_lines_count ?? 0
  );
  const preOcrGatePassed = Boolean(
    artifact?.pre_ocr_gate_passed ??
      mapSummary?.pre_ocr_gate_passed ??
      (totalGapCount === 0 && !ocrBlockedByGaps && Math.max(mapFrames.length, mapFramesCount) > 0)
  );

  const effParts = Number(artifact?.totals?.total_parts ?? mapSummary?.total_parts ?? totalParts ?? 0);
  const effFiles = Number(artifact?.totals?.total_project_files ?? mapSummary?.total_project_files ?? totalFiles ?? 0);
  const effLines = Number(artifact?.totals?.total_lines ?? mapSummary?.total_lines ?? totalLines ?? 0);
  const effMapBytes = Number(artifact?.map_size_bytes ?? mapSummary?.map_size_bytes ?? 0);
  const effMapSizeStr = effMapBytes > 0 ? formatBytesCompact(effMapBytes) : mapSizeLabel;
  const effCapturesCount = Math.max(
    mapFrames.length,
    Number(artifact?.totals?.map_frames_captured ?? mapSummary?.map_frames_captured ?? mapFramesCount ?? 0)
  );
  const effOcrLinesCount = Number(
    artifact?.totals?.stitched_lines_count ??
      artifact?.ocr_map_lines?.length ??
      mapSummary?.stitched_lines_count ??
      0
  );

  const recreatedMapJson = artifact?.recreated_map_json;
  const recreatedJsonString = useMemo(() => {
    if (!artifactHasJson || !recreatedMapJson) return '{}';
    try {
      return JSON.stringify(recreatedMapJson, null, 2);
    } catch {
      return '{}';
    }
  }, [artifactHasJson, recreatedMapJson]);

  const recreatedJsonBytes = useMemo(() => {
    if (!artifactHasJson) {
      return 0;
    }
    return recreatedJsonString.length;
  }, [artifactHasJson, recreatedJsonString]);

  const toggleMapChipExpanded = (e?: React.MouseEvent) => {
    e?.stopPropagation();
    setMapChipExpanded((prev) => {
      const next = !prev;
      const saved = loadExplorerTreeState();
      const set = new Set(saved.collapsedMapChipKeys);
      if (next) set.delete(mapScopeKey);
      else set.add(mapScopeKey);
      saveExplorerTreeState({ collapsedMapChipKeys: Array.from(set) });
      return next;
    });
  };

  const toggleMapJsonFramesExpanded = (e?: React.MouseEvent) => {
    e?.stopPropagation();
    setMapJsonFramesExpanded((prev) => {
      const next = !prev;
      const saved = loadExplorerTreeState();
      const set = new Set(saved.expandedMapJsonKeys);
      if (next) set.add(mapScopeKey);
      else set.delete(mapScopeKey);
      saveExplorerTreeState({ expandedMapJsonKeys: Array.from(set) });
      return next;
    });
  };

  const centerFrameInList = useCallback((idx: number, behavior: ScrollBehavior = 'smooth') => {
    const item = frameItemRefs.current[idx];
    if (item) {
      try {
        item.scrollIntoView({ block: 'nearest', behavior });
      } catch {}
    }
  }, []);

  const selectFrameAndOpenDrawer = useCallback(
    (targetIdx: number, opts?: { openDrawer?: boolean; view?: MapDrawerViewMode; behavior?: ScrollBehavior }) => {
      if (mapFrames.length === 0) return;
      const clamped = Math.max(0, Math.min(mapFrames.length - 1, targetIdx));
      setSelectedFrameIndex(clamped);
      requestAnimationFrame(() => centerFrameInList(clamped, opts?.behavior ?? 'smooth'));
      if (opts?.openDrawer !== false) {
        onOpenMapDrawer({
          bundleId,
          bundleName,
          mapFileName: displayMapName,
          frameIndex: clamped,
          initialView: opts?.view,
          artifact,
        });
      }
    },
    [mapFrames.length, centerFrameInList, onOpenMapDrawer, bundleId, bundleName, displayMapName, artifact]
  );

  // Auto-center selected frame in list when changed while expanded
  useEffect(() => {
    if (!mapJsonFramesExpanded || mapFrames.length === 0) return;
    const raf = requestAnimationFrame(() => centerFrameInList(clampedFrameIdx, 'smooth'));
    return () => cancelAnimationFrame(raf);
  }, [clampedFrameIdx, mapJsonFramesExpanded, mapFrames.length, isCompactThumbs, centerFrameInList]);

  const jumpToNextGapFrame = useCallback(
    (e?: React.MouseEvent) => {
      e?.stopPropagation();
      if (frameGapIndices.length === 0) return;
      if (!mapChipExpanded) setMapChipExpanded(true);
      if (!mapJsonFramesExpanded) {
        setMapJsonFramesExpanded(true);
        const saved = loadExplorerTreeState();
        const set = new Set(saved.expandedMapJsonKeys);
        set.add(mapScopeKey);
        saveExplorerTreeState({ expandedMapJsonKeys: Array.from(set) });
      }
      const next = frameGapIndices.find((i) => i > clampedFrameIdx) ?? frameGapIndices[0];
      selectFrameAndOpenDrawer(next, { openDrawer: true, behavior: 'smooth' });
    },
    [frameGapIndices, mapChipExpanded, mapJsonFramesExpanded, mapScopeKey, clampedFrameIdx, selectFrameAndOpenDrawer]
  );

  const handleJumpSubmit = useCallback(
    (e: React.FormEvent) => {
      e.preventDefault();
      e.stopPropagation();
      const raw = jumpInput.trim();
      if (!raw || mapFrames.length === 0) return;
      const lineMatch = raw.match(/^(?:l|ln|line)\s*[:#]?\s*(\d+)$/i);
      if (lineMatch) {
        const targetLn = parseInt(lineMatch[1], 10);
        if (!Number.isNaN(targetLn)) {
          let bestIdx = mapFrames.findIndex(
            (f) => f.top_line > 0 && f.bottom_line >= f.top_line && targetLn >= f.top_line && targetLn <= f.bottom_line
          );
          if (bestIdx < 0) {
            let bestDist = Infinity;
            mapFrames.forEach((f, idx) => {
              const anchor = f.top_line > 0 ? f.top_line : f.bottom_line;
              if (anchor > 0) {
                const d = Math.abs(anchor - targetLn);
                if (d < bestDist) {
                  bestDist = d;
                  bestIdx = idx;
                }
              }
            });
          }
          if (bestIdx >= 0) {
            selectFrameAndOpenDrawer(bestIdx, { openDrawer: true, behavior: 'smooth' });
            setJumpInput('');
          }
        }
        return;
      }
      const pgMatch = raw.match(/^(?:p|pg|page)?\s*[:#]?\s*(\d+)$/i);
      if (pgMatch) {
        const targetPg = parseInt(pgMatch[1], 10);
        if (!Number.isNaN(targetPg)) {
          let idx = mapFrames.findIndex((f) => f.page_index === targetPg);
          if (idx < 0) {
            idx = Math.max(0, Math.min(mapFrames.length - 1, targetPg - 1));
          }
          selectFrameAndOpenDrawer(idx, { openDrawer: true, behavior: 'smooth' });
          setJumpInput('');
        }
      }
    },
    [jumpInput, mapFrames, selectFrameAndOpenDrawer]
  );

  const handleCapturesKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLDivElement>) => {
      if (mapFrames.length === 0) return;
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA') return;
      if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') {
        e.preventDefault();
        selectFrameAndOpenDrawer(clampedFrameIdx - 1, { openDrawer: isMapDrawerOpen });
      } else if (e.key === 'ArrowRight' || e.key === 'ArrowDown') {
        e.preventDefault();
        selectFrameAndOpenDrawer(clampedFrameIdx + 1, { openDrawer: isMapDrawerOpen });
      } else if (e.key === 'Home') {
        e.preventDefault();
        selectFrameAndOpenDrawer(0, { openDrawer: isMapDrawerOpen });
      } else if (e.key === 'End') {
        e.preventDefault();
        selectFrameAndOpenDrawer(mapFrames.length - 1, { openDrawer: isMapDrawerOpen });
      } else if (e.key === 'PageUp') {
        e.preventDefault();
        selectFrameAndOpenDrawer(clampedFrameIdx - stepDelta, { openDrawer: isMapDrawerOpen });
      } else if (e.key === 'PageDown') {
        e.preventDefault();
        selectFrameAndOpenDrawer(clampedFrameIdx + stepDelta, { openDrawer: isMapDrawerOpen });
      }
    },
    [mapFrames.length, clampedFrameIdx, stepDelta, isMapDrawerOpen, selectFrameAndOpenDrawer]
  );

  const handleReocrCaptures = async (e: React.MouseEvent) => {
    e.stopPropagation();
    if (reocring) return;
    setReocring(true);
    setReocrNote(null);
    setErrorMsg(null);
    try {
      const res = await fetch(`${apiBase}/api/projects/bundle/${encodeURIComponent(bundleId)}/map/reocr`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          bundle_name: bundleName || artifact?.bundle_name || '',
          map_file_name: displayMapName,
          hydrate_sqlite: true,
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}: Re-OCR failed`);
      const data = await res.json();
      if (data?.artifact) {
        setLocalArtifact(data.artifact as BundleMapArtifact);
        onArtifactChange?.(bundleId, data.artifact as BundleMapArtifact);
      } else {
        await fetchMapArtifact();
      }
      const rInfo = data?.reocr || {};
      const aud: BundleMapAuditReport | undefined = rInfo.audit || data?.artifact?.audit;
      const linesCnt = Number(rInfo.unique_lines_stitched ?? data?.artifact?.ocr_map_lines?.length ?? 0);
      const framesCnt = Number(rInfo.frames_scanned ?? data?.artifact?.map_frames?.length ?? 0);
      const pctLabel = aud ? `${aud.integrity_pct}% (${aud.checks_passed}/${aud.checks_total})` : 'OK';
      setReocrNote(`Re-OCR'd ${framesCnt} imgs → ${linesCnt.toLocaleString()}L · ${pctLabel}`);
      if (aud && !aud.passed) setAuditOpen(true);
    } catch (err: any) {
      setErrorMsg(err?.message || 'Re-OCR failed');
    } finally {
      setReocring(false);
    }
  };

  const ensureArtifactThen = async (fn: (art: BundleMapArtifact) => void) => {
    const hasJson = Boolean(
      artifact?.recreated_map_json && Object.keys(artifact.recreated_map_json).length > 0
    );
    const isActivelyCapturing =
      mapSummary != null
        ? Boolean(mapSummary.live_capturing) ||
          String(mapSummary.parse_mode || '').toLowerCase() === 'capturing_live'
        : Boolean((artifact as any)?.live_capturing) ||
          String(artifact?.parse_mode || '').toLowerCase() === 'capturing_live';
    if (artifact && (hasJson || isActivelyCapturing)) {
      fn(artifact);
      return;
    }
    const fresh = await fetchMapArtifact();
    if (fresh) {
      fn(fresh);
    } else if (artifact) {
      fn(artifact);
    }
  };

  const handleCopyJson = (e: React.MouseEvent) => {
    e.stopPropagation();
    void ensureArtifactThen(async (art) => {
      if (!art.recreated_map_json || Object.keys(art.recreated_map_json).length === 0) {
        setErrorMsg('Recreated map.json is not ready yet — wait for Phase 2 OCR or run Re-OCR.');
        return;
      }
      try {
        const txt = JSON.stringify(art.recreated_map_json, null, 2);
        await navigator.clipboard.writeText(txt);
        setErrorMsg(null);
        setCopiedKey('json');
        window.setTimeout(() => setCopiedKey((prev) => (prev === 'json' ? null : prev)), 1800);
      } catch {}
    });
  };

  const handleDownloadJson = (e: React.MouseEvent) => {
    e.stopPropagation();
    void ensureArtifactThen((art) => {
      if (!art.recreated_map_json || Object.keys(art.recreated_map_json).length === 0) {
        setErrorMsg('Recreated map.json is not ready yet — wait for Phase 2 OCR or run Re-OCR.');
        return;
      }
      setErrorMsg(null);
      const txt = JSON.stringify(art.recreated_map_json, null, 2);
      triggerTextDownload(`${displayMapName.replace(/\.md$/i, '')}.json`, txt, 'application/json');
    });
  };

  const handleDownloadMd = (e: React.MouseEvent) => {
    e.stopPropagation();
    void ensureArtifactThen((art) => {
      triggerTextDownload(displayMapName, art.stitched_markdown || '', 'text/markdown');
    });
  };

  const renderCapturedFrameRow = (mf: BundleMapFrame, globalIdx: number) => {
    const isSel = globalIdx === clampedFrameIdx;
    const prevMf = globalIdx > 0 ? mapFrames[globalIdx - 1] : null;
    const hasGapBefore = Boolean(
      prevMf && prevMf.bottom_line > 0 && mf.top_line > 0 && mf.top_line > prevMf.bottom_line + 1
    );
    const thumbSrc = resolveImageSrc(apiBase, mf.thumbnail_url || mf.image_url, mf.captured_at);

    return (
      <button
        key={mf.frame_id || `map_pg_${mf.page_index}_${globalIdx}`}
        ref={(el) => {
          frameItemRefs.current[globalIdx] = el;
        }}
        type="button"
        className={`sidebar-map-capture-item ${isSel ? 'active' : ''} ${hasGapBefore ? 'has-gap' : ''} ${
          isCompactThumbs ? 'compact' : ''
        }`}
        data-testid={`sidebar-map-frame-${mf.page_index}`}
        data-frame-id={mf.frame_id}
        data-page-index={mf.page_index}
        data-selected={isSel ? 'true' : 'false'}
        onClick={(e) => {
          e.stopPropagation();
          selectFrameAndOpenDrawer(globalIdx, { openDrawer: true, view: 'image_ocr' });
        }}
        title={`${mf.filename}${mf.top_line > 0 ? ` • Lines ${mf.top_line}–${mf.bottom_line}` : ''}${
          hasGapBefore ? ` • GAP after L${prevMf?.bottom_line}` : ''
        } • Click to open Image + Stitched OCR _map.md drawer`}
      >
        {!isCompactThumbs && thumbSrc && (
          <div className="sidebar-map-capture-thumb-wrap">
            <img src={thumbSrc} alt={`Map Pg ${mf.page_index}`} className="sidebar-map-capture-thumb" loading="lazy" />
            {mf.has_codescan_map_start && <span className="map-thumb-corner start">START</span>}
            {mf.has_codescan_map_end && <span className="map-thumb-corner end">END</span>}
            {hasGapBefore && <span className="map-thumb-corner gap">GAP</span>}
          </div>
        )}
        <div className="sidebar-map-capture-info">
          <div className="sidebar-map-capture-top">
            <span className="sidebar-map-capture-pg">Map Pg {mf.page_index}</span>
            <span className="sidebar-map-capture-lines">
              {mf.top_line > 0 ? `L${mf.top_line}→${mf.bottom_line}` : mf.has_codescan_map_end ? 'END' : 'Map'}
            </span>
          </div>
          <div className="sidebar-map-capture-sub">
            {mf.has_codescan_map_start && <span className="map-inline-tag start">MAP_START</span>}
            {mf.has_codescan_map_end && <span className="map-inline-tag end">MAP_END</span>}
            {hasGapBefore && (
              <span className="map-inline-tag gap">
                <AlertCircle size={8} />
                <span>GAP</span>
              </span>
            )}
            {mf.file_size ? (
              <span className="sidebar-map-capture-size">{formatBytesCompact(mf.file_size)}</span>
            ) : (
              <span className="sidebar-map-capture-size">_map.md</span>
            )}
          </div>
        </div>
      </button>
    );
  };

  return (
    <div className="sidebar-map-file-wrap consolidated" data-testid="sidebar-bundle-map-section" onClick={(e) => e.stopPropagation()}>
      {/* CONSOLIDATED AMBER MAP CHIP (Pink relocated Map toggle button + Red consolidated header metrics, audit & actions) */}
      <div
        className={`sidebar-map-file-card consolidated ${isMapDrawerOpen ? 'selected' : ''}`}
        data-testid="bundle-map-card"
        data-bundle-id={bundleId}
        data-selected={isMapDrawerOpen ? 'true' : 'false'}
      >
        {/* Row 1: Chevron + Pink-Box Relocated MAP Toggle Button + Filename + Captures Count */}
        <div className="sidebar-map-card-top">
          <button
            type="button"
            className={`part-chevron-btn map-chevron ${mapChipExpanded ? 'expanded' : ''}`}
            data-testid="map-chip-expand-chevron"
            aria-expanded={mapChipExpanded}
            onClick={toggleMapChipExpanded}
            title={mapChipExpanded ? 'Collapse nested map.json & captures' : 'Expand nested map.json & captures'}
          >
            {mapChipExpanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
          </button>

          {/* PINK BOX RELOCATED MAP BUTTON — toggles Left Sidebar Map OCR & Image Slide-Out Drawer */}
          <button
            type="button"
            className={`project-map-toggle-btn ${isMapDrawerOpen ? 'is-open' : ''}`}
            data-testid="project-map-toggle-btn"
            aria-pressed={isMapDrawerOpen}
            onClick={(e) => {
              e.stopPropagation();
              onToggleMapDrawer({
                bundleId,
                bundleName,
                mapFileName: displayMapName,
                frameIndex: clampedFrameIdx,
                initialView: 'image_ocr',
                artifact,
              });
            }}
            title={
              isMapDrawerOpen
                ? `Hide Map OCR & Image Drawer for ${displayMapName}`
                : `Open Map OCR & Image Slide-Out Drawer for ${displayMapName}`
            }
          >
            <span className="project-map-toggle-dot" />
            <Layers size={12} />
            <span>MAP</span>
          </button>

          <span
            className="sidebar-map-filename clickable"
            title={`${displayMapName} — Click to toggle Map OCR Slide-Out Drawer`}
            onClick={(e) => {
              e.stopPropagation();
              onToggleMapDrawer({
                bundleId,
                bundleName,
                mapFileName: displayMapName,
                frameIndex: clampedFrameIdx,
                initialView: 'image_ocr',
                artifact,
              });
            }}
          >
            {displayMapName}
          </span>

          {effCapturesCount > 0 && (
            <button
              type="button"
              className={`file-frames-nest-pill amber ${mapChipExpanded && mapJsonFramesExpanded ? 'open' : ''}`}
              data-testid="map-frames-toggle-btn"
              onClick={(e) => {
                e.stopPropagation();
                if (!mapChipExpanded) {
                  setMapChipExpanded(true);
                  const saved = loadExplorerTreeState();
                  const cSet = new Set(saved.collapsedMapChipKeys);
                  cSet.delete(mapScopeKey);
                  const eSet = new Set(saved.expandedMapJsonKeys);
                  eSet.add(mapScopeKey);
                  saveExplorerTreeState({
                    collapsedMapChipKeys: Array.from(cSet),
                    expandedMapJsonKeys: Array.from(eSet),
                  });
                  setMapJsonFramesExpanded(true);
                } else {
                  toggleMapJsonFramesExpanded(e);
                }
              }}
              title={`${effCapturesCount} captured _map.md image(s) nested under map.json`}
            >
              <Camera size={9} />
              <span>{effCapturesCount}</span>
            </button>
          )}
        </div>

        {/* Row 2 (RED BOX): Consolidated Status & Integrity Audit Tags */}
        <div className="sidebar-map-status-chips" data-testid="sidebar-map-status-chips">
          {parseMode && (
            <span className="smap-tag tag-parse" data-testid="sidebar-map-parse-mode" title={`Map parse mode: ${parseMode}`}>
              <Sparkles size={9} />
              <span>{parseMode}</span>
            </span>
          )}
          {(stopGateTriggered || mapEndLine > 0) && (
            <span className="smap-tag tag-stopgate" data-testid="sidebar-map-stopgate">
              END {mapEndLine > 0 ? `L${mapEndLine.toLocaleString()}` : '✔'}
            </span>
          )}
          {mapEofTotalLines > 0 && (
            <span
              className="smap-tag tag-eof"
              data-testid="sidebar-map-eof-tag"
              title={`Ctrl+End EOF calibrated at L${mapEofTotalLines.toLocaleString()}${offlineOverlayDetected ? ' (Offline overlay compensated)' : ''}`}
            >
              EOF L{mapEofTotalLines.toLocaleString()}
              {offlineOverlayDetected ? ' · Off✔' : ''}
            </span>
          )}
          <button
            type="button"
            className={`smap-tag ${totalGapCount === 0 ? 'tag-gap-zero' : 'tag-gap-alert'}`}
            data-testid="sidebar-map-gap-badge"
            onClick={(e) => {
              e.stopPropagation();
              if (totalGapCount > 0) {
                setAuditOpen(true);
                if (frameGapIndices.length > 0) jumpToNextGapFrame(e);
              } else {
                setAuditOpen((v) => !v);
              }
            }}
            title={
              totalGapCount === 0
                ? 'Zero gaps across all captured map pages (Pre-OCR 0-Gap Gate PASSED)'
                : `${totalGapCount} gap(s) (${totalMissingLines.toLocaleString()} missing lines) — click to jump to gap & inspect audit`
            }
          >
            {totalGapCount === 0 ? <Check size={9} /> : <AlertTriangle size={9} />}
            <span>
              {totalGapCount === 0
                ? `Gaps: 0${preOcrGatePassed ? ' ✔' : ''}`
                : `Gaps: ${totalGapCount} ⛔`}
            </span>
          </button>
          {audit && (
            <button
              type="button"
              className={`smap-tag ${audit.passed ? 'tag-audit-pass' : 'tag-audit-fail'}`}
              data-testid="sidebar-map-audit-badge"
              onClick={(e) => {
                e.stopPropagation();
                setAuditOpen((v) => !v);
              }}
              title={
                audit.passed
                  ? `100% Audit Pass (${audit.checks_passed}/${audit.checks_total}) — click to inspect 8-check checklist`
                  : `Audit ${audit.integrity_pct}% (${audit.checks_passed}/${audit.checks_total}) — click to inspect discrepancies`
              }
            >
              {audit.passed ? <ShieldCheck size={9} /> : <ShieldAlert size={9} />}
              <span>
                {audit.passed
                  ? `AUDIT ${audit.checks_passed}/${audit.checks_total}`
                  : `AUDIT ${audit.integrity_pct}% (${audit.checks_passed}/${audit.checks_total})`}
              </span>
              <ChevronDown
                size={9}
                style={{
                  transform: auditOpen ? 'rotate(180deg)' : 'rotate(0deg)',
                  transition: 'transform 140ms ease',
                }}
              />
            </button>
          )}
        </div>

        {/* Row 3 (RED BOX): Consolidated KPIs Summary Pill */}
        <div className="sidebar-map-meta-pill" data-testid="bundle-map-meta-pill">
          {effParts > 0 ? `${effParts}P · ` : ''}
          Files: {effFiles.toLocaleString()}, Lines: {effLines.toLocaleString()}
          {effMapSizeStr ? `, Map: ${effMapSizeStr}` : ''}
          {effCapturesCount > 0 ? ` · ${effCapturesCount}F` : ''}
          {effOcrLinesCount > 0 ? ` · ${effOcrLinesCount.toLocaleString()} OCR` : ''}
        </div>

        {/* Row 4 (RED BOX): Consolidated Action Strip (Re-OCR · Copy · map.json · _map.md · Refresh) */}
        <div className="sidebar-map-actions-bar" data-testid="sidebar-map-actions-bar">
          {effCapturesCount > 0 && (
            <button
              type="button"
              className={`smap-action-btn ${needsReocr || (audit && !audit.passed) ? 'highlight' : ''}`}
              data-testid="sidebar-map-reocr-btn"
              onClick={handleReocrCaptures}
              disabled={reocring || loading}
              title="Re-run tuned precision _map.md OCR across captured screenshots, rebuild map.json, and re-audit"
            >
              {reocring ? <RefreshCw size={10} className="spin" /> : <Cpu size={10} />}
              <span>{reocring ? 'Re-OCR…' : 'Re-OCR'}</span>
            </button>
          )}
          <button
            type="button"
            className="smap-action-btn"
            data-testid="sidebar-map-copy-json-btn"
            onClick={handleCopyJson}
            title="Copy recreated map.json to clipboard"
          >
            {copiedKey === 'json' ? <Check size={10} color="#34d399" /> : <Copy size={10} />}
            <span>{copiedKey === 'json' ? 'Copied' : 'Copy'}</span>
          </button>
          <button
            type="button"
            className="smap-action-btn"
            data-testid="sidebar-map-dl-json-btn"
            onClick={handleDownloadJson}
            title="Download recreated map.json"
          >
            <Download size={10} />
            <span>map.json</span>
          </button>
          <button
            type="button"
            className="smap-action-btn"
            data-testid="sidebar-map-dl-md-btn"
            onClick={handleDownloadMd}
            title="Download stitched _map.md"
          >
            <Download size={10} />
            <span>_map.md</span>
          </button>
          <button
            type="button"
            className="smap-action-btn icon-only"
            data-testid="sidebar-map-refresh-btn"
            onClick={(e) => {
              e.stopPropagation();
              void fetchMapArtifact();
            }}
            disabled={loading}
            title="Reload map captures, OCR lines & recreated map.json"
          >
            <RefreshCw size={10} className={loading ? 'spin' : ''} />
          </button>
        </div>

        {/* Inline Alerts / Re-OCR Note / Expandable 8-Check Audit Matrix */}
        {ocrBlockedByGaps && (
          <div className="sidebar-map-inline-alert danger" data-testid="sidebar-map-ocr-blocked-banner">
            <AlertTriangle size={11} />
            <span>
              Pre-OCR Gate blocked: {totalGapCount} gap(s) ({totalMissingLines.toLocaleString()} missing lines).
            </span>
          </div>
        )}
        {errorMsg && (
          <div className="sidebar-map-inline-alert danger">
            <AlertTriangle size={11} />
            <span>{errorMsg}</span>
          </div>
        )}
        {reocrNote && (
          <div className="sidebar-map-inline-alert success" data-testid="sidebar-map-reocr-note">
            <Sparkles size={10} />
            <span>{reocrNote}</span>
            <button type="button" onClick={() => setReocrNote(null)} title="Dismiss">
              <X size={10} />
            </button>
          </div>
        )}

        {auditOpen && audit && (
          <div className="sidebar-map-audit-panel" data-testid="sidebar-map-audit-panel">
            <div className="smap-audit-head">
              <span>
                Coverage: <strong>{audit.coverage_pct.toFixed(1)}%</strong> ({audit.captured_unique_lines.toLocaleString()}/
                {audit.total_expected_lines.toLocaleString()}L)
              </span>
              <button type="button" onClick={() => setAuditOpen(false)} title="Close audit panel">
                <X size={10} />
              </button>
            </div>
            <div className="smap-audit-checks-list">
              {audit.checks.map((chk) => (
                <div
                  key={chk.id}
                  className={`smap-audit-check ${chk.passed ? 'pass' : 'fail'}`}
                  data-testid={`sidebar-map-audit-check-${chk.id}`}
                  title={chk.detail}
                >
                  {chk.passed ? <Check size={10} color="#34d399" /> : <AlertTriangle size={10} color="#f87171" />}
                  <div className="smap-audit-check-body">
                    <span className="smap-audit-check-label">{chk.label}</span>
                    <span className="smap-audit-check-detail">{chk.detail}</span>
                  </div>
                </div>
              ))}
            </div>
            {audit.missing_line_ranges.length > 0 && (
              <div className="smap-audit-gaps">
                <span>Gaps:</span>
                {audit.missing_line_ranges.slice(0, 8).map(([a, b], idx) => (
                  <span key={`sgap_${idx}`} className="smap-gap-chip">
                    {a === b ? `L${a}` : `L${a}–L${b}`}
                  </span>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* NESTED SUB-HIERARCHY UNDER _map.md: Optional Preamble Frames + Nested `map.json` File Card + Full Map Image Captures */}
      {mapChipExpanded && (
        <div className="sidebar-map-subhierarchy" data-testid="sidebar-map-subhierarchy">
          {/* Optional Preamble/Postamble frames outside CODESCAN_MAP_START..END */}
          {outerEntries.length > 0 && (
            <div className="part-only-frames-banner map-preamble-banner" data-testid="map-preamble-frames-banner">
              <button
                type="button"
                className="part-only-frames-toggle-btn"
                onClick={() => setOuterFramesExpanded((v) => !v)}
                title="Captured _map.md frames outside CODESCAN_MAP_START..END markers"
              >
                {outerFramesExpanded ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
                <Camera size={11} color="#f59e0b" />
                <span>
                  {outerEntries.length} preamble map frame{outerEntries.length === 1 ? '' : 's'}
                </span>
              </button>
              {outerFramesExpanded && (
                <div className="sidebar-map-captures-list">
                  {outerEntries.map(({ frame, globalIndex }) => renderCapturedFrameRow(frame, globalIndex))}
                </div>
              )}
            </div>
          )}

          {/* NESTED `Recreated map.json` FILE CARD (styled like a `.json` file inside a bundle part!) */}
          <div
            className={`sidebar-map-json-file-card ${mapJsonFramesExpanded ? 'expanded' : ''} ${
              isMapDrawerOpen ? 'drawer-active' : ''
            }`}
            data-testid="sidebar-map-json-file-card"
            data-has-json={artifactHasJson ? 'true' : 'false'}
          >
            <div
              className="sidebar-map-json-row-main"
              role="button"
              tabIndex={0}
              onClick={() =>
                onOpenMapDrawer({
                  bundleId,
                  bundleName,
                  mapFileName: displayMapName,
                  frameIndex: clampedFrameIdx,
                  initialView: 'image_ocr',
                  artifact,
                })
              }
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  onOpenMapDrawer({
                    bundleId,
                    bundleName,
                    mapFileName: displayMapName,
                    frameIndex: clampedFrameIdx,
                    initialView: 'image_ocr',
                    artifact,
                  });
                }
              }}
              title={
                artifactHasJson
                  ? `Recreated map.json (${effOcrLinesCount.toLocaleString()} OCR lines · ${formatBytesCompact(recreatedJsonBytes)} · ${effParts} parts · ${effFiles} files) — Click to open Map Image & OCR Drawer`
                  : `Recreated map.json (${loading ? 'loading' : summaryLiveCapturing || parseMode === 'capturing_live' || parseMode === 'captured_pending_ocr' ? 'pending Phase 2 OCR' : `not yet parsed: ${parseMode || 'empty'}`}) — Click to inspect or refresh`
              }
            >
              <div className="sidebar-map-json-top-line">
                <Braces
                  size={13}
                  color={artifactHasJson ? '#34d399' : loading || summaryLiveCapturing ? '#38bdf8' : '#f59e0b'}
                  style={{ flexShrink: 0 }}
                />
                <span className="sidebar-map-json-name" data-testid="sidebar-map-json-filename">
                  map.json
                </span>
                <div className="sidebar-map-json-actions">
                  <button
                    type="button"
                    className="sidebar-map-json-raw-btn"
                    data-testid="sidebar-map-json-raw-btn"
                    onClick={(e) => {
                      e.stopPropagation();
                      onOpenMapDrawer({
                        bundleId,
                        bundleName,
                        mapFileName: displayMapName,
                        frameIndex: clampedFrameIdx,
                        initialView: 'image_json',
                        artifact,
                      });
                    }}
                    title="Open Raw recreated map.json alongside active map capture in Slide-Out Drawer"
                  >
                    <FileJson size={10} />
                    <span>Raw</span>
                  </button>
                  <button
                    type="button"
                    className={`file-frames-nest-pill amber ${mapJsonFramesExpanded ? 'open' : ''}`}
                    data-testid="map-json-frames-toggle-btn"
                    aria-expanded={mapJsonFramesExpanded}
                    onClick={toggleMapJsonFramesExpanded}
                    title={
                      mapJsonFramesExpanded
                        ? `Collapse ${mapJsonEntries.length || effCapturesCount} captured image(s) making up map.json`
                        : `Expand ${mapJsonEntries.length || effCapturesCount} captured image(s) making up map.json`
                    }
                  >
                    {mapJsonFramesExpanded ? <ChevronDown size={9} /> : <ChevronRight size={9} />}
                    <Camera size={9} />
                    <span>{mapJsonEntries.length || effCapturesCount}</span>
                  </button>
                </div>
              </div>
              <div className="sidebar-map-json-sub-meta">
                {artifactHasJson ? (
                  <>
                    {effOcrLinesCount > 0 && <span>{effOcrLinesCount.toLocaleString()}L</span>}
                    {recreatedJsonBytes > 0 && <span>{formatBytesCompact(recreatedJsonBytes)}</span>}
                    {effParts > 0 && <span>{effParts}P · {effFiles.toLocaleString()}F</span>}
                  </>
                ) : loading ? (
                  <span style={{ color: '#7dd3fc' }}>Loading map.json…</span>
                ) : summaryLiveCapturing ||
                  parseMode === 'capturing_live' ||
                  parseMode === 'captured_pending_ocr' ? (
                  <span style={{ color: '#7dd3fc' }}>Pending Phase 2 OCR…</span>
                ) : (
                  <span style={{ color: '#fbbf24' }}>Not yet parsed ({parseMode || 'empty'})</span>
                )}
              </div>
            </div>

            {/* YELLOW BOX — FULL MAP IMAGE CAPTURES NAVIGATOR + NESTED IMAGES MAKING UP `map.json` */}
            {mapJsonFramesExpanded && (
              <div
                className="sidebar-map-json-captures-tree"
                data-testid="map-json-captures-hierarchy"
                tabIndex={0}
                onKeyDown={handleCapturesKeyDown}
              >
                {mapFrames.length === 0 ? (
                  <div className="sidebar-map-captures-empty">
                    {loading ? 'Loading map captures…' : 'No PNG captures recorded for map.json yet.'}
                  </div>
                ) : (
                  <>
                    {/* Full Scrubber, Slider, Jump Input, Center, Compact/Thumb & Next Gap Navigator */}
                    <div className="sidebar-map-captures-nav" data-testid="sidebar-map-captures-navigator">
                      <div className="smap-nav-scrubber-row">
                        <button
                          type="button"
                          className="smap-nav-btn"
                          data-testid="sidebar-map-thumb-first"
                          disabled={clampedFrameIdx <= 0}
                          onClick={() => selectFrameAndOpenDrawer(0)}
                          title="First capture page (Home)"
                        >
                          <ChevronsLeft size={10} />
                          <span>1</span>
                        </button>
                        <button
                          type="button"
                          className="smap-nav-btn"
                          data-testid="sidebar-map-thumb-step-back"
                          disabled={clampedFrameIdx <= 0}
                          onClick={() => selectFrameAndOpenDrawer(clampedFrameIdx - stepDelta)}
                          title={`Back ${stepDelta} pages (PageUp)`}
                        >
                          -{stepDelta}
                        </button>
                        <button
                          type="button"
                          className="smap-nav-btn icon"
                          data-testid="sidebar-map-thumb-prev"
                          disabled={clampedFrameIdx <= 0}
                          onClick={() => selectFrameAndOpenDrawer(clampedFrameIdx - 1)}
                          title="Previous page (Left/Up Arrow)"
                        >
                          <ChevronLeft size={10} />
                        </button>
                        <input
                          type="range"
                          className="sidebar-map-thumb-slider"
                          data-testid="sidebar-map-thumb-slider"
                          min={0}
                          max={Math.max(0, mapFrames.length - 1)}
                          value={clampedFrameIdx}
                          title={`Scrub Map Captures 1..${mapFrames.length}`}
                          onChange={(e) => {
                            const nextIdx = parseInt(e.target.value, 10);
                            if (!Number.isNaN(nextIdx)) {
                              selectFrameAndOpenDrawer(nextIdx, { openDrawer: true, behavior: 'auto' });
                            }
                          }}
                        />
                        <button
                          type="button"
                          className="smap-nav-btn icon"
                          data-testid="sidebar-map-thumb-next"
                          disabled={clampedFrameIdx >= mapFrames.length - 1}
                          onClick={() => selectFrameAndOpenDrawer(clampedFrameIdx + 1)}
                          title="Next page (Right/Down Arrow)"
                        >
                          <ChevronRight size={10} />
                        </button>
                        <button
                          type="button"
                          className="smap-nav-btn"
                          data-testid="sidebar-map-thumb-step-fwd"
                          disabled={clampedFrameIdx >= mapFrames.length - 1}
                          onClick={() => selectFrameAndOpenDrawer(clampedFrameIdx + stepDelta)}
                          title={`Forward ${stepDelta} pages (PageDown)`}
                        >
                          +{stepDelta}
                        </button>
                        <button
                          type="button"
                          className="smap-nav-btn"
                          data-testid="sidebar-map-thumb-last"
                          disabled={clampedFrameIdx >= mapFrames.length - 1}
                          onClick={() => selectFrameAndOpenDrawer(mapFrames.length - 1)}
                          title={`Last page (${mapFrames.length}, End)`}
                        >
                          <span>{mapFrames.length}</span>
                          <ChevronsRight size={10} />
                        </button>
                      </div>

                      <div className="smap-nav-meta-row">
                        <span className="smap-nav-pos" data-testid="sidebar-map-thumb-position">
                          Pg <strong>{activeFrame?.page_index ?? clampedFrameIdx + 1}</strong>/{mapFrames.length}
                          {activeFrame && activeFrame.top_line > 0 ? (
                            <>
                              {' '}
                              · L<strong>{activeFrame.top_line}</strong>–<strong>{activeFrame.bottom_line}</strong>
                            </>
                          ) : null}
                        </span>

                        {frameGapIndices.length > 0 && (
                          <button
                            type="button"
                            className="smap-nav-btn gap-jump"
                            data-testid="sidebar-map-next-gap-btn"
                            onClick={jumpToNextGapFrame}
                            title={`Jump to next transition gap (${frameGapIndices.length} detected)`}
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
                            data-testid="sidebar-map-thumb-jump-input"
                            value={jumpInput}
                            onChange={(e) => setJumpInput(e.target.value)}
                            placeholder="Pg# or L#"
                            title="Enter a Page # (e.g. 42) or Line # (e.g. L5011) and press Enter"
                          />
                          <button
                            type="submit"
                            className="smap-jump-go"
                            data-testid="sidebar-map-thumb-jump-btn"
                            title="Jump to Page or Line"
                          >
                            <CornerDownLeft size={9} />
                          </button>
                        </form>

                        <button
                          type="button"
                          className="smap-nav-btn"
                          data-testid="sidebar-map-thumb-center-btn"
                          onClick={() => centerFrameInList(clampedFrameIdx, 'smooth')}
                          title="Scroll active capture into view"
                        >
                          Center
                        </button>

                        <button
                          type="button"
                          className={`smap-nav-btn density ${isCompactThumbs ? 'active' : ''}`}
                          data-testid="sidebar-map-thumb-density-toggle"
                          onClick={() => setIsCompactThumbs((v) => !v)}
                          title={isCompactThumbs ? 'Switch to Thumbnail Cards' : 'Switch to Compact List'}
                        >
                          {isCompactThumbs ? <LayoutGrid size={9} /> : <List size={9} />}
                          <span>{isCompactThumbs ? 'Thumb' : 'Compact'}</span>
                        </button>
                      </div>
                    </div>

                    {/* Nested Scrollable Image List Making Up `map.json` */}
                    <div
                      ref={capturesScrollRef}
                      className={`sidebar-map-captures-list ${isCompactThumbs ? 'compact' : ''}`}
                      data-testid="map-nested-frames-list"
                    >
                      {mapJsonEntries.map(({ frame, globalIndex }) => renderCapturedFrameRow(frame, globalIndex))}
                    </div>
                  </>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
