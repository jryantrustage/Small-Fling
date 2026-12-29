import React, { useState, useMemo, useEffect } from 'react';
import {
  Layers, AlertTriangle, CheckCircle2, FileCode, Eye, Sparkles,
  ChevronDown, ChevronRight, ArrowRight, ShieldCheck, Wrench, Network
} from 'lucide-react';
import type {
  OcrAndCorrectionScores,
  DiffFileEntry,
  DiffLineChange,
  FilenameRepair,
  StructuralAnomaly,
  HierarchicalLineMap,
} from '../../types/dag';
import { SurfaceFlowConnector } from '../dag/SurfaceFlowConnector';
import { loadAnalyzerSandboxState, saveAnalyzerSandboxState } from '../../utils/workspaceStateStore';

/* ==========================================================================
   1. DUAL SCORE DASHBOARD BAR (Raw OCR Score + OCR Correction Score + Combined)
   ========================================================================== */

export interface DualScoreDashboardBarProps {
  scores: OcrAndCorrectionScores | null;
  activeCategoryFilter: string | null;
  onSelectCategoryFilter: (cat: string | null) => void;
  onJumpToDiff?: () => void;
}

function scoreColor(score: number): string {
  if (score >= 95) return '#34d399';
  if (score >= 85) return '#60a5fa';
  if (score >= 70) return '#eab308';
  return '#f87171';
}

export const DualScoreDashboardBar: React.FC<DualScoreDashboardBarProps> = ({
  scores,
  activeCategoryFilter,
  onSelectCategoryFilter,
  onJumpToDiff,
}) => {
  const [expanded, setExpanded] = useState(false);

  if (!scores || scores.raw_ocr_score_pct === undefined) {
    return null;
  }

  const rawScorePct = Number(scores.raw_ocr_score_pct ?? 0);
  const corrScorePct = Number(scores.correction_score_pct ?? 0);
  const combScorePct = Number(scores.combined_quality_score_pct ?? 0);
  const rawCol = scoreColor(rawScorePct);
  const corrCol = scoreColor(corrScorePct);
  const combCol = scoreColor(combScorePct);
  const sub = scores.sub_scores || ({} as OcrAndCorrectionScores['sub_scores']);
  const cnt = scores.counts || ({} as OcrAndCorrectionScores['counts']);
  const categoriesCount = Array.isArray(scores.category_breakdown) ? scores.category_breakdown.length : 0;

  return (
    <div className="dual-score-dashboard" data-testid="dual-score-dashboard">
      {/* Compact Single-Row Summary Bar */}
      <div className="dual-score-compact-row">
        <div className="dual-score-compact-metrics">
          <span className="dual-score-inline-stat" title="Pre-fix raw OCR baseline">
            <span>Raw OCR</span>
            <strong style={{ color: rawCol }}>{rawScorePct.toFixed(1)}%</strong>
            <span className="dual-score-grade-pill" style={{ color: rawCol, borderColor: `${rawCol}55`, background: `${rawCol}14` }}>
              {scores.raw_ocr_grade || 'A'}
            </span>
          </span>
          <ArrowRight size={11} color="var(--text-faint)" />
          <span className="dual-score-inline-stat" title={`${cnt.total_fixes_applied ?? 0} fixes (${cnt.pre_compile_fixes ?? 0} pre · ${cnt.ast_compile_heals ?? 0} AST)`}>
            <span>Fix</span>
            <strong style={{ color: corrCol }}>{corrScorePct.toFixed(1)}%</strong>
            <span className="dual-score-grade-pill" style={{ color: corrCol, borderColor: `${corrCol}55`, background: `${corrCol}14` }}>
              {scores.correction_grade || 'A'}
            </span>
          </span>
          <span style={{ color: 'var(--text-faint)' }}>&middot;</span>
          <span className="dual-score-inline-stat" title={`${cnt.files_modified ?? 0}/${cnt.total_files ?? 0} files patched`}>
            <span>Combined</span>
            <strong style={{ color: combCol }}>{combScorePct.toFixed(1)}%</strong>
            <span className="dual-score-grade-pill" style={{ color: combCol, borderColor: `${combCol}55`, background: `${combCol}14` }}>
              {scores.combined_grade || 'A'}
            </span>
          </span>
          <span style={{ color: 'var(--text-faint)' }}>&middot;</span>
          <span className="dual-score-inline-stat">
            <span>{(cnt.total_fixes_applied ?? 0).toLocaleString()} fixes</span>
          </span>
          <span className="dual-score-inline-stat">
            <span>TS Errs:</span>
            <strong style={{ color: (cnt.remaining_compiler_errors ?? 0) === 0 ? 'var(--color-primary)' : 'var(--color-danger)' }}>
              {cnt.remaining_compiler_errors ?? 0}
            </strong>
          </span>
          {activeCategoryFilter && (
            <button
              type="button"
              className="ocr-filter-clear-pill"
              onClick={() => onSelectCategoryFilter(null)}
              style={{ fontSize: '9.5px', padding: '1px 6px' }}
            >
              <span>{activeCategoryFilter}</span>
              <span>×</span>
            </button>
          )}
        </div>

        <button
          type="button"
          className="ui-icon-btn"
          onClick={() => setExpanded((v) => !v)}
          style={{ height: '22px', fontSize: '10px' }}
          title="Expand detailed OCR scorecards and category filter chips"
        >
          {expanded ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
          <span>{expanded ? 'Hide Breakdown' : `Breakdown${categoriesCount > 0 ? ` & Filters (${categoriesCount})` : ''}`}</span>
        </button>
      </div>

      {/* Expandable Detailed Scorecards & Category Filter Chips */}
      {expanded && (
        <>
          <div className="dual-score-cards-row">
            {/* Card 1: Raw OCR Score */}
            <div className="dual-score-card raw-ocr">
              <div className="dual-score-card-top">
                <span className="dual-score-label">RAW OCR QUALITY</span>
                <span
                  className="dual-score-grade-pill"
                  style={{ color: rawCol, borderColor: `${rawCol}55`, background: `${rawCol}18` }}
                >
                  {scores.raw_ocr_grade}
                </span>
              </div>
              <div className="dual-score-value-row">
                <span className="dual-score-big-num" style={{ color: rawCol }}>
                  {scores.raw_ocr_score_pct.toFixed(1)}%
                </span>
                <span className="dual-score-meta">Pre-fix baseline</span>
              </div>
              <div className="dual-score-submetrics">
                <span title="Lines requiring no OCR repair">Clean: <strong>{(sub.clean_lines_pct ?? 100).toFixed(1)}%</strong></span>
                <span title="Character-level similarity between raw OCR and corrected VFS">Char: <strong>{(sub.char_fidelity_pct ?? 100).toFixed(1)}%</strong></span>
                <span title="CODESCAN tag & filename integrity before fix">Tags: <strong>{(sub.tag_boundary_fidelity_pct ?? 100).toFixed(1)}%</strong></span>
                <span title="Lines without column-0 lost indentation">Indent: <strong>{(sub.indentation_integrity_pct ?? 100).toFixed(1)}%</strong></span>
              </div>
            </div>

            {/* Connector Arrow between Raw OCR and Correction Score */}
            <div className="dual-score-transition">
              <Sparkles size={12} color="var(--color-cyan)" />
              <ArrowRight size={13} color="var(--color-primary)" />
              <span className="dual-score-delta-badge">
                +{(scores.correction_score_pct - scores.raw_ocr_score_pct >= 0 ? scores.correction_score_pct - scores.raw_ocr_score_pct : 0).toFixed(1)}%
              </span>
            </div>

            {/* Card 2: OCR Correction / Remediation Score */}
            <div className="dual-score-card correction-score">
              <div className="dual-score-card-top">
                <span className="dual-score-label">OCR CORRECTION SCORE</span>
                <span
                  className="dual-score-grade-pill"
                  style={{ color: corrCol, borderColor: `${corrCol}55`, background: `${corrCol}18` }}
                >
                  {scores.correction_grade}
                </span>
              </div>
              <div className="dual-score-value-row">
                <span className="dual-score-big-num" style={{ color: corrCol }}>
                  {scores.correction_score_pct.toFixed(1)}%
                </span>
                <span className="dual-score-meta">
                  {cnt.total_fixes_applied ?? 0} fixes ({cnt.pre_compile_fixes ?? 0} pre · {cnt.ast_compile_heals ?? 0} AST)
                </span>
              </div>
              <div className="dual-score-submetrics">
                <span title="Detected OCR & syntax issues automatically resolved">Resolved: <strong>{(sub.issue_resolution_rate_pct ?? 100).toFixed(1)}%</strong></span>
                <span title="Reduction in compiler/syntax errors">Err Cut: <strong>{(sub.compile_error_reduction_pct ?? 100).toFixed(1)}%</strong></span>
                <span title="VFS files passing TypeScript AST validation">Compile OK: <strong>{(sub.compilable_files_pct ?? 100).toFixed(1)}%</strong></span>
              </div>
            </div>

            {/* Card 3: Combined Readiness Score */}
            <div className="dual-score-card combined-score">
              <div className="dual-score-card-top">
                <span className="dual-score-label">COMBINED VFS SCORE</span>
                <span
                  className="dual-score-grade-pill"
                  style={{ color: combCol, borderColor: `${combCol}55`, background: `${combCol}18` }}
                >
                  {scores.combined_grade}
                </span>
              </div>
              <div className="dual-score-value-row">
                <span className="dual-score-big-num" style={{ color: combCol }}>
                  {scores.combined_quality_score_pct.toFixed(1)}%
                </span>
                <span className="dual-score-meta">
                  {cnt.files_modified ?? 0}/{cnt.total_files ?? 0} files patched
                </span>
              </div>
              <div className="dual-score-submetrics">
                <span>Renames: <strong>{cnt.filename_repairs ?? 0}</strong></span>
                <span>Col-0: <strong>{cnt.col0_risk_lines ?? 0}</strong></span>
                <span>TS Errs: <strong style={{ color: (cnt.remaining_compiler_errors ?? 0) === 0 ? 'var(--color-primary)' : 'var(--color-danger)' }}>{cnt.remaining_compiler_errors ?? 0}</strong></span>
              </div>
            </div>
          </div>

          {/* Category Breakdown Filter Chips */}
          {Array.isArray(scores.category_breakdown) && scores.category_breakdown.length > 0 && (
            <div className="dual-score-categories-row" data-testid="ocr-category-chips">
              <span className="dual-score-cat-heading">Categories:</span>
              <button
                type="button"
                className={`ocr-cat-chip ${activeCategoryFilter === null ? 'active' : ''}`}
                onClick={() => onSelectCategoryFilter(null)}
              >
                All ({cnt.total_fixes_applied ?? 0})
              </button>
              {scores.category_breakdown.map((cat) => {
                const isActive = activeCategoryFilter === cat.category;
                return (
                  <button
                    key={cat.category}
                    type="button"
                    className={`ocr-cat-chip ${isActive ? 'active' : ''}`}
                    onClick={() => {
                      onSelectCategoryFilter(isActive ? null : cat.category);
                      onJumpToDiff?.();
                    }}
                    title={`Filter Diff View to ${cat.label} (${cat.auto_resolved_count} fixes)`}
                  >
                    <span className="ocr-cat-dot" style={{ background: cat.color }} />
                    <span>{cat.label}</span>
                    <strong>{cat.auto_resolved_count}</strong>
                  </button>
                );
              })}
            </div>
          )}
        </>
      )}
    </div>
  );
};

/* ==========================================================================
   2. OCR DIFF VIEW PANEL (Side-by-Side Inline Char Diff + Unified Diff)
   ========================================================================== */

export interface OcrDiffViewPanelProps {
  projectId?: string;
  diffFiles: DiffFileEntry[];
  filenameRepairs: FilenameRepair[];
  structuralAnomalies: StructuralAnomaly[];
  scores: OcrAndCorrectionScores | null;
  activeFilePath: string;
  activeCategoryFilter: string | null;
  onClearCategoryFilter: () => void;
  onOpenFileInEditor: (filePath: string, fileLine: number) => void;
  onInspectLoupe: (globalMdLine: number, filePath: string, fileLine: number) => void;
  onInspectSourceGutter?: (frameId: string, lineNumber: number, sourceLabel?: string) => void;
}

function renderInlineOps(chg: DiffLineChange, side: 'before' | 'after') {
  const ops = chg.inline_ops;
  if (!Array.isArray(ops) || ops.length === 0) {
    const raw = side === 'before' ? chg.before : chg.after;
    return <span>{raw || ' '}</span>;
  }
  return ops.map((op, idx) => {
    const kind = op.type || op.op;
    if (kind === 'equal') {
      const txt = op.text !== undefined ? op.text : side === 'before' ? op.before : op.after;
      return <span key={idx}>{txt}</span>;
    }
    if (side === 'before') {
      if (kind === 'delete' || kind === 'replace') {
        const txt = op.text !== undefined ? op.text : op.before;
        return (
          <span key={idx} className="diff-char-del">
            {txt}
          </span>
        );
      }
      return null;
    } else {
      if (kind === 'insert' || kind === 'replace') {
        const txt = op.text !== undefined ? op.text : op.after;
        return (
          <span key={idx} className="diff-char-ins">
            {txt}
          </span>
        );
      }
      return null;
    }
  });
}

export const OcrDiffViewPanel: React.FC<OcrDiffViewPanelProps> = ({
  projectId,
  diffFiles,
  filenameRepairs,
  structuralAnomalies,
  scores,
  activeFilePath,
  activeCategoryFilter,
  onClearCategoryFilter,
  onOpenFileInEditor,
  onInspectLoupe,
  onInspectSourceGutter,
}) => {
  const savedDiffState = useMemo(() => loadAnalyzerSandboxState(projectId), [projectId]);
  const [scope, setScope] = useState<'all' | 'active'>(() => savedDiffState.diffScope ?? 'all');
  const [layoutMode, setLayoutMode] = useState<'side-by-side' | 'unified'>(
    () => savedDiffState.diffLayoutMode ?? 'side-by-side'
  );

  useEffect(() => {
    saveAnalyzerSandboxState(projectId, { diffScope: scope, diffLayoutMode: layoutMode });
  }, [projectId, scope, layoutMode]);

  const normActive = (activeFilePath || '').replace(/^\/+/, '');

  const visibleDiffFiles = useMemo(() => {
    let list = diffFiles;
    if (scope === 'active' && normActive) {
      list = list.filter((df) => df.file_path.replace(/^\/+/, '') === normActive);
    }
    if (activeCategoryFilter) {
      list = list
        .map((df) => ({
          ...df,
          changed_lines: df.changed_lines.filter((c) => c.categories.includes(activeCategoryFilter)),
        }))
        .filter((df) => df.changed_lines.length > 0 || (activeCategoryFilter === 'filename_repair' && Boolean(df.renamed_from)));
    }
    return list;
  }, [diffFiles, scope, normActive, activeCategoryFilter]);

  const totalShownChanges = useMemo(
    () => visibleDiffFiles.reduce((acc, df) => acc + df.changed_lines.length, 0),
    [visibleDiffFiles]
  );

  return (
    <div className="ocr-diff-view-container pane-scrollable-with-buffer" data-testid="ocr-diff-view-panel">
      {/* Diff Controls Toolbar */}
      <div className="ocr-diff-toolbar">
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
          <div className="ocr-seg-control">
            <button
              type="button"
              className={`ocr-seg-btn ${scope === 'all' ? 'active' : ''}`}
              onClick={() => setScope('all')}
            >
              All Modified Files ({diffFiles.length})
            </button>
            <button
              type="button"
              className={`ocr-seg-btn ${scope === 'active' ? 'active' : ''}`}
              onClick={() => setScope('active')}
              disabled={!normActive}
            >
              Active File Only
            </button>
          </div>

          <div className="ocr-seg-control">
            <button
              type="button"
              className={`ocr-seg-btn ${layoutMode === 'side-by-side' ? 'active' : ''}`}
              onClick={() => setLayoutMode('side-by-side')}
            >
              Side-by-Side
            </button>
            <button
              type="button"
              className={`ocr-seg-btn ${layoutMode === 'unified' ? 'active' : ''}`}
              onClick={() => setLayoutMode('unified')}
            >
              Unified Diff
            </button>
          </div>

          {activeCategoryFilter && (
            <button
              type="button"
              className="ocr-filter-clear-pill"
              onClick={onClearCategoryFilter}
            >
              <span>Filter: {activeCategoryFilter}</span>
              <span>×</span>
            </button>
          )}
        </div>

        <div style={{ fontSize: '10.5px', fontFamily: 'var(--font-mono)', color: '#8b949e' }}>
          Showing <strong style={{ color: '#00ff9d' }}>{totalShownChanges}</strong> resolved line change(s) across{' '}
          <strong style={{ color: '#38bdf8' }}>{visibleDiffFiles.length}</strong> file(s)
        </div>
      </div>

      {/* Filename & Import Normalization Repairs (collapsible) */}
      {filenameRepairs.length > 0 && (
        <details className="ui-disclosure" data-testid="filename-repairs-banner" style={{ marginBottom: '6px' }}>
          <summary className="ui-disclosure-summary">
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', color: 'var(--color-purple)' }}>
              <Wrench size={12} />
              <span>Auto-Repaired Filenames &amp; Paths ({filenameRepairs.length})</span>
            </span>
            <span className="ui-pill">Expand</span>
          </summary>
          <div className="ui-disclosure-body ocr-repairs-list">
            {filenameRepairs.map((fr, idx) => (
              <div key={`${fr.old_path}-${idx}`} className="ocr-repair-row">
                <code className="diff-char-del">{fr.old_path}</code>
                <ArrowRight size={11} color="var(--color-purple)" />
                <code className="diff-char-ins">{fr.new_path}</code>
                <span className="ocr-repair-meta">
                  ({fr.reason} · via {fr.matched_by})
                </span>
                {fr.tag_start_md_line > 0 && onInspectSourceGutter && (
                  <SurfaceFlowConnector
                    variant="surface-jump"
                    fromLabel="Tag"
                    toLabel={`Gutter L${fr.tag_start_md_line}`}
                    accentColor="#a78bfa"
                    onClick={() =>
                      onInspectSourceGutter(
                        fr.source_frame_ids?.[0] || '',
                        fr.tag_start_md_line,
                        `Rename ${fr.old_path} → ${fr.new_path}`
                      )
                    }
                  />
                )}
              </div>
            ))}
          </div>
        </details>
      )}

      {/* Structural Anomalies Banner (collapsible) */}
      {structuralAnomalies.length > 0 && (
        <details className="ui-disclosure" data-testid="structural-anomalies-banner" style={{ marginBottom: '6px', borderColor: 'rgba(234, 179, 8, 0.32)' }}>
          <summary className="ui-disclosure-summary">
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', color: 'var(--color-warning)' }}>
              <AlertTriangle size={12} />
              <span>Structural &amp; Boundary Audits ({structuralAnomalies.length})</span>
            </span>
            <span className="ui-pill ui-pill-warning">Expand</span>
          </summary>
          <div className="ui-disclosure-body ocr-repairs-list">
            {structuralAnomalies.map((anom, idx) => (
              <div key={`${anom.file_path}-${idx}`} className="ocr-repair-row">
                <span className={`ui-pill ${anom.severity === 'critical' ? 'ui-pill-danger' : 'ui-pill-warning'}`} style={{ fontSize: '9px' }}>
                  {anom.severity.toUpperCase()}
                </span>
                <strong style={{ fontFamily: 'var(--font-mono)', fontSize: '11px', color: 'var(--text-main)' }}>
                  {anom.file_path}
                </strong>
                <span style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>{anom.detail}</span>
              </div>
            ))}
          </div>
        </details>
      )}

      {/* Diff File Cards */}
      {visibleDiffFiles.length === 0 ? (
        <div className="ocr-diff-empty">
          <CheckCircle2 size={24} color="#00ff9d" />
          <div style={{ fontWeight: 700, color: '#f0f6fc', marginTop: '6px' }}>
            {diffFiles.length === 0
              ? 'Zero OCR Substitutions Required — Clean VFS Extraction!'
              : 'No diff changes match the current filter.'}
          </div>
          <div style={{ fontSize: '11px', color: '#8b949e', marginTop: '4px' }}>
            Run "Pre-Compile &amp; AST Check" to re-evaluate VFS files against all OCR post-processing rules.
          </div>
        </div>
      ) : (
        visibleDiffFiles.map((df) => {
          const fScore = scores?.per_file_scores?.[df.file_path];
          return (
            <div key={df.file_path} className="ocr-diff-file-card" data-testid={`diff-file-card-${df.file_path}`}>
              <div className="ocr-diff-file-header">
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0, flexWrap: 'wrap' }}>
                  <FileCode size={13} color="#38bdf8" />
                  <span className="ocr-diff-file-path">{df.file_path}</span>
                  {df.renamed_from && (
                    <span className="ocr-renamed-pill" title={`Renamed from OCR path ${df.renamed_from}`}>
                      renamed from {df.renamed_from}
                    </span>
                  )}
                  <span className="dag-phase-telemetry-chip purple">
                    Part {df.part_number}/{df.total_parts}
                  </span>
                  <span className="dag-phase-telemetry-chip emerald">
                    Δ {df.changed_lines.length} line(s)
                  </span>
                  {df.col0_risk_count > 0 && (
                    <span className="col0-risk-chip">
                      {df.col0_risk_count} Col-0 Risk
                    </span>
                  )}
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexShrink: 0 }}>
                  {fScore && (
                    <span className="ocr-file-score-inline">
                      Raw <strong>{fScore.raw_ocr_score_pct.toFixed(0)}%</strong> ➔ Fix{' '}
                      <strong style={{ color: '#00ff9d' }}>{fScore.correction_score_pct.toFixed(0)}%</strong>
                    </span>
                  )}
                  <button
                    type="button"
                    className="btn btn-sm btn-outline"
                    style={{ padding: '2px 7px', fontSize: '10px' }}
                    onClick={() => onOpenFileInEditor(df.file_path, df.changed_lines[0]?.file_line || 1)}
                  >
                    Open in Editor
                  </button>
                </div>
              </div>

              {layoutMode === 'unified' ? (
                <pre className="ocr-unified-diff-pre">
                  {(df.unified_diff || '(filename normalized; content unchanged)').split('\n').map((ln, i) => {
                    const cls = ln.startsWith('+++') || ln.startsWith('---')
                      ? 'ud-meta'
                      : ln.startsWith('@@')
                      ? 'ud-hunk'
                      : ln.startsWith('-')
                      ? 'ud-del'
                      : ln.startsWith('+')
                      ? 'ud-ins'
                      : 'ud-ctx';
                    return (
                      <div key={i} className={`ud-line ${cls}`}>
                        {ln || ' '}
                      </div>
                    );
                  })}
                </pre>
              ) : (
                <div className="ocr-diff-lines-list">
                  {df.changed_lines.map((chg, idx) => (
                    <div key={`${df.file_path}-${chg.file_line}-${idx}`} className="ocr-diff-line-entry">
                      {/* Lineage & Rule Metadata Bar */}
                      <div className="ocr-diff-line-meta">
                        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                          <button
                            type="button"
                            className="ocr-lineage-pill file"
                            onClick={() => onOpenFileInEditor(df.file_path, chg.file_line)}
                            title="Jump to this line in VFS Code Editor"
                          >
                            File Ln {chg.file_line}
                          </button>
                          <span className="ocr-lineage-pill part">
                            Part {chg.part_number}:Ln {chg.part_line}
                          </span>
                          <span className="ocr-lineage-pill bundle">
                            Bundle L{chg.bundle_line}
                          </span>
                          <span className="ocr-lineage-pill stage">
                            {chg.stage === 'ast_compile_heal'
                              ? 'AST Heal'
                              : chg.stage === 'pre_compile+ast'
                              ? 'Pre-Compile + AST'
                              : 'Pre-Compile'}
                          </span>
                          {chg.col0_risk && <span className="col0-risk-chip">COL-0</span>}
                          {chg.rules.slice(0, 3).map((r, rIdx) => (
                            <span
                              key={`${r}-${rIdx}`}
                              className="ocr-rule-tag"
                              title={chg.descriptions?.[rIdx] || chg.descriptions?.join('\n') || r}
                            >
                              {r}
                            </span>
                          ))}
                        </div>

                        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexShrink: 0 }}>
                          <button
                            type="button"
                            className="btn btn-sm btn-outline"
                            style={{ padding: '1px 6px', fontSize: '9.5px' }}
                            onClick={() => onInspectLoupe(chg.bundle_line, df.file_path, chg.file_line)}
                            title="Preview original captured image strip in Capture Loupe"
                          >
                            <Eye size={10} />
                            <span>Loupe</span>
                          </button>
                          {onInspectSourceGutter && (
                            <SurfaceFlowConnector
                              variant="surface-jump"
                              fromLabel={`Ln ${chg.file_line}`}
                              toLabel={`Gutter L${chg.image_gutter_line}`}
                              isConnected={true}
                              isActive={true}
                              accentColor="#00ff9d"
                              badgeText={chg.frame_id ? `Pg${chg.page_index || ''}` : undefined}
                              title={`Jump to OCR Line Inspector -> Frame ${chg.frame_id || 'source'}, Gutter Line ${chg.image_gutter_line}`}
                              onClick={() =>
                                onInspectSourceGutter(
                                  chg.frame_id || '',
                                  chg.image_gutter_line || chg.bundle_line,
                                  `${df.file_path}:${chg.file_line}`
                                )
                              }
                            />
                          )}
                        </div>
                      </div>

                      {/* Side-by-Side Char-Level Diff Columns */}
                      <div className="ocr-diff-sbs-grid">
                        <div className="ocr-diff-col before">
                          <span className="ocr-diff-col-tag">RAW OCR</span>
                          <pre className="ocr-diff-code">{renderInlineOps(chg, 'before')}</pre>
                        </div>
                        <div className="ocr-diff-col after">
                          <span className="ocr-diff-col-tag">RESOLVED</span>
                          <pre className="ocr-diff-code">{renderInlineOps(chg, 'after')}</pre>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          );
        })
      )}
    </div>
  );
};

/* ==========================================================================
   3. HIERARCHICAL LINEAGE MAP PANEL (Bundle -> Part -> File -> Line <-> Gutter)
   ========================================================================== */

export interface HierarchicalLineageMapPanelProps {
  hierarchicalLineMap: HierarchicalLineMap | null;
  scores: OcrAndCorrectionScores | null;
  onOpenFile: (filePath: string, fileLine: number, viewMode: 'editor' | 'diff') => void;
  onInspectSourceGutter?: (frameId: string, lineNumber: number, sourceLabel?: string) => void;
}

export const HierarchicalLineageMapPanel: React.FC<HierarchicalLineageMapPanelProps> = ({
  hierarchicalLineMap,
  scores,
  onOpenFile,
  onInspectSourceGutter,
}) => {
  const [collapsedParts, setCollapsedParts] = useState<Set<number>>(new Set());

  const parts = hierarchicalLineMap?.parts || [];
  const bundle = hierarchicalLineMap?.bundle;
  const partScoreMap = useMemo(() => {
    const m = new Map<number, { raw: number; corr: number }>();
    for (const ps of scores?.per_part_scores || []) {
      m.set(ps.part_number, { raw: ps.raw_ocr_score_pct, corr: ps.correction_score_pct });
    }
    return m;
  }, [scores]);

  const togglePart = (pNum: number) => {
    setCollapsedParts((prev) => {
      const next = new Set(prev);
      if (next.has(pNum)) next.delete(pNum);
      else next.add(pNum);
      return next;
    });
  };

  if (!hierarchicalLineMap || parts.length === 0) {
    return (
      <div className="ocr-diff-empty" data-testid="lineage-map-panel">
        <Network size={24} color="#38bdf8" />
        <div style={{ fontWeight: 700, color: '#f0f6fc', marginTop: '6px' }}>
          Hierarchical Lineage Map Not Yet Generated
        </div>
        <div style={{ fontSize: '11px', color: '#8b949e', marginTop: '4px' }}>
          Click "Pre-Compile &amp; AST Check" to map Bundle Parts → VFS Files → Lines ↔ Original Source Image Gutters.
        </div>
      </div>
    );
  }

  return (
    <div className="lineage-map-container pane-scrollable-with-buffer" data-testid="lineage-map-panel">
      {/* Top Bundle Summary Bar */}
      <div className="lineage-bundle-summary">
        <div className="lineage-summary-stat">
          <span className="lineage-stat-lbl">BUNDLE PARTS</span>
          <strong className="lineage-stat-val" style={{ color: '#d2a8ff' }}>
            {bundle?.total_parts ?? parts.length}
          </strong>
        </div>
        <div className="lineage-summary-stat">
          <span className="lineage-stat-lbl">BUNDLE LINES</span>
          <strong className="lineage-stat-val" style={{ color: '#58a6ff' }}>
            {(bundle?.total_bundle_lines ?? 0).toLocaleString()}
          </strong>
        </div>
        <div className="lineage-summary-stat">
          <span className="lineage-stat-lbl">MAPPED VFS FILES</span>
          <strong className="lineage-stat-val" style={{ color: '#38bdf8' }}>
            {bundle?.total_mapped_files ?? 0}
          </strong>
        </div>
        <div className="lineage-summary-stat">
          <span className="lineage-stat-lbl">CORRELATED LINES</span>
          <strong className="lineage-stat-val" style={{ color: '#00ff9d' }}>
            {(bundle?.total_mapped_lines ?? 0).toLocaleString()}
          </strong>
        </div>
        <div className="lineage-summary-stat">
          <span className="lineage-stat-lbl">SOURCE FRAMES</span>
          <strong className="lineage-stat-val" style={{ color: '#f59e0b' }}>
            {bundle?.total_correlated_frames ?? 0}
          </strong>
        </div>
      </div>

      {/* Part -> File -> Line <-> Gutter Tree */}
      {parts.map((part) => {
        const isCollapsed = collapsedParts.has(part.part_number);
        const pScore = partScoreMap.get(part.part_number);
        return (
          <div key={part.part_number} className="lineage-part-card">
            <div
              className="lineage-part-header"
              onClick={() => togglePart(part.part_number)}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0 }}>
                {isCollapsed ? <ChevronRight size={14} color="#8b949e" /> : <ChevronDown size={14} color="#38bdf8" />}
                <Layers size={13} color="#d2a8ff" />
                <span className="lineage-part-title">
                  Part {part.part_number} of {part.total_parts}
                  {part.part_name ? ` — ${part.part_name}` : ''}
                </span>
                <span className="ocr-lineage-pill bundle">
                  Bundle Ln {part.bundle_start_line}–{part.bundle_end_line}
                </span>
                <span className="ocr-lineage-pill file">
                  {part.files_count} files · {part.mapped_file_lines} lines
                </span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexShrink: 0 }}>
                {part.fixed_lines_count > 0 && (
                  <span className="dag-phase-telemetry-chip emerald">
                    Δ {part.fixed_lines_count} fixed
                  </span>
                )}
                {part.col0_risk_lines > 0 && (
                  <span className="col0-risk-chip">
                    {part.col0_risk_lines} Col-0
                  </span>
                )}
                {pScore && (
                  <span className="ocr-file-score-inline">
                    OCR <strong>{pScore.raw.toFixed(0)}%</strong> ➔ Fix{' '}
                    <strong style={{ color: '#00ff9d' }}>{pScore.corr.toFixed(0)}%</strong>
                  </span>
                )}
              </div>
            </div>

            {!isCollapsed && (
              <div className="lineage-files-table-wrap">
                <table className="lineage-files-table">
                  <thead>
                    <tr>
                      <th>VFS File</th>
                      <th>Part Lines</th>
                      <th>Bundle Lines</th>
                      <th>File Lines</th>
                      <th>Fixes / Col-0</th>
                      <th>Source Image Frames (Gutter)</th>
                      <th style={{ textAlign: 'right' }}>Surface Connectors</th>
                    </tr>
                  </thead>
                  <tbody>
                    {part.files.map((pf) => {
                      const fScore = scores?.per_file_scores?.[pf.normalized_path];
                      return (
                        <tr key={pf.normalized_path}>
                          <td>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                              <FileCode size={12} color="#38bdf8" />
                              <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#f0f6fc' }}>
                                {pf.normalized_path}
                              </span>
                            </div>
                            {pf.renamed_from && (
                              <div style={{ fontSize: '9.5px', color: '#d2a8ff', fontFamily: 'var(--font-mono)' }}>
                                ↳ OCR path: {pf.renamed_from}
                              </div>
                            )}
                          </td>
                          <td className="mono-cell">
                            P{part.part_number}:{pf.part_content_start_line}–{pf.part_end_line}
                          </td>
                          <td className="mono-cell">
                            L{pf.content_start_md_line}–{pf.end_md_line}
                          </td>
                          <td className="mono-cell">
                            {pf.actual_lines}
                            {pf.expected_lines > 0 ? ` / ${pf.expected_lines}` : ''}{' '}
                            {pf.markers_paired ? (
                              <ShieldCheck size={10} color="#00ff9d" style={{ verticalAlign: 'middle' }} />
                            ) : (
                              <AlertTriangle size={10} color="#f59e0b" style={{ verticalAlign: 'middle' }} />
                            )}
                          </td>
                          <td className="mono-cell">
                            {pf.fixed_lines_count > 0 ? (
                              <span className="dag-phase-telemetry-chip emerald">
                                Δ{pf.fixed_lines_count} ({pf.total_fixes_count})
                              </span>
                            ) : (
                              <span style={{ color: '#6e7681' }}>0</span>
                            )}
                            {pf.col0_risk_count > 0 && (
                              <span className="col0-risk-chip" style={{ marginLeft: '4px' }}>
                                {pf.col0_risk_count} C0
                              </span>
                            )}
                            {fScore && (
                              <div style={{ fontSize: '9.5px', color: '#8b949e', marginTop: '2px' }}>
                                {fScore.raw_ocr_score_pct.toFixed(0)}% → {fScore.correction_score_pct.toFixed(0)}%
                              </div>
                            )}
                          </td>
                          <td>
                            <div style={{ display: 'flex', gap: '4px', flexWrap: 'wrap' }}>
                              {(pf.source_frame_ids || []).slice(0, 3).map((fid) => (
                                <button
                                  key={fid}
                                  type="button"
                                  className="lineage-frame-chip"
                                  onClick={() =>
                                    onInspectSourceGutter?.(
                                      fid,
                                      pf.part_content_start_line || pf.content_start_md_line,
                                      `${pf.normalized_path}:1`
                                    )
                                  }
                                  title={`Open ${fid} at Gutter L${pf.part_content_start_line || pf.content_start_md_line} in OCR Line Inspector`}
                                >
                                  {fid}
                                </button>
                              ))}
                              {(pf.source_frame_ids || []).length > 3 && (
                                <span style={{ fontSize: '9.5px', color: '#8b949e' }}>
                                  +{pf.source_frame_ids.length - 3}
                                </span>
                              )}
                            </div>
                          </td>
                          <td style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                            <div style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
                              {pf.fixed_lines_count > 0 && (
                                <SurfaceFlowConnector
                                  variant="surface-jump"
                                  fromLabel="VFS"
                                  toLabel="Diff"
                                  accentColor="#00ff9d"
                                  isActive={true}
                                  onClick={() => onOpenFile(pf.normalized_path, 1, 'diff')}
                                />
                              )}
                              {onInspectSourceGutter && (
                                <SurfaceFlowConnector
                                  variant="surface-jump"
                                  fromLabel={`P${part.part_number}`}
                                  toLabel={`G${pf.part_content_start_line || pf.content_start_md_line}`}
                                  accentColor="#38bdf8"
                                  onClick={() =>
                                    onInspectSourceGutter(
                                      pf.source_frame_ids?.[0] || '',
                                      pf.part_content_start_line || pf.content_start_md_line,
                                      `${pf.normalized_path}:1`
                                    )
                                  }
                                />
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
};
