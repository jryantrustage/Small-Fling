import React, { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import {
  FileCode, CheckCircle2, AlertTriangle, RotateCw, Sparkles, ShieldCheck,
  HardDrive, Wrench, Layers, Eye
} from 'lucide-react';
import type {
  BundleAttributeAudit,
  FileAttributeAuditItem,
  ReproducedMarkdownBlock,
  ReproducedMarkdownRow,
  RootCauseAnalysisItem,
} from '../../types/dag';
import { SurfaceFlowConnector } from '../dag/SurfaceFlowConnector';
import { loadAnalyzerSandboxState, saveAnalyzerSandboxState } from '../../utils/workspaceStateStore';

const mdBlockMemoryCache = new Map<string, ReproducedMarkdownBlock>();

function getCachedMdBlock(cacheKey: string): ReproducedMarkdownBlock | null {
  return mdBlockMemoryCache.get(cacheKey) || null;
}

function setCachedMdBlock(cacheKey: string, block: ReproducedMarkdownBlock): void {
  mdBlockMemoryCache.delete(cacheKey);
  mdBlockMemoryCache.set(cacheKey, block);
  while (mdBlockMemoryCache.size > 24) {
    const oldest = mdBlockMemoryCache.keys().next().value;
    if (!oldest) break;
    mdBlockMemoryCache.delete(oldest);
  }
}

export interface ReproducedMdVfsBridgePanelProps {
  apiBase: string;
  projectId: string;
  isActive?: boolean;
  activeFilePath: string;
  focusedFileLine: number;
  selectedBundleLine?: number | null;
  syncScrollToken?: number;
  onFocusFileLine: (line: number) => void;
  onReproducedMdRowSelect?: (row: ReproducedMarkdownRow, filePath: string) => void;
  /** Emits the server-resolved active row when a user-initiated file change loads its reproduced markdown block */
  userFileSelectToken?: number;
  onResolvedMdSelection?: (row: ReproducedMarkdownRow, filePath: string) => void;
  attributeAudit: BundleAttributeAudit | null;
  rootCauseAnalyses: RootCauseAnalysisItem[];
  onSelectFilePath: (filePath: string, fileLine?: number) => void;
  onOpenFileInDiff: (filePath: string, fileLine?: number) => void;
  onInspectLoupe: (globalMdLine: number, filePath: string, fileLine: number) => void;
  onInspectSourceGutter?: (frameId: string, lineNumber: number, sourceLabel?: string) => void;
}

export const ReproducedMdVfsBridgePanel: React.FC<ReproducedMdVfsBridgePanelProps> = ({
  apiBase,
  projectId,
  isActive = true,
  activeFilePath,
  focusedFileLine,
  selectedBundleLine = null,
  syncScrollToken = 0,
  onFocusFileLine,
  onReproducedMdRowSelect,
  userFileSelectToken = 0,
  onResolvedMdSelection,
  attributeAudit,
  rootCauseAnalyses,
  onSelectFilePath,
  onOpenFileInDiff,
  onInspectLoupe,
  onInspectSourceGutter,
}) => {
  const normActive = (activeFilePath || '').replace(/^\/+/, '');
  const savedInit = useMemo(() => loadAnalyzerSandboxState(projectId), [projectId]);
  const [mdBlock, setMdBlock] = useState<ReproducedMarkdownBlock | null>(() =>
    normActive ? getCachedMdBlock(`${projectId}::${normActive}`) : null
  );
  const [isLoadingBlock, setIsLoadingBlock] = useState(false);
  const [showAttributeTable, setShowAttributeTable] = useState<boolean>(
    () => savedInit.showAttributeTable ?? false
  );

  const stageRef = useRef<HTMLDivElement>(null);
  const leftScrollRef = useRef<HTMLDivElement>(null);
  const rightScrollRef = useRef<HTMLDivElement>(null);
  const leftScrollTopRef = useRef<number>(savedInit.mdLeftScrollTop ?? 0);
  const rightScrollTopRef = useRef<number>(savedInit.mdRightScrollTop ?? 0);
  const wasActiveRef = useRef<boolean>(isActive);
  const lastScrolledTokenRef = useRef<number>(0);
  const lastEmittedFileSelectTokenRef = useRef<number>(0);
  const didRestoreInitialScrollRef = useRef<boolean>(false);
  const lastFetchedBlockKeyRef = useRef<string>('');
  const onResolvedMdSelectionRef = useRef(onResolvedMdSelection);
  useEffect(() => {
    onResolvedMdSelectionRef.current = onResolvedMdSelection;
  }, [onResolvedMdSelection]);

  const [beamCoords, setBeamCoords] = useState<{
    x1: number;
    y1: number;
    x2: number;
    y2: number;
    width: number;
    height: number;
    label: string;
    isError: boolean;
  } | null>(null);

  useEffect(() => {
    saveAnalyzerSandboxState(projectId, { showAttributeTable });
  }, [projectId, showAttributeTable]);

  // Determine whether the currently loaded mdBlock already covers the focused/synced line
  const needsBlockRefetch = useMemo(() => {
    if (!normActive) return false;
    if (!mdBlock || mdBlock.file_path.replace(/^\/+/, '') !== normActive) return true;
    if (!mdBlock.truncated) return false;
    const rows = mdBlock.rows || [];
    if (rows.length === 0) return true;
    if (selectedBundleLine != null && selectedBundleLine > 0) {
      const firstB = mdBlock.window_start_bundle_line ?? rows[0].bundle_line;
      const lastB = mdBlock.window_end_bundle_line ?? rows[rows.length - 1].bundle_line;
      if (selectedBundleLine < firstB || selectedBundleLine > lastB) {
        return true;
      }
      return false;
    }
    if (focusedFileLine > 0) {
      const hasFileLn = rows.some((r) => r.file_line === focusedFileLine);
      if (!hasFileLn && focusedFileLine <= (mdBlock.total_file_lines || Infinity)) {
        return true;
      }
    }
    return false;
  }, [normActive, mdBlock, selectedBundleLine, focusedFileLine]);

  useEffect(() => {
    if (!normActive) {
      setMdBlock(null);
      return;
    }
    const baseCacheKey = `${projectId}::${normActive}`;
    if (!needsBlockRefetch) {
      return;
    }
    // Check memory cache first when switching files without out-of-window focus
    const cached = getCachedMdBlock(baseCacheKey);
    if (cached && (!cached.truncated || (
      (selectedBundleLine == null || (
        selectedBundleLine >= (cached.window_start_bundle_line ?? cached.rows[0]?.bundle_line ?? 0) &&
        selectedBundleLine <= (cached.window_end_bundle_line ?? cached.rows[cached.rows.length - 1]?.bundle_line ?? 0)
      )) &&
      (focusedFileLine <= 1 || cached.rows.some((r) => r.file_line === focusedFileLine))
    ))) {
      setMdBlock(cached);
      return;
    }

    const focusKey =
      selectedBundleLine != null && selectedBundleLine > 0
        ? `b:${selectedBundleLine}`
        : `f:${focusedFileLine}`;
    const fullReqKey = `${baseCacheKey}::${focusKey}`;
    if (lastFetchedBlockKeyRef.current === fullReqKey) {
      return;
    }
    lastFetchedBlockKeyRef.current = fullReqKey;

    let cancelled = false;
    let completed = false;
    setIsLoadingBlock(true);
    const params = new URLSearchParams({
      file_path: normActive,
      max_lines: '360',
    });
    if (selectedBundleLine != null && selectedBundleLine > 0) {
      params.set('focus_bundle_line', String(selectedBundleLine));
    } else if (focusedFileLine > 1) {
      params.set('focus_file_line', String(focusedFileLine));
    }
    fetch(
      `${apiBase}/api/analyzer/workspace/${encodeURIComponent(projectId || 'default')}/reproduced-markdown-block?${params.toString()}`
    )
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!cancelled && data && Array.isArray(data.rows)) {
          completed = true;
          setCachedMdBlock(baseCacheKey, data);
          setMdBlock(data);
        }
      })
      .catch(() => {
        if (lastFetchedBlockKeyRef.current === fullReqKey) {
          lastFetchedBlockKeyRef.current = '';
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoadingBlock(false);
      });
    return () => {
      cancelled = true;
      if (!completed && lastFetchedBlockKeyRef.current === fullReqKey) {
        lastFetchedBlockKeyRef.current = '';
      }
    };
  }, [apiBase, projectId, normActive, needsBlockRefetch, selectedBundleLine, focusedFileLine]);

  const activeFileAudit: FileAttributeAuditItem | null = useMemo(() => {
    if (!attributeAudit?.per_file_audit || !normActive) return null;
    return (
      attributeAudit.per_file_audit.find(
        (item) => item.file_path.replace(/^\/+/, '') === normActive
      ) || null
    );
  }, [attributeAudit, normActive]);

  const activeFileRootCauses = useMemo(() => {
    if (!normActive) return [];
    return rootCauseAnalyses.filter(
      (rc) => rc.file_path.replace(/^\/+/, '') === normActive
    );
  }, [rootCauseAnalyses, normActive]);

  const rootCauseByLine = useMemo(() => {
    const m = new Map<number, RootCauseAnalysisItem>();
    for (const rc of activeFileRootCauses) {
      if (!m.has(rc.file_line)) m.set(rc.file_line, rc);
    }
    return m;
  }, [activeFileRootCauses]);

  const codeRows = useMemo(
    () => (mdBlock?.rows || []).filter((r) => r.kind === 'code' && r.file_line != null),
    [mdBlock]
  );

  // Pick the active code line for the VFS column & overlay beam
  const effectiveLine = useMemo(() => {
    if (selectedBundleLine != null) {
      const exactRow = (mdBlock?.rows || []).find((r) => r.bundle_line === selectedBundleLine);
      if (exactRow?.file_line != null) return exactRow.file_line;
    }
    if (codeRows.some((r) => r.file_line === focusedFileLine)) return focusedFileLine;
    const firstInteresting = codeRows.find((r) => r.has_ts_error || r.has_fix);
    return firstInteresting?.file_line || codeRows[0]?.file_line || 1;
  }, [mdBlock, selectedBundleLine, codeRows, focusedFileLine]);

  // Exact selected row in the Reproduced Markdown column (works for both code lines and marker/tag lines)
  const effectiveBundleLine = useMemo(() => {
    const rows = mdBlock?.rows || [];
    if (selectedBundleLine != null && rows.some((r) => r.bundle_line === selectedBundleLine)) {
      return selectedBundleLine;
    }
    const matchedCode = codeRows.find((r) => r.file_line === effectiveLine);
    return matchedCode?.bundle_line ?? rows[0]?.bundle_line ?? null;
  }, [mdBlock, selectedBundleLine, codeRows, effectiveLine]);

  const recomputeBeam = useCallback(() => {
    if (!isActive) return;
    const stage = stageRef.current;
    if (!stage || !effectiveLine) {
      setBeamCoords(null);
      return;
    }
    const leftRow = (
      (effectiveBundleLine != null
        ? stage.querySelector(`[data-md-bundle-line="${effectiveBundleLine}"]`)
        : null) || stage.querySelector(`[data-md-file-line="${effectiveLine}"]`)
    ) as HTMLElement | null;
    const rightRow = stage.querySelector(`[data-vfs-file-line="${effectiveLine}"]`) as HTMLElement | null;
    if (!leftRow || !rightRow) {
      setBeamCoords(null);
      return;
    }
    const stageRect = stage.getBoundingClientRect();
    const lRect = leftRow.getBoundingClientRect();
    const rRect = rightRow.getBoundingClientRect();
    if (stageRect.width <= 0 || stageRect.height <= 0 || lRect.height <= 0 || rRect.height <= 0) {
      setBeamCoords(null);
      return;
    }
    const lPane = leftScrollRef.current?.getBoundingClientRect();
    const rPane = rightScrollRef.current?.getBoundingClientRect();

    if (lPane && (lRect.bottom < lPane.top || lRect.top > lPane.bottom)) {
      setBeamCoords(null);
      return;
    }
    if (rPane && (rRect.bottom < rPane.top || rRect.top > rPane.bottom)) {
      setBeamCoords(null);
      return;
    }

    const rowData =
      (mdBlock?.rows || []).find((r) => r.bundle_line === effectiveBundleLine) ||
      codeRows.find((r) => r.file_line === effectiveLine);
    setBeamCoords({
      x1: lRect.right - stageRect.left - 2,
      y1: lRect.top + lRect.height * 0.5 - stageRect.top,
      x2: rRect.left - stageRect.left + 2,
      y2: rRect.top + rRect.height * 0.5 - stageRect.top,
      width: stageRect.width,
      height: stageRect.height,
      label: rowData
        ? `P${rowData.part_number}:G${rowData.image_gutter_line} ➔ File Ln ${effectiveLine}`
        : `File Ln ${effectiveLine}`,
      isError: Boolean(rowData?.has_ts_error),
    });
  }, [isActive, effectiveLine, effectiveBundleLine, mdBlock, codeRows]);

  useEffect(() => {
    if (!isActive) return;
    const raf = window.requestAnimationFrame(recomputeBeam);
    const onResize = () => window.requestAnimationFrame(recomputeBeam);
    window.addEventListener('resize', onResize);
    return () => {
      window.cancelAnimationFrame(raf);
      window.removeEventListener('resize', onResize);
    };
  }, [isActive, recomputeBeam, mdBlock, showAttributeTable]);

  // Restore saved scroll positions on initial mount (when returning from sub-tabs like VFS Editor / Diff)
  useEffect(() => {
    if (didRestoreInitialScrollRef.current || !mdBlock || !isActive) return;
    if (syncScrollToken > lastScrolledTokenRef.current) return;
    didRestoreInitialScrollRef.current = true;
    window.requestAnimationFrame(() => {
      if (leftScrollRef.current && leftScrollTopRef.current > 0) {
        leftScrollRef.current.scrollTop = leftScrollTopRef.current;
      }
      if (rightScrollRef.current && rightScrollTopRef.current > 0) {
        rightScrollRef.current.scrollTop = rightScrollTopRef.current;
      }
      window.requestAnimationFrame(recomputeBeam);
    });
  }, [mdBlock, isActive, syncScrollToken, recomputeBeam]);

  // Restore saved scroll positions & recompute beam when keep-alive Analyzer tab becomes active
  useEffect(() => {
    const becameActive = isActive && !wasActiveRef.current;
    wasActiveRef.current = isActive;
    if (!becameActive) return;
    if (syncScrollToken > lastScrolledTokenRef.current) {
      // Let the sync-scroll effect below center the synced line instead
      return;
    }
    const raf = window.requestAnimationFrame(() => {
      if (leftScrollRef.current) {
        leftScrollRef.current.scrollTop = leftScrollTopRef.current;
      }
      if (rightScrollRef.current) {
        rightScrollRef.current.scrollTop = rightScrollTopRef.current;
      }
      window.requestAnimationFrame(recomputeBeam);
    });
    return () => window.cancelAnimationFrame(raf);
  }, [isActive, syncScrollToken, recomputeBeam]);

  // Scroll synced Reproduced Markdown & VFS rows into center view when a cross-surface sync arrives
  useEffect(() => {
    if (!isActive || !mdBlock || syncScrollToken <= lastScrolledTokenRef.current) return;
    if (mdBlock.file_path.replace(/^\/+/, '') !== normActive) return;
    const stage = stageRef.current;
    if (!stage) return;

    const targetLeft = (
      (effectiveBundleLine != null
        ? stage.querySelector(`[data-md-bundle-line="${effectiveBundleLine}"]`)
        : null) || stage.querySelector(`[data-md-file-line="${effectiveLine}"]`)
    ) as HTMLElement | null;
    const targetRight = stage.querySelector(`[data-vfs-file-line="${effectiveLine}"]`) as HTMLElement | null;
    if (!targetLeft && !targetRight) return;

    lastScrolledTokenRef.current = syncScrollToken;
    didRestoreInitialScrollRef.current = true;

    const raf = window.requestAnimationFrame(() => {
      const centerChildInScroll = (container: HTMLDivElement | null, child: HTMLElement | null) => {
        if (!container || !child) return null;
        const cRect = container.getBoundingClientRect();
        const elRect = child.getBoundingClientRect();
        const delta = elRect.top - cRect.top - (cRect.height - elRect.height) * 0.42;
        const nextTop = Math.max(0, container.scrollTop + delta);
        container.scrollTop = nextTop;
        return nextTop;
      };
      const newLeftTop = centerChildInScroll(leftScrollRef.current, targetLeft);
      const newRightTop = centerChildInScroll(rightScrollRef.current, targetRight);
      if (newLeftTop !== null) {
        leftScrollTopRef.current = newLeftTop;
        saveAnalyzerSandboxState(projectId, { mdLeftScrollTop: newLeftTop });
      }
      if (newRightTop !== null) {
        rightScrollTopRef.current = newRightTop;
        saveAnalyzerSandboxState(projectId, { mdRightScrollTop: newRightTop });
      }
      window.requestAnimationFrame(recomputeBeam);
    });
    return () => window.cancelAnimationFrame(raf);
  }, [isActive, mdBlock, normActive, syncScrollToken, effectiveBundleLine, effectiveLine, projectId, recomputeBeam]);

  // When a user-initiated file selection loads its reproduced markdown block, sync the exact resolved row to OCR Line Inspector
  useEffect(() => {
    if (userFileSelectToken <= lastEmittedFileSelectTokenRef.current) return;
    if (!mdBlock || mdBlock.file_path.replace(/^\/+/, '') !== normActive) return;
    const rows = mdBlock.rows || [];
    const targetRow =
      (effectiveBundleLine != null ? rows.find((r) => r.bundle_line === effectiveBundleLine) : undefined) ||
      codeRows.find((r) => r.file_line === effectiveLine) ||
      rows[0];
    if (!targetRow) return;
    lastEmittedFileSelectTokenRef.current = userFileSelectToken;
    onResolvedMdSelectionRef.current?.(targetRow, normActive);
  }, [userFileSelectToken, mdBlock, normActive, effectiveBundleLine, codeRows, effectiveLine]);

  const handleSelectRow = (row: ReproducedMarkdownRow) => {
    if (row.file_line != null) {
      onFocusFileLine(row.file_line);
    }
    onReproducedMdRowSelect?.(row, normActive);
    if (row.bundle_line > 0) {
      onInspectLoupe(row.bundle_line, normActive, row.file_line ?? effectiveLine);
    }
  };

  return (
    <div className="md-vfs-bridge-wrapper" data-testid="md-vfs-bridge-panel">
      {/* 1. Bundle & Active File CODESCAN_FILE_START Attribute Comparison Strip */}
      <div className="bridge-attr-audit-bar" data-testid="bundle-attribute-audit-bar">
        <div className="bridge-attr-summary-left">
          <span className="dag-phase-telemetry-chip cyan">
            <Layers size={10} />
            <span>
              Bundle Files: {attributeAudit?.extracted_files_count ?? 0}/
              {attributeAudit?.declared_total_project_files ?? 0}
              {(attributeAudit?.missing_files_count ?? 0) > 0
                ? ` (${attributeAudit?.missing_files_count} missing)`
                : ' ✔'}
            </span>
          </span>
          <span className="dag-phase-telemetry-chip emerald" title="Files whose line count matches CODESCAN_FILE_START lines attribute">
            Lines Match: {attributeAudit?.lines_matched_count ?? 0}/{attributeAudit?.extracted_files_count ?? 0}
          </span>
          <span className="dag-phase-telemetry-chip" title="Files whose UTF-8 byte size matches CODESCAN_FILE_START size attribute">
            Size Match: {attributeAudit?.size_matched_count ?? 0}/{attributeAudit?.extracted_files_count ?? 0}
          </span>
          <span className="dag-phase-telemetry-chip" title="Files whose character count matches CODESCAN_FILE_START chars attribute">
            Chars Match: {attributeAudit?.chars_matched_count ?? 0}/{attributeAudit?.extracted_files_count ?? 0}
          </span>
          <span className="dag-phase-telemetry-chip purple" title="Physical sandbox files verified on disk">
            <HardDrive size={9} />
            <span>Disk Verified: {attributeAudit?.disk_verified_files_count ?? 0}</span>
          </span>
          <span
            className="dag-phase-telemetry-chip"
            style={{
              color: (attributeAudit?.files_needing_correction_count ?? 0) > 0 ? '#fbbf24' : '#00ff9d',
              borderColor:
                (attributeAudit?.files_needing_correction_count ?? 0) > 0
                  ? 'rgba(245,158,11,0.45)'
                  : 'rgba(0,255,157,0.4)',
              background:
                (attributeAudit?.files_needing_correction_count ?? 0) > 0
                  ? 'rgba(245,158,11,0.12)'
                  : 'rgba(0,255,157,0.12)',
            }}
          >
            Needs Correction: {attributeAudit?.files_needing_correction_count ?? 0}
          </span>
        </div>

        <button
          type="button"
          className="btn btn-sm btn-outline"
          style={{ padding: '2px 8px', fontSize: '10px', flexShrink: 0 }}
          onClick={() => setShowAttributeTable((v) => !v)}
          data-testid="toggle-all-files-attr-audit-btn"
        >
          <Wrench size={10} />
          <span>{showAttributeTable ? 'Hide All-Files Audit' : `All Files Attribute Audit (${attributeAudit?.per_file_audit?.length ?? 0})`}</span>
        </button>
      </div>

      {/* Expandable All-Files CODESCAN Attribute Comparison Table */}
      {showAttributeTable && attributeAudit && (
        <div className="bridge-all-files-audit-drawer" data-testid="all-files-attribute-audit-table">
          <table className="lineage-files-table">
            <thead>
              <tr>
                <th>VFS File</th>
                <th>Part</th>
                <th>Size (Actual / Expected)</th>
                <th>Lines (Actual / Expected)</th>
                <th>Chars (Actual / Expected)</th>
                <th>TS Errs</th>
                <th>Status / Action</th>
              </tr>
            </thead>
            <tbody>
              {attributeAudit.per_file_audit.slice(0, 120).map((fa) => (
                <tr
                  key={fa.file_path}
                  onClick={() => {
                    onSelectFilePath(fa.file_path, 1);
                    setShowAttributeTable(false);
                  }}
                  style={{ cursor: 'pointer' }}
                >
                  <td className="mono-cell" style={{ color: '#f0f6fc', fontWeight: 700 }}>
                    {fa.file_path}
                  </td>
                  <td className="mono-cell">P{fa.part_number}</td>
                  <td className="mono-cell" style={{ color: fa.size_matches ? '#00ff9d' : '#fbbf24' }}>
                    {fa.actual_size.toLocaleString()} / {fa.expected_size.toLocaleString()}B ({fa.size_delta >= 0 ? '+' : ''}{fa.size_delta})
                  </td>
                  <td className="mono-cell" style={{ color: fa.lines_matches ? '#00ff9d' : '#f85149' }}>
                    {fa.actual_lines} / {fa.expected_lines} ({fa.lines_delta >= 0 ? '+' : ''}{fa.lines_delta})
                  </td>
                  <td className="mono-cell" style={{ color: fa.chars_matches ? '#00ff9d' : '#fbbf24' }}>
                    {fa.actual_chars.toLocaleString()} / {fa.expected_chars.toLocaleString()} ({fa.chars_delta >= 0 ? '+' : ''}{fa.chars_delta})
                  </td>
                  <td className="mono-cell" style={{ color: fa.ts_errors_count === 0 ? '#00ff9d' : '#f85149', fontWeight: 800 }}>
                    {fa.ts_errors_count}
                  </td>
                  <td className="mono-cell">
                    {fa.severity === 'matched' ? (
                      <span className="dag-phase-telemetry-chip emerald">✔ Matched</span>
                    ) : (
                      <span className="col0-risk-chip">{fa.reasons.slice(0, 2).join(' · ') || fa.severity}</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Active File Attribute Delta Strip */}
      {activeFileAudit && (
        <div className="bridge-active-file-attrs">
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
            <FileCode size={12} color="#38bdf8" />
            <strong style={{ fontFamily: 'var(--font-mono)', fontSize: '11.5px', color: '#f0f6fc' }}>
              {activeFileAudit.file_path}
            </strong>
            <span className="ocr-lineage-pill part">
              Part {activeFileAudit.part_number} · START L{activeFileAudit.tag_start_md_line} → END L{activeFileAudit.end_md_line}
            </span>
            <span className={`bridge-attr-pill ${activeFileAudit.size_matches ? 'ok' : 'warn'}`}>
              size: {activeFileAudit.actual_size}/{activeFileAudit.expected_size}B ({activeFileAudit.size_delta >= 0 ? '+' : ''}{activeFileAudit.size_delta})
            </span>
            <span className={`bridge-attr-pill ${activeFileAudit.lines_matches ? 'ok' : 'err'}`}>
              lines: {activeFileAudit.actual_lines}/{activeFileAudit.expected_lines} ({activeFileAudit.lines_delta >= 0 ? '+' : ''}{activeFileAudit.lines_delta})
            </span>
            <span className={`bridge-attr-pill ${activeFileAudit.chars_matches ? 'ok' : 'warn'}`}>
              chars: {activeFileAudit.actual_chars}/{activeFileAudit.expected_chars} ({activeFileAudit.chars_delta >= 0 ? '+' : ''}{activeFileAudit.chars_delta})
            </span>
            {activeFileAudit.disk_matches_vfs && (
              <span className="bridge-attr-pill ok" title="Physical sandbox file on disk matches VFS byte-for-byte">
                <ShieldCheck size={10} /> Disk Synced
              </span>
            )}
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
            <button
              type="button"
              className="btn btn-sm btn-outline"
              style={{ padding: '2px 7px', fontSize: '10px' }}
              onClick={() => onOpenFileInDiff(activeFileAudit.file_path, effectiveLine)}
            >
              View File Diff
            </button>
          </div>
        </div>
      )}

      {/* 2. Dual-Surface Visual Correlation Stage with Glowing SVG Overlay Connector Line */}
      <div ref={stageRef} className="md-vfs-bridge-stage">
        {/* Left Half: Reproduced Markdown (CODESCAN_FILE_START -> END with Part Gutter # & File Ln #) */}
        <div className="md-vfs-bridge-col">
          <div className="md-vfs-col-header">
            <span>Reproduced Markdown (Part {mdBlock?.part_number ?? 1} · CODESCAN_FILE_START → END)</span>
            {isLoadingBlock && <RotateCw size={11} className="spin" color="#38bdf8" />}
          </div>
          <div
            ref={leftScrollRef}
            className="md-vfs-col-scroll"
            onScroll={(e) => {
              leftScrollTopRef.current = e.currentTarget.scrollTop;
              saveAnalyzerSandboxState(projectId, { mdLeftScrollTop: e.currentTarget.scrollTop });
              window.requestAnimationFrame(recomputeBeam);
            }}
          >
            {(mdBlock?.rows || []).map((row) => {
              const isSelected =
                effectiveBundleLine !== null
                  ? row.bundle_line === effectiveBundleLine
                  : row.file_line !== null && row.file_line === effectiveLine;
              const isMarker = row.kind === 'start_tag' || row.kind === 'end_tag';
              return (
                <div
                  key={`${row.bundle_line}-${row.kind}`}
                  data-md-bundle-line={row.bundle_line}
                  data-md-gutter-line={row.image_gutter_line}
                  data-md-file-line={row.file_line ?? undefined}
                  className={`bridge-md-row kind-${row.kind} ${isSelected ? 'selected' : ''} ${row.has_ts_error ? 'has-error' : row.has_fix ? 'has-fix' : ''}`}
                  onClick={() => handleSelectRow(row)}
                >
                  <span className="bridge-col-gutter" title={`Original Part ${row.part_number} Gutter Line #${row.image_gutter_line} (Bundle L${row.bundle_line})`}>
                    G{row.image_gutter_line}
                  </span>
                  <span className="bridge-col-fileln" title={row.file_line ? `CODESCAN File Line #${row.file_line}` : row.kind}>
                    {row.file_line !== null ? `F${row.file_line}` : isMarker ? (row.kind === 'start_tag' ? 'BEG' : 'END') : '—'}
                  </span>
                  <span className="bridge-col-code">{row.raw_text || ' '}</span>
                </div>
              );
            })}
          </div>
        </div>

        {/* Center Visual Bridge Gutter (SVG overlay draws glowing laser beam right across this gap!) */}
        <div className="md-vfs-bridge-gap" aria-hidden="true" />

        {/* Right Half: VFS Generated File Output & 4-Hop Image Root-Cause Solutions */}
        <div className="md-vfs-bridge-col">
          <div className="md-vfs-col-header">
            <span>VFS File Output &amp; Source Image Root-Cause Correlation</span>
            <span style={{ fontSize: '9.5px', color: '#8b949e' }}>
              {activeFileRootCauses.length} diagnosed line(s)
            </span>
          </div>
          <div
            ref={rightScrollRef}
            className="md-vfs-col-scroll"
            onScroll={(e) => {
              rightScrollTopRef.current = e.currentTarget.scrollTop;
              saveAnalyzerSandboxState(projectId, { mdRightScrollTop: e.currentTarget.scrollTop });
              window.requestAnimationFrame(recomputeBeam);
            }}
          >
            {/* Pinned Above-the-Fold 4-Hop Root-Cause & Image Solution Strip */}
            {activeFileRootCauses.length > 0 && (() => {
              const pinnedRc =
                rootCauseByLine.get(effectiveLine) || activeFileRootCauses[0];
              return (
                <div
                  className={`bridge-root-cause-card ${pinnedRc.resolved ? 'resolved' : 'unresolved'}`}
                  data-testid="bridge-pinned-root-cause"
                  style={{ margin: '6px 8px 8px' }}
                >
                  <div className="bridge-rc-top">
                    <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                      {pinnedRc.resolved ? (
                        <CheckCircle2 size={11} color="#00ff9d" />
                      ) : (
                        <AlertTriangle size={11} color="#f59e0b" />
                      )}
                      <span className="bridge-rc-cat">{pinnedRc.root_cause_category}</span>
                      <span className="ocr-lineage-pill bundle">
                        {pinnedRc.code} • F{pinnedRc.file_line} • P{pinnedRc.part_number}:G{pinnedRc.image_gutter_line}
                      </span>
                      {pinnedRc.image_exists_on_disk && (
                        <span className="dag-phase-telemetry-chip cyan" style={{ fontSize: '8px' }}>
                          PNG Verified
                        </span>
                      )}
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '5px', flexShrink: 0 }}>
                      <button
                        type="button"
                        className="btn btn-sm btn-outline"
                        style={{ padding: '1px 6px', fontSize: '9px' }}
                        onClick={() => onInspectLoupe(pinnedRc.bundle_line, pinnedRc.file_path, pinnedRc.file_line)}
                      >
                        <Eye size={9} /> Loupe
                      </button>
                      {onInspectSourceGutter && (
                        <SurfaceFlowConnector
                          variant="surface-jump"
                          fromLabel="Root Cause"
                          toLabel={`OCR G${pinnedRc.image_gutter_line}`}
                          accentColor="#00ff9d"
                          isActive={true}
                          testId="bridge-root-cause-ocr-jump"
                          onClick={() =>
                            onInspectSourceGutter(
                              pinnedRc.frame_id,
                              pinnedRc.image_gutter_line,
                              `${pinnedRc.root_cause_category} • ${pinnedRc.file_path}:${pinnedRc.file_line}`
                            )
                          }
                        />
                      )}
                    </div>
                  </div>
                  <div className="bridge-rc-body">
                    <div><strong>Root Cause:</strong> {pinnedRc.root_cause_summary}</div>
                    <div>
                      <Sparkles size={10} color="#38bdf8" style={{ verticalAlign: 'middle', marginRight: 4 }} />
                      <strong>{pinnedRc.resolved ? 'Solution Applied:' : 'Recommended Solution:'}</strong>{' '}
                      {pinnedRc.solution_applied || pinnedRc.solution_proposed}
                    </div>
                    {activeFileRootCauses.length > 1 && (
                      <div style={{ display: 'flex', gap: '4px', flexWrap: 'wrap', marginTop: '4px' }}>
                        {activeFileRootCauses.slice(0, 6).map((rcItem) => (
                          <button
                            key={`${rcItem.file_line}-${rcItem.code}`}
                            type="button"
                            className="ocr-lineage-pill file"
                            style={{ cursor: 'pointer', fontSize: '9px' }}
                            onClick={() => {
                              onFocusFileLine(rcItem.file_line);
                              onReproducedMdRowSelect?.(
                                {
                                  bundle_line: rcItem.bundle_line,
                                  part_number: rcItem.part_number,
                                  part_line: rcItem.part_line,
                                  image_gutter_line: rcItem.image_gutter_line,
                                  file_line: rcItem.file_line,
                                  kind: 'code',
                                  raw_text: rcItem.before || '',
                                  vfs_text: rcItem.after || '',
                                  changed: rcItem.before !== rcItem.after,
                                  frame_id: rcItem.frame_id,
                                  page_index: rcItem.page_index,
                                  part_project_id: rcItem.part_project_id,
                                  has_fix: rcItem.resolved,
                                  has_ts_error: !rcItem.resolved,
                                },
                                rcItem.file_path.replace(/^\/+/, '')
                              );
                              onInspectLoupe(rcItem.bundle_line, rcItem.file_path, rcItem.file_line);
                              const targetMd = stageRef.current?.querySelector(`[data-md-file-line="${rcItem.file_line}"]`);
                              const targetVfs = stageRef.current?.querySelector(`[data-vfs-file-line="${rcItem.file_line}"]`);
                              targetMd?.scrollIntoView({ block: 'center', behavior: 'smooth' });
                              targetVfs?.scrollIntoView({ block: 'center', behavior: 'smooth' });
                            }}
                          >
                            {rcItem.resolved ? '✔' : '⚠'} F{rcItem.file_line} ({rcItem.root_cause_category})
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              );
            })()}
            {codeRows.map((row) => {
              const fln = row.file_line!;
              const isSelected = fln === effectiveLine;
              const rc = rootCauseByLine.get(fln);
              return (
                <div key={`vfs-${fln}`} className="bridge-vfs-row-wrap">
                  <div
                    data-vfs-file-line={fln}
                    className={`bridge-vfs-row ${isSelected ? 'selected' : ''} ${row.has_ts_error ? 'has-error' : row.has_fix ? 'has-fix' : ''}`}
                    onClick={() => handleSelectRow(row)}
                  >
                    <span className="bridge-col-fileln">{fln}</span>
                    <span className="bridge-col-code">{row.vfs_text ?? row.raw_text ?? ' '}</span>
                    <div className="bridge-row-actions">
                      {row.has_fix && !row.has_ts_error && (
                        <span className="dag-phase-telemetry-chip emerald" style={{ fontSize: '8px', padding: '0 4px' }}>
                          FIXED
                        </span>
                      )}
                      {row.has_ts_error && (
                        <span className="col0-risk-chip" style={{ color: '#ff7b72', borderColor: 'rgba(248,81,73,0.5)', background: 'rgba(248,81,73,0.16)' }}>
                          TS ERR
                        </span>
                      )}
                      {onInspectSourceGutter && (
                        <SurfaceFlowConnector
                          variant="surface-jump"
                          fromLabel={`F${fln}`}
                          toLabel={`G${row.image_gutter_line}`}
                          accentColor={row.has_ts_error ? '#f85149' : '#00ff9d'}
                          isActive={isSelected}
                          title={`Tie back to OCR Line Inspector: Frame ${row.frame_id || 'source'} · Gutter L${row.image_gutter_line}`}
                          onClick={(e) => {
                            e.stopPropagation();
                            onInspectSourceGutter(
                              row.frame_id || '',
                              row.image_gutter_line,
                              `${normActive}:${fln} (P${row.part_number}:G${row.image_gutter_line})`
                            );
                          }}
                        />
                      )}
                    </div>
                  </div>

                  {/* Inline 4-Hop Root-Cause & Image Solution Card */}
                  {rc && (
                    <div className={`bridge-root-cause-card ${rc.resolved ? 'resolved' : 'unresolved'}`}>
                      <div className="bridge-rc-top">
                        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                          {rc.resolved ? (
                            <CheckCircle2 size={11} color="#00ff9d" />
                          ) : (
                            <AlertTriangle size={11} color="#f59e0b" />
                          )}
                          <span className="bridge-rc-cat">{rc.root_cause_category}</span>
                          <span className="ocr-lineage-pill bundle">
                            {rc.code} • P{rc.part_number}:G{rc.image_gutter_line} • {rc.frame_id || 'frame'}
                          </span>
                          {rc.image_exists_on_disk && (
                            <span className="dag-phase-telemetry-chip cyan" style={{ fontSize: '8px' }}>
                              PNG Verified
                            </span>
                          )}
                        </div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
                          <button
                            type="button"
                            className="btn btn-sm btn-outline"
                            style={{ padding: '1px 6px', fontSize: '9px' }}
                            onClick={() => onInspectLoupe(rc.bundle_line, rc.file_path, rc.file_line)}
                          >
                            <Eye size={9} /> Loupe
                          </button>
                          {onInspectSourceGutter && (
                            <SurfaceFlowConnector
                              variant="surface-jump"
                              fromLabel="Root Cause"
                              toLabel={`OCR L${rc.image_gutter_line}`}
                              accentColor="#00ff9d"
                              isActive={true}
                              onClick={() =>
                                onInspectSourceGutter(
                                  rc.frame_id,
                                  rc.image_gutter_line,
                                  `${rc.root_cause_category} • ${rc.file_path}:${rc.file_line}`
                                )
                              }
                            />
                          )}
                        </div>
                      </div>
                      <div className="bridge-rc-body">
                        <div><strong>Root Cause:</strong> {rc.root_cause_summary}</div>
                        <div>
                          <Sparkles size={10} color="#38bdf8" style={{ verticalAlign: 'middle', marginRight: 4 }} />
                          <strong>{rc.resolved ? 'Solution Applied:' : 'Recommended Solution:'}</strong>{' '}
                          {rc.solution_applied || rc.solution_proposed}
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>

        {/* Full-Stage Glowing SVG Overlay Beam: Reproduced Markdown Row <-> VFS File Row */}
        {beamCoords && beamCoords.width > 0 && beamCoords.height > 0 && (
          <svg
            className="ocr-overlay-beam-svg"
            data-testid="md-to-vfs-overlay-beam"
            width={beamCoords.width}
            height={beamCoords.height}
            viewBox={`0 0 ${beamCoords.width} ${beamCoords.height}`}
          >
            <defs>
              <filter id="md-vfs-beam-glow" x="-20%" y="-20%" width="140%" height="140%">
                <feGaussianBlur stdDeviation="3" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
            </defs>
            <path
              d={`M ${beamCoords.x1} ${beamCoords.y1} C ${beamCoords.x1 + 26} ${beamCoords.y1}, ${beamCoords.x2 - 26} ${beamCoords.y2}, ${beamCoords.x2} ${beamCoords.y2}`}
              fill="none"
              stroke={beamCoords.isError ? '#f85149' : '#00ff9d'}
              strokeWidth="5.5"
              strokeOpacity="0.28"
              filter="url(#md-vfs-beam-glow)"
            />
            <path
              d={`M ${beamCoords.x1} ${beamCoords.y1} C ${beamCoords.x1 + 26} ${beamCoords.y1}, ${beamCoords.x2 - 26} ${beamCoords.y2}, ${beamCoords.x2} ${beamCoords.y2}`}
              fill="none"
              stroke={beamCoords.isError ? '#ff7b72' : '#22ff88'}
              strokeWidth="2.2"
            />
            <circle cx={beamCoords.x1} cy={beamCoords.y1} r="4" fill="#0d1117" stroke={beamCoords.isError ? '#ff7b72' : '#22ff88'} strokeWidth="2" />
            <circle cx={beamCoords.x2} cy={beamCoords.y2} r="4" fill={beamCoords.isError ? '#ff7b72' : '#22ff88'} stroke="#0d1117" strokeWidth="1.5" />
          </svg>
        )}
      </div>
    </div>
  );
};

export default ReproducedMdVfsBridgePanel;
