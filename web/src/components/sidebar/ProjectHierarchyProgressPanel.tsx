import React, { useState, useEffect, useCallback } from 'react';
import {
  Activity,
  Camera,
  ChevronDown,
  ChevronRight,
  Code2,
  FileCode2,
  FolderOpen,
  Layers,
  RefreshCw,
  ScanText,
} from 'lucide-react';
import type {
  BundleHierarchyProgress,
  HierarchyPhases,
  PartHierarchyProgress,
  ProjectHierarchyProgressResponse,
} from '../../types';
import { getActiveApiBase } from '../../utils/apiClient';

export interface ProjectHierarchyProgressPanelProps {
  /** Signal counter or signature that triggers an immediate refresh when projects/frames/swarm update. */
  refreshSignal: string;
  projectsCount: number;
  onSelectProject?: (projectId: string) => void;
}

function pctTone(pct: number): 'done' | 'progress' | 'idle' {
  if (pct >= 99.5) return 'done';
  if (pct > 0) return 'progress';
  return 'idle';
}

function fmtPct(pct?: number): string {
  return `${Math.max(0, Math.min(100, Math.round(Number(pct || 0))))}%`;
}

interface PhaseTripleGridProps {
  phases: HierarchyPhases;
  compact?: boolean;
  testIdPrefix?: string;
}

const PhaseTripleGrid: React.FC<PhaseTripleGridProps> = ({ phases, compact = false, testIdPrefix }) => {
  const items = [
    {
      key: 'image_capture' as const,
      label: compact ? 'Cap' : 'Image Capture',
      icon: Camera,
      colorClass: 'cap',
      metric: phases.image_capture,
    },
    {
      key: 'ocr_inspect' as const,
      label: compact ? 'OCR' : 'OCR Inspect',
      icon: ScanText,
      colorClass: 'ocr',
      metric: phases.ocr_inspect,
    },
    {
      key: 'sandbox_ide' as const,
      label: compact ? 'SBX' : 'Sandbox IDE',
      icon: Code2,
      colorClass: 'sbx',
      metric: phases.sandbox_ide,
    },
  ];

  return (
    <div className={`hierarchy-phase-grid ${compact ? 'compact' : ''}`}>
      {items.map(({ key, label, icon: Icon, colorClass, metric }) => {
        const pct = Math.max(0, Math.min(100, Math.round(Number(metric?.pct || 0))));
        const tone = pctTone(pct);
        return (
          <div
            key={key}
            className={`hierarchy-phase-cell ${colorClass} ${tone}`}
            data-testid={testIdPrefix ? `${testIdPrefix}-${key}` : undefined}
            title={`${label}: ${pct}% (${metric?.completed ?? 0}/${metric?.total ?? 0})`}
          >
            <div className="hierarchy-phase-cell-top">
              <span className="hierarchy-phase-cell-label">
                <Icon size={compact ? 9 : 10} />
                <span>{label}</span>
              </span>
              <span className="hierarchy-phase-cell-pct">{pct}%</span>
            </div>
            <div className="hierarchy-phase-bar-track">
              <div className={`hierarchy-phase-bar-fill ${colorClass}`} style={{ width: `${pct}%` }} />
            </div>
            {!compact && (metric?.total ?? 0) > 0 && (
              <div className="hierarchy-phase-cell-sub">
                {metric.completed.toLocaleString()}/{metric.total.toLocaleString()}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
};

export const ProjectHierarchyProgressPanel: React.FC<ProjectHierarchyProgressPanelProps> = ({
  refreshSignal,
  projectsCount,
  onSelectProject,
}) => {
  const [data, setData] = useState<ProjectHierarchyProgressResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [expandedBundles, setExpandedBundles] = useState<Set<string>>(new Set());
  const [expandedParts, setExpandedParts] = useState<Set<string>>(new Set());

  const fetchHierarchy = useCallback(async () => {
    setIsLoading(true);
    try {
      const res = await fetch(`${getActiveApiBase()}/api/projects/progress-hierarchy`);
      if (!res.ok) return;
      const payload: ProjectHierarchyProgressResponse = await res.json();
      setData(payload);
      // Auto-expand the active bundle once if nothing expanded yet
      if (Array.isArray(payload.bundles) && payload.bundles.length > 0) {
        setExpandedBundles((prev) => {
          if (prev.size > 0) return prev;
          const active = payload.bundles.find((b) => b.is_active) || payload.bundles[0];
          return new Set([active.bundle_id]);
        });
      }
    } catch {
      // ignore transient network errors
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (projectsCount === 0) {
      setData(null);
      return;
    }
    void fetchHierarchy();
  }, [fetchHierarchy, refreshSignal, projectsCount]);

  useEffect(() => {
    const onRefresh = () => {
      void fetchHierarchy();
    };
    window.addEventListener('small-fling:hierarchy-progress-refresh', onRefresh);
    return () => window.removeEventListener('small-fling:hierarchy-progress-refresh', onRefresh);
  }, [fetchHierarchy]);

  const toggleBundle = (bundleId: string) => {
    setExpandedBundles((prev) => {
      const next = new Set(prev);
      if (next.has(bundleId)) next.delete(bundleId);
      else next.add(bundleId);
      return next;
    });
  };

  const togglePart = (partId: string) => {
    setExpandedParts((prev) => {
      const next = new Set(prev);
      if (next.has(partId)) next.delete(partId);
      else next.add(partId);
      return next;
    });
  };

  if (projectsCount === 0 || !data || data.bundles.length === 0) {
    return (
      <div className="hierarchy-progress-panel empty" data-testid="hierarchy-progress-panel">
        <div className="hierarchy-panel-hdr">
          <span className="hierarchy-panel-title">
            <Activity size={12} color="#38bdf8" />
            <span>Process Progress Hierarchy</span>
          </span>
        </div>
        <div className="hierarchy-empty-note">No active projects to summarize yet.</div>
      </div>
    );
  }

  const ov = data.overall_reproduction;

  return (
    <div className="hierarchy-progress-panel" data-testid="hierarchy-progress-panel">
      <div className="hierarchy-panel-hdr">
        <span className="hierarchy-panel-title">
          <Activity size={12} color="#38bdf8" />
          <span>Reproduction Progress</span>
        </span>
        <div style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
          <span className="hierarchy-overall-badge" data-testid="hierarchy-overall-pct">
            {fmtPct(ov.overall_pct)}
          </span>
          <button
            type="button"
            className="hierarchy-refresh-btn"
            data-testid="hierarchy-progress-refresh-btn"
            onClick={() => void fetchHierarchy()}
            disabled={isLoading}
            title="Refresh process progress hierarchy"
          >
            <RefreshCw size={10} className={isLoading ? 'spin' : ''} />
          </button>
        </div>
      </div>

      {/* Dynamic Session Description summarizing unique projects & live phase progress */}
      {data.session_description && (
        <div
          className="hierarchy-session-description"
          data-testid="hierarchy-session-description"
          title={data.session_description}
        >
          {data.session_description}
        </div>
      )}

      {/* Level 1: Overall Project Reproduction across all 3 phases */}
      <div className="hierarchy-section-block" data-testid="hierarchy-overall-section">
        <div className="hierarchy-section-caption">
          <span>Overall Project Reproduction</span>
          <span className="hierarchy-caption-counts">
            {ov.total_projects} proj · {ov.total_parts} parts · {ov.total_files} files
          </span>
        </div>
        <PhaseTripleGrid phases={ov.phases} testIdPrefix="hierarchy-overall" />
      </div>

      {/* Level 2 & 3: Per-Project -> Parts Reproduction -> Files of Part Reproduction */}
      <div className="hierarchy-bundles-list">
        {data.bundles.map((bundle: BundleHierarchyProgress) => {
          const isBundleOpen = expandedBundles.has(bundle.bundle_id);
          return (
            <div
              key={bundle.bundle_id}
              className={`hierarchy-bundle-card ${bundle.is_active ? 'active' : ''}`}
              data-testid={`hierarchy-bundle-${bundle.bundle_id}`}
            >
              <button
                type="button"
                className="hierarchy-row-toggle"
                data-testid={`hierarchy-bundle-toggle-${bundle.bundle_id}`}
                onClick={() => toggleBundle(bundle.bundle_id)}
              >
                <span className="hierarchy-row-left">
                  {isBundleOpen ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
                  <FolderOpen size={12} color="#a78bfa" />
                  <span className="hierarchy-row-name" title={bundle.name}>{bundle.name}</span>
                </span>
                <span className={`hierarchy-pct-chip ${pctTone(bundle.overall_pct)}`}>
                  {fmtPct(bundle.overall_pct)}
                </span>
              </button>

              <PhaseTripleGrid
                phases={bundle.phases}
                compact
                testIdPrefix={`hierarchy-bundle-${bundle.bundle_id}`}
              />

              {isBundleOpen && (
                <div className="hierarchy-nested-body">
                  {/* Overall Project Parts Reproduction Summary */}
                  <div
                    className="hierarchy-rollup-strip"
                    data-testid={`hierarchy-parts-rollup-${bundle.bundle_id}`}
                  >
                    <div className="hierarchy-rollup-hdr">
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                        <Layers size={10} color="#38bdf8" />
                        <span>Project Parts Reproduction</span>
                      </span>
                      <span className="hierarchy-rollup-count">
                        {bundle.parts_reproduction.completed_parts}/{bundle.parts_reproduction.total_parts} parts
                      </span>
                    </div>
                    <PhaseTripleGrid
                      phases={bundle.parts_reproduction.phases}
                      compact
                      testIdPrefix={`hierarchy-parts-rollup-${bundle.bundle_id}`}
                    />
                  </div>

                  {/* Individual Parts */}
                  <div className="hierarchy-parts-list">
                    {bundle.parts.map((part: PartHierarchyProgress) => {
                      const isPartOpen = expandedParts.has(part.project_id);
                      const filesArr = part.files || [];
                      return (
                        <div
                          key={part.project_id}
                          className={`hierarchy-part-card ${part.is_active ? 'active' : ''}`}
                          data-testid={`hierarchy-part-${part.project_id}`}
                        >
                          <div className="hierarchy-part-top">
                            <button
                              type="button"
                              className="hierarchy-part-expand-btn"
                              data-testid={`hierarchy-part-toggle-${part.project_id}`}
                              onClick={() => togglePart(part.project_id)}
                              title={`Toggle files of ${part.file_name} (${filesArr.length})`}
                            >
                              {isPartOpen ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
                            </button>
                            <button
                              type="button"
                              className="hierarchy-part-name-btn"
                              onClick={() => onSelectProject?.(part.project_id)}
                              title={`Open ${part.file_name} (Part ${part.part_number}/${part.total_parts})`}
                            >
                              <span>P{part.part_number} · {part.file_name}</span>
                            </button>
                            <span className={`hierarchy-pct-chip sm ${pctTone(part.overall_pct)}`}>
                              {fmtPct(part.overall_pct)}
                            </span>
                          </div>

                          <PhaseTripleGrid
                            phases={part.phases}
                            compact
                            testIdPrefix={`hierarchy-part-${part.project_id}`}
                          />

                          {isPartOpen && (
                            <div
                              className="hierarchy-files-block"
                              data-testid={`hierarchy-files-section-${part.project_id}`}
                            >
                              {/* Overall Files of Part Reproduction Summary */}
                              <div
                                className="hierarchy-rollup-strip files"
                                data-testid={`hierarchy-files-rollup-${part.project_id}`}
                              >
                                <div className="hierarchy-rollup-hdr">
                                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                                    <FileCode2 size={10} color="#34d399" />
                                    <span>Files of Part Reproduction</span>
                                  </span>
                                  <span className="hierarchy-rollup-count">
                                    {part.files_reproduction.total_files} file{part.files_reproduction.total_files === 1 ? '' : 's'}
                                  </span>
                                </div>
                                <PhaseTripleGrid
                                  phases={part.files_reproduction.phases}
                                  compact
                                  testIdPrefix={`hierarchy-files-rollup-${part.project_id}`}
                                />
                              </div>

                              {/* Per-file phase bars */}
                              {filesArr.length > 0 ? (
                                <div className="hierarchy-files-list">
                                  {filesArr.map((f) => (
                                    <div
                                      key={`${part.project_id}_${f.file_number}`}
                                      className="hierarchy-file-row"
                                      data-testid={`hierarchy-file-${part.project_id}-${f.file_number}`}
                                      title={`${f.path} • Capture: ${fmtPct(f.phases.image_capture.pct)} · OCR: ${fmtPct(f.phases.ocr_inspect.pct)} · Sandbox: ${fmtPct(f.phases.sandbox_ide.pct)}`}
                                    >
                                      <div className="hierarchy-file-row-top">
                                        <span className="hierarchy-file-num">#{f.file_number}</span>
                                        <span className="hierarchy-file-name">{f.name}</span>
                                        <span className={`hierarchy-pct-chip xs ${pctTone(f.overall_pct)}`}>
                                          {fmtPct(f.overall_pct)}
                                        </span>
                                      </div>
                                      <div className="hierarchy-file-phase-pills">
                                        <span className="hf-pill cap">Cap {fmtPct(f.phases.image_capture.pct)}</span>
                                        <span className="hf-pill ocr">OCR {fmtPct(f.phases.ocr_inspect.pct)}</span>
                                        <span className="hf-pill sbx">SBX {fmtPct(f.phases.sandbox_ide.pct)}</span>
                                      </div>
                                    </div>
                                  ))}
                                </div>
                              ) : (
                                <div className="hierarchy-empty-note">No files indexed for this part yet.</div>
                              )}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};
