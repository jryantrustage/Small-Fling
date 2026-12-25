import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  Camera,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
  Code2,
  Copy,
  CornerDownLeft,
  Cpu,
  Download,
  FileJson,
  FileText,
  FolderTree,
  Layers,
  LayoutGrid,
  List,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import type { BundleMapArtifact, BundleMapAuditReport, BundleMapFrame, BundleMapOcrLine } from '../../types';
import { formatBytesCompact } from '../../utils/formatters';

interface BundleMapInspectorWorkspaceProps {
  apiBase: string;
  bundleId: string;
  bundleName: string;
  mapFileName?: string;
  onClose: () => void;
  onSelectPart?: (partNumber: number, fileName: string, totalParts: number) => void;
}

const formatBytesHuman = formatBytesCompact;

function classifyOcrLineKind(text: string): 'marker' | 'fence' | 'heading' | 'key' | 'brace' | 'plain' {
  const s = (text || '').trim();
  if (/codescan_map_(start|end)/i.test(s)) return 'marker';
  if (s.startsWith('```')) return 'fence';
  if (s.startsWith('#') || s.startsWith('>')) return 'heading';
  if (/^"[^"]+"\s*:/.test(s)) return 'key';
  if (/^[\{\}\[\],]+$/.test(s)) return 'brace';
  return 'plain';
}

export const BundleMapInspectorWorkspace: React.FC<BundleMapInspectorWorkspaceProps> = ({
  apiBase,
  bundleId,
  bundleName,
  mapFileName,
  onClose,
  onSelectPart,
}) => {
  const [artifact, setArtifact] = useState<BundleMapArtifact | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedFrameIndex, setSelectedFrameIndex] = useState<number>(0);
  const [zoomed, setZoomed] = useState(false);
  const [isCompactThumbs, setIsCompactThumbs] = useState(false);
  const [thumbJumpInput, setThumbJumpInput] = useState('');
  const [ocrSearch, setOcrSearch] = useState('');
  const [onlySelectedFrameLines, setOnlySelectedFrameLines] = useState(false);
  const [jsonViewMode, setJsonViewMode] = useState<'structured' | 'raw'>('structured');
  const [jsonSearch, setJsonSearch] = useState('');
  const [expandedJsonParts, setExpandedJsonParts] = useState<Set<number>>(new Set([1]));
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [layoutMode, setLayoutMode] = useState<'all' | 'captures_ocr' | 'ocr_json'>('all');
  const [reocring, setReocring] = useState(false);
  const [reocrNote, setReocrNote] = useState<string | null>(null);
  const [auditDrawerOpen, setAuditDrawerOpen] = useState(false);

  const ocrListRef = useRef<HTMLDivElement>(null);
  const thumbStripRef = useRef<HTMLDivElement>(null);
  const thumbCardRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const fetchMapArtifact = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams();
      if (bundleName) qs.set('bundle_name', bundleName);
      if (mapFileName) qs.set('map_file_name', mapFileName);
      const url = `${apiBase}/api/projects/bundle/${encodeURIComponent(bundleId)}/map${qs.toString() ? `?${qs.toString()}` : ''}`;
      const res = await fetch(url);
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}: Failed to load bundle map`);
      }
      const data: BundleMapArtifact = await res.json();
      setArtifact(data);
      setSelectedFrameIndex(0);
    } catch (e: any) {
      setError(e?.message || 'Failed to load bundle map artifact');
    } finally {
      setLoading(false);
    }
  }, [apiBase, bundleId, bundleName, mapFileName]);

  useEffect(() => {
    fetchMapArtifact();
  }, [fetchMapArtifact]);

  // Stream newly captured `_map.md` frames into the Map Inspector live during G1 without manual refresh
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
        thumbnail_url: String(incoming.thumbnail_url || `/api/frames/${incoming.frame_id}/thumbnail?w=320&h=256&q=80&fmt=webp`),
        top_line: Number(incoming.top_line || 0),
        safe_bottom_line: Number(incoming.safe_bottom_line || incoming.bottom_line || 0),
        bottom_line: Number(incoming.bottom_line || 0),
        lines_count: Number(incoming.lines_count || 0),
        has_codescan_map_start: Boolean(incoming.has_codescan_map_start),
        has_codescan_map_end: Boolean(incoming.has_codescan_map_end),
        captured_at: String(incoming.captured_at || ''),
        exists: true,
      };
      setArtifact((prev) => {
        if (!prev) {
          return {
            status: 'ok',
            found: true,
            bundle_id: bundleId,
            bundle_name: String(detail.bundle_name || bundleName || bundleId),
            map_file_name: String(detail.map_file_name || mapFileName || `${bundleName}_map.md`),
            map_files: [String(detail.map_file_name || mapFileName || `${bundleName}_map.md`)],
            parse_mode: 'capturing_live',
            map_eof_total_lines: Number(detail.map_eof_total_lines || 0),
            totals: {
              total_parts: 0,
              total_project_files: 0,
              total_lines: 0,
              total_chars: 0,
              total_size_bytes: 0,
              total_size_kb: 0,
              map_frames_captured: Number(detail.map_frames_captured || 1),
              stitched_lines_count: 0,
            },
            map_frames: [nextFrame],
            ocr_map_lines: [],
            stitched_markdown: '',
            recreated_map_json: {},
            parts: [],
          };
        }
        const existingFrames = Array.isArray(prev.map_frames) ? prev.map_frames : [];
        const idx = existingFrames.findIndex((f) => f.frame_id === nextFrame.frame_id);
        const updatedFrames = idx >= 0
          ? existingFrames.map((f, i) => (i === idx ? nextFrame : f))
          : [...existingFrames, nextFrame].sort((a, b) => (a.page_index || 0) - (b.page_index || 0));
        return {
          ...prev,
          found: true,
          map_eof_total_lines: Math.max(Number(prev.map_eof_total_lines || 0), Number(detail.map_eof_total_lines || 0)),
          totals: {
            ...prev.totals,
            map_frames_captured: Math.max(updatedFrames.length, Number(detail.map_frames_captured || 0)),
          },
          map_frames: updatedFrames,
        };
      });
    };
    window.addEventListener('small-fling:map-frame-captured', onLiveMapFrame);
    return () => window.removeEventListener('small-fling:map-frame-captured', onLiveMapFrame);
  }, [bundleId, bundleName, mapFileName]);

  const handleReocrCaptures = useCallback(async () => {
    if (reocring) return;
    setReocring(true);
    setReocrNote(null);
    setError(null);
    try {
      const res = await fetch(
        `${apiBase}/api/projects/bundle/${encodeURIComponent(bundleId)}/map/reocr`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            bundle_name: bundleName || artifact?.bundle_name || '',
            map_file_name: mapFileName || artifact?.map_file_name || '',
            hydrate_sqlite: true,
          }),
        }
      );
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}: Failed to re-OCR captured _map.md frames`);
      }
      const data = await res.json();
      if (data?.artifact) {
        setArtifact(data.artifact as BundleMapArtifact);
      } else {
        await fetchMapArtifact();
      }
      const rInfo = data?.reocr || {};
      const aud: BundleMapAuditReport | undefined = rInfo.audit || data?.artifact?.audit;
      const linesCnt = Number(rInfo.unique_lines_stitched ?? data?.artifact?.ocr_map_lines?.length ?? 0);
      const framesCnt = Number(rInfo.frames_scanned ?? data?.artifact?.map_frames?.length ?? 0);
      const dupsRemoved = Number(rInfo.duplicates_removed ?? 0);
      const dupText = dupsRemoved > 0 ? ` (${dupsRemoved} dup${dupsRemoved === 1 ? '' : 's'} removed)` : '';
      const pctLabel = aud ? `${aud.integrity_pct}% audit (${aud.checks_passed}/${aud.checks_total})` : 'complete';
      setReocrNote(`Re-OCR'd ${framesCnt} unique captures${dupText} → ${linesCnt.toLocaleString()} lines • ${pctLabel}`);
      if (aud && !aud.passed) {
        setAuditDrawerOpen(true);
      }
    } catch (e: any) {
      setError(e?.message || 'Re-OCR captures failed');
    } finally {
      setReocring(false);
    }
  }, [apiBase, bundleId, bundleName, mapFileName, artifact?.bundle_name, artifact?.map_file_name, reocring, fetchMapArtifact]);

  const mapFrames: BundleMapFrame[] = artifact?.map_frames || [];
  const clampedFrameIdx = mapFrames.length > 0 ? Math.min(selectedFrameIndex, mapFrames.length - 1) : 0;
  const activeFrame: BundleMapFrame | null =
    mapFrames.length > 0 ? mapFrames[clampedFrameIdx] : null;
  const thumbStepDelta = mapFrames.length > 250 ? 50 : mapFrames.length > 80 ? 25 : 10;

  const centerThumbnailInRail = useCallback((idx: number, behavior: ScrollBehavior = 'smooth') => {
    const rail = thumbStripRef.current;
    const card = thumbCardRefs.current[idx];
    if (!rail) return;
    if (card) {
      const targetLeft = Math.max(
        0,
        card.offsetLeft - Math.max(0, (rail.clientWidth - card.offsetWidth) / 2)
      );
      rail.scrollTo({ left: targetLeft, behavior });
    } else if (mapFrames.length > 1) {
      const ratio = idx / (mapFrames.length - 1);
      rail.scrollTo({ left: Math.round(ratio * Math.max(0, rail.scrollWidth - rail.clientWidth)), behavior });
    }
  }, [mapFrames.length]);

  const selectAndCenterFrame = useCallback(
    (targetIdx: number, behavior: ScrollBehavior = 'smooth') => {
      if (mapFrames.length === 0) return;
      const clamped = Math.max(0, Math.min(mapFrames.length - 1, targetIdx));
      setSelectedFrameIndex(clamped);
      requestAnimationFrame(() => centerThumbnailInRail(clamped, behavior));
    },
    [mapFrames.length, centerThumbnailInRail]
  );

  // Keep the active thumbnail centered whenever selection changes (e.g. clicking OCR line or arrows)
  useEffect(() => {
    if (mapFrames.length === 0) return;
    const raf = requestAnimationFrame(() => centerThumbnailInRail(clampedFrameIdx, 'smooth'));
    return () => cancelAnimationFrame(raf);
  }, [clampedFrameIdx, mapFrames.length, isCompactThumbs, centerThumbnailInRail]);

  const handleThumbJumpSubmit = useCallback(
    (e: React.FormEvent) => {
      e.preventDefault();
      const raw = thumbJumpInput.trim();
      if (!raw || mapFrames.length === 0) return;
      const lineMatch = raw.match(/^(?:l|ln|line)\s*[:#]?\s*(\d+)$/i);
      if (lineMatch) {
        const targetLn = parseInt(lineMatch[1], 10);
        if (!Number.isNaN(targetLn)) {
          let bestIdx = mapFrames.findIndex(
            f => f.top_line > 0 && f.bottom_line >= f.top_line && targetLn >= f.top_line && targetLn <= f.bottom_line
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
            selectAndCenterFrame(bestIdx, 'smooth');
            setThumbJumpInput('');
          }
        }
        return;
      }
      const pgMatch = raw.match(/^(?:p|pg|page)?\s*[:#]?\s*(\d+)$/i);
      if (pgMatch) {
        const targetPg = parseInt(pgMatch[1], 10);
        if (!Number.isNaN(targetPg)) {
          let idx = mapFrames.findIndex(f => f.page_index === targetPg);
          if (idx < 0) {
            idx = Math.max(0, Math.min(mapFrames.length - 1, targetPg - 1));
          }
          selectAndCenterFrame(idx, 'smooth');
          setThumbJumpInput('');
        }
      }
    },
    [thumbJumpInput, mapFrames, selectAndCenterFrame]
  );

  const handleThumbStripWheel = useCallback((e: React.WheelEvent<HTMLDivElement>) => {
    const rail = thumbStripRef.current;
    if (!rail || rail.scrollWidth <= rail.clientWidth) return;
    const primaryDelta = Math.abs(e.deltaY) >= Math.abs(e.deltaX) ? e.deltaY : e.deltaX;
    if (primaryDelta !== 0) {
      e.preventDefault();
      const mult = e.shiftKey || e.altKey ? 6 : 1.4;
      rail.scrollLeft += primaryDelta * mult;
    }
  }, []);

  const handleCapturesPaneKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLElement>) => {
      if (mapFrames.length === 0) return;
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA') return;
      if (e.key === 'ArrowLeft') {
        e.preventDefault();
        selectAndCenterFrame(clampedFrameIdx - 1);
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        selectAndCenterFrame(clampedFrameIdx + 1);
      } else if (e.key === 'Home') {
        e.preventDefault();
        selectAndCenterFrame(0);
      } else if (e.key === 'End') {
        e.preventDefault();
        selectAndCenterFrame(mapFrames.length - 1);
      } else if (e.key === 'PageUp') {
        e.preventDefault();
        selectAndCenterFrame(clampedFrameIdx - thumbStepDelta);
      } else if (e.key === 'PageDown') {
        e.preventDefault();
        selectAndCenterFrame(clampedFrameIdx + thumbStepDelta);
      }
    },
    [mapFrames.length, clampedFrameIdx, thumbStepDelta, selectAndCenterFrame]
  );

  const ocrLines: BundleMapOcrLine[] = artifact?.ocr_map_lines || [];

  const filteredOcrLines = useMemo(() => {
    const q = ocrSearch.trim().toLowerCase();
    return ocrLines.filter(ln => {
      if (onlySelectedFrameLines && activeFrame) {
        const matchesFrameId = Boolean(ln.frame_id && ln.frame_id === activeFrame.frame_id);
        const matchesPage = Boolean(ln.page_index && ln.page_index === activeFrame.page_index);
        const matchesRange =
          activeFrame.top_line > 0 &&
          activeFrame.bottom_line >= activeFrame.top_line &&
          ln.line_number >= activeFrame.top_line &&
          ln.line_number <= activeFrame.bottom_line;
        if (!matchesFrameId && !matchesPage && !matchesRange) return false;
      }
      if (!q) return true;
      return (
        String(ln.line_number).includes(q) ||
        (ln.text || '').toLowerCase().includes(q)
      );
    });
  }, [ocrLines, ocrSearch, onlySelectedFrameLines, activeFrame]);

  // Keep DOM responsive for very large maps while showing exact matched ranges
  const MAX_RENDER_OCR_LINES = 800;
  const [ocrWindowStart, setOcrWindowStart] = useState(0);

  useEffect(() => {
    if (!activeFrame || onlySelectedFrameLines || ocrSearch.trim()) {
      setOcrWindowStart(0);
      return;
    }
    const targetIdx = filteredOcrLines.findIndex(
      ln =>
        (activeFrame.frame_id && ln.frame_id === activeFrame.frame_id) ||
        (activeFrame.top_line > 0 && ln.line_number >= activeFrame.top_line)
    );
    if (targetIdx >= 0) {
      const nextStart = Math.max(0, targetIdx - 12);
      setOcrWindowStart(nextStart);
      requestAnimationFrame(() => {
        if (ocrListRef.current) ocrListRef.current.scrollTop = 0;
      });
    }
  }, [activeFrame?.frame_id, activeFrame?.top_line, onlySelectedFrameLines, ocrSearch, filteredOcrLines]);

  const visibleOcrLines = useMemo(() => {
    return filteredOcrLines.slice(ocrWindowStart, ocrWindowStart + MAX_RENDER_OCR_LINES);
  }, [filteredOcrLines, ocrWindowStart]);

  const recreatedJsonString = useMemo(() => {
    if (!artifact?.recreated_map_json) return '{}';
    try {
      return JSON.stringify(artifact.recreated_map_json, null, 2);
    } catch {
      return '{}';
    }
  }, [artifact?.recreated_map_json]);

  const rawJsonLines = useMemo(() => {
    const all = recreatedJsonString.split('\n');
    const q = jsonSearch.trim().toLowerCase();
    if (!q) {
      return all.slice(0, 1200).map((text, idx) => ({ num: idx + 1, text }));
    }
    const matched: Array<{ num: number; text: string }> = [];
    for (let i = 0; i < all.length; i++) {
      if (all[i].toLowerCase().includes(q)) {
        matched.push({ num: i + 1, text: all[i] });
        if (matched.length >= 600) break;
      }
    }
    return matched;
  }, [recreatedJsonString, jsonSearch]);

  const schemaParts: Array<Record<string, any>> = useMemo(() => {
    const rp = artifact?.recreated_map_json?.parts;
    if (Array.isArray(rp) && rp.length > 0) return rp;
    return artifact?.parts || [];
  }, [artifact]);

  const handleCopy = async (key: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(prev => (prev === key ? null : prev)), 1800);
    } catch {
      // ignore clipboard errors in headless environments
    }
  };

  const handleDownloadText = (filename: string, content: string, mime: string) => {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const handleClickOcrLine = (ln: BundleMapOcrLine) => {
    if (mapFrames.length === 0) return;
    let idx = -1;
    if (ln.frame_id) {
      idx = mapFrames.findIndex(f => f.frame_id === ln.frame_id);
    }
    if (idx < 0 && ln.page_index && ln.page_index > 0) {
      idx = mapFrames.findIndex(f => f.page_index === ln.page_index);
    }
    if (idx < 0 && ln.line_number > 0) {
      idx = mapFrames.findIndex(
        f => f.top_line > 0 && f.bottom_line >= f.top_line && ln.line_number >= f.top_line && ln.line_number <= f.bottom_line
      );
    }
    if (idx >= 0) {
      setSelectedFrameIndex(idx);
    }
  };

  const isLineInActiveFrame = (ln: BundleMapOcrLine): boolean => {
    if (!activeFrame) return false;
    if (ln.frame_id && ln.frame_id === activeFrame.frame_id) return true;
    if (ln.page_index && ln.page_index === activeFrame.page_index) return true;
    if (
      activeFrame.top_line > 0 &&
      activeFrame.bottom_line >= activeFrame.top_line &&
      ln.line_number >= activeFrame.top_line &&
      ln.line_number <= activeFrame.bottom_line
    ) {
      return true;
    }
    return false;
  };

  const displayMapName = artifact?.map_file_name || mapFileName || `${bundleName}_map.md`;
  const totals = artifact?.totals;
  const audit: BundleMapAuditReport | null = artifact?.audit || null;
  const needsReocr = Boolean(artifact?.needs_reocr || artifact?.ocr_lines_source === 'unscanned_captures');

  // Compute exact total gap count (both true missing-line gaps across 1..EOF and frame-transition gaps)
  const frameGapIndices = useMemo(() => {
    const idxs: number[] = [];
    for (let i = 1; i < mapFrames.length; i++) {
      const prev = mapFrames[i - 1];
      const cur = mapFrames[i];
      if (prev.bottom_line > 0 && cur.top_line > 0 && cur.top_line > prev.bottom_line + 1) {
        idxs.push(i);
      }
    }
    return idxs;
  }, [mapFrames]);

  const totalGapCount = useMemo(() => {
    const reported =
      artifact?.gap_count ??
      artifact?.capture_gap_count ??
      audit?.gap_count ??
      (Array.isArray(audit?.missing_line_ranges) ? audit.missing_line_ranges.length : undefined);
    if (typeof reported === 'number' && Number.isFinite(reported)) {
      return Math.max(0, reported);
    }
    return frameGapIndices.length;
  }, [artifact?.gap_count, artifact?.capture_gap_count, audit?.gap_count, audit?.missing_line_ranges, frameGapIndices.length]);

  const totalMissingLines = useMemo(() => {
    const reported = artifact?.missing_lines_count ?? audit?.missing_lines_count;
    if (typeof reported === 'number' && Number.isFinite(reported)) {
      return Math.max(0, reported);
    }
    return 0;
  }, [artifact?.missing_lines_count, audit?.missing_lines_count]);

  const repositionCount = Number(artifact?.reposition_count ?? 0);
  const preOcrGatePassed = Boolean(
    artifact?.pre_ocr_gate_passed ?? (totalGapCount === 0 && !artifact?.ocr_blocked_by_gaps && mapFrames.length > 0)
  );

  const jumpToNextGapFrame = useCallback(() => {
    if (frameGapIndices.length === 0) return;
    const next = frameGapIndices.find(i => i > clampedFrameIdx) ?? frameGapIndices[0];
    selectAndCenterFrame(next, 'smooth');
  }, [frameGapIndices, clampedFrameIdx, selectAndCenterFrame]);

  return (
    <div className="bundle-map-workspace" data-testid="bundle-map-inspector-workspace">
      {/* Top Amber-Tinted _map.md Header Banner */}
      <div className="bundle-map-workspace-header">
        <div className="bundle-map-header-left">
          <div className="bundle-map-title-line">
            <Layers size={16} color="#f59e0b" />
            <span className="sidebar-map-badge">MAP</span>
            <h2 className="bundle-map-filename" data-testid="bundle-map-inspector-title">
              {displayMapName}
            </h2>
            {artifact?.parse_mode && (
              <span className="bundle-map-meta-tag tag-parse" data-testid="bundle-map-parse-mode">
                <Sparkles size={10} />
                <span>{artifact.parse_mode}</span>
              </span>
            )}
            {artifact?.stop_gate_triggered && (
              <span className="bundle-map-meta-tag tag-stopgate">
                CODESCAN_MAP_END {artifact.map_end_line ? `L${artifact.map_end_line}` : '✔'}
              </span>
            )}
            {artifact?.map_eof_total_lines ? (
              <span
                className="bundle-map-meta-tag tag-eof"
                data-testid="bundle-map-eof-tag"
                title={
                  artifact.offline_overlay_detected
                    ? `Ctrl+End EOF calibrated at Line ${artifact.map_eof_total_lines.toLocaleString()} (Offline overlay icon compensated via ${artifact.eof_probe_method || 'gutter'})`
                    : `Ctrl+End EOF calibrated at Line ${artifact.map_eof_total_lines.toLocaleString()}`
                }
              >
                EOF L{artifact.map_eof_total_lines.toLocaleString()}
                {artifact.offline_overlay_detected ? ' · Offline✔' : ''}
              </span>
            ) : null}
            <button
              type="button"
              className={`bundle-map-meta-tag ${totalGapCount === 0 ? 'tag-gap-zero' : 'tag-gap-alert'}`}
              data-testid="bundle-map-gap-count-badge"
              onClick={() => {
                if (totalGapCount > 0) {
                  setAuditDrawerOpen(true);
                  if (frameGapIndices.length > 0) jumpToNextGapFrame();
                } else {
                  setAuditDrawerOpen(v => !v);
                }
              }}
              title={
                totalGapCount === 0
                  ? `Zero gaps across all captured pages (${repositionCount > 0 ? `${repositionCount} auto-reposition(s), ` : ''}Pre-OCR 0-Gap Gate PASSED)`
                  : `${totalGapCount} total gap(s) (${totalMissingLines.toLocaleString()} missing line(s)) — Gap count MUST be 0 before OCR parsing! Click to inspect.`
              }
            >
              {totalGapCount === 0 ? <Check size={10} /> : <AlertTriangle size={10} />}
              <span>
                {totalGapCount === 0
                  ? `Gaps: 0${preOcrGatePassed ? ' ✔' : ''}`
                  : `Gaps: ${totalGapCount}${totalMissingLines > 0 ? ` (${totalMissingLines.toLocaleString()}L)` : ''} ⛔`}
              </span>
            </button>
            {audit && (
              <button
                type="button"
                className={`bundle-map-audit-badge ${audit.passed ? 'audit-pass' : 'audit-fail'}`}
                data-testid="bundle-map-audit-badge"
                onClick={() => setAuditDrawerOpen(v => !v)}
                title={
                  audit.passed
                    ? `100% Map Integrity Audit Passed (${audit.checks_passed}/${audit.checks_total} checks) — click to inspect checklist`
                    : `Map Integrity Audit ${audit.integrity_pct}% (${audit.checks_passed}/${audit.checks_total} passed, ${audit.missing_lines_count} missing lines) — click to inspect discrepancies`
                }
              >
                {audit.passed ? <ShieldCheck size={11} /> : <ShieldAlert size={11} />}
                <span>
                  {audit.passed
                    ? `100% AUDIT PASS (${audit.checks_passed}/${audit.checks_total})`
                    : `AUDIT ${audit.integrity_pct}% (${audit.checks_passed}/${audit.checks_total})`}
                </span>
                <ChevronDown
                  size={10}
                  style={{
                    transform: auditDrawerOpen ? 'rotate(180deg)' : 'rotate(0deg)',
                    transition: 'transform 140ms ease',
                  }}
                />
              </button>
            )}
          </div>
          <div className="bundle-map-kpis-row" data-testid="bundle-map-kpis">
            <span className="bundle-map-kpi">
              <strong>{totals?.total_parts ?? schemaParts.length}</strong> Parts
            </span>
            <span className="bundle-map-kpi">
              <strong>{(totals?.total_project_files ?? 0).toLocaleString()}</strong> Files
            </span>
            <span className="bundle-map-kpi">
              <strong>{(totals?.total_lines ?? 0).toLocaleString()}</strong> Lines
            </span>
            <span className="bundle-map-kpi">
              Map: <strong>{formatBytesHuman(artifact?.map_size_bytes || 0)}</strong>
            </span>
            <span className="bundle-map-kpi kpi-amber">
              <Camera size={11} />
              <strong>{totals?.map_frames_captured ?? mapFrames.length}</strong> Image Captures
            </span>
            <span className="bundle-map-kpi kpi-cyan">
              <FileText size={11} />
              <strong>{(totals?.stitched_lines_count ?? ocrLines.length).toLocaleString()}</strong> OCR Lines
            </span>
          </div>
        </div>

        <div className="bundle-map-header-actions">
          <div className="bundle-map-layout-toggle" role="group" aria-label="Map workspace layout">
            <button
              type="button"
              className={layoutMode === 'all' ? 'active' : ''}
              onClick={() => setLayoutMode('all')}
              title="Show Image Captures, Stitched OCR Map, and Recreated map.json side-by-side"
            >
              All 3
            </button>
            <button
              type="button"
              className={layoutMode === 'captures_ocr' ? 'active' : ''}
              onClick={() => setLayoutMode('captures_ocr')}
              title="Focus on Image Captures + Stitched OCR Map"
            >
              Captures + OCR
            </button>
            <button
              type="button"
              className={layoutMode === 'ocr_json' ? 'active' : ''}
              onClick={() => setLayoutMode('ocr_json')}
              title="Focus on Stitched OCR Map + Recreated map.json"
            >
              OCR + map.json
            </button>
          </div>

          {mapFrames.length > 0 && (
            <button
              type="button"
              className={`bundle-map-action-btn ${needsReocr || (audit && !audit.passed) ? 'reocr-highlight' : ''}`}
              data-testid="bundle-map-reocr-btn"
              onClick={handleReocrCaptures}
              disabled={reocring || loading}
              title="Re-run tuned precision _map.md OCR across captured PNG screenshots, rebuild map.json, and re-audit all 8 integrity checks"
            >
              {reocring ? <RefreshCw size={12} className="spin" /> : <Cpu size={12} />}
              <span>{reocring ? 'Re-OCR Running...' : 'Re-OCR Captures'}</span>
            </button>
          )}

          <button
            type="button"
            className="bundle-map-action-btn"
            onClick={() => handleCopy('json', recreatedJsonString)}
            title="Copy recreated map.json to clipboard"
          >
            {copiedKey === 'json' ? <Check size={12} color="#34d399" /> : <Copy size={12} />}
            <span>{copiedKey === 'json' ? 'Copied' : 'Copy JSON'}</span>
          </button>

          <button
            type="button"
            className="bundle-map-action-btn"
            onClick={() =>
              handleDownloadText(
                `${displayMapName.replace(/\.md$/i, '')}.json`,
                recreatedJsonString,
                'application/json'
              )
            }
            title="Download recreated map.json"
          >
            <Download size={12} />
            <span>map.json</span>
          </button>

          <button
            type="button"
            className="bundle-map-action-btn"
            onClick={() =>
              handleDownloadText(
                displayMapName,
                artifact?.stitched_markdown || '',
                'text/markdown'
              )
            }
            title="Download stitched _map.md"
          >
            <Download size={12} />
            <span>_map.md</span>
          </button>

          <button
            type="button"
            className="bundle-map-action-btn icon-only"
            onClick={fetchMapArtifact}
            disabled={loading}
            title="Reload map captures & recreated map.json"
          >
            <RefreshCw size={12} className={loading ? 'spin' : ''} />
          </button>

          <button
            type="button"
            className="bundle-map-action-btn icon-only close-btn"
            data-testid="close-bundle-map-inspector-btn"
            onClick={onClose}
            title="Return to active part workspace"
          >
            <X size={14} />
          </button>
        </div>
      </div>

      {artifact?.ocr_blocked_by_gaps && (
        <div
          className="bundle-map-reocr-note"
          data-testid="bundle-map-ocr-blocked-banner"
          style={{
            background: 'rgba(220, 38, 38, 0.16)',
            borderColor: 'rgba(248, 113, 113, 0.55)',
            color: '#fecaca',
          }}
        >
          <AlertTriangle size={13} color="#f87171" />
          <span>
            <strong>Pre-OCR 0-Gap Gate Blocked OCR Parsing:</strong> {totalGapCount} gap
            {totalGapCount === 1 ? '' : 's'} ({totalMissingLines.toLocaleString()} missing line
            {totalMissingLines === 1 ? '' : 's'}) detected across captured images. Gap count must equal 0 before OCR parses{' '}
            <code>{displayMapName}</code>.
          </span>
        </div>
      )}

      {reocrNote && (
        <div className="bundle-map-reocr-note" data-testid="bundle-map-reocr-note">
          <Sparkles size={12} color="#34d399" />
          <span>{reocrNote}</span>
          <button type="button" onClick={() => setReocrNote(null)} title="Dismiss notice">
            <X size={11} />
          </button>
        </div>
      )}

      {auditDrawerOpen && audit && (
        <div className="bundle-map-audit-drawer" data-testid="bundle-map-audit-panel">
          <div className="bundle-map-audit-drawer-head">
            <div className="bundle-map-audit-summary-line">
              {audit.passed ? (
                <ShieldCheck size={14} color="#34d399" />
              ) : (
                <ShieldAlert size={14} color="#f59e0b" />
              )}
              <strong>
                {audit.passed
                  ? 'Map Integrity Verified — Ready to Police Split Parts'
                  : `Map Integrity Issues Detected (${audit.checks_passed}/${audit.checks_total} Checks Passed)`}
              </strong>
              <span className="audit-meta-pill">
                Coverage: <strong>{audit.coverage_pct.toFixed(1)}%</strong> ({audit.captured_unique_lines.toLocaleString()}/{audit.total_expected_lines.toLocaleString()} ln)
              </span>
              {audit.missing_lines_count > 0 && (
                <span className="audit-meta-pill pill-warn">
                  Missing: <strong>{audit.missing_lines_count.toLocaleString()}</strong> ln across {audit.missing_line_ranges.length} gap{audit.missing_line_ranges.length === 1 ? '' : 's'}
                </span>
              )}
            </div>
            <button
              type="button"
              className="bundle-map-action-btn icon-only"
              onClick={() => setAuditDrawerOpen(false)}
              title="Collapse audit checklist"
            >
              <X size={12} />
            </button>
          </div>

          <div className="bundle-map-audit-grid">
            {audit.checks.map(chk => (
              <div
                key={chk.id}
                className={`bundle-map-audit-check ${chk.passed ? 'check-pass' : 'check-fail'}`}
                data-testid={`bundle-map-audit-check-${chk.id}`}
              >
                <div className="audit-check-title">
                  {chk.passed ? (
                    <Check size={12} color="#34d399" />
                  ) : (
                    <AlertTriangle size={12} color="#f87171" />
                  )}
                  <span>{chk.label}</span>
                </div>
                <div className="audit-check-detail">{chk.detail}</div>
              </div>
            ))}
          </div>

          {audit.missing_line_ranges.length > 0 && (
            <div className="bundle-map-audit-gaps">
              <span className="gaps-label">Missing Line Gaps:</span>
              {audit.missing_line_ranges.slice(0, 12).map(([a, b], idx) => (
                <span key={`gap_${idx}`} className="audit-gap-chip">
                  {a === b ? `L${a}` : `L${a}–L${b}`}
                </span>
              ))}
              {audit.missing_line_ranges.length > 12 && (
                <span className="audit-gap-more">+{audit.missing_line_ranges.length - 12} more</span>
              )}
            </div>
          )}
        </div>
      )}

      {loading && !artifact ? (
        <div className="bundle-map-loading-state">
          <RefreshCw size={18} className="spin" color="#f59e0b" />
          <span>Loading image captures, OCR map, and recreated map.json for {displayMapName}...</span>
        </div>
      ) : error ? (
        <div className="bundle-map-error-state">
          <span>{error}</span>
          <button type="button" className="bundle-map-action-btn" onClick={fetchMapArtifact}>
            Retry
          </button>
        </div>
      ) : (
        <div className={`bundle-map-panes layout-${layoutMode}`}>
          {/* PANE 1: Image Captures used to scan _map.md */}
          {layoutMode !== 'ocr_json' && (
            <section
              className="bundle-map-pane pane-captures"
              data-testid="bundle-map-captures-pane"
              tabIndex={0}
              onKeyDown={handleCapturesPaneKeyDown}
            >
              <div className="bundle-map-pane-header">
                <div className="bundle-map-pane-title">
                  <Camera size={13} color="#f59e0b" />
                  <span>1. _map.md Image Captures ({mapFrames.length})</span>
                  <span
                    className={`bundle-map-meta-tag ${totalGapCount === 0 ? 'tag-gap-zero' : 'tag-gap-alert'}`}
                    data-testid="bundle-map-capture-gaps-pill"
                    title={
                      totalGapCount === 0
                        ? 'Pre-OCR 0-Gap Gate PASSED: 0 gaps across all captured pages'
                        : `Pre-OCR Gate: ${totalGapCount} gap(s) (${totalMissingLines.toLocaleString()} missing lines) — must be 0 before OCR`
                    }
                  >
                    {totalGapCount === 0 ? 'Gaps: 0 · Pre-OCR Gate ✔' : `Gaps: ${totalGapCount} · Gate ⛔`}
                  </span>
                  {frameGapIndices.length > 0 && (
                    <button
                      type="button"
                      className="bundle-map-next-gap-btn"
                      data-testid="bundle-map-next-gap-btn"
                      onClick={jumpToNextGapFrame}
                      title={`Jump directly to next gapped capture (${frameGapIndices.length} transition gap${frameGapIndices.length === 1 ? '' : 's'})`}
                    >
                      Next Gap →
                    </button>
                  )}
                </div>
                {mapFrames.length > 0 && (
                  <div className="bundle-map-frame-nav">
                    <button
                      type="button"
                      disabled={clampedFrameIdx <= 0}
                      onClick={() => selectAndCenterFrame(0)}
                      title="First capture page (Home)"
                    >
                      <ChevronsLeft size={12} />
                    </button>
                    <button
                      type="button"
                      disabled={clampedFrameIdx <= 0}
                      onClick={() => selectAndCenterFrame(clampedFrameIdx - 1)}
                      title="Previous capture page (Left Arrow)"
                    >
                      <ChevronLeft size={12} />
                    </button>
                    <span>
                      Pg {activeFrame?.page_index ?? clampedFrameIdx + 1} / {mapFrames.length}
                    </span>
                    <button
                      type="button"
                      disabled={clampedFrameIdx >= mapFrames.length - 1}
                      onClick={() => selectAndCenterFrame(clampedFrameIdx + 1)}
                      title="Next capture page (Right Arrow)"
                    >
                      <ChevronRight size={12} />
                    </button>
                    <button
                      type="button"
                      disabled={clampedFrameIdx >= mapFrames.length - 1}
                      onClick={() => selectAndCenterFrame(mapFrames.length - 1)}
                      title="Last capture page (End)"
                    >
                      <ChevronsRight size={12} />
                    </button>
                    <button
                      type="button"
                      onClick={() => setZoomed(z => !z)}
                      title={zoomed ? 'Fit image to stage' : 'Zoom image'}
                    >
                      {zoomed ? <ZoomOut size={12} /> : <ZoomIn size={12} />}
                    </button>
                  </div>
                )}
              </div>

              {mapFrames.length === 0 ? (
                <div className="bundle-map-pane-empty" data-testid="bundle-map-no-captures">
                  <Camera size={22} color="#64748b" />
                  <p>No PNG screen captures recorded for this map snapshot yet.</p>
                  <span>
                    Run <strong>Bundle &amp; Map Detect</strong> on a connected device to capture and OCR{' '}
                    <code>{displayMapName}</code> pages automatically.
                  </span>
                </div>
              ) : (
                <div className="bundle-map-captures-body">
                  {/* Full-resolution active frame stage */}
                  {activeFrame && (
                    <div className="bundle-map-active-stage">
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
                          {activeFrame.has_codescan_map_start && (
                            <span className="stage-badge badge-start">MAP_START</span>
                          )}
                          {activeFrame.has_codescan_map_end && (
                            <span className="stage-badge badge-end">MAP_END</span>
                          )}
                          {activeFrame.file_size ? (
                            <span className="stage-badge">{formatBytesHuman(activeFrame.file_size)}</span>
                          ) : null}
                        </div>
                      </div>
                      <div className={`bundle-map-stage-img-wrap ${zoomed ? 'zoomed' : ''}`}>
                        <img
                          key={`${activeFrame.frame_id}:${activeFrame.captured_at || activeFrame.file_size || ''}`}
                          src={`${apiBase}${activeFrame.image_url}${activeFrame.captured_at ? `${activeFrame.image_url.includes('?') ? '&' : '?'}v=${encodeURIComponent(activeFrame.captured_at)}` : ''}`}
                          alt={`Map capture page ${activeFrame.page_index}`}
                          data-testid="bundle-map-active-image"
                          className="bundle-map-stage-img"
                        />
                      </div>
                    </div>
                  )}

                  {/* Horizontal Filmstrip Navigation Controls (Parity with Part VirtualizedFrameStrip) */}
                  <div className="bundle-map-thumb-dock" data-testid="bundle-map-thumb-dock">
                    <div className="bundle-map-thumb-scrubber" data-testid="bundle-map-thumb-scrubber">
                      <div className="bundle-map-scrubber-row">
                        <button
                          type="button"
                          className="scrubber-step-btn"
                          data-testid="bundle-map-thumb-first"
                          disabled={clampedFrameIdx <= 0}
                          onClick={() => selectAndCenterFrame(0)}
                          title="Jump to Page 1 (Start)"
                        >
                          <ChevronsLeft size={11} />
                          <span>1</span>
                        </button>
                        <button
                          type="button"
                          className="scrubber-step-btn"
                          data-testid="bundle-map-thumb-step-back"
                          disabled={clampedFrameIdx <= 0}
                          onClick={() => selectAndCenterFrame(clampedFrameIdx - thumbStepDelta)}
                          title={`Back ${thumbStepDelta} Pages`}
                        >
                          -{thumbStepDelta}
                        </button>
                        <input
                          type="range"
                          className="bundle-map-thumb-slider"
                          data-testid="bundle-map-thumb-slider"
                          min={0}
                          max={Math.max(0, mapFrames.length - 1)}
                          value={clampedFrameIdx}
                          title={`Scrub Map Captures 1..${mapFrames.length} (Current: Pg ${activeFrame?.page_index ?? clampedFrameIdx + 1}${activeFrame?.top_line ? `, L${activeFrame.top_line}–L${activeFrame.bottom_line}` : ''})`}
                          onChange={e => {
                            const nextIdx = parseInt(e.target.value, 10);
                            if (!Number.isNaN(nextIdx)) {
                              selectAndCenterFrame(nextIdx, 'auto');
                            }
                          }}
                        />
                        <button
                          type="button"
                          className="scrubber-step-btn"
                          data-testid="bundle-map-thumb-step-fwd"
                          disabled={clampedFrameIdx >= mapFrames.length - 1}
                          onClick={() => selectAndCenterFrame(clampedFrameIdx + thumbStepDelta)}
                          title={`Forward ${thumbStepDelta} Pages`}
                        >
                          +{thumbStepDelta}
                        </button>
                        <button
                          type="button"
                          className="scrubber-step-btn"
                          data-testid="bundle-map-thumb-last"
                          disabled={clampedFrameIdx >= mapFrames.length - 1}
                          onClick={() => selectAndCenterFrame(mapFrames.length - 1)}
                          title={`Jump to Last Page (${mapFrames.length})`}
                        >
                          <span>{mapFrames.length}</span>
                          <ChevronsRight size={11} />
                        </button>
                      </div>

                      <div className="bundle-map-scrubber-meta-row">
                        <span
                          className="bundle-map-scrubber-pos"
                          data-testid="bundle-map-thumb-position"
                          title="Scroll wheel horizontally across thumbnails; hold Shift+Wheel for 6x turbo scroll"
                        >
                          Pg <strong>{activeFrame?.page_index ?? clampedFrameIdx + 1}</strong>/{mapFrames.length}
                          {activeFrame && activeFrame.top_line > 0 ? (
                            <>
                              {' '}• L<strong>{activeFrame.top_line}</strong>–<strong>{activeFrame.bottom_line}</strong>
                            </>
                          ) : null}
                        </span>

                        <form className="scrubber-jump-form" onSubmit={handleThumbJumpSubmit}>
                          <input
                            type="text"
                            className="scrubber-jump-input"
                            data-testid="bundle-map-thumb-jump-input"
                            value={thumbJumpInput}
                            onChange={e => setThumbJumpInput(e.target.value)}
                            placeholder="Pg# or L#"
                            title="Enter a Page number (e.g. 42) or Line number (e.g. L5011) and press Enter"
                          />
                          <button
                            type="submit"
                            className="scrubber-jump-go-btn"
                            data-testid="bundle-map-thumb-jump-btn"
                            title="Jump to Page or Line"
                          >
                            <CornerDownLeft size={10} />
                          </button>
                        </form>

                        <button
                          type="button"
                          className="scrubber-step-btn"
                          data-testid="bundle-map-thumb-center-btn"
                          onClick={() => centerThumbnailInRail(clampedFrameIdx, 'smooth')}
                          title="Center the currently selected page in the horizontal strip"
                        >
                          Center
                        </button>

                        <button
                          type="button"
                          className={`scrubber-density-btn ${isCompactThumbs ? 'active' : ''}`}
                          data-testid="bundle-map-thumb-density-toggle"
                          onClick={() => setIsCompactThumbs(v => !v)}
                          title={
                            isCompactThumbs
                              ? 'Switch to Full Thumbnail Cards'
                              : 'Switch to Compact Horizontal Strip (fits 2x more pages)'
                          }
                        >
                          {isCompactThumbs ? <LayoutGrid size={10} /> : <List size={10} />}
                          <span>{isCompactThumbs ? 'Thumb' : 'Compact'}</span>
                        </button>
                      </div>
                    </div>

                    {/* Consistent Horizontal Thumbnail Strip with Always-Visible Fast Scrollbar */}
                    <div
                      ref={thumbStripRef}
                      className={`bundle-map-thumb-strip ${isCompactThumbs ? 'compact' : ''}`}
                      data-testid="bundle-map-thumb-strip"
                      onWheel={handleThumbStripWheel}
                    >
                      {mapFrames.map((mf, idx) => {
                        const isSel = idx === clampedFrameIdx;
                        const prevMf = idx > 0 ? mapFrames[idx - 1] : null;
                        const hasGapBefore = Boolean(
                          prevMf &&
                            prevMf.bottom_line > 0 &&
                            mf.top_line > 0 &&
                            mf.top_line > prevMf.bottom_line + 1
                        );
                        return (
                          <button
                            key={mf.frame_id}
                            ref={el => {
                              thumbCardRefs.current[idx] = el;
                            }}
                            type="button"
                            className={`bundle-map-thumb-card ${isSel ? 'selected' : ''} ${
                              hasGapBefore ? 'has-gap' : ''
                            } ${isCompactThumbs ? 'compact' : ''}`}
                            data-testid={`bundle-map-thumb-${mf.page_index}`}
                            onClick={() => selectAndCenterFrame(idx, 'smooth')}
                            title={`${mf.filename}${
                              mf.top_line > 0 ? ` • Lines ${mf.top_line}–${mf.bottom_line}` : ''
                            }${hasGapBefore ? ` • GAP after L${prevMf?.bottom_line}` : ''}`}
                          >
                            {!isCompactThumbs && (
                              <div className="bundle-map-thumb-media">
                                <img
                                  src={`${apiBase}${mf.thumbnail_url}`}
                                  alt={`Pg ${mf.page_index}`}
                                  loading="lazy"
                                  className="bundle-map-thumb-img"
                                />
                                {mf.has_codescan_map_start && (
                                  <span className="thumb-corner-tag tag-start">START</span>
                                )}
                                {mf.has_codescan_map_end && (
                                  <span className="thumb-corner-tag tag-end">END</span>
                                )}
                                {hasGapBefore && (
                                  <span className="thumb-corner-tag tag-gap" title={`Line gap before L${mf.top_line}`}>
                                    <AlertCircle size={8} />
                                    <span>GAP</span>
                                  </span>
                                )}
                              </div>
                            )}
                            <div className="bundle-map-thumb-caption">
                              <span className="thumb-pg">Pg {mf.page_index}</span>
                              <span className={`thumb-ln ${mf.top_line > 0 ? '' : 'muted'}`}>
                                {mf.top_line > 0
                                  ? `L${mf.top_line}–${mf.bottom_line}`
                                  : mf.has_codescan_map_end
                                  ? 'END'
                                  : '—'}
                              </span>
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>
              )}
            </section>
          )}

          {/* PANE 2: Stitched OCR Map (_map.md) */}
          <section className="bundle-map-pane pane-ocr" data-testid="bundle-map-ocr-pane">
            <div className="bundle-map-pane-header">
              <div className="bundle-map-pane-title">
                <Code2 size={13} color="#38bdf8" />
                <span>
                  2. OCR Map &amp; Stitched _map.md ({filteredOcrLines.length.toLocaleString()} ln)
                </span>
              </div>
              <div className="bundle-map-ocr-tools">
                {activeFrame && (
                  <label className="bundle-map-checkbox-pill" title="Filter OCR lines to the currently selected capture image">
                    <input
                      type="checkbox"
                      checked={onlySelectedFrameLines}
                      onChange={e => setOnlySelectedFrameLines(e.target.checked)}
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
                onChange={e => {
                  setOcrSearch(e.target.value);
                  setOcrWindowStart(0);
                }}
                placeholder="Search stitched OCR _map.md lines..."
                data-testid="bundle-map-ocr-search"
              />
              {artifact?.ocr_lines_source && (
                <span className="ocr-source-pill" title="Source of stitched OCR lines">
                  {artifact.ocr_lines_source === 'captured_ocr'
                    ? 'LIVE OCR'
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
                    onClick={() => setOcrWindowStart(s => Math.max(0, s - MAX_RENDER_OCR_LINES))}
                  >
                    Prev
                  </button>
                  <button
                    type="button"
                    disabled={ocrWindowStart + MAX_RENDER_OCR_LINES >= filteredOcrLines.length}
                    onClick={() => setOcrWindowStart(s => s + MAX_RENDER_OCR_LINES)}
                  >
                    Next
                  </button>
                </div>
              </div>
            )}

            <div className="bundle-map-ocr-lines" ref={ocrListRef} data-testid="bundle-map-ocr-lines">
              {needsReocr && visibleOcrLines.length === 0 ? (
                <div className="bundle-map-reocr-banner" data-testid="bundle-map-reocr-banner">
                  <AlertTriangle size={20} color="#f59e0b" />
                  <strong>{mapFrames.length} Captured _map.md Screenshots Not Yet OCR-Stitched</strong>
                  <p>
                    Screenshots exist on disk, but no verified OCR snapshot has been saved yet. Run the tuned precision{' '}
                    <code>_map.md</code> OCR engine to extract all lines and rebuild <code>map.json</code> with zero fabricated fields.
                  </p>
                  <button
                    type="button"
                    className="bundle-map-action-btn reocr-highlight"
                    onClick={handleReocrCaptures}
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
                visibleOcrLines.map(ln => {
                  const inFrame = isLineInActiveFrame(ln);
                  const kind = classifyOcrLineKind(ln.text);
                  return (
                    <div
                      key={`ocr_ln_${ln.line_number}`}
                      className={`bundle-map-ocr-row kind-${kind} ${inFrame ? 'in-active-frame' : ''}`}
                      onClick={() => handleClickOcrLine(ln)}
                      title={
                        ln.frame_id
                          ? `Line ${ln.line_number} • Captured on Pg ${ln.page_index || '?'} (${ln.frame_id}) • Click to view capture`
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

          {/* PANE 3: Recreated map.json File */}
          {layoutMode !== 'captures_ocr' && (
            <section className="bundle-map-pane pane-json" data-testid="bundle-map-json-pane">
              <div className="bundle-map-pane-header">
                <div className="bundle-map-pane-title">
                  <FileJson size={13} color="#a78bfa" />
                  <span>3. Recreated map.json</span>
                </div>
                <div className="bundle-map-subtabs">
                  <button
                    type="button"
                    className={jsonViewMode === 'structured' ? 'active' : ''}
                    data-testid="bundle-map-tab-structured"
                    onClick={() => setJsonViewMode('structured')}
                  >
                    <FolderTree size={11} />
                    <span>Parts Tree</span>
                  </button>
                  <button
                    type="button"
                    className={jsonViewMode === 'raw' ? 'active' : ''}
                    data-testid="bundle-map-tab-raw-json"
                    onClick={() => setJsonViewMode('raw')}
                  >
                    <FileJson size={11} />
                    <span>Raw JSON</span>
                  </button>
                </div>
              </div>

              {needsReocr && schemaParts.length === 0 ? (
                <div className="bundle-map-reocr-banner">
                  <FileJson size={20} color="#a78bfa" />
                  <strong>map.json Awaits Tuned OCR Stitch</strong>
                  <p>
                    Click <strong>Re-OCR Captures</strong> to reconstruct <code>map.json</code> directly from the captured{' '}
                    <code>{displayMapName}</code> screenshots and run all 8 mathematical checksum audits.
                  </p>
                </div>
              ) : jsonViewMode === 'raw' ? (
                <>
                  <div className="bundle-map-pane-search">
                    <Search size={12} color="#64748b" />
                    <input
                      type="text"
                      value={jsonSearch}
                      onChange={e => setJsonSearch(e.target.value)}
                      placeholder="Filter recreated map.json lines..."
                      data-testid="bundle-map-json-search"
                    />
                  </div>
                  <div className="bundle-map-raw-json" data-testid="bundle-map-raw-json">
                    {rawJsonLines.map(item => (
                      <div key={`jln_${item.num}`} className="bundle-map-json-line">
                        <span className="ocr-ln-gutter">{item.num}</span>
                        <span className="ocr-ln-text">{item.text}</span>
                      </div>
                    ))}
                  </div>
                </>
              ) : (
                <div className="bundle-map-structured-parts" data-testid="bundle-map-structured-parts">
                  {schemaParts.length === 0 ? (
                    <div className="bundle-map-pane-empty">
                      <FileJson size={20} color="#64748b" />
                      <p>No parsed parts inside map.json yet.</p>
                    </div>
                  ) : (
                    schemaParts.map((pt: any, idx: number) => {
                      const pno = Number(pt.partIndex ?? pt.part_number ?? idx + 1);
                      const totP = Number(pt.totalParts ?? pt.total_parts ?? schemaParts.length);
                      const fname = String(pt.fileName || pt.file_name || `${bundleName}_part${pno}.md`);
                      const fCount = Number(pt.filesInPart ?? pt.files_in_part ?? 0);
                      const pLines = Number(pt.partTotalLines ?? pt.declared_lines ?? 0);
                      const pChars = Number(pt.partTotalChars ?? pt.declared_chars ?? 0);
                      const pSize =
                        pt.partSize ||
                        pt.part_size_label ||
                        formatBytesHuman(Number(pt.partSizeBytes ?? pt.part_size_bytes ?? 0));
                      const dirGroups: Array<Record<string, any>> = Array.isArray(pt.directoryStructure)
                        ? pt.directoryStructure
                        : Array.isArray(pt.directory_structure?.directories)
                        ? pt.directory_structure.directories
                        : [];
                      const isOpen = expandedJsonParts.has(pno);

                      return (
                        <div key={`map_json_pt_${pno}`} className="bundle-map-part-accordion">
                          <div
                            className="bundle-map-part-accordion-head"
                            onClick={() =>
                              setExpandedJsonParts(prev => {
                                const next = new Set(prev);
                                if (next.has(pno)) next.delete(pno);
                                else next.add(pno);
                                return next;
                              })
                            }
                          >
                            <div className="bundle-map-part-head-left">
                              {isOpen ? (
                                <ChevronDown size={13} color="#a78bfa" />
                              ) : (
                                <ChevronRight size={13} color="#64748b" />
                              )}
                              <FileText size={12} color="#a78bfa" />
                              <span className="bundle-map-part-fn">{fname}</span>
                            </div>
                            <div className="bundle-map-part-head-right">
                              <span className="bundle-map-part-pill">{fCount}f</span>
                              <span className="bundle-map-part-pill">{pLines.toLocaleString()}L</span>
                              <span className="bundle-map-part-pill">{pSize}</span>
                              {onSelectPart && (
                                <button
                                  type="button"
                                  className="bundle-map-open-part-btn"
                                  onClick={e => {
                                    e.stopPropagation();
                                    onSelectPart(pno, fname, totP);
                                  }}
                                  title={`Open ${fname} in Capture Workspace`}
                                >
                                  Open
                                </button>
                              )}
                            </div>
                          </div>

                          {isOpen && (
                            <div className="bundle-map-part-accordion-body">
                              <div className="bundle-map-part-meta-strip">
                                <span>Part {pno}/{totP}</span>
                                <span>•</span>
                                <span>Files: {fCount}</span>
                                <span>•</span>
                                <span>Lines: {pLines.toLocaleString()}</span>
                                <span>•</span>
                                <span>Chars: {pChars.toLocaleString()}</span>
                                <span>•</span>
                                <span>Size: {pSize}</span>
                              </div>
                              <div className="bundle-map-part-dirs">
                                {dirGroups.map((dg: any, dIdx: number) => {
                                  const dPath = String(dg.path || 'Root');
                                  const dFiles: Array<Record<string, any>> = Array.isArray(dg.files) ? dg.files : [];
                                  return (
                                    <div key={`dg_${pno}_${dIdx}`} className="bundle-map-dir-group">
                                      <div className="bundle-map-dir-label">{dPath}/</div>
                                      {dFiles.map((df: any, fIdx: number) => {
                                        const csi = df.code_scan_index || {};
                                        const fnum = Number(csi['#'] ?? fIdx + 1);
                                        const flines = Number(csi.lines ?? 0);
                                        const fbytes = Number(csi.bytes ?? 0);
                                        const sl = Number(df.startLine ?? 0);
                                        const el = Number(df.endLine ?? 0);
                                        return (
                                          <div key={`df_${pno}_${dIdx}_${fIdx}`} className="bundle-map-dir-file">
                                            <span className="bm-f-num">#{fnum}</span>
                                            <span className="bm-f-name" title={String(csi.path || df.name || '')}>
                                              {df.name}
                                            </span>
                                            <span className="bm-f-range">
                                              {sl > 0 ? `L${sl}–${el}` : ''}
                                            </span>
                                            <span className="bm-f-stats">
                                              {flines.toLocaleString()}L {formatBytesHuman(fbytes)}
                                            </span>
                                          </div>
                                        );
                                      })}
                                    </div>
                                  );
                                })}
                              </div>
                            </div>
                          )}
                        </div>
                      );
                    })
                  )}
                </div>
              )}
            </section>
          )}
        </div>
      )}
    </div>
  );
};
