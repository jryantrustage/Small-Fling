import React from 'react';
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Camera,
  CheckCircle2,
  ChevronRight,
  Code2,
  FileCheck2,
  FolderKanban,
  FolderOpen,
  GitBranch,
  Keyboard,
  Layers,
  Maximize2,
  Monitor,
  PanelLeft,
  ScanLine,
  Settings,
  SlidersHorizontal,
  Square,
  Terminal,
} from 'lucide-react';
import type { SideSheetKind } from '../common/ContextualSideSheet';
import { DeviceMonitorPill } from '../DeviceMonitorPill';
import { SessionManagerPopover } from '../session/SessionManagerPopover';
import type { OcrAndCorrectionScores } from '../../types/dag';
import type { ProjectBundleGroup, ProjectData } from '../../types';

export type WorkspaceMode = 'capture_dag' | 'ocr_inspector' | 'analyzer_sandbox';

const WORKSPACE_META: Record<WorkspaceMode, { label: string; shortLabel: string; accent: string; icon: React.ReactNode }> = {
  capture_dag: {
    label: 'Capture & DAG Flow',
    shortLabel: 'Capture',
    accent: '#34d399',
    icon: <Camera size={12} color="#34d399" />,
  },
  ocr_inspector: {
    label: 'OCR Line Inspector',
    shortLabel: 'OCR Inspector',
    accent: '#38bdf8',
    icon: <ScanLine size={12} color="#38bdf8" />,
  },
  analyzer_sandbox: {
    label: 'Analyzer & Sandbox IDE',
    shortLabel: 'Analyzer IDE',
    accent: '#a78bfa',
    icon: <Code2 size={12} color="#a78bfa" />,
  },
};

export interface StudioNavbarProps {
  apiBase: string;
  projectImportInputRef: React.RefObject<HTMLInputElement | null>;
  onImportProjectFile: (file: File) => void;
  isCurrentDeviceConnected: boolean;
  workspaceMode: WorkspaceMode;
  isBundleMapOpen?: boolean;
  bundleMapLabel?: string;
  activeDrawerKind?: SideSheetKind | null;
  activeDrawerSide?: 'left' | 'right' | null;
  activeDrawerLabel?: string | null;
  isActiveDrawerMaximized?: boolean;
  onFocusDagCanvas?: () => void;
  onToggleActiveDrawerMaximize?: () => void;
  previousViewLabel?: string | null;
  onNavigateBack?: () => void;
  activeProjectName?: string;
  activePartLabel?: string;
  verifiedFilesCount?: number;
  totalFilesCount?: number;
  onOpenLowerViewsFlyout?: () => void;
  isCaptureLoopRunning: boolean;
  isAnyPipelineRunning?: boolean;
  isScanHaltedOrPaused?: boolean;
  canResumePipeline?: boolean;
  pipelineActionMode?: 'resume' | 'run';
  onChangePipelineActionMode?: (mode: 'resume' | 'run') => void;
  onAbortScan?: () => void;
  runningGroupCodes?: string[];
  onSessionSwitched?: (sessionId: string) => void;
  onSessionDataCleared?: (opts?: { deletedAllSessions?: boolean; sessionId?: string }) => void;
  framesCount: number;
  liveAnalyzerScores: OcrAndCorrectionScores | null;
  headlessMode: boolean;
  onToggleHeadlessMode: () => void;
  globalCurrentLine: number;
  globalTargetLines: number;
  globalPercent: number;
  onToggleTelemetry: () => void;
  onPrimaryPipelineAction: () => void;
  onOpenSettings: () => void;
  isProjectsOpen?: boolean;
  onToggleProjects?: () => void;
}

export const StudioNavbar: React.FC<StudioNavbarProps> = ({
  apiBase,
  projectImportInputRef,
  onImportProjectFile,
  isCurrentDeviceConnected,
  workspaceMode,
  isBundleMapOpen = false,
  bundleMapLabel,
  activeDrawerKind = null,
  activeDrawerSide = null,
  activeDrawerLabel = null,
  isActiveDrawerMaximized = false,
  onFocusDagCanvas,
  onToggleActiveDrawerMaximize,
  previousViewLabel,
  onNavigateBack,
  activeProjectName,
  activePartLabel,
  verifiedFilesCount = 0,
  totalFilesCount = 0,
  onOpenLowerViewsFlyout,
  isCaptureLoopRunning,
  isAnyPipelineRunning = false,
  isScanHaltedOrPaused = false,
  canResumePipeline = false,
  pipelineActionMode = 'resume',
  onChangePipelineActionMode,
  onAbortScan,
  runningGroupCodes = [],
  onSessionSwitched,
  onSessionDataCleared,
  framesCount,
  globalCurrentLine,
  globalTargetLines,
  globalPercent,
  onToggleTelemetry,
  onPrimaryPipelineAction,
  onOpenSettings,
  isProjectsOpen = false,
  onToggleProjects,
}) => {
  const drawerMeta = activeDrawerKind
    ? ({
        file_audit: { label: activeDrawerLabel || 'File Audit', accent: '#34d399', icon: <FileCheck2 size={12} color="#34d399" /> },
        bundle_map: { label: activeDrawerLabel || (bundleMapLabel ? `Map · ${bundleMapLabel}` : 'Bundle Map'), accent: '#f59e0b', icon: <Layers size={12} color="#f59e0b" /> },
        hierarchy_progress: { label: activeDrawerLabel || 'Progress', accent: '#38bdf8', icon: <Activity size={12} color="#38bdf8" /> },
        ocr_inspector: { label: activeDrawerLabel || 'OCR Inspector', accent: '#38bdf8', icon: <ScanLine size={12} color="#38bdf8" /> },
        analyzer_sandbox: { label: activeDrawerLabel || 'Sandbox IDE', accent: '#a78bfa', icon: <Code2 size={12} color="#a78bfa" /> },
        live_viewport: { label: activeDrawerLabel || 'Live Cam', accent: '#34d399', icon: <Monitor size={12} color="#34d399" /> },
        verified_lines: { label: activeDrawerLabel || 'Lines', accent: '#22d3ee', icon: <Terminal size={12} color="#22d3ee" /> },
        lower_views: { label: activeDrawerLabel || 'Tools', accent: '#a78bfa', icon: <SlidersHorizontal size={12} color="#a78bfa" /> },
        frame_trace: { label: activeDrawerLabel || 'Frame Trace', accent: '#a78bfa', icon: <Keyboard size={12} color="#a78bfa" /> },
      }[activeDrawerKind])
    : null;
  const wsMeta = isBundleMapOpen
    ? {
        label: bundleMapLabel ? `Bundle Map · ${bundleMapLabel}` : 'Bundle Map',
        shortLabel: 'Bundle Map',
        accent: '#f59e0b',
        icon: <Layers size={12} color="#f59e0b" />,
      }
    : WORKSPACE_META[workspaceMode];
  const allFilesVerified = totalFilesCount > 0 && verifiedFilesCount >= totalFilesCount;

  return (
  <header className="unified-top-navbar">
    <div className="navbar-left">
      <div className="brand-group" style={{ display: 'flex', alignItems: 'center', gap: '7px', marginRight: '4px' }}>
        {onToggleProjects && (
          <button
            type="button"
            className={`navbar-pane-toggle-btn ${isProjectsOpen ? 'active' : ''}`}
            data-testid="navbar-toggle-projects-btn"
            onClick={onToggleProjects}
            title={isProjectsOpen ? 'Collapse Projects & Frames Explorer' : 'Open Consolidated Projects & Frames Explorer'}
            aria-label="Toggle Projects & Frames Explorer"
          >
            <PanelLeft size={14} />
          </button>
        )}
        <span className="brand-dot" />
        <h1 className="brand-title" style={{ fontSize: '13.5px', fontWeight: 800, margin: 0, whiteSpace: 'nowrap' }}>Rehydrate</h1>
      </div>

      <input
        type="file"
        ref={projectImportInputRef}
        accept=".zip"
        style={{ display: 'none' }}
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) onImportProjectFile(file);
        }}
      />

      <div style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
        <SessionManagerPopover
          apiBase={apiBase}
          onSessionSwitched={onSessionSwitched}
          onSessionDataCleared={onSessionDataCleared}
        />
      </div>
    </div>

    {/* Persistent Symmetrical Breadcrumb & Return Navigation Bar across all views */}
    <nav className="navbar-center navbar-center-status-strip navbar-breadcrumb-bar" data-testid="navbar-center-status-strip" aria-label="Workspace Breadcrumbs">
      {previousViewLabel && onNavigateBack && (
        <button
          type="button"
          className="navbar-back-btn"
          data-testid="navbar-back-btn"
          onClick={onNavigateBack}
          title={`Return to ${previousViewLabel}`}
        >
          <ArrowLeft size={12} />
          <span>{previousViewLabel}</span>
        </button>
      )}

      {activeProjectName ? (
        <button
          type="button"
          className="navbar-active-proj-pill"
          data-testid="navbar-active-project-pill"
          onClick={onToggleProjects}
          title={`Active project: ${activeProjectName}${activePartLabel ? ` (${activePartLabel})` : ''} — Click to toggle Projects & Frames sidebar`}
        >
          <FolderOpen size={12} color="#a78bfa" />
          <span className="navbar-active-proj-name">{activeProjectName}</span>
          {activePartLabel && <span className="navbar-active-part-tag">{activePartLabel}</span>}
        </button>
      ) : (
        <span className="navbar-idle-hint">Ready · Click New or select a project</span>
      )}

      <ChevronRight size={12} className="navbar-breadcrumb-chevron" aria-hidden="true" />

      <button
        type="button"
        className={`navbar-mode-indicator ${!drawerMeta ? 'current-stage' : 'stage-parent'}`}
        data-testid="navbar-active-workspace-pill"
        style={{ ['--ws-accent' as any]: drawerMeta ? '#34d399' : wsMeta.accent }}
        onClick={drawerMeta && onFocusDagCanvas ? onFocusDagCanvas : onOpenLowerViewsFlyout}
        title={drawerMeta ? 'Return to unobstructed Center DAG Flow (tuck open drawer)' : 'Center Comprehensive DAG Flow — Click for tools'}
      >
        {drawerMeta ? <GitBranch size={12} color="#34d399" /> : wsMeta.icon}
        <span className="navbar-mode-label">{drawerMeta ? 'DAG Flow' : wsMeta.shortLabel}</span>
      </button>

      {drawerMeta && (
        <>
          <ChevronRight size={12} className="navbar-breadcrumb-chevron" aria-hidden="true" />
          <button
            type="button"
            className="navbar-mode-indicator navbar-drawer-crumb"
            data-testid="navbar-active-drawer-pill"
            style={{ ['--ws-accent' as any]: drawerMeta.accent }}
            onClick={onToggleActiveDrawerMaximize}
            title={`${activeDrawerSide === 'left' ? 'Left' : 'Right'} Pull-Out Drawer: ${drawerMeta.label} — Click to toggle Full Screen`}
          >
            {drawerMeta.icon}
            <span className="navbar-mode-label">{drawerMeta.label}</span>
            <Maximize2 size={10} style={{ opacity: 0.75, marginLeft: '2px' }} />
            {isActiveDrawerMaximized && <span className="navbar-crumb-fs-dot" title="Full Screen" />}
          </button>
        </>
      )}

      {totalFilesCount > 0 && (
        <span
          className={`navbar-verify-badge ${allFilesVerified ? 'exact' : ''}`}
          data-testid="navbar-verified-files-badge"
          title={`${verifiedFilesCount} of ${totalFilesCount} file(s) verified against _map.md attributes${framesCount > 0 ? ` · ${framesCount} captured frame(s)` : ''}`}
        >
          {allFilesVerified && <CheckCircle2 size={11} />}
          <span>{verifiedFilesCount}/{totalFilesCount}</span>
        </span>
      )}
    </nav>

    <div className="navbar-right">
      <DeviceMonitorPill apiBase={apiBase} />

      <div
        className="global-progress-pill"
        onClick={onToggleTelemetry}
        style={{ cursor: 'pointer' }}
        title="Click to toggle telemetry & event drawer"
      >
        <span style={{ color: 'var(--color-primary)' }}>Ln {globalCurrentLine}</span>
        <span style={{ color: 'var(--text-muted)' }}>/</span>
        <span>{globalTargetLines || '—'}</span>
        <span style={{ color: 'var(--text-muted)' }}>&middot;</span>
        <span style={{ color: 'var(--color-cyan)' }}>{globalPercent}%</span>
      </div>

      <div className="pipeline-cta-group" data-testid="pipeline-cta-group">
        {canResumePipeline && !isAnyPipelineRunning && !isCaptureLoopRunning && onChangePipelineActionMode && (
          <div
            className="pipeline-mode-toggle"
            data-testid="pipeline-mode-toggle"
            role="group"
            aria-label="Toggle Resume or Run mode"
            title="Toggle between Resume (continue from last captured line) and Run (start fresh from Line 1)"
          >
            <button
              type="button"
              className={`pipeline-mode-btn ${pipelineActionMode === 'resume' ? 'active' : ''}`}
              data-testid="pipeline-mode-resume-btn"
              onClick={() => onChangePipelineActionMode('resume')}
            >
              Resume
            </button>
            <button
              type="button"
              className={`pipeline-mode-btn ${pipelineActionMode === 'run' ? 'active' : ''}`}
              data-testid="pipeline-mode-run-btn"
              onClick={() => onChangePipelineActionMode('run')}
            >
              Run
            </button>
          </div>
        )}

        <button
          type="button"
          className={`primary-cta-pipeline-btn ${isAnyPipelineRunning || isCaptureLoopRunning ? 'stop' : 'run'}`}
          data-testid="primary-pipeline-cta-btn"
          title={
            isAnyPipelineRunning || isCaptureLoopRunning
              ? `Stop all running DAG groups${runningGroupCodes.length > 0 ? ` (${runningGroupCodes.join(', ')})` : ''}`
              : canResumePipeline && pipelineActionMode === 'resume'
                ? `Auto-Resume capture loop at Line ${(globalCurrentLine + 1).toLocaleString()} (last line ${globalCurrentLine.toLocaleString()} + 1 on top)`
                : 'Run capture pipeline from Line 1'
          }
          onClick={onPrimaryPipelineAction}
        >
          <span>
            {isAnyPipelineRunning || isCaptureLoopRunning
              ? 'Stop'
              : canResumePipeline && pipelineActionMode === 'resume'
                ? `Resume (Ln ${globalCurrentLine + 1})`
                : 'Run Pipeline'}
          </span>
        </button>

        {(isAnyPipelineRunning || isCaptureLoopRunning || isScanHaltedOrPaused) && onAbortScan && (
          <button
            type="button"
            className="navbar-abort-scan-btn"
            data-testid="navbar-abort-scan-btn"
            onClick={onAbortScan}
            title="Abort active or paused scan and detach cleanly so you can start a new scan safely"
          >
            <Square size={9} fill="currentColor" />
            <span>Abort</span>
          </button>
        )}
      </div>

      <button
        type="button"
        className="gear-btn"
        data-testid="navbar-settings-btn"
        onClick={onOpenSettings}
        title="Studio Settings (Pixel View, ADB Hardware Studio, HID, Pipeline & PIN)"
        aria-label="Settings"
        style={{ width: '30px', height: '30px', display: 'inline-flex', alignItems: 'center', justifyContent: 'center', position: 'relative' }}
      >
        <Settings size={15} />
        <span
          style={{
            position: 'absolute',
            top: '4px',
            right: '4px',
            width: '6px',
            height: '6px',
            borderRadius: '50%',
            background: isCurrentDeviceConnected ? 'var(--color-primary)' : 'var(--color-danger)',
            border: '1px solid var(--bg-surface)',
          }}
        />
      </button>
    </div>
  </header>
  );
};

export interface BackendStatusBannersProps {
  backendConnected: boolean;
  connectionBannerKind: 'none' | 'vite_failover' | 'fastapi_down' | 'both_down';
  backendSupervisorStatus: string | null;
  backendUnreachableReason: string;
  onRetryNow: () => void;
}

export const BackendStatusBanners: React.FC<BackendStatusBannersProps> = ({
  backendConnected,
  connectionBannerKind,
  backendSupervisorStatus,
  backendUnreachableReason,
  onRetryNow,
}) => (
  <>
    {!backendConnected && (
      <div
        data-testid="backend-unreachable-banner"
        style={{ backgroundColor: '#ff7b7218', borderBottom: '1px solid #ff7b7233', color: '#ff7b72', padding: '6px 16px', fontSize: '12px', display: 'flex', alignItems: 'center', gap: '8px', justifyContent: 'center', fontWeight: 500, flexWrap: 'wrap' }}
      >
        <AlertCircle size={14} />
        <span>
          {connectionBannerKind === 'both_down'
            ? 'Vite web server (port 5173) and FastAPI backend (port 8000) unreachable. Retrying...'
            : (backendSupervisorStatus === 'restarting' || backendSupervisorStatus === 'starting')
              ? 'FastAPI backend restarting on port 8000. Reconnecting automatically...'
              : 'FastAPI backend unreachable. Retrying connection to port 8000...'}
        </span>
        {backendUnreachableReason && (
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '10.5px', color: '#ffa198', opacity: 0.9 }}>
            ({backendUnreachableReason})
          </span>
        )}
        <button
          type="button"
          data-testid="backend-retry-now-btn"
          onClick={onRetryNow}
          style={{
            background: 'rgba(255, 123, 114, 0.16)',
            border: '1px solid rgba(255, 123, 114, 0.45)',
            borderRadius: '4px',
            color: '#ffdcd7',
            padding: '2px 8px',
            fontSize: '11px',
            fontWeight: 600,
            cursor: 'pointer',
          }}
        >
          Retry Now
        </button>
      </div>
    )}

    {backendConnected && connectionBannerKind === 'vite_failover' && (
      <div
        data-testid="vite-failover-banner"
        style={{ backgroundColor: '#d2992218', borderBottom: '1px solid #d2992244', color: '#e3b341', padding: '6px 16px', fontSize: '12px', display: 'flex', alignItems: 'center', gap: '8px', justifyContent: 'center', fontWeight: 500, flexWrap: 'wrap' }}
      >
        <AlertTriangle size={14} />
        <span>Vite dev server (port 5173) unreachable — Live failover active directly on FastAPI port 8000.</span>
        {backendUnreachableReason && (
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '10.5px', color: '#f2cc60', opacity: 0.9 }}>
            ({backendUnreachableReason})
          </span>
        )}
      </div>
    )}
  </>
);

export interface ProjectsCollapsedRailProps {
  projectGroups: ProjectBundleGroup[];
  projectsCount: number;
  activeProject: ProjectData | null;
  framesCount: number;
  globalTargetLines: number;
  documentTotalLines: number;
  onExpandSidebar: () => void;
  onSwitchProject: (id: string) => void;
}

export const ProjectsCollapsedRail: React.FC<ProjectsCollapsedRailProps> = ({
  projectGroups,
  projectsCount,
  activeProject,
  framesCount,
  globalTargetLines,
  documentTotalLines,
  onExpandSidebar,
  onSwitchProject,
}) => {
  const activeGrp = projectGroups.find((g) => g.is_active) || projectGroups[0];
  const expParts = activeGrp ? Math.max(activeGrp.total_parts_count, activeGrp.expected_total_parts || activeGrp.total_parts_count) : 0;
  const totFrames = activeGrp ? (activeGrp.total_frames || framesCount || 0) : 0;
  const totLns = activeGrp ? (activeGrp.total_lines || globalTargetLines || documentTotalLines || 0) : 0;
  const verLns = activeGrp ? (activeGrp.verified_lines || documentTotalLines || 0) : 0;

  return (
    <aside
      className="projects-collapsed-rail"
      data-testid="projects-collapsed-rail"
      onClick={onExpandSidebar}
      title="Click to expand Projects & Multi-Part Bundles Left Sidebar"
    >
      <button
        type="button"
        className="rail-expand-btn"
        data-testid="toggle-projects-sidebar-btn"
        onClick={(e) => {
          e.stopPropagation();
          onExpandSidebar();
        }}
        title="Expand Projects Left Sidebar"
      >
        <PanelLeft size={14} color="#00ff9d" />
      </button>

      <div className="rail-mini-projects-list" onClick={(e) => e.stopPropagation()}>
        {projectGroups.map((group) => {
          const firstPart = group.parts[0];
          const isGroupActive = group.is_active;
          const expectedTot = Math.max(group.total_parts_count, group.expected_total_parts || group.total_parts_count);
          const badgeText = group.type === 'bundle'
            ? (expectedTot > 1 ? `${group.total_parts_count}/${expectedTot}` : `${group.total_parts_count}P`)
            : 'P1';
          return (
            <button
              key={group.bundle_id}
              type="button"
              className={`rail-mini-project-icon ${isGroupActive ? 'active' : ''}`}
              data-testid="rail-mini-project-btn"
              onClick={(e) => {
                e.stopPropagation();
                if (firstPart && firstPart.id !== activeProject?.id) {
                  onSwitchProject(firstPart.id);
                } else {
                  onExpandSidebar();
                }
              }}
              title={`${group.bundle_name} • ${group.total_parts_count}${expectedTot > group.total_parts_count ? `/${expectedTot}` : ''} Part(s) • ${group.total_frames.toLocaleString()} Captures • ${group.verified_lines.toLocaleString()} / ${group.total_lines.toLocaleString()} Verified Lines`}
            >
              {group.type === 'bundle' ? (
                <FolderOpen size={12} color={isGroupActive ? '#00ff9d' : '#a371f7'} />
              ) : (
                <FolderKanban size={12} color={isGroupActive ? '#00ff9d' : '#8b949e'} />
              )}
              <span className="rail-mini-project-badge">{badgeText}</span>
            </button>
          );
        })}
      </div>

      <div className="rail-splayed-stats">
        <span className="rail-vertical-label">PROJECTS &amp; FRAMES ({projectsCount})</span>
        {activeGrp && (
          <span className="rail-vertical-stats">
            {expParts > 1 ? `${activeGrp.total_parts_count}/${expParts} PARTS` : `${activeGrp.total_parts_count} MD`}
            {' • '}
            {totFrames.toLocaleString()} IMGS
            {' • '}
            {verLns.toLocaleString()}/{totLns.toLocaleString()} LNS
          </span>
        )}
      </div>

      <Maximize2 size={12} style={{ marginTop: 'auto', opacity: 0.75, flexShrink: 0 }} />
    </aside>
  );
};
