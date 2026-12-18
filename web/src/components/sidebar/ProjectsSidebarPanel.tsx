import React, { useState } from 'react';
import {
  Camera,
  ChevronDown,
  ChevronRight,
  Download,
  FileText,
  FolderKanban,
  FolderOpen,
  Layers,
  PanelLeftClose,
  Plus,
  Trash2,
  Upload,
} from 'lucide-react';
import type {
  AlignmentData,
  BundleMapSummary,
  CodescanIndexEntry,
  MultipartBundleState,
  ProjectBundleGroup,
  ProjectData,
} from '../../types';
import { PartCodescanFilesList } from './PartCodescanFilesList';

export interface SelectedBundleMapTarget {
  bundleId: string;
  bundleName: string;
  mapFileName: string;
}

interface ProjectsSidebarPanelProps {
  projectGroups: ProjectBundleGroup[];
  activeProject: ProjectData | null;
  multipartState: MultipartBundleState;
  alignmentData: AlignmentData;
  telemetry: any;
  bundleMapSummaries: Record<string, BundleMapSummary>;
  dagP0PartsByNum: Record<number, any>;
  expandedBundleIds: Set<string>;
  expandedPartKeys: Set<string>;
  selectedBundleMap: SelectedBundleMapTarget | null;
  isImportingProject: boolean;
  isExportingMarkdown: boolean;
  isExportingProject: boolean;
  isScanningFolderBundle: boolean;
  isAutoCreatingProject?: boolean;
  deletingProjectId: string | null;
  verifyingCodescanProjectId: string | null;
  loadingValidationProjectId?: string | null;
  onCollapseSidebar: () => void;
  onOpenNewProject: () => void;
  onTriggerImport: () => void;
  onBundleDetect: () => void;
  onToggleAutoChain: (next: boolean) => void;
  onToggleBundleExpanded: (bundleId: string, e?: React.MouseEvent) => void;
  onTogglePartExpanded: (partKey: string, e?: React.MouseEvent) => void;
  onSelectBundleMap: (sel: SelectedBundleMapTarget) => void;
  onActivateBundlePart: (
    partNumber: number,
    fileName?: string,
    bundleId?: string,
    bundleName?: string,
    totalParts?: number
  ) => void;
  onSwitchProject: (id: string) => void;
  onExportMarkdown: (id: string, name: string) => void;
  onExportBundleMarkdown: (bundleId: string, bundleName: string) => void;
  onExportProject: (id: string, name: string) => void;
  onExportBundle: (bundleId: string, bundleName: string) => void;
  onDeleteProject: (id: string, name: string) => void;
  onDeleteBundle: (bundleId: string, bundleName: string, partIds: string[]) => void;
  onVerifyPartCodescanIndex: (projectId: string, e?: React.MouseEvent) => void;
  onSelectFile?: (entry: CodescanIndexEntry, partProjectId?: string, partNumber?: number) => void;
  onOpenFileInAnalyzer?: (entry: CodescanIndexEntry, partProjectId?: string, partNumber?: number) => void;
  doesMultipartMatchBundleUI: (name?: string | null, bundleId?: string | null) => boolean;
  normalizeBundleStemUI: (raw?: string | null) => string;
  bundleStemsMatchUI: (a: string, b: string) => boolean;
  stripTechStackSuffixUI: (raw: string) => { parent: string; techStack: string };
}

function formatBundleSizeShort(bytes?: number, kbFallback?: number): string {
  const b = bytes && bytes > 0 ? bytes : Math.round((kbFallback || 0) * 1024);
  if (!Number.isFinite(b) || b <= 0) return '';
  if (b >= 1024 * 1024) return `${(b / (1024 * 1024)).toFixed(1)}M`;
  if (b >= 1024) return `${(b / 1024).toFixed(0)}K`;
  return `${b}B`;
}

function formatSizeKbLabel(kb?: number, bytes?: number): string {
  const effKb = kb && kb > 0 ? kb : bytes && bytes > 0 ? bytes / 1024 : 0;
  if (!Number.isFinite(effKb) || effKb <= 0) return '';
  if (effKb >= 1024) return `${(effKb / 1024).toFixed(2)} MB`;
  return `${effKb.toFixed(1)} KB`;
}

function deriveDefaultMapFilename(bundleName: string): string {
  const clean = (bundleName || 'bundle').replace(/\.md$/i, '').replace(/_part\d+$/i, '').trim() || 'bundle';
  return clean.toLowerCase().endsWith('_map') ? `${clean}.md` : `${clean}_map.md`;
}

export const ProjectsSidebarPanel: React.FC<ProjectsSidebarPanelProps> = ({
  projectGroups,
  activeProject,
  multipartState,
  alignmentData,
  telemetry,
  bundleMapSummaries,
  dagP0PartsByNum,
  expandedBundleIds,
  expandedPartKeys,
  selectedBundleMap,
  isImportingProject,
  isExportingMarkdown,
  isExportingProject,
  isScanningFolderBundle,
  isAutoCreatingProject = false,
  deletingProjectId,
  verifyingCodescanProjectId,
  loadingValidationProjectId = null,
  onCollapseSidebar,
  onOpenNewProject,
  onTriggerImport,
  onBundleDetect,
  onToggleAutoChain,
  onToggleBundleExpanded,
  onTogglePartExpanded,
  onSelectBundleMap,
  onActivateBundlePart,
  onSwitchProject,
  onExportMarkdown,
  onExportBundleMarkdown,
  onExportProject,
  onExportBundle,
  onDeleteProject,
  onDeleteBundle,
  onVerifyPartCodescanIndex,
  onSelectFile,
  onOpenFileInAnalyzer,
  doesMultipartMatchBundleUI,
  normalizeBundleStemUI,
  bundleStemsMatchUI,
  stripTechStackSuffixUI,
}) => {
  // Single-expanded accordion key shared across ALL parts so single-clicking any file chip
  // returns every other expanded file chip in the sidebar to its original compact height.
  const [selectedFileKey, setSelectedFileKey] = useState<string | null>(null);
  const resolveMapSummaryForBundle = (bundleId: string, bundleName: string): BundleMapSummary | undefined => {
    if (bundleMapSummaries[bundleId]) return bundleMapSummaries[bundleId];
    const targetStem = normalizeBundleStemUI(bundleName || bundleId);
    for (const s of Object.values(bundleMapSummaries)) {
      if (
        s.bundle_id === bundleId ||
        bundleStemsMatchUI(normalizeBundleStemUI(s.bundle_name || s.bundle_id), targetStem)
      ) {
        return s;
      }
    }
    return undefined;
  };

  return (
    <aside className="projects-slideout-sidebar" data-testid="projects-slideout-sidebar">
      {/* Sleek Top Header & Action Strip */}
      <div className="projects-sidebar-header">
        <div className="sidebar-header-top-row">
          <div style={{ display: 'flex', alignItems: 'center', gap: '7px' }}>
            <FolderKanban size={14} color="#a78bfa" />
            <span className="sidebar-header-title">
              PROJECTS ({projectGroups.length})
            </span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
            <button
              type="button"
              className="sidebar-pill-btn accent-emerald"
              data-testid="sidebar-new-project-btn"
              onClick={onOpenNewProject}
              disabled={isAutoCreatingProject || isScanningFolderBundle}
              title="Auto-detect bundle name, create project without prompting, and run full DAG pipeline (P0 → P1 → P2 → P3)"
            >
              <Plus size={11} />
              <span>{isAutoCreatingProject ? 'Starting...' : 'New'}</span>
            </button>
            <button
              type="button"
              className="sidebar-pill-btn accent-cyan"
              data-testid="sidebar-import-project-btn"
              onClick={onTriggerImport}
              disabled={isImportingProject}
              title="Import Project or Multi-Part Markdown Bundle (.zip)"
            >
              <Upload size={11} />
              <span>{isImportingProject ? '...' : 'Import'}</span>
            </button>
            <button
              type="button"
              className="sidebar-icon-btn"
              data-testid="toggle-projects-sidebar-btn"
              onClick={onCollapseSidebar}
              title="Collapse Projects Left Sidebar"
            >
              <PanelLeftClose size={13} />
            </button>
          </div>
        </div>

        <div className="sidebar-detect-toolbar">
          <button
            type="button"
            className="sidebar-pill-btn accent-cyan flex-fill"
            data-testid="scan-folder-bundle-btn"
            onClick={onBundleDetect}
            disabled={isScanningFolderBundle}
            title="Bundle & Map Detect (DAG 0): Capture and parse consolidated _map.md once to hydrate all parts and files"
          >
            <Camera size={11} />
            <span>{isScanningFolderBundle ? 'Detecting _map.md...' : 'Bundle & Map Detect'}</span>
          </button>
          <button
            type="button"
            className={`sidebar-pill-btn ${multipartState.auto_chain_enabled ? 'accent-emerald' : ''}`}
            onClick={() => onToggleAutoChain(!multipartState.auto_chain_enabled)}
            title="Auto-chain to the next split markdown part upon 100% EOF"
          >
            <span>Chain: {multipartState.auto_chain_enabled ? 'ON' : 'OFF'}</span>
          </button>
        </div>
      </div>

      {/* Scrollable Project & Bundle Cards (Reference Screenshot Aesthetic) */}
      <div className="projects-sidebar-scroll" data-testid="projects-sidebar-list">
        {projectGroups.length === 0 ? (
          <div className="sidebar-empty-projects">
            No projects yet. Click <strong>Bundle &amp; Map Detect</strong> or <strong>New</strong> to start.
          </div>
        ) : (
          projectGroups.map(group => {
            if (group.type === 'bundle') {
              const isExpanded = expandedBundleIds.has(group.bundle_id);
              const expectedTotal = Math.max(
                group.total_parts_count,
                group.expected_total_parts || group.total_parts_count
              );
              const mpMatches =
                group.is_active &&
                doesMultipartMatchBundleUI(group.bundle_name, group.bundle_id);
              const predeterminedList =
                mpMatches && Array.isArray(multipartState.predetermined_parts)
                  ? Array.from(
                      multipartState.predetermined_parts
                        .filter(pt => {
                          const ptStem = normalizeBundleStemUI(pt.base_prefix || pt.file_name);
                          const grpStem = normalizeBundleStemUI(group.bundle_name || group.bundle_id);
                          return bundleStemsMatchUI(ptStem, grpStem);
                        })
                        .reduce((acc, pt) => {
                          const pno = Number(pt.part_number || 0);
                          if (pno <= 0) return acc;
                          const prev = acc.get(pno);
                          if (
                            !prev ||
                            (pt.header_verified && !prev.header_verified) ||
                            (pt.files_in_part || 0) > (prev.files_in_part || 0)
                          ) {
                            acc.set(pno, pt);
                          }
                          return acc;
                        }, new Map<number, NonNullable<MultipartBundleState['predetermined_parts']>[number]>())
                        .values()
                    ).sort((a, b) => (a.part_number || 0) - (b.part_number || 0))
                  : [];

              const selectedPartInBundle = group.parts.find(pt => pt.id === activeProject?.id)?.part_number;
              const liveAlignFileName = group.is_active
                ? alignmentData.file_name || multipartState.active_file_name || ''
                : '';
              const liveAlignMatch = liveAlignFileName.match(/(?:part|pt)[_\-\s#]*(\d+)/i);
              const liveAlignPartNum = group.is_active
                ? alignmentData.part_number ||
                  (liveAlignMatch ? parseInt(liveAlignMatch[1], 10) : 0) ||
                  multipartState.current_part ||
                  0
                : 0;
              const curActivePartNum =
                selectedPartInBundle || (group.is_active ? multipartState.current_part || liveAlignPartNum || 1 : 1);

              // Collision-safe map of parts 1..N combining SQLite part projects & _map.md predetermined parts
              const partByNumber = new Map<number, ProjectData>();
              let nextOverflowSlot = Math.max(
                ...group.parts.map(pt => pt.part_number || 0),
                expectedTotal,
                0
              );
              group.parts.forEach((pt, idx) => {
                let slot = pt.part_number || idx + 1;
                if (partByNumber.has(slot)) {
                  nextOverflowSlot += 1;
                  slot = nextOverflowSlot;
                }
                partByNumber.set(slot, pt);
              });
              const predByNumber = new Map<number, typeof predeterminedList[number]>();
              predeterminedList.forEach(pt => {
                if (pt.part_number) predByNumber.set(pt.part_number, pt);
              });

              const mapSummary = resolveMapSummaryForBundle(group.bundle_id, group.bundle_name);
              const liveMapSummary = mpMatches ? multipartState.bundle_map_summary : undefined;
              const liveTotals = mpMatches ? multipartState.bundle_totals : undefined;

              const effectiveTotalParts = Math.max(
                expectedTotal,
                nextOverflowSlot,
                partByNumber.size,
                Number(liveMapSummary?.total_parts || mapSummary?.total_parts || 0)
              );
              const allPartNums = Array.from(
                new Set<number>([
                  ...Array.from(partByNumber.keys()),
                  ...Array.from(predByNumber.keys()),
                  ...Array.from({ length: effectiveTotalParts }, (_, i) => i + 1),
                ])
              ).sort((a, b) => a - b);

              // Aggregate authoritative project-level metrics from _map.md / parts
              const partsSumFiles = allPartNums.reduce((acc, pno) => {
                const pt = partByNumber.get(pno);
                const pred = predByNumber.get(pno);
                const cnt =
                  pt?.files_in_part ||
                  pt?.declared_files_in_part ||
                  pt?.codescan_index?.length ||
                  pred?.files_in_part ||
                  pred?.codescan_index?.length ||
                  0;
                return acc + cnt;
              }, 0);
              const partsSumLines = allPartNums.reduce((acc, pno) => {
                const pt = partByNumber.get(pno);
                const pred = predByNumber.get(pno);
                return acc + (pt?.declared_lines || pt?.declared_part_lines || pred?.declared_lines || 0);
              }, 0);
              const partsSumBytes = allPartNums.reduce((acc, pno) => {
                const pt = partByNumber.get(pno);
                const pred = predByNumber.get(pno);
                const b =
                  pt?.part_size_bytes ||
                  pt?.declared_part_size_bytes ||
                  pred?.part_size_bytes ||
                  Math.round(((pt?.part_size_kb || pt?.declared_part_size_kb || pred?.part_size_kb || 0) as number) * 1024);
                return acc + b;
              }, 0);

              const totalProjFiles = Math.max(
                Number(liveMapSummary?.total_project_files || 0),
                Number(liveTotals?.total_project_files || 0),
                Number(mapSummary?.total_project_files || 0),
                partsSumFiles
              );
              const totalProjLines =
                Number(liveMapSummary?.total_bundle_lines || liveMapSummary?.total_lines || 0) ||
                Number(liveTotals?.total_bundle_lines || 0) ||
                Number(mapSummary?.total_lines || 0) ||
                partsSumLines ||
                group.total_lines;
              const totalProjSizeBytes =
                Number(liveMapSummary?.total_bundle_size_bytes || liveMapSummary?.total_size_bytes || 0) ||
                Number(liveTotals?.total_bundle_size_bytes || 0) ||
                Number(mapSummary?.total_size_bytes || 0) ||
                partsSumBytes;
              const totalProjSizeShort = formatBundleSizeShort(
                totalProjSizeBytes,
                Number(liveTotals?.total_bundle_size_kb || 0)
              );

              const mapFileName =
                String(
                  liveMapSummary?.map_file_name ||
                    (mpMatches ? multipartState.map_file_name : '') ||
                    mapSummary?.map_file_name ||
                    group.parts.find(p => p.part_header?.map_file_name)?.part_header?.map_file_name ||
                    deriveDefaultMapFilename(group.bundle_name)
                );
              const mapSizeKb =
                Number(liveMapSummary?.map_size_kb || 0) ||
                Number(liveTotals?.map_size_kb || 0) ||
                Number(mapSummary?.map_size_kb || 0);
              const mapSizeBytes =
                Number(liveMapSummary?.map_size_bytes || 0) ||
                Number(liveTotals?.map_size_bytes || 0) ||
                Number(mapSummary?.map_size_bytes || 0);
              const mapSizeLabel = formatSizeKbLabel(mapSizeKb, mapSizeBytes);
              const mapFramesCount = Math.max(
                Number(liveMapSummary?.map_frames_captured || 0),
                Number(liveTotals?.map_frames_captured || 0),
                Number(mapSummary?.map_frames_captured || 0)
              );
              const isMapSelected = selectedBundleMap?.bundleId === group.bundle_id;

              return (
                <div
                  key={group.bundle_id}
                  className={`sidebar-bundle-card ${group.is_active ? 'active' : ''} ${isExpanded ? 'expanded' : ''}`}
                  data-testid="project-bundle-card"
                  data-bundle-id={group.bundle_id}
                >
                  {/* Project / Bundle Header (Matches uploaded screenshot) */}
                  <div
                    className="bundle-card-header"
                    data-testid="bundle-card-header"
                    onClick={e => onToggleBundleExpanded(group.bundle_id, e)}
                  >
                    <div className="bundle-card-top-row">
                      <div className="bundle-card-identity">
                        <button
                          type="button"
                          className="bundle-expand-chevron-btn"
                          data-testid="bundle-toggle-parts-btn"
                          onClick={e => onToggleBundleExpanded(group.bundle_id, e)}
                          title={isExpanded ? 'Collapse project parts' : `Expand ${allPartNums.length} part(s) & _map.md`}
                          aria-label={isExpanded ? `Collapse ${group.bundle_name}` : `Expand ${group.bundle_name}`}
                        >
                          {isExpanded ? (
                            <ChevronDown size={14} color="#94a3b8" />
                          ) : (
                            <ChevronRight size={14} color="#94a3b8" />
                          )}
                        </button>
                        <FolderOpen size={15} color="#a78bfa" style={{ flexShrink: 0 }} />
                        <span className="bundle-card-title" title={group.bundle_name}>
                          {group.bundle_name}
                        </span>
                        <span className="bundle-parts-count-circle" data-testid="bundle-parts-count" title={`${allPartNums.length} part(s)`}>
                          {allPartNums.length}
                        </span>
                        {totalProjSizeShort && (
                          <span className="bundle-size-compact" title={`Total bundle size: ${totalProjSizeShort}`}>
                            {totalProjSizeShort}
                          </span>
                        )}
                      </div>

                      <div className="bundle-card-controls" onClick={e => e.stopPropagation()}>
                        <div className="sidebar-action-pill-group">
                          <button
                            type="button"
                            className="sidebar-pill-group-btn"
                            data-testid="bundle-md-export-btn"
                            onClick={() => onExportBundleMarkdown(group.bundle_id, group.bundle_name)}
                            disabled={isExportingMarkdown}
                            title={`Download Combined Bundle Markdown (.md) • Downloaded ${group.markdown_download_count} time(s)`}
                          >
                            <Download size={10} />
                            <span>MD</span>
                            {group.markdown_download_count > 0 && (
                              <span className="mini-dl-badge" data-testid="bundle-md-download-count">
                                {group.markdown_download_count}
                              </span>
                            )}
                          </button>
                          <button
                            type="button"
                            className="sidebar-pill-group-btn"
                            data-testid="bundle-zip-export-btn"
                            onClick={() => onExportBundle(group.bundle_id, group.bundle_name)}
                            disabled={isExportingProject}
                            title={`Export Full Bundle Archive (.zip) • Downloaded ${group.project_download_count} time(s)`}
                          >
                            <span>ZIP</span>
                            {group.project_download_count > 0 && (
                              <span className="mini-dl-badge" data-testid="bundle-zip-download-count">
                                {group.project_download_count}
                              </span>
                            )}
                          </button>
                        </div>
                        <button
                          type="button"
                          className="sidebar-trash-btn"
                          data-testid="bundle-delete-btn"
                          onClick={() =>
                            onDeleteBundle(
                              group.bundle_id,
                              group.bundle_name,
                              group.parts.map(pt => pt.id)
                            )
                          }
                          title={`Delete entire bundle "${group.bundle_name}" (${group.total_parts_count} parts)`}
                        >
                          <Trash2 size={13} />
                        </button>
                      </div>
                    </div>

                    {/* Crisp Emerald Subtitle: `98,696 TLC • 376f` */}
                    <div className="bundle-card-tlc-row" data-testid="bundle-card-tlc-row">
                      <span className="bundle-tlc-value">
                        {totalProjLines.toLocaleString()} TLC
                      </span>
                      <span className="bundle-tlc-sep">•</span>
                      <span className="bundle-files-value">
                        {totalProjFiles > 0 ? `${totalProjFiles.toLocaleString()}f` : `${group.total_frames} img`}
                      </span>
                      {group.total_frames > 0 && totalProjFiles > 0 && (
                        <>
                          <span className="bundle-tlc-sep">•</span>
                          <span className="bundle-captures-muted">{group.total_frames.toLocaleString()} cap</span>
                        </>
                      )}
                    </div>
                  </div>

                  {/* Expanded Body: Amber `_map.md` Selection Card + Parts List */}
                  {isExpanded && (
                    <div className="bundle-expanded-body">
                      {/* Amber `_map.md` File Card (Clicking displays Image Captures + OCR Map + Recreated map.json!) */}
                      <div
                        role="button"
                        tabIndex={0}
                        className={`sidebar-map-file-card ${isMapSelected ? 'selected' : ''}`}
                        data-testid="bundle-map-card"
                        data-bundle-id={group.bundle_id}
                        data-selected={isMapSelected ? 'true' : 'false'}
                        onClick={e => {
                          e.stopPropagation();
                          onSelectBundleMap({
                            bundleId: group.bundle_id,
                            bundleName: group.bundle_name,
                            mapFileName,
                          });
                        }}
                        onKeyDown={e => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            onSelectBundleMap({
                              bundleId: group.bundle_id,
                              bundleName: group.bundle_name,
                              mapFileName,
                            });
                          }
                        }}
                        title={`Inspect ${mapFileName}: View captured images, stitched OCR map, and recreated map.json`}
                      >
                        <div className="sidebar-map-card-top">
                          <Layers size={14} color="#eab308" style={{ flexShrink: 0 }} />
                          <span className="sidebar-map-badge">MAP</span>
                          <span className="sidebar-map-filename" title={mapFileName}>
                            {mapFileName}
                          </span>
                          {isMapSelected && <span className="sidebar-map-selected-dot" />}
                        </div>
                        <div className="sidebar-map-meta-pill" data-testid="bundle-map-meta-pill">
                          Files: {totalProjFiles.toLocaleString()}, Lines: {totalProjLines.toLocaleString()}
                          {mapSizeLabel ? `, Map: ${mapSizeLabel}` : ''}
                          {mapFramesCount > 0 ? ` • ${mapFramesCount}F` : ''}
                        </div>
                      </div>

                      {/* Parts List (`_part1.md .. _partN.md`) */}
                      <div className="bundle-parts-drawer" data-testid="bundle-parts-drawer">
                        {allPartNums.map(partNum => {
                          const part = partByNumber.get(partNum);
                          const predPt = predByNumber.get(partNum);
                          const partExpandKey = `bundle_${group.bundle_id}_part_${partNum}`;
                          const isPartFilesExpanded = expandedPartKeys.has(partExpandKey);

                          if (part) {
                            const isPartSelected = !isMapSelected && part.id === activeProject?.id;
                            const isPartActive = isPartSelected || (!isMapSelected && group.is_active && partNum === curActivePartNum);
                            const partFileLabel =
                              part.part_file_name ||
                              predPt?.file_name ||
                              (part.name.toLowerCase().endsWith('.md') ? part.name : `${part.name}.md`);
                            const partCaptures = part.frame_count ?? 0;
                            const partCapturedLines = part.total_lines ?? part.line_count ?? 0;
                            const partTargetLines = part.target_total_lines ?? 0;
                            const isCompletedPart =
                              !isPartActive &&
                              ((partTargetLines > 0 && partCapturedLines >= partTargetLines - 4) ||
                                (part.status === 'completed' && partTargetLines <= 0 && partCapturedLines > 0));
                            const isPausedPart =
                              !isPartActive && !isCompletedPart && (partCapturedLines > 0 || partCaptures > 0);

                            const telemetryMatchesPart =
                              part.id === activeProject?.id &&
                              (!(telemetry as any)?.codescan_index_project_id ||
                                (telemetry as any).codescan_index_project_id === part.id);
                            const dagP0Row =
                              dagP0PartsByNum[partNum] &&
                              (group.is_active ||
                                dagP0PartsByNum[partNum].project_id === part.id ||
                                dagP0PartsByNum[partNum].bundle_id === group.bundle_id)
                                ? dagP0PartsByNum[partNum]
                                : undefined;
                            const livePartIndex: CodescanIndexEntry[] =
                              (telemetryMatchesPart &&
                              Array.isArray((telemetry as any)?.codescan_index) &&
                              (telemetry as any).codescan_index.length > 0
                                ? (telemetry as any).codescan_index
                                : null) ||
                              (Array.isArray(part.codescan_index) && part.codescan_index.length > 0
                                ? part.codescan_index
                                : null) ||
                              (Array.isArray(predPt?.codescan_index) && predPt.codescan_index.length > 0
                                ? predPt.codescan_index
                                : null) ||
                              (Array.isArray(dagP0Row?.codescan_index) && dagP0Row.codescan_index.length > 0
                                ? dagP0Row.codescan_index
                                : null) ||
                              [];
                            const livePartIndexSummary =
                              (telemetryMatchesPart ? (telemetry as any)?.codescan_index_summary : undefined) ||
                              part.codescan_index_summary ||
                              predPt?.codescan_index_summary;

                            const filesInPart =
                              livePartIndex.length ||
                              part.files_in_part ||
                              part.declared_files_in_part ||
                              predPt?.files_in_part ||
                              dagP0Row?.files_in_part ||
                              0;
                            const declLines =
                              part.declared_lines ||
                              part.declared_part_lines ||
                              predPt?.declared_lines ||
                              dagP0Row?.declared_lines ||
                              partCapturedLines;
                            const declChars =
                              part.declared_chars ||
                              part.declared_part_chars ||
                              predPt?.declared_chars ||
                              dagP0Row?.declared_chars ||
                              0;
                            const partSizeStr = formatSizeKbLabel(
                              part.part_size_kb || part.declared_part_size_kb || predPt?.part_size_kb || dagP0Row?.part_size_kb,
                              part.part_size_bytes || part.declared_part_size_bytes || predPt?.part_size_bytes
                            );
                            const techStackBadge =
                              part.tech_stack_folder ||
                              predPt?.tech_stack_folder ||
                              stripTechStackSuffixUI(partFileLabel).techStack;

                            const statusDotClass = isPartActive
                              ? 'dot-active'
                              : isCompletedPart
                              ? 'dot-done'
                              : isPausedPart
                              ? 'dot-paused'
                              : 'dot-ready';

                            return (
                              <div
                                key={part.id}
                                className={`bundle-part-card ${isPartActive ? 'active' : ''} ${isPartFilesExpanded ? 'files-open' : ''}`}
                                data-testid="bundle-part-card"
                                data-part-id={part.id}
                                data-part-number={partNum}
                                onClick={() =>
                                  onActivateBundlePart(
                                    partNum,
                                    partFileLabel,
                                    group.bundle_id,
                                    group.bundle_name,
                                    effectiveTotalParts
                                  )
                                }
                                title={`Click to open ${partFileLabel} (Part ${partNum} of ${effectiveTotalParts})`}
                              >
                                <div className="sidebar-part-top-row">
                                  <div className="sidebar-part-left">
                                    <button
                                      type="button"
                                      className={`part-chevron-btn ${isPartFilesExpanded ? 'expanded' : ''}`}
                                      data-testid="part-files-chevron"
                                      data-part-number={partNum}
                                      data-expanded={isPartFilesExpanded ? 'true' : 'false'}
                                      onClick={e => onTogglePartExpanded(partExpandKey, e)}
                                      title={
                                        isPartFilesExpanded
                                          ? `Collapse Part ${partNum} files`
                                          : `Expand Part ${partNum} files (${filesInPart})`
                                      }
                                      aria-label={`Toggle files for Part ${partNum}`}
                                    >
                                      {isPartFilesExpanded ? (
                                        <ChevronDown size={13} />
                                      ) : (
                                        <ChevronRight size={13} />
                                      )}
                                    </button>
                                    <FileText
                                      size={14}
                                      color={isPartActive || isPartFilesExpanded ? '#a78bfa' : '#7c8aa5'}
                                      style={{ flexShrink: 0 }}
                                    />
                                    <span className="sidebar-part-filename" title={partFileLabel}>
                                      {partFileLabel}
                                    </span>
                                    {techStackBadge && (
                                      <span
                                        className="sidebar-tech-stack-pill"
                                        data-testid={`part-tech-stack-badge-${partNum}`}
                                        title={`Tech-stack folder: ${techStackBadge}`}
                                      >
                                        {techStackBadge}
                                      </span>
                                    )}
                                  </div>

                                  <div className="sidebar-part-right" onClick={e => e.stopPropagation()}>
                                    <button
                                      type="button"
                                      className="sidebar-part-mini-btn"
                                      onClick={() => onExportMarkdown(part.id, partFileLabel)}
                                      disabled={isExportingMarkdown}
                                      title={`Download ${partFileLabel}`}
                                    >
                                      <Download size={10} />
                                      <span>MD</span>
                                    </button>
                                    <button
                                      type="button"
                                      className="sidebar-part-mini-btn danger"
                                      onClick={() => onDeleteProject(part.id, part.name)}
                                      disabled={deletingProjectId === part.id}
                                      title={`Delete Part ${partNum}`}
                                    >
                                      <Trash2 size={10} />
                                    </button>
                                    <span
                                      className={`sidebar-part-status-dot ${statusDotClass}`}
                                      title={
                                        isPartActive
                                          ? 'Active part'
                                          : isCompletedPart
                                          ? 'Completed'
                                          : isPausedPart
                                          ? 'In progress / Paused'
                                          : 'Ready'
                                      }
                                    />
                                  </div>
                                </div>

                                {/* Rounded Single-Line Metadata Pill matching screenshot */}
                                <div className="sidebar-part-meta-pill" data-testid={`part-meta-pill-${partNum}`}>
                                  {(() => {
                                    const segs: string[] = [];
                                    if (filesInPart > 0) segs.push(`Files: ${filesInPart.toLocaleString()}`);
                                    if (declLines > 0) segs.push(`Lines: ${declLines.toLocaleString()}`);
                                    if (declChars > 0) segs.push(`Chars: ${declChars.toLocaleString()}`);
                                    if (partSizeStr) segs.push(`Size: ${partSizeStr}`);
                                    const metaStr = segs.length > 0 ? segs.join(', ') : `Part ${partNum} of ${effectiveTotalParts}`;
                                    return (
                                      <>
                                        <span title={metaStr}>{metaStr}</span>
                                        {partCaptures > 0 && (
                                          <span className="part-meta-captures-tag"> • {partCaptures} cap</span>
                                        )}
                                      </>
                                    );
                                  })()}
                                </div>

                                {isPartFilesExpanded && (
                                  <PartCodescanFilesList
                                    entries={livePartIndex}
                                    summary={livePartIndexSummary}
                                    partNumber={partNum}
                                    totalParts={effectiveTotalParts}
                                    projectId={part.id}
                                    isVerifying={verifyingCodescanProjectId === part.id}
                                    isLoadingValidation={loadingValidationProjectId === part.id}
                                    onVerifyNow={onVerifyPartCodescanIndex}
                                    partHeader={part.part_header || dagP0Row}
                                    directoryStructure={
                                      part.directory_structure ||
                                      predPt?.directory_structure ||
                                      dagP0Row?.directory_structure
                                    }
                                    p0Verification={
                                      part.p0_verification ||
                                      predPt?.p0_verification ||
                                      dagP0Row?.p0_verification
                                    }
                                    frameCount={part.frame_count ?? predPt?.frame_count}
                                    selectedFileKey={selectedFileKey}
                                    onSelectedFileKeyChange={setSelectedFileKey}
                                    onSelectFile={onSelectFile}
                                    onOpenFileInAnalyzer={onOpenFileInAnalyzer}
                                  />
                                )}
                              </div>
                            );
                          }

                          // Queued part discovered from `_map.md` (not yet opened in Phase II)
                          const queuedFileName = predPt?.file_name || `${group.bundle_name}_part${partNum}.md`;
                          const isQueuedActive =
                            !isMapSelected && ((group.is_active && partNum === curActivePartNum) || predPt?.status === 'scanning');
                          const queuedDagP0Row =
                            dagP0PartsByNum[partNum] &&
                            (group.is_active || dagP0PartsByNum[partNum].bundle_id === group.bundle_id)
                              ? dagP0PartsByNum[partNum]
                              : undefined;
                          const queuedIndexEntries: CodescanIndexEntry[] =
                            (Array.isArray(predPt?.codescan_index) && predPt.codescan_index.length > 0
                              ? predPt.codescan_index
                              : Array.isArray(queuedDagP0Row?.codescan_index)
                              ? queuedDagP0Row.codescan_index
                              : []);
                          const qFiles = predPt?.files_in_part || queuedDagP0Row?.files_in_part || queuedIndexEntries.length || 0;
                          const qLines = predPt?.declared_lines || queuedDagP0Row?.declared_lines || 0;
                          const qChars = predPt?.declared_chars || queuedDagP0Row?.declared_chars || 0;
                          const qSizeStr = formatSizeKbLabel(
                            predPt?.part_size_kb || queuedDagP0Row?.part_size_kb,
                            predPt?.part_size_bytes
                          );
                          const qTechStack =
                            predPt?.tech_stack_folder || stripTechStackSuffixUI(queuedFileName).techStack;

                          return (
                            <div
                              key={`queued_part_${partNum}`}
                              className={`bundle-part-card queued-part ${isQueuedActive ? 'active' : ''} ${isPartFilesExpanded ? 'files-open' : ''}`}
                              data-testid="bundle-queued-part-card"
                              data-part-number={partNum}
                              onClick={() =>
                                onActivateBundlePart(
                                  partNum,
                                  queuedFileName,
                                  group.bundle_id,
                                  group.bundle_name,
                                  effectiveTotalParts
                                )
                              }
                              title={`Click to activate Part ${partNum} (${queuedFileName})`}
                            >
                              <div className="sidebar-part-top-row">
                                <div className="sidebar-part-left">
                                  <button
                                    type="button"
                                    className={`part-chevron-btn ${isPartFilesExpanded ? 'expanded' : ''}`}
                                    data-testid="part-files-chevron"
                                    data-part-number={partNum}
                                    data-expanded={isPartFilesExpanded ? 'true' : 'false'}
                                    onClick={e => onTogglePartExpanded(partExpandKey, e)}
                                    title={
                                      isPartFilesExpanded
                                        ? `Collapse Part ${partNum} files`
                                        : `Expand Part ${partNum} mapped files (${qFiles})`
                                    }
                                    aria-label={`Toggle files for Part ${partNum}`}
                                  >
                                    {isPartFilesExpanded ? (
                                      <ChevronDown size={13} />
                                    ) : (
                                      <ChevronRight size={13} />
                                    )}
                                  </button>
                                  <FileText size={14} color={isQueuedActive ? '#a78bfa' : '#64748b'} style={{ flexShrink: 0 }} />
                                  <span className="sidebar-part-filename" title={queuedFileName}>
                                    {queuedFileName}
                                  </span>
                                  {qTechStack && (
                                    <span
                                      className="sidebar-tech-stack-pill"
                                      data-testid={`part-tech-stack-badge-${partNum}`}
                                    >
                                      {qTechStack}
                                    </span>
                                  )}
                                </div>
                                <span
                                  className={`sidebar-part-status-dot ${isQueuedActive ? 'dot-active' : 'dot-queued'}`}
                                  title={isQueuedActive ? 'Active' : 'Queued from _map.md'}
                                />
                              </div>

                              <div className="sidebar-part-meta-pill" data-testid={`part-meta-pill-${partNum}`}>
                                {(() => {
                                  const segs: string[] = [];
                                  if (qFiles > 0) segs.push(`Files: ${qFiles.toLocaleString()}`);
                                  if (qLines > 0) segs.push(`Lines: ${qLines.toLocaleString()}`);
                                  if (qChars > 0) segs.push(`Chars: ${qChars.toLocaleString()}`);
                                  if (qSizeStr) segs.push(`Size: ${qSizeStr}`);
                                  const metaStr = segs.length > 0 ? segs.join(', ') : `Part ${partNum} of ${effectiveTotalParts} • Queued`;
                                  return <span title={metaStr}>{metaStr}</span>;
                                })()}
                              </div>

                              {isPartFilesExpanded && (
                                <PartCodescanFilesList
                                  entries={queuedIndexEntries}
                                  summary={predPt?.codescan_index_summary}
                                  partNumber={partNum}
                                  totalParts={effectiveTotalParts}
                                  partHeader={queuedDagP0Row}
                                  directoryStructure={
                                    predPt?.directory_structure || queuedDagP0Row?.directory_structure
                                  }
                                  p0Verification={
                                    predPt?.p0_verification || queuedDagP0Row?.p0_verification
                                  }
                                  frameCount={predPt?.frame_count}
                                  selectedFileKey={selectedFileKey}
                                  onSelectedFileKeyChange={setSelectedFileKey}
                                  onSelectFile={onSelectFile}
                                  onOpenFileInAnalyzer={onOpenFileInAnalyzer}
                                />
                              )}
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}
                </div>
              );
            }

            // Single standalone project card (same cohesive dark-indigo aesthetic)
            const p = group.parts[0];
            const isSingleActive = !selectedBundleMap && p.id === activeProject?.id;
            const singleExpandKey = `single_${p.id}`;
            const isSingleFilesExpanded = expandedPartKeys.has(singleExpandKey);
            const telemetryMatchesSingle =
              p.id === activeProject?.id &&
              (!(telemetry as any)?.codescan_index_project_id ||
                (telemetry as any).codescan_index_project_id === p.id);
            const singleCodescanIndex: CodescanIndexEntry[] =
              (telemetryMatchesSingle &&
              Array.isArray((telemetry as any)?.codescan_index) &&
              (telemetry as any).codescan_index.length > 0
                ? (telemetry as any).codescan_index
                : null) || (Array.isArray(p.codescan_index) ? p.codescan_index : []);
            const singleCodescanSummary =
              (telemetryMatchesSingle ? (telemetry as any)?.codescan_index_summary : undefined) ||
              p.codescan_index_summary;
            const pLines = p.declared_lines || p.declared_part_lines || p.total_lines || p.line_count || 0;
            const pFiles = singleCodescanIndex.length || p.files_in_part || p.declared_files_in_part || 0;
            const pSizeShort = formatBundleSizeShort(p.part_size_bytes || p.declared_part_size_bytes, p.part_size_kb || p.declared_part_size_kb);
            const singleMapSummary = resolveMapSummaryForBundle(p.id, p.name);
            const isSingleMapSelected = selectedBundleMap?.bundleId === p.id;

            return (
              <div
                key={p.id}
                className={`sidebar-bundle-card sidebar-single-card ${isSingleActive ? 'active' : ''}`}
                data-testid="project-card"
                onClick={() => onSwitchProject(p.id)}
              >
                <div className="bundle-card-header">
                  <div className="bundle-card-top-row">
                    <div className="bundle-card-identity">
                      <button
                        type="button"
                        className={`part-chevron-btn ${isSingleFilesExpanded ? 'expanded' : ''}`}
                        data-testid="part-files-chevron"
                        data-part-number={p.part_number || 1}
                        data-expanded={isSingleFilesExpanded ? 'true' : 'false'}
                        onClick={e => onTogglePartExpanded(singleExpandKey, e)}
                        title={isSingleFilesExpanded ? 'Collapse files' : `Expand files (${pFiles})`}
                        aria-label={`Toggle files for ${p.name}`}
                      >
                        {isSingleFilesExpanded ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
                      </button>
                      <FolderOpen size={14} color={isSingleActive ? '#a78bfa' : '#7c8aa5'} style={{ flexShrink: 0 }} />
                      <span className="bundle-card-title" title={p.name}>
                        {p.name}
                      </span>
                      {pSizeShort && <span className="bundle-size-compact">{pSizeShort}</span>}
                    </div>
                    <div className="bundle-card-controls" onClick={e => e.stopPropagation()}>
                      <div className="sidebar-action-pill-group">
                        <button
                          type="button"
                          className="sidebar-pill-group-btn"
                          data-testid="project-md-export-btn"
                          onClick={() => onExportMarkdown(p.id, p.name)}
                          disabled={isExportingMarkdown}
                          title={`Download Markdown (.md) • Downloaded ${p.markdown_download_count ?? 0} time(s)`}
                        >
                          <Download size={10} />
                          <span>MD</span>
                          {(p.markdown_download_count ?? 0) > 0 && (
                            <span className="mini-dl-badge" data-testid="project-md-download-count">
                              {p.markdown_download_count}
                            </span>
                          )}
                        </button>
                        <button
                          type="button"
                          className="sidebar-pill-group-btn"
                          data-testid="project-zip-export-btn"
                          onClick={() => onExportProject(p.id, p.name)}
                          disabled={isExportingProject}
                          title={`Export Project Archive (.zip) • Downloaded ${p.project_download_count ?? 0} time(s)`}
                        >
                          <span>ZIP</span>
                          {(p.project_download_count ?? 0) > 0 && (
                            <span className="mini-dl-badge" data-testid="project-zip-download-count">
                              {p.project_download_count}
                            </span>
                          )}
                        </button>
                      </div>
                      <button
                        type="button"
                        className="sidebar-trash-btn"
                        data-testid="project-delete-btn"
                        onClick={() => onDeleteProject(p.id, p.name)}
                        disabled={deletingProjectId === p.id}
                        title="Delete project"
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </div>
                  <div className="bundle-card-tlc-row">
                    <span className="bundle-tlc-value">{pLines.toLocaleString()} TLC</span>
                    <span className="bundle-tlc-sep">•</span>
                    <span className="bundle-files-value">
                      {pFiles > 0 ? `${pFiles}f` : `${p.frame_count ?? 0} cap`}
                    </span>
                  </div>
                </div>

                {singleMapSummary && (
                  <div
                    role="button"
                    tabIndex={0}
                    className={`sidebar-map-file-card ${isSingleMapSelected ? 'selected' : ''}`}
                    data-testid="bundle-map-card"
                    data-bundle-id={p.id}
                    data-selected={isSingleMapSelected ? 'true' : 'false'}
                    onClick={e => {
                      e.stopPropagation();
                      onSelectBundleMap({
                        bundleId: p.id,
                        bundleName: p.name,
                        mapFileName: singleMapSummary.map_file_name,
                      });
                    }}
                  >
                    <div className="sidebar-map-card-top">
                      <Layers size={13} color="#eab308" style={{ flexShrink: 0 }} />
                      <span className="sidebar-map-badge">MAP</span>
                      <span className="sidebar-map-filename">{singleMapSummary.map_file_name}</span>
                    </div>
                    <div className="sidebar-map-meta-pill">
                      Files: {(singleMapSummary.total_project_files || pFiles).toLocaleString()}, Lines:{' '}
                      {(singleMapSummary.total_lines || pLines).toLocaleString()}
                      {singleMapSummary.map_size_kb ? `, Map: ${singleMapSummary.map_size_kb.toFixed(1)} KB` : ''}
                    </div>
                  </div>
                )}

                {isSingleFilesExpanded && (
                  <PartCodescanFilesList
                    entries={singleCodescanIndex}
                    summary={singleCodescanSummary}
                    partNumber={p.part_number || 1}
                    totalParts={p.total_parts || 1}
                    projectId={p.id}
                    isVerifying={verifyingCodescanProjectId === p.id}
                    isLoadingValidation={loadingValidationProjectId === p.id}
                    onVerifyNow={onVerifyPartCodescanIndex}
                    partHeader={p.part_header}
                    directoryStructure={p.directory_structure}
                    p0Verification={p.p0_verification}
                    frameCount={p.frame_count}
                    selectedFileKey={selectedFileKey}
                    onSelectedFileKeyChange={setSelectedFileKey}
                    onSelectFile={onSelectFile}
                    onOpenFileInAnalyzer={onOpenFileInAnalyzer}
                  />
                )}
              </div>
            );
          })
        )}
      </div>
    </aside>
  );
};
