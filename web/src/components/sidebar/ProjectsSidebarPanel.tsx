import React, { useEffect, useRef, useState } from 'react';
import {
  Activity,
  Camera,
  ChevronDown,
  ChevronRight,
  Download,
  FileCheck2,
  FileText,
  FolderKanban,
  FolderOpen,
  Layers,
  MoreHorizontal,
  PanelLeftClose,
  Plus,
  Trash2,
  Upload,
} from 'lucide-react';
import type { LeftDrawerKind } from '../common/ContextualSideSheet';
import type {
  AlignmentData,
  BundleMapSummary,
  CodescanIndexEntry,
  CodescanIndexSummary,
  DirectoryStructureData,
  FrameData,
  MultipartBundleState,
  P0PartVerificationData,
  ProjectBundleGroup,
  ProjectData,
} from '../../types';
import { PartCodescanFilesList } from './PartCodescanFilesList';
import { ProjectHierarchyProgressPanel } from './ProjectHierarchyProgressPanel';
import { buildFrameThumbnailUrl } from '../frames/LazyFrameCard';
import { formatBytesCompact, formatSizeKb } from '../../utils/formatters';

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
  isDeletingAllProjects?: boolean;
  verifyingCodescanProjectId: string | null;
  loadingValidationProjectId?: string | null;
  isCaptureLoopRunning?: boolean;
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
  onDeleteAllSessionProjects?: () => void;
  onVerifyPartCodescanIndex: (projectId: string, e?: React.MouseEvent) => void;
  onToggleSkipFile?: (opts: {
    projectId?: string;
    bundleId?: string;
    partNumber: number;
    entry: CodescanIndexEntry;
    skipped: boolean;
  }) => void;
  onSelectFile?: (entry: CodescanIndexEntry, partProjectId?: string, partNumber?: number) => void;
  onOpenFileInAnalyzer?: (entry: CodescanIndexEntry, partProjectId?: string, partNumber?: number) => void;
  // Left Pull-Out Drawers (slide out from under this Left Sidebar; all Full-Screen maximizable)
  activeLeftDrawer?: LeftDrawerKind | null;
  onToggleLeftDrawer?: (kind: LeftDrawerKind) => void;
  hasInspectedFileAudit?: boolean;
  hasActiveBundleMap?: boolean;
  // Consolidated nested frames support (frames nested under each file + part-only frames under the part)
  apiBase?: string;
  activePartFrames?: FrameData[];
  liveMapFrames?: FrameData[];
  selectedFrameId?: string | null;
  reprocessingFrameId?: string | null;
  deletingFrameId?: string | null;
  sequentialRescanStatus?: {
    is_running: boolean;
    current_index: number;
    total_frames: number;
    status_message?: string;
  };
  onSelectFrame?: (frame: FrameData) => void;
  onDoubleClickFrame?: (frame: FrameData, e: React.MouseEvent) => void;
  onOpenFrameTrace?: (fid: string, e: React.MouseEvent) => void;
  onReprocessFrame?: (fid: string, e: React.MouseEvent) => void;
  onDeleteFrame?: (fid: string, e: React.MouseEvent) => void;
  onStartSequentialRescan?: () => void;
  onCancelSequentialRescan?: () => void;
  onOpenFramesReport?: () => void;
  onReprocessAllFailed?: () => void;
  doesMultipartMatchBundleUI: (name?: string | null, bundleId?: string | null) => boolean;
  normalizeBundleStemUI: (raw?: string | null) => string;
  bundleStemsMatchUI: (a: string, b: string) => boolean;
  stripTechStackSuffixUI: (raw: string) => { parent: string; techStack: string };
}

function formatBundleSizeUltra(bytes?: number, kbFallback?: number): string {
  const effBytes = bytes && bytes > 0 ? bytes : Math.round((kbFallback || 0) * 1024);
  return formatBytesCompact(effBytes, { ultra: true, emptyIfZero: true });
}

function deriveDefaultMapFilename(bundleName: string): string {
  const clean = (bundleName || 'bundle').replace(/\.md$/i, '').replace(/_part\d+$/i, '').trim() || 'bundle';
  return clean.toLowerCase().endsWith('_map') ? `${clean}.md` : `${clean}_map.md`;
}

interface SidebarExportControlsProps {
  testIdPrefix: 'bundle' | 'project';
  mdCount: number;
  zipCount: number;
  isExportingMd: boolean;
  isExportingZip: boolean;
  isDeleting?: boolean;
  mdTitle: string;
  zipTitle: string;
  deleteTitle: string;
  onExportMd: () => void;
  onExportZip: () => void;
  onDelete: () => void;
}

const SidebarExportControls: React.FC<SidebarExportControlsProps> = ({
  testIdPrefix, mdCount, zipCount, isExportingMd, isExportingZip, isDeleting,
  mdTitle, zipTitle, deleteTitle, onExportMd, onExportZip, onDelete,
}) => (
  <div className="bundle-card-controls" onClick={(e) => e.stopPropagation()}>
    <div className="sidebar-action-pill-group">
      <button type="button" className="sidebar-pill-group-btn" data-testid={`${testIdPrefix}-md-export-btn`} onClick={onExportMd} disabled={isExportingMd} title={mdTitle}>
        <Download size={10} />
        <span>MD</span>
        {mdCount > 0 && <span className="mini-dl-badge" data-testid={`${testIdPrefix}-md-download-count`}>{mdCount}</span>}
      </button>
      <button type="button" className="sidebar-pill-group-btn" data-testid={`${testIdPrefix}-zip-export-btn`} onClick={onExportZip} disabled={isExportingZip} title={zipTitle}>
        <span>ZIP</span>
        {zipCount > 0 && <span className="mini-dl-badge" data-testid={`${testIdPrefix}-zip-download-count`}>{zipCount}</span>}
      </button>
    </div>
    <button type="button" className="sidebar-trash-btn" data-testid={`${testIdPrefix}-delete-btn`} onClick={onDelete} disabled={isDeleting} title={deleteTitle}>
      <Trash2 size={13} />
    </button>
  </div>
);

interface SidebarMapFileCardProps {
  bundleId: string;
  bundleName: string;
  mapFileName: string;
  isSelected: boolean;
  totalFiles: number;
  totalLines: number;
  mapSizeLabel: string;
  mapFramesCount?: number;
  apiBase?: string;
  mapFrames?: FrameData[];
  selectedFrameId?: string | null;
  onSelectFrame?: (frame: FrameData) => void;
  onSelect: (sel: SelectedBundleMapTarget) => void;
}

const SidebarMapFileCard: React.FC<SidebarMapFileCardProps> = ({
  bundleId, bundleName, mapFileName, isSelected, totalFiles, totalLines, mapSizeLabel, mapFramesCount = 0,
  apiBase, mapFrames = [], selectedFrameId, onSelectFrame, onSelect,
}) => {
  const [mapFramesOpen, setMapFramesOpen] = useState(false);
  const triggerSelect = () => onSelect({ bundleId, bundleName, mapFileName });
  const effectiveMapFramesCount = Math.max(mapFramesCount, mapFrames.length);
  return (
    <div className="sidebar-map-file-wrap">
      <div
        role="button"
        tabIndex={0}
        className={`sidebar-map-file-card ${isSelected ? 'selected' : ''}`}
        data-testid="bundle-map-card"
        data-bundle-id={bundleId}
        data-selected={isSelected ? 'true' : 'false'}
        onClick={(e) => { e.stopPropagation(); triggerSelect(); }}
        onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); triggerSelect(); } }}
        title={`Inspect ${mapFileName}: View captured images, stitched OCR map, and recreated map.json`}
      >
        <div className="sidebar-map-card-top">
          <Layers size={14} color="#eab308" style={{ flexShrink: 0 }} />
          <span className="sidebar-map-badge">MAP</span>
          <span className="sidebar-map-filename" title={mapFileName}>{mapFileName}</span>
          {mapFrames.length > 0 && (
            <button
              type="button"
              className={`file-frames-nest-pill ${mapFramesOpen ? 'open' : ''}`}
              data-testid="map-frames-toggle-btn"
              onClick={(e) => { e.stopPropagation(); setMapFramesOpen((v) => !v); }}
              title={`${mapFramesOpen ? 'Hide' : 'Show'} ${mapFrames.length} captured _map.md frame(s)`}
            >
              <Camera size={9} />
              <span>{mapFrames.length}</span>
            </button>
          )}
          {isSelected && <span className="sidebar-map-selected-dot" />}
        </div>
        <div className="sidebar-map-meta-pill" data-testid="bundle-map-meta-pill">
          Files: {totalFiles.toLocaleString()}, Lines: {totalLines.toLocaleString()}
          {mapSizeLabel ? `, Map: ${mapSizeLabel}` : ''}
          {effectiveMapFramesCount > 0 ? ` • ${effectiveMapFramesCount}F` : ''}
        </div>
      </div>
      {mapFramesOpen && mapFrames.length > 0 && (
        <div className="sidebar-nested-frames-list part-level" data-testid="map-nested-frames-list" onClick={(e) => e.stopPropagation()}>
          {mapFrames.map((frame, idx) => {
            const pageNum = frame.page_index || idx + 1;
            const thumbSrc = frame.thumbnail_url
              ? (frame.thumbnail_url.startsWith('http') ? frame.thumbnail_url : `${apiBase || ''}${frame.thumbnail_url}`)
              : apiBase
                ? buildFrameThumbnailUrl(apiBase, frame.frame_id)
                : '';
            const isFrameSelected = Boolean(selectedFrameId && selectedFrameId === frame.frame_id);
            return (
              <div
                key={frame.frame_id}
                role="button"
                tabIndex={0}
                className={`sidebar-nested-frame-item ${isFrameSelected ? 'active' : ''}`}
                onClick={(e) => {
                  e.stopPropagation();
                  if (onSelectFrame) onSelectFrame(frame);
                  else triggerSelect();
                }}
                onDoubleClick={(e) => { e.stopPropagation(); triggerSelect(); }}
                title={`Map Frame Pg ${pageNum} (Ln ${frame.top_line}→${frame.bottom_line}) • Double-click for Map Inspector`}
              >
                {thumbSrc && (
                  <img
                    src={thumbSrc}
                    alt={`Map Pg ${pageNum}`}
                    className="sidebar-nested-frame-thumb"
                    loading="lazy"
                  />
                )}
                <div className="sidebar-nested-frame-info">
                  <div className="sidebar-nested-frame-top">
                    <span className="sidebar-nested-frame-pg">Map Pg {pageNum}</span>
                    <span className="sidebar-nested-frame-lines">
                      {frame.top_line > 0 ? `L${frame.top_line}→${frame.bottom_line}` : 'Map'}
                    </span>
                  </div>
                  <div className="sidebar-nested-frame-sub">
                    <span className="sidebar-nested-frame-status ok">_map.md</span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

interface PartMetaPillProps {
  partNumber: number;
  filesCount: number;
  linesCount: number;
  charsCount: number;
  sizeStr: string;
  capturesCount?: number;
  fallbackText: string;
}

const PartMetaPill: React.FC<PartMetaPillProps> = ({
  partNumber, filesCount, linesCount, charsCount, sizeStr, capturesCount = 0, fallbackText,
}) => {
  const segs: string[] = [];
  if (filesCount > 0) segs.push(`Files: ${filesCount.toLocaleString()}`);
  if (linesCount > 0) segs.push(`Lines: ${linesCount.toLocaleString()}`);
  if (charsCount > 0) segs.push(`Chars: ${charsCount.toLocaleString()}`);
  if (sizeStr) segs.push(`Size: ${sizeStr}`);
  const metaStr = segs.length > 0 ? segs.join(', ') : fallbackText;

  return (
    <div className="sidebar-part-meta-pill" data-testid={`part-meta-pill-${partNumber}`}>
      <span title={metaStr}>{metaStr}</span>
      {capturesCount > 0 && <span className="part-meta-captures-tag"> • {capturesCount} cap</span>}
    </div>
  );
};

interface BundlePartCardProps {
  isQueued: boolean;
  bundleId?: string;
  partNumber: number;
  totalParts: number;
  partId?: string;
  fileName: string;
  techStackBadge?: string;
  isActive: boolean;
  isCapturingPart?: boolean;
  activeCaptureLine?: number;
  activeCaptureFilePath?: string;
  isExpanded: boolean;
  statusDotClass: string;
  statusTitle: string;
  filesCount: number;
  linesCount: number;
  charsCount: number;
  sizeStr: string;
  capturesCount?: number;
  isExportingMarkdown?: boolean;
  isDeleting?: boolean;
  onActivate: () => void;
  onToggleExpand: (e: React.MouseEvent) => void;
  onExportMd?: () => void;
  onDelete?: () => void;
  entries: CodescanIndexEntry[];
  summary?: CodescanIndexSummary;
  isVerifying?: boolean;
  isLoadingValidation?: boolean;
  onVerifyNow?: (projectId: string, e: React.MouseEvent) => void;
  onToggleSkipFile?: (opts: {
    projectId?: string;
    bundleId?: string;
    partNumber: number;
    entry: CodescanIndexEntry;
    skipped: boolean;
  }) => void;
  partHeader?: Record<string, any> | null;
  directoryStructure?: DirectoryStructureData | null;
  p0Verification?: P0PartVerificationData | null;
  frameCount?: number;
  selectedFileKey: string | null;
  onSelectedFileKeyChange: (k: string | null) => void;
  onSelectFile?: (entry: CodescanIndexEntry, partProjectId?: string, partNumber?: number) => void;
  onOpenFileInAnalyzer?: (entry: CodescanIndexEntry, partProjectId?: string, partNumber?: number) => void;
  // Left Pull-Out Drawers (slide out from under this Left Sidebar; all Full-Screen maximizable)
  activeLeftDrawer?: LeftDrawerKind | null;
  onToggleLeftDrawer?: (kind: LeftDrawerKind) => void;
  hasInspectedFileAudit?: boolean;
  hasActiveBundleMap?: boolean;
  // Nested Frames props
  apiBase?: string;
  partFrames?: FrameData[];
  selectedFrameId?: string | null;
  reprocessingFrameId?: string | null;
  deletingFrameId?: string | null;
  sequentialRescanStatus?: {
    is_running: boolean;
    current_index: number;
    total_frames: number;
    status_message?: string;
  };
  onSelectFrame?: (frame: FrameData) => void;
  onDoubleClickFrame?: (frame: FrameData, e: React.MouseEvent) => void;
  onOpenFrameTrace?: (fid: string, e: React.MouseEvent) => void;
  onReprocessFrame?: (fid: string, e: React.MouseEvent) => void;
  onDeleteFrame?: (fid: string, e: React.MouseEvent) => void;
  onStartSequentialRescan?: () => void;
  onCancelSequentialRescan?: () => void;
  onOpenFramesReport?: () => void;
  onReprocessAllFailed?: () => void;
}

const BundlePartCard: React.FC<BundlePartCardProps> = ({
  isQueued, bundleId, partNumber, totalParts, partId, fileName, techStackBadge,
  isActive, isCapturingPart = false, activeCaptureLine = 0, activeCaptureFilePath = '', isExpanded, statusDotClass, statusTitle,
  filesCount, linesCount, charsCount, sizeStr, capturesCount = 0,
  isExportingMarkdown, isDeleting, onActivate, onToggleExpand, onExportMd, onDelete,
  entries, summary, isVerifying, isLoadingValidation, onVerifyNow, onToggleSkipFile,
  partHeader, directoryStructure, p0Verification, frameCount,
  selectedFileKey, onSelectedFileKeyChange, onSelectFile, onOpenFileInAnalyzer,
  apiBase, partFrames, selectedFrameId, reprocessingFrameId, deletingFrameId, sequentialRescanStatus,
  onSelectFrame, onDoubleClickFrame, onOpenFrameTrace, onReprocessFrame, onDeleteFrame,
  onStartSequentialRescan, onCancelSequentialRescan, onOpenFramesReport, onReprocessAllFailed,
}) => (
  <div
    className={`bundle-part-card ${isQueued ? 'queued-part' : ''} ${isActive ? 'active' : ''} ${isExpanded ? 'files-open' : ''}`}
    data-testid={isQueued ? 'bundle-queued-part-card' : 'bundle-part-card'}
    data-part-id={partId}
    data-part-number={partNumber}
    onClick={onActivate}
    title={isQueued ? `Click to activate Part ${partNumber} (${fileName})` : `Click to open ${fileName} (Part ${partNumber} of ${totalParts})`}
  >
    <div className="sidebar-part-top-row">
      <div className="sidebar-part-left">
        <button
          type="button"
          className={`part-chevron-btn ${isExpanded ? 'expanded' : ''}`}
          data-testid="part-files-chevron"
          data-part-number={partNumber}
          data-expanded={isExpanded ? 'true' : 'false'}
          onClick={onToggleExpand}
          title={isExpanded ? `Collapse Part ${partNumber} files` : `Expand Part ${partNumber} ${isQueued ? 'mapped ' : ''}files (${filesCount})`}
          aria-label={`Toggle files for Part ${partNumber}`}
        >
          {isExpanded ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
        </button>
        <FileText size={14} color={isActive || (!isQueued && isExpanded) ? '#a78bfa' : isQueued ? '#64748b' : '#7c8aa5'} style={{ flexShrink: 0 }} />
        <span className="sidebar-part-filename" title={fileName}>{fileName}</span>
        {techStackBadge && (
          <span className="sidebar-tech-stack-pill" data-testid={`part-tech-stack-badge-${partNumber}`} title={`Tech-stack folder: ${techStackBadge}`}>
            {techStackBadge}
          </span>
        )}
      </div>

      {isQueued ? (
        <span className={`sidebar-part-status-dot ${statusDotClass}`} title={statusTitle} />
      ) : (
        <div className="sidebar-part-right" onClick={(e) => e.stopPropagation()}>
          {onExportMd && (
            <button type="button" className="sidebar-part-mini-btn" onClick={onExportMd} disabled={isExportingMarkdown} title={`Download ${fileName}`}>
              <Download size={10} /><span>MD</span>
            </button>
          )}
          {onDelete && (
            <button type="button" className="sidebar-part-mini-btn danger" onClick={onDelete} disabled={isDeleting} title={`Delete Part ${partNumber}`}>
              <Trash2 size={10} />
            </button>
          )}
          <span className={`sidebar-part-status-dot ${statusDotClass}`} title={statusTitle} />
        </div>
      )}
    </div>

    <PartMetaPill
      partNumber={partNumber}
      filesCount={filesCount}
      linesCount={linesCount}
      charsCount={charsCount}
      sizeStr={sizeStr}
      capturesCount={isQueued ? 0 : capturesCount}
      fallbackText={`Part ${partNumber} of ${totalParts}${isQueued ? ' • Queued' : ''}`}
    />

    {isExpanded && (
      <PartCodescanFilesList
        entries={entries}
        summary={summary}
        partNumber={partNumber}
        totalParts={totalParts}
        projectId={partId}
        bundleId={bundleId}
        isActivePart={isActive}
        isCapturingPart={isCapturingPart}
        activeCaptureLine={activeCaptureLine}
        activeCaptureFilePath={activeCaptureFilePath}
        isVerifying={isVerifying}
        isLoadingValidation={isLoadingValidation}
        onVerifyNow={onVerifyNow}
        onToggleSkipFile={onToggleSkipFile}
        partHeader={partHeader}
        directoryStructure={directoryStructure}
        p0Verification={p0Verification}
        frameCount={frameCount}
        selectedFileKey={selectedFileKey}
        onSelectedFileKeyChange={onSelectedFileKeyChange}
        onSelectFile={onSelectFile}
        onOpenFileInAnalyzer={onOpenFileInAnalyzer}
        apiBase={apiBase}
        partFrames={partFrames}
        selectedFrameId={selectedFrameId}
        reprocessingFrameId={reprocessingFrameId}
        deletingFrameId={deletingFrameId}
        sequentialRescanStatus={sequentialRescanStatus}
        onSelectFrame={onSelectFrame}
        onDoubleClickFrame={onDoubleClickFrame}
        onOpenFrameTrace={onOpenFrameTrace}
        onReprocessFrame={onReprocessFrame}
        onDeleteFrame={onDeleteFrame}
        onStartSequentialRescan={onStartSequentialRescan}
        onCancelSequentialRescan={onCancelSequentialRescan}
        onOpenFramesReport={onOpenFramesReport}
        onReprocessAllFailed={onReprocessAllFailed}
      />
    )}
  </div>
);

export const ProjectsSidebarPanel: React.FC<ProjectsSidebarPanelProps> = ({
  projectGroups, activeProject, multipartState, alignmentData, telemetry,
  bundleMapSummaries, dagP0PartsByNum, expandedBundleIds, expandedPartKeys, selectedBundleMap,
  isImportingProject, isExportingMarkdown, isExportingProject, isScanningFolderBundle,
  isAutoCreatingProject = false, deletingProjectId, isDeletingAllProjects = false, verifyingCodescanProjectId, loadingValidationProjectId = null,
  isCaptureLoopRunning = false,
  onCollapseSidebar, onOpenNewProject, onTriggerImport, onBundleDetect, onToggleAutoChain,
  onToggleBundleExpanded, onTogglePartExpanded, onSelectBundleMap, onActivateBundlePart,
  onSwitchProject, onExportMarkdown, onExportBundleMarkdown, onExportProject, onExportBundle,
  onDeleteProject, onDeleteBundle, onDeleteAllSessionProjects, onVerifyPartCodescanIndex, onToggleSkipFile, onSelectFile, onOpenFileInAnalyzer,
  activeLeftDrawer = null, onToggleLeftDrawer, hasInspectedFileAudit = false, hasActiveBundleMap = false,
  apiBase, activePartFrames = [], liveMapFrames = [], selectedFrameId, reprocessingFrameId, deletingFrameId, sequentialRescanStatus,
  onSelectFrame, onDoubleClickFrame, onOpenFrameTrace, onReprocessFrame, onDeleteFrame,
  onStartSequentialRescan, onCancelSequentialRescan, onOpenFramesReport, onReprocessAllFailed,
  doesMultipartMatchBundleUI, normalizeBundleStemUI, bundleStemsMatchUI, stripTechStackSuffixUI,
}) => {
  const [selectedFileKey, setSelectedFileKey] = useState<string | null>(null);
  const [showHierarchyProgress, setShowHierarchyProgress] = useState<boolean>(false);
  const [showMoreActions, setShowMoreActions] = useState<boolean>(false);
  const moreActionsRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!showMoreActions) return;
    const onDown = (ev: MouseEvent) => {
      if (moreActionsRef.current && !moreActionsRef.current.contains(ev.target as Node)) {
        setShowMoreActions(false);
      }
    };
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') setShowMoreActions(false);
    };
    document.addEventListener('mousedown', onDown);
    window.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      window.removeEventListener('keydown', onKey);
    };
  }, [showMoreActions]);

  const hierarchyRefreshSignal = `${projectGroups.length}:${activeProject?.id || ''}:${activeProject?.frame_count || 0}:${activeProject?.line_count || 0}:${(telemetry as any)?.current_page || 0}:${(telemetry as any)?.current_bottom_line || 0}`;

  const liveCaptureLine = Number(
    (telemetry as any)?.wrap_telemetry?.parent_line ||
      (telemetry as any)?.current_bottom_line ||
      (telemetry as any)?.current_top_line ||
      0
  );
  const liveCaptureFilePath = String(
    (telemetry as any)?.active_codescan_file?.normalized_path ||
      (telemetry as any)?.active_codescan_file?.path ||
      (telemetry as any)?.active_file_marker?.normalized_path ||
      (telemetry as any)?.active_file_marker?.path ||
      ''
  );
  const livePhaseStr = String((telemetry as any)?.phase || '').toUpperCase();
  const isActivelyCapturingAny = Boolean(
    isCaptureLoopRunning ||
      livePhaseStr.includes('CAPTURE') ||
      livePhaseStr.includes('PACING') ||
      livePhaseStr.includes('SCAN')
  );

  const resolveMapSummaryForBundle = (bundleId: string, bundleName: string): BundleMapSummary | undefined => {
    const targetStem = normalizeBundleStemUI(bundleName || bundleId);
    const mapFilenameMatchesBundle = (mfn?: string | null): boolean => {
      if (!mfn || !targetStem) return true;
      const mStem = normalizeBundleStemUI(String(mfn).replace(/\.(?:md|markdown|txt)$/i, '').replace(/[_\-\s]+map$/i, ''));
      return !mStem || bundleStemsMatchUI(mStem, targetStem);
    };
    const exact = bundleMapSummaries[bundleId];
    if (exact && mapFilenameMatchesBundle(exact.map_file_name)) return exact;
    return Object.values(bundleMapSummaries).find(
      (s) =>
        (s.bundle_id === bundleId || bundleStemsMatchUI(normalizeBundleStemUI(s.bundle_name || s.bundle_id), targetStem)) &&
        mapFilenameMatchesBundle(s.map_file_name)
    );
  };

  return (
    <aside className="projects-slideout-sidebar" data-testid="projects-slideout-sidebar">
      <div className="projects-sidebar-header">
        <div className="sidebar-header-top-row">
          <div className="sidebar-header-title-wrap">
            <FolderKanban size={13} color="#a78bfa" style={{ flexShrink: 0 }} />
            <span className="sidebar-header-title">PROJECTS &amp; FRAMES ({projectGroups.length})</span>
            {activePartFrames.length > 0 && (
              <span className="sidebar-header-frames-badge" data-testid="sidebar-consolidated-frames-count" title={`${activePartFrames.length} captured frame(s) nested under files & part`}>
                {activePartFrames.length}F
              </span>
            )}
          </div>
          <button type="button" className="sidebar-icon-btn" data-testid="toggle-projects-sidebar-btn" onClick={onCollapseSidebar} title="Collapse Projects & Frames Left Sidebar">
            <PanelLeftClose size={13} />
          </button>
        </div>

        <div className="sidebar-primary-actions-row">
          <button
            type="button"
            className="sidebar-pill-btn accent-emerald flex-fill"
            data-testid="sidebar-new-project-btn"
            onClick={onOpenNewProject}
            disabled={isAutoCreatingProject || isScanningFolderBundle}
            title="Auto-detect bundle name, create project, and run full DAG pipeline"
          >
            <Plus size={11} /><span>{isAutoCreatingProject ? 'Starting...' : 'New'}</span>
          </button>
          <button
            type="button"
            className="sidebar-pill-btn accent-cyan flex-fill"
            data-testid="sidebar-import-project-btn"
            onClick={onTriggerImport}
            disabled={isImportingProject}
            title="Import Project or Multi-Part Markdown Bundle (.zip)"
          >
            <Upload size={11} /><span>{isImportingProject ? '...' : 'Import'}</span>
          </button>

          <div className="sidebar-more-wrap" ref={moreActionsRef}>
            <button
              type="button"
              className={`sidebar-pill-btn sidebar-more-btn ${showMoreActions || showHierarchyProgress ? 'accent-cyan' : ''}`}
              data-testid="sidebar-more-actions-btn"
              onClick={() => setShowMoreActions((v) => !v)}
              title="More project actions: Detect Map, Progress Summary, Auto-Chain, Clear Session"
              aria-label="More project actions"
              aria-expanded={showMoreActions}
            >
              <MoreHorizontal size={13} />
            </button>

            {showMoreActions && (
              <div className="sidebar-more-popover" data-testid="sidebar-more-popover" role="menu">
                <button
                  type="button"
                  role="menuitem"
                  className="sidebar-more-item"
                  data-testid="scan-folder-bundle-btn"
                  disabled={isScanningFolderBundle}
                  onClick={() => { setShowMoreActions(false); onBundleDetect(); }}
                >
                  <Camera size={12} color="#38bdf8" />
                  <span>{isScanningFolderBundle ? 'Detecting Map...' : 'Detect Bundle Map'}</span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  className={`sidebar-more-item ${(onToggleLeftDrawer ? activeLeftDrawer === 'hierarchy_progress' : showHierarchyProgress) ? 'active' : ''}`}
                  data-testid="toggle-hierarchy-progress-btn"
                  onClick={() => {
                    if (onToggleLeftDrawer) onToggleLeftDrawer('hierarchy_progress');
                    else setShowHierarchyProgress((v) => !v);
                    setShowMoreActions(false);
                  }}
                >
                  <Activity size={12} color="#38bdf8" />
                  <span>{(onToggleLeftDrawer ? activeLeftDrawer === 'hierarchy_progress' : showHierarchyProgress) ? 'Close Progress Drawer' : 'Hierarchy Progress Drawer'}</span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  className="sidebar-more-item"
                  onClick={() => { onToggleAutoChain(!multipartState.auto_chain_enabled); setShowMoreActions(false); }}
                >
                  <Layers size={12} color={multipartState.auto_chain_enabled ? '#34d399' : '#94a3b8'} />
                  <span>Auto-Chain Parts: <strong>{multipartState.auto_chain_enabled ? 'ON' : 'OFF'}</strong></span>
                </button>
                {projectGroups.length > 0 && onDeleteAllSessionProjects && (
                  <>
                    <div className="sidebar-more-divider" />
                    <button
                      type="button"
                      role="menuitem"
                      className="sidebar-more-item danger"
                      data-testid="delete-all-session-projects-btn"
                      disabled={isDeletingAllProjects}
                      onClick={() => { setShowMoreActions(false); onDeleteAllSessionProjects(); }}
                    >
                      <Trash2 size={12} />
                      <span>{isDeletingAllProjects ? 'Clearing...' : 'Clear All Session Projects'}</span>
                    </button>
                  </>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Left Pull-Out Drawers Strip — drawers glide smoothly out from under this Left Sidebar */}
        {onToggleLeftDrawer && (
          <div className="left-drawer-quickbar" data-testid="left-drawer-quickbar" role="tablist" aria-label="Left Pull-Out Drawers">
            <button
              type="button"
              role="tab"
              aria-selected={activeLeftDrawer === 'file_audit'}
              className={`left-drawer-pill accent-emerald ${activeLeftDrawer === 'file_audit' ? 'active' : ''}`}
              data-testid="left-drawer-trigger-file-audit"
              onClick={() => onToggleLeftDrawer('file_audit')}
              title={hasInspectedFileAudit ? 'Pull out File Audit drawer (supports Full Screen)' : 'Pull out File Audit drawer — click any file to inspect its PNG & map attributes'}
            >
              <FileCheck2 size={11} />
              <span>Audit</span>
              <ChevronRight size={10} className="left-drawer-pill-caret" />
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeLeftDrawer === 'bundle_map'}
              disabled={!hasActiveBundleMap}
              className={`left-drawer-pill accent-amber ${activeLeftDrawer === 'bundle_map' ? 'active' : ''}`}
              data-testid="left-drawer-trigger-bundle-map"
              onClick={() => onToggleLeftDrawer('bundle_map')}
              title={hasActiveBundleMap ? 'Pull out Bundle _map.md Explorer drawer (supports Full Screen)' : 'No _map.md available for active project'}
            >
              <Layers size={11} />
              <span>Map</span>
              <ChevronRight size={10} className="left-drawer-pill-caret" />
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeLeftDrawer === 'hierarchy_progress'}
              className={`left-drawer-pill accent-cyan ${activeLeftDrawer === 'hierarchy_progress' ? 'active' : ''}`}
              data-testid="left-drawer-trigger-progress"
              onClick={() => onToggleLeftDrawer('hierarchy_progress')}
              title="Pull out Session -> Project -> Part -> File Progress drawer (supports Full Screen)"
            >
              <Activity size={11} />
              <span>Progress</span>
              <ChevronRight size={10} className="left-drawer-pill-caret" />
            </button>
          </div>
        )}
      </div>

      <div className="projects-sidebar-scroll" data-testid="projects-sidebar-list">
        {showHierarchyProgress && (
          <ProjectHierarchyProgressPanel
            refreshSignal={hierarchyRefreshSignal}
            projectsCount={projectGroups.length}
            onSelectProject={onSwitchProject}
          />
        )}
        {projectGroups.length === 0 ? (
          <div className="sidebar-empty-projects">
            No projects yet. Click <strong>Bundle &amp; Map Detect</strong> or <strong>New</strong> to start.
          </div>
        ) : (
          projectGroups.map((group) => {
            if (group.type === 'bundle') {
              const isExpanded = expandedBundleIds.has(group.bundle_id);
              const expectedTotal = Math.max(group.total_parts_count, group.expected_total_parts || group.total_parts_count);
              const mpMatches = group.is_active && doesMultipartMatchBundleUI(group.bundle_name, group.bundle_id);
              const predeterminedList =
                mpMatches && Array.isArray(multipartState.predetermined_parts)
                  ? Array.from(
                      multipartState.predetermined_parts
                        .filter((pt) => bundleStemsMatchUI(normalizeBundleStemUI(pt.base_prefix || pt.file_name), normalizeBundleStemUI(group.bundle_name || group.bundle_id)))
                        .reduce((acc, pt) => {
                          const pno = Number(pt.part_number || 0);
                          if (pno <= 0) return acc;
                          const prev = acc.get(pno);
                          if (!prev || (pt.header_verified && !prev.header_verified) || (pt.files_in_part || 0) > (prev.files_in_part || 0)) {
                            acc.set(pno, pt);
                          }
                          return acc;
                        }, new Map<number, NonNullable<MultipartBundleState['predetermined_parts']>[number]>())
                        .values()
                    ).sort((a, b) => (a.part_number || 0) - (b.part_number || 0))
                  : [];

              const selectedPartInBundle = group.parts.find((pt) => pt.id === activeProject?.id)?.part_number;
              const liveAlignFileName = group.is_active ? alignmentData.file_name || multipartState.active_file_name || '' : '';
              const liveAlignMatch = liveAlignFileName.match(/(?:part|pt)[_\-\s#]*(\d+)/i);
              const liveAlignPartNum = group.is_active
                ? alignmentData.part_number || (liveAlignMatch ? parseInt(liveAlignMatch[1], 10) : 0) || multipartState.current_part || 0
                : 0;
              const curActivePartNum = selectedPartInBundle || (group.is_active ? multipartState.current_part || liveAlignPartNum || 1 : 1);

              const partByNumber = new Map<number, ProjectData>();
              let nextOverflowSlot = Math.max(...group.parts.map((pt) => pt.part_number || 0), expectedTotal, 0);
              group.parts.forEach((pt, idx) => {
                let slot = pt.part_number || idx + 1;
                if (partByNumber.has(slot)) { nextOverflowSlot += 1; slot = nextOverflowSlot; }
                partByNumber.set(slot, pt);
              });
              const predByNumber = new Map<number, typeof predeterminedList[number]>();
              predeterminedList.forEach((pt) => { if (pt.part_number) predByNumber.set(pt.part_number, pt); });

              const mapSummary = resolveMapSummaryForBundle(group.bundle_id, group.bundle_name);
              const groupStem = normalizeBundleStemUI(group.bundle_name || group.bundle_id);
              const rawLiveMapSummary = mpMatches ? multipartState.bundle_map_summary : undefined;
              const liveMapSummary = (() => {
                if (!rawLiveMapSummary) return undefined;
                const candStem = normalizeBundleStemUI(
                  rawLiveMapSummary.bundle_name ||
                    rawLiveMapSummary.bundle_id ||
                    String(rawLiveMapSummary.map_file_name || '').replace(/\.(?:md|markdown|txt)$/i, '').replace(/[_\-\s]+map$/i, '')
                );
                if (candStem && groupStem && !bundleStemsMatchUI(candStem, groupStem)) return undefined;
                return rawLiveMapSummary;
              })();
              const liveTotals = mpMatches ? multipartState.bundle_totals : undefined;
              const safeMultipartMapFileName = (() => {
                if (!mpMatches || !multipartState.map_file_name) return '';
                const mStem = normalizeBundleStemUI(
                  String(multipartState.map_file_name).replace(/\.(?:md|markdown|txt)$/i, '').replace(/[_\-\s]+map$/i, '')
                );
                return !mStem || !groupStem || bundleStemsMatchUI(mStem, groupStem) ? multipartState.map_file_name : '';
              })();
              const effectiveTotalParts = Math.max(expectedTotal, nextOverflowSlot, partByNumber.size, Number(liveMapSummary?.total_parts || mapSummary?.total_parts || 0));
              const allPartNums = Array.from(
                new Set<number>([...partByNumber.keys(), ...predByNumber.keys(), ...Array.from({ length: effectiveTotalParts }, (_, i) => i + 1)])
              ).sort((a, b) => a - b);

              let partsSumFiles = 0;
              let partsSumLines = 0;
              let partsSumBytes = 0;
              for (const pno of allPartNums) {
                const pt = partByNumber.get(pno);
                const pred = predByNumber.get(pno);
                partsSumFiles += pt?.files_in_part || pt?.declared_files_in_part || pt?.codescan_index?.length || pred?.files_in_part || pred?.codescan_index?.length || 0;
                partsSumLines += pt?.declared_lines || pt?.declared_part_lines || pred?.declared_lines || 0;
                partsSumBytes +=
                  pt?.part_size_bytes ||
                  pt?.declared_part_size_bytes ||
                  pred?.part_size_bytes ||
                  Math.round(((pt?.part_size_kb || pt?.declared_part_size_kb || pred?.part_size_kb || 0) as number) * 1024);
              }

              const totalProjFiles = Math.max(Number(liveMapSummary?.total_project_files || 0), Number(liveTotals?.total_project_files || 0), Number(mapSummary?.total_project_files || 0), partsSumFiles);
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
              const totalProjSizeShort = formatBundleSizeUltra(totalProjSizeBytes, Number(liveTotals?.total_bundle_size_kb || 0));

              const mapFileName = String(
                liveMapSummary?.map_file_name ||
                  safeMultipartMapFileName ||
                  mapSummary?.map_file_name ||
                  group.parts.find((p) => {
                    const mfn = p.part_header?.map_file_name;
                    if (!mfn) return false;
                    const mStem = normalizeBundleStemUI(String(mfn).replace(/\.(?:md|markdown|txt)$/i, '').replace(/[_\-\s]+map$/i, ''));
                    return !mStem || !groupStem || bundleStemsMatchUI(mStem, groupStem);
                  })?.part_header?.map_file_name ||
                  deriveDefaultMapFilename(group.bundle_name)
              );
              const mapSizeLabel = formatSizeKb(
                Number(liveMapSummary?.map_size_kb || 0) || Number(liveTotals?.map_size_kb || 0) || Number(mapSummary?.map_size_kb || 0),
                Number(liveMapSummary?.map_size_bytes || 0) || Number(liveTotals?.map_size_bytes || 0) || Number(mapSummary?.map_size_bytes || 0)
              );
              const mapFramesCount = Math.max(Number(liveMapSummary?.map_frames_captured || 0), Number(liveTotals?.map_frames_captured || 0), Number(mapSummary?.map_frames_captured || 0));
              const isMapSelected = selectedBundleMap?.bundleId === group.bundle_id;

              return (
                <div key={group.bundle_id} className={`sidebar-bundle-card ${group.is_active ? 'active' : ''} ${isExpanded ? 'expanded' : ''}`} data-testid="project-bundle-card" data-bundle-id={group.bundle_id}>
                  <div className="bundle-card-header" data-testid="bundle-card-header" onClick={(e) => onToggleBundleExpanded(group.bundle_id, e)}>
                    <div className="bundle-card-top-row">
                      <div className="bundle-card-identity">
                        <button
                          type="button"
                          className="bundle-expand-chevron-btn"
                          data-testid="bundle-toggle-parts-btn"
                          onClick={(e) => onToggleBundleExpanded(group.bundle_id, e)}
                          title={isExpanded ? 'Collapse project parts' : `Expand ${allPartNums.length} part(s) & _map.md`}
                          aria-label={isExpanded ? `Collapse ${group.bundle_name}` : `Expand ${group.bundle_name}`}
                        >
                          {isExpanded ? <ChevronDown size={14} color="#94a3b8" /> : <ChevronRight size={14} color="#94a3b8" />}
                        </button>
                        <FolderOpen size={15} color="#a78bfa" style={{ flexShrink: 0 }} />
                        <span className="bundle-card-title" title={group.bundle_name}>{group.bundle_name}</span>
                        <span className="bundle-parts-count-circle" data-testid="bundle-parts-count" title={`${allPartNums.length} part(s)`}>{allPartNums.length}</span>
                        {totalProjSizeShort && <span className="bundle-size-compact" title={`Total bundle size: ${totalProjSizeShort}`}>{totalProjSizeShort}</span>}
                      </div>

                      <SidebarExportControls
                        testIdPrefix="bundle"
                        mdCount={group.markdown_download_count}
                        zipCount={group.project_download_count}
                        isExportingMd={isExportingMarkdown}
                        isExportingZip={isExportingProject}
                        mdTitle={`Download Combined Bundle Markdown (.md) • Downloaded ${group.markdown_download_count} time(s)`}
                        zipTitle={`Export Full Bundle Archive (.zip) • Downloaded ${group.project_download_count} time(s)`}
                        deleteTitle={`Delete entire bundle "${group.bundle_name}" (${group.total_parts_count} parts)`}
                        onExportMd={() => onExportBundleMarkdown(group.bundle_id, group.bundle_name)}
                        onExportZip={() => onExportBundle(group.bundle_id, group.bundle_name)}
                        onDelete={() => onDeleteBundle(group.bundle_id, group.bundle_name, group.parts.map((pt) => pt.id))}
                      />
                    </div>

                    <div className="bundle-card-tlc-row" data-testid="bundle-card-tlc-row">
                      <span className="bundle-tlc-value">{totalProjLines.toLocaleString()} TLC</span>
                      <span className="bundle-tlc-sep">•</span>
                      <span className="bundle-files-value">{totalProjFiles > 0 ? `${totalProjFiles.toLocaleString()}f` : `${group.total_frames} img`}</span>
                      {group.total_frames > 0 && totalProjFiles > 0 && (
                        <>
                          <span className="bundle-tlc-sep">•</span>
                          <span className="bundle-captures-muted">{group.total_frames.toLocaleString()} cap</span>
                        </>
                      )}
                    </div>
                  </div>

                  {isExpanded && (
                    <div className="bundle-expanded-body">
                      <SidebarMapFileCard
                        bundleId={group.bundle_id}
                        bundleName={group.bundle_name}
                        mapFileName={mapFileName}
                        isSelected={isMapSelected}
                        totalFiles={totalProjFiles}
                        totalLines={totalProjLines}
                        mapSizeLabel={mapSizeLabel}
                        mapFramesCount={mapFramesCount}
                        apiBase={apiBase}
                        mapFrames={group.is_active ? liveMapFrames : []}
                        selectedFrameId={selectedFrameId}
                        onSelectFrame={onSelectFrame}
                        onSelect={onSelectBundleMap}
                      />

                      <div className="bundle-parts-drawer" data-testid="bundle-parts-drawer">
                        {allPartNums.map((partNum) => {
                          const part = partByNumber.get(partNum);
                          const predPt = predByNumber.get(partNum);
                          const partExpandKey = `bundle_${group.bundle_id}_part_${partNum}`;
                          const isPartFilesExpanded = expandedPartKeys.has(partExpandKey);

                          if (part) {
                            const isPartActive = (!isMapSelected && part.id === activeProject?.id) || (!isMapSelected && group.is_active && partNum === curActivePartNum);
                            const partFileLabel = part.part_file_name || predPt?.file_name || (part.name.toLowerCase().endsWith('.md') ? part.name : `${part.name}.md`);
                            const partCaptures = part.frame_count ?? 0;
                            const partCapturedLines = part.total_lines ?? part.line_count ?? 0;
                            const partTargetLines = part.target_total_lines ?? 0;
                            const isCompletedPart =
                              !isPartActive &&
                              ((partTargetLines > 0 && partCapturedLines >= partTargetLines - 4) ||
                                (part.status === 'completed' && partTargetLines <= 0 && partCapturedLines > 0));
                            const isPausedPart = !isPartActive && !isCompletedPart && (partCapturedLines > 0 || partCaptures > 0);

                            const telemetryMatchesPart =
                              part.id === activeProject?.id &&
                              (!(telemetry as any)?.codescan_index_project_id || (telemetry as any).codescan_index_project_id === part.id);
                            const dagP0Row =
                              dagP0PartsByNum[partNum] &&
                              (group.is_active || dagP0PartsByNum[partNum].project_id === part.id || dagP0PartsByNum[partNum].bundle_id === group.bundle_id)
                                ? dagP0PartsByNum[partNum]
                                : undefined;
                            const livePartIndex: CodescanIndexEntry[] =
                              (telemetryMatchesPart && Array.isArray((telemetry as any)?.codescan_index) && (telemetry as any).codescan_index.length > 0 ? (telemetry as any).codescan_index : null) ||
                              (Array.isArray(part.codescan_index) && part.codescan_index.length > 0 ? part.codescan_index : null) ||
                              (Array.isArray(predPt?.codescan_index) && predPt.codescan_index.length > 0 ? predPt.codescan_index : null) ||
                              (Array.isArray(dagP0Row?.codescan_index) && dagP0Row.codescan_index.length > 0 ? dagP0Row.codescan_index : null) ||
                              [];

                            return (
                              <BundlePartCard
                                key={part.id}
                                isQueued={false}
                                bundleId={group.bundle_id}
                                partNumber={partNum}
                                totalParts={effectiveTotalParts}
                                partId={part.id}
                                fileName={partFileLabel}
                                techStackBadge={part.tech_stack_folder || predPt?.tech_stack_folder || stripTechStackSuffixUI(partFileLabel).techStack}
                                isActive={isPartActive}
                                isCapturingPart={Boolean(isPartActive && isActivelyCapturingAny)}
                                activeCaptureLine={isPartActive ? liveCaptureLine : 0}
                                activeCaptureFilePath={isPartActive ? liveCaptureFilePath : ''}
                                isExpanded={isPartFilesExpanded}
                                statusDotClass={isPartActive ? 'dot-active' : isCompletedPart ? 'dot-done' : isPausedPart ? 'dot-paused' : 'dot-ready'}
                                statusTitle={isPartActive ? 'Active part' : isCompletedPart ? 'Completed' : isPausedPart ? 'In progress / Paused' : 'Ready'}
                                filesCount={livePartIndex.length || part.files_in_part || part.declared_files_in_part || predPt?.files_in_part || dagP0Row?.files_in_part || 0}
                                linesCount={part.declared_lines || part.declared_part_lines || predPt?.declared_lines || dagP0Row?.declared_lines || partCapturedLines}
                                charsCount={part.declared_chars || part.declared_part_chars || predPt?.declared_chars || dagP0Row?.declared_chars || 0}
                                sizeStr={formatSizeKb(
                                  part.part_size_kb || part.declared_part_size_kb || predPt?.part_size_kb || dagP0Row?.part_size_kb,
                                  part.part_size_bytes || part.declared_part_size_bytes || predPt?.part_size_bytes
                                )}
                                capturesCount={partCaptures}
                                isExportingMarkdown={isExportingMarkdown}
                                isDeleting={deletingProjectId === part.id}
                                onActivate={() => onActivateBundlePart(partNum, partFileLabel, group.bundle_id, group.bundle_name, effectiveTotalParts)}
                                onToggleExpand={(e) => onTogglePartExpanded(partExpandKey, e)}
                                onExportMd={() => onExportMarkdown(part.id, partFileLabel)}
                                onDelete={() => onDeleteProject(part.id, part.name)}
                                entries={livePartIndex}
                                summary={(telemetryMatchesPart ? (telemetry as any)?.codescan_index_summary : undefined) || part.codescan_index_summary || predPt?.codescan_index_summary}
                                isVerifying={verifyingCodescanProjectId === part.id}
                                isLoadingValidation={loadingValidationProjectId === part.id}
                                onVerifyNow={onVerifyPartCodescanIndex}
                                onToggleSkipFile={onToggleSkipFile}
                                partHeader={part.part_header || dagP0Row}
                                directoryStructure={part.directory_structure || predPt?.directory_structure || dagP0Row?.directory_structure}
                                p0Verification={part.p0_verification || predPt?.p0_verification || dagP0Row?.p0_verification}
                                frameCount={part.frame_count ?? predPt?.frame_count}
                                selectedFileKey={selectedFileKey}
                                onSelectedFileKeyChange={setSelectedFileKey}
                                onSelectFile={onSelectFile}
                                onOpenFileInAnalyzer={onOpenFileInAnalyzer}
                                apiBase={apiBase}
                                partFrames={part.id === activeProject?.id ? activePartFrames : undefined}
                                selectedFrameId={selectedFrameId}
                                reprocessingFrameId={reprocessingFrameId}
                                deletingFrameId={deletingFrameId}
                                sequentialRescanStatus={part.id === activeProject?.id ? sequentialRescanStatus : undefined}
                                onSelectFrame={onSelectFrame}
                                onDoubleClickFrame={onDoubleClickFrame}
                                onOpenFrameTrace={onOpenFrameTrace}
                                onReprocessFrame={onReprocessFrame}
                                onDeleteFrame={onDeleteFrame}
                                onStartSequentialRescan={onStartSequentialRescan}
                                onCancelSequentialRescan={onCancelSequentialRescan}
                                onOpenFramesReport={onOpenFramesReport}
                                onReprocessAllFailed={onReprocessAllFailed}
                              />
                            );
                          }

                          const queuedFileName = predPt?.file_name || `${group.bundle_name}_part${partNum}.md`;
                          const isQueuedActive = !isMapSelected && ((group.is_active && partNum === curActivePartNum) || predPt?.status === 'scanning');
                          const queuedDagP0Row =
                            dagP0PartsByNum[partNum] && (group.is_active || dagP0PartsByNum[partNum].bundle_id === group.bundle_id)
                              ? dagP0PartsByNum[partNum]
                              : undefined;
                          const queuedIndexEntries: CodescanIndexEntry[] =
                            Array.isArray(predPt?.codescan_index) && predPt.codescan_index.length > 0
                              ? predPt.codescan_index
                              : Array.isArray(queuedDagP0Row?.codescan_index)
                              ? queuedDagP0Row.codescan_index
                              : [];

                          return (
                            <BundlePartCard
                              key={`queued_part_${partNum}`}
                              isQueued={true}
                              bundleId={group.bundle_id}
                              partNumber={partNum}
                              totalParts={effectiveTotalParts}
                              fileName={queuedFileName}
                              techStackBadge={predPt?.tech_stack_folder || stripTechStackSuffixUI(queuedFileName).techStack}
                              isActive={isQueuedActive}
                              isCapturingPart={Boolean(isQueuedActive && isActivelyCapturingAny)}
                              activeCaptureLine={isQueuedActive ? liveCaptureLine : 0}
                              activeCaptureFilePath={isQueuedActive ? liveCaptureFilePath : ''}
                              isExpanded={isPartFilesExpanded}
                              statusDotClass={isQueuedActive ? 'dot-active' : 'dot-queued'}
                              statusTitle={isQueuedActive ? 'Active' : 'Queued from _map.md'}
                              filesCount={predPt?.files_in_part || queuedDagP0Row?.files_in_part || queuedIndexEntries.length || 0}
                              linesCount={predPt?.declared_lines || queuedDagP0Row?.declared_lines || 0}
                              charsCount={predPt?.declared_chars || queuedDagP0Row?.declared_chars || 0}
                              sizeStr={formatSizeKb(predPt?.part_size_kb || queuedDagP0Row?.part_size_kb, predPt?.part_size_bytes)}
                              onActivate={() => onActivateBundlePart(partNum, queuedFileName, group.bundle_id, group.bundle_name, effectiveTotalParts)}
                              onToggleExpand={(e) => onTogglePartExpanded(partExpandKey, e)}
                              entries={queuedIndexEntries}
                              summary={predPt?.codescan_index_summary}
                              onToggleSkipFile={onToggleSkipFile}
                              partHeader={queuedDagP0Row}
                              directoryStructure={predPt?.directory_structure || queuedDagP0Row?.directory_structure}
                              p0Verification={predPt?.p0_verification || queuedDagP0Row?.p0_verification}
                              frameCount={predPt?.frame_count}
                              selectedFileKey={selectedFileKey}
                              onSelectedFileKeyChange={setSelectedFileKey}
                              onSelectFile={onSelectFile}
                              onOpenFileInAnalyzer={onOpenFileInAnalyzer}
                            />
                          );
                        })}
                      </div>
                    </div>
                  )}
                </div>
              );
            }

            // Single standalone project card
            const p = group.parts[0];
            const isSingleActive = !selectedBundleMap && p.id === activeProject?.id;
            const singleExpandKey = `single_${p.id}`;
            const isSingleFilesExpanded = expandedPartKeys.has(singleExpandKey);
            const telemetryMatchesSingle =
              p.id === activeProject?.id &&
              (!(telemetry as any)?.codescan_index_project_id || (telemetry as any).codescan_index_project_id === p.id);
            const singleCodescanIndex: CodescanIndexEntry[] =
              (telemetryMatchesSingle && Array.isArray((telemetry as any)?.codescan_index) && (telemetry as any).codescan_index.length > 0 ? (telemetry as any).codescan_index : null) ||
              (Array.isArray(p.codescan_index) ? p.codescan_index : []);
            const singleCodescanSummary = (telemetryMatchesSingle ? (telemetry as any)?.codescan_index_summary : undefined) || p.codescan_index_summary;
            const pLines = p.declared_lines || p.declared_part_lines || p.total_lines || p.line_count || 0;
            const pFiles = singleCodescanIndex.length || p.files_in_part || p.declared_files_in_part || 0;
            const pSizeShort = formatBundleSizeUltra(p.part_size_bytes || p.declared_part_size_bytes, p.part_size_kb || p.declared_part_size_kb);
            const singleMapSummary = resolveMapSummaryForBundle(p.bundle_id || p.id, p.name);
            const resolvedSingleMapBundleId = singleMapSummary?.bundle_id || p.bundle_id || p.id;
            const isSingleMapSelected = selectedBundleMap?.bundleId === resolvedSingleMapBundleId || selectedBundleMap?.bundleId === p.id;

            return (
              <div key={p.id} className={`sidebar-bundle-card sidebar-single-card ${isSingleActive ? 'active' : ''}`} data-testid="project-card" onClick={() => onSwitchProject(p.id)}>
                <div className="bundle-card-header">
                  <div className="bundle-card-top-row">
                    <div className="bundle-card-identity">
                      <button
                        type="button"
                        className={`part-chevron-btn ${isSingleFilesExpanded ? 'expanded' : ''}`}
                        data-testid="part-files-chevron"
                        data-part-number={p.part_number || 1}
                        data-expanded={isSingleFilesExpanded ? 'true' : 'false'}
                        onClick={(e) => onTogglePartExpanded(singleExpandKey, e)}
                        title={isSingleFilesExpanded ? 'Collapse files' : `Expand files (${pFiles})`}
                        aria-label={`Toggle files for ${p.name}`}
                      >
                        {isSingleFilesExpanded ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
                      </button>
                      <FolderOpen size={14} color={isSingleActive ? '#a78bfa' : '#7c8aa5'} style={{ flexShrink: 0 }} />
                      <span className="bundle-card-title" title={p.name}>{p.name}</span>
                      {pSizeShort && <span className="bundle-size-compact">{pSizeShort}</span>}
                    </div>
                    <SidebarExportControls
                      testIdPrefix="project"
                      mdCount={p.markdown_download_count ?? 0}
                      zipCount={p.project_download_count ?? 0}
                      isExportingMd={isExportingMarkdown}
                      isExportingZip={isExportingProject}
                      isDeleting={deletingProjectId === p.id}
                      mdTitle={`Download Markdown (.md) • Downloaded ${p.markdown_download_count ?? 0} time(s)`}
                      zipTitle={`Export Project Archive (.zip) • Downloaded ${p.project_download_count ?? 0} time(s)`}
                      deleteTitle="Delete project"
                      onExportMd={() => onExportMarkdown(p.id, p.name)}
                      onExportZip={() => onExportProject(p.id, p.name)}
                      onDelete={() => onDeleteProject(p.id, p.name)}
                    />
                  </div>
                  <div className="bundle-card-tlc-row">
                    <span className="bundle-tlc-value">{pLines.toLocaleString()} TLC</span>
                    <span className="bundle-tlc-sep">•</span>
                    <span className="bundle-files-value">{pFiles > 0 ? `${pFiles}f` : `${p.frame_count ?? 0} cap`}</span>
                  </div>
                </div>

                {singleMapSummary && (
                  <SidebarMapFileCard
                    bundleId={resolvedSingleMapBundleId}
                    bundleName={p.name}
                    mapFileName={singleMapSummary.map_file_name}
                    isSelected={isSingleMapSelected}
                    totalFiles={singleMapSummary.total_project_files || pFiles}
                    totalLines={singleMapSummary.total_lines || pLines}
                    mapSizeLabel={formatSizeKb(singleMapSummary.map_size_kb, singleMapSummary.map_size_bytes)}
                    mapFramesCount={singleMapSummary.map_frames_captured}
                    onSelect={onSelectBundleMap}
                  />
                )}

                {isSingleFilesExpanded && (
                  <PartCodescanFilesList
                    entries={singleCodescanIndex}
                    summary={singleCodescanSummary}
                    partNumber={p.part_number || 1}
                    totalParts={p.total_parts || 1}
                    projectId={p.id}
                    bundleId={p.bundle_id || p.id}
                    isActivePart={isSingleActive}
                    isCapturingPart={Boolean(isSingleActive && isActivelyCapturingAny)}
                    activeCaptureLine={isSingleActive ? liveCaptureLine : 0}
                    activeCaptureFilePath={isSingleActive ? liveCaptureFilePath : ''}
                    isVerifying={verifyingCodescanProjectId === p.id}
                    isLoadingValidation={loadingValidationProjectId === p.id}
                    onVerifyNow={onVerifyPartCodescanIndex}
                    onToggleSkipFile={onToggleSkipFile}
                    partHeader={p.part_header}
                    directoryStructure={p.directory_structure}
                    p0Verification={p.p0_verification}
                    frameCount={p.frame_count}
                    selectedFileKey={selectedFileKey}
                    onSelectedFileKeyChange={setSelectedFileKey}
                    onSelectFile={onSelectFile}
                    onOpenFileInAnalyzer={onOpenFileInAnalyzer}
                    apiBase={apiBase}
                    partFrames={p.id === activeProject?.id ? activePartFrames : undefined}
                    selectedFrameId={selectedFrameId}
                    reprocessingFrameId={reprocessingFrameId}
                    deletingFrameId={deletingFrameId}
                    sequentialRescanStatus={p.id === activeProject?.id ? sequentialRescanStatus : undefined}
                    onSelectFrame={onSelectFrame}
                    onDoubleClickFrame={onDoubleClickFrame}
                    onOpenFrameTrace={onOpenFrameTrace}
                    onReprocessFrame={onReprocessFrame}
                    onDeleteFrame={onDeleteFrame}
                    onStartSequentialRescan={onStartSequentialRescan}
                    onCancelSequentialRescan={onCancelSequentialRescan}
                    onOpenFramesReport={onOpenFramesReport}
                    onReprocessAllFailed={onReprocessAllFailed}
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
