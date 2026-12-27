import React from 'react';
import {
  AlertCircle,
  AlertTriangle,
  FolderKanban,
  FolderOpen,
  Lock,
  Maximize2,
  PanelLeft,
  PanelRight,
  Settings,
  Smartphone,
  Square,
} from 'lucide-react';
import { SurfaceFlowConnector } from '../dag/SurfaceFlowConnector';
import { DeviceMonitorPill } from '../DeviceMonitorPill';
import { SessionManagerPopover } from '../session/SessionManagerPopover';
import type { OcrAndCorrectionScores } from '../../types/dag';
import type { ProjectBundleGroup, ProjectData } from '../../types';

export type WorkspaceMode = 'capture_dag' | 'ocr_inspector' | 'analyzer_sandbox';

export interface StudioNavbarProps {
  apiBase: string;
  projectImportInputRef: React.RefObject<HTMLInputElement | null>;
  onImportProjectFile: (file: File) => void;
  deviceModel: 'pixel_10' | 'pixel_8';
  devLines: number;
  isCurrentDeviceConnected: boolean;
  disableDeviceFallback: boolean;
  lockDeviceInput: boolean;
  onToggleDeviceDrawer: () => void;
  workspaceMode: WorkspaceMode;
  onSelectWorkspaceMode: (mode: WorkspaceMode) => void;
  onClickOcrConnector: () => void;
  onClickAnalyzerConnector: () => void;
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
  isSideSheetOpen?: boolean;
  sideSheetLabel?: string;
  onToggleSideSheet?: () => void;
}

export const StudioNavbar: React.FC<StudioNavbarProps> = ({
  apiBase,
  projectImportInputRef,
  onImportProjectFile,
  deviceModel,
  devLines,
  isCurrentDeviceConnected,
  disableDeviceFallback,
  lockDeviceInput,
  onToggleDeviceDrawer,
  workspaceMode,
  onSelectWorkspaceMode,
  onClickOcrConnector,
  onClickAnalyzerConnector,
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
  liveAnalyzerScores,
  headlessMode,
  onToggleHeadlessMode,
  globalCurrentLine,
  globalTargetLines,
  globalPercent,
  onToggleTelemetry,
  onPrimaryPipelineAction,
  onOpenSettings,
  isProjectsOpen = false,
  onToggleProjects,
  isSideSheetOpen = false,
  sideSheetLabel,
  onToggleSideSheet,
}) => (
  <header className="unified-top-navbar">
    <div className="navbar-left">
      <div className="brand-group" style={{ display: 'flex', alignItems: 'center', gap: '7px', marginRight: '4px' }}>
        {onToggleProjects && (
          <button
            type="button"
            className={`navbar-pane-toggle-btn ${isProjectsOpen ? 'active' : ''}`}
            data-testid="navbar-toggle-projects-btn"
            onClick={onToggleProjects}
            title={isProjectsOpen ? 'Switch Left Pane / Close Projects Explorer' : 'Open Projects & Bundles Explorer'}
            aria-label="Toggle Projects Explorer"
          >
            <PanelLeft size={14} />
          </button>
        )}
        <span className="brand-dot" />
        <h1 className="brand-title" style={{ fontSize: '13.5px', fontWeight: 800, margin: 0, whiteSpace: 'nowrap' }}>Small-Fling</h1>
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
        <button
          type="button"
          className="device-target-pill"
          onClick={onToggleDeviceDrawer}
          title={`Toggle Device & ADB Hardware Drawer • ${disableDeviceFallback ? 'Dedicated Mode (Auto-Fallback Disabled)' : 'Auto-Fallback Enabled'}`}
        >
          <span
            style={{
              width: '7px',
              height: '7px',
              borderRadius: '50%',
              background: isCurrentDeviceConnected ? 'var(--color-primary)' : 'var(--color-danger)',
            }}
          />
          <Smartphone size={12} color={isCurrentDeviceConnected ? 'var(--color-primary)' : 'var(--color-danger)'} />
          <span>{deviceModel === 'pixel_8' ? 'Pixel 8' : 'Pixel 10'}</span>
          <span style={{ color: 'var(--text-muted)', fontSize: '10px' }}>({devLines}L)</span>
          {disableDeviceFallback && (
            <span
              className="ui-pill ui-pill-primary"
              style={{ fontSize: '8.5px', padding: '0 4px' }}
              title="Dedicated Device Mode: Auto-fallback to other devices is disabled"
            >
              DEDICATED
            </span>
          )}
          <Lock size={11} color={lockDeviceInput || disableDeviceFallback ? 'var(--color-warning)' : 'var(--text-muted)'} />
        </button>
        <SessionManagerPopover
          apiBase={apiBase}
          onSessionSwitched={onSessionSwitched}
          onSessionDataCleared={onSessionDataCleared}
        />
      </div>
    </div>

    <div className="navbar-center" role="tablist" aria-label="Workspace Modes">
      <button
        type="button"
        role="tab"
        aria-selected={workspaceMode === 'capture_dag'}
        className={`workspace-mode-pill ${workspaceMode === 'capture_dag' ? 'active' : ''}`}
        onClick={() => onSelectWorkspaceMode('capture_dag')}
      >
        <span>1. Capture &amp; DAG Flow</span>
      </button>
      <SurfaceFlowConnector
        variant="navbar-surface"
        fromLabel="Capture"
        toLabel="OCR Inspector"
        isConnected={true}
        isActive={isCaptureLoopRunning || workspaceMode === 'ocr_inspector'}
        accentColor="#34d399"
        badgeText={framesCount > 0 ? `${framesCount}f` : undefined}
        title="Correlated flow: Captured Source Frames -> OCR Line Inspector"
        onClick={onClickOcrConnector}
        testId="surface-connector-capture-to-ocr"
      />
      <button
        type="button"
        role="tab"
        aria-selected={workspaceMode === 'ocr_inspector'}
        className={`workspace-mode-pill ${workspaceMode === 'ocr_inspector' ? 'active' : ''}`}
        onClick={() => onSelectWorkspaceMode('ocr_inspector')}
      >
        <span>2. OCR Line Inspector</span>
      </button>
      <SurfaceFlowConnector
        variant="navbar-surface"
        fromLabel="OCR Gutter"
        toLabel="VFS & Diff"
        isConnected={true}
        isActive={workspaceMode === 'analyzer_sandbox' || Boolean(liveAnalyzerScores)}
        accentColor="#60a5fa"
        badgeText={liveAnalyzerScores ? `${Math.round(liveAnalyzerScores.correction_score_pct)}%` : undefined}
        title="Correlated flow: OCR Line Inspector Gutter -> Pre-Compile VFS, Diff View & Dual Scores"
        onClick={onClickAnalyzerConnector}
        testId="surface-connector-ocr-to-analyzer"
      />
      <button
        type="button"
        role="tab"
        aria-selected={workspaceMode === 'analyzer_sandbox'}
        className={`workspace-mode-pill ${workspaceMode === 'analyzer_sandbox' ? 'active' : ''}`}
        onClick={() => onSelectWorkspaceMode('analyzer_sandbox')}
      >
        <span>3. Analyzer &amp; Sandbox IDE</span>
      </button>
    </div>

    <div className="navbar-right">
      <DeviceMonitorPill apiBase={apiBase} />
      <div className="exec-mode-toggle" title="Switch between Headless Speed and Live Monitor">
        <button
          type="button"
          className={`exec-mode-btn headless ${headlessMode ? 'active' : ''}`}
          onClick={() => { if (!headlessMode) onToggleHeadlessMode(); }}
        >
          <span>Headless</span>
        </button>
        <button
          type="button"
          className={`exec-mode-btn live ${!headlessMode ? 'active' : ''}`}
          onClick={() => { if (headlessMode) onToggleHeadlessMode(); }}
        >
          <span>Live</span>
        </button>
      </div>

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

      {onToggleSideSheet && (
        <button
          type="button"
          className={`navbar-sidesheet-btn ${isSideSheetOpen ? 'active' : ''}`}
          data-testid="navbar-toggle-sidesheet-btn"
          onClick={onToggleSideSheet}
          title={isSideSheetOpen ? 'Close Contextual Side Sheet (Esc)' : 'Open Contextual Slide-Out Drawer (Device Studio, File Audit & Trace)'}
        >
          <PanelRight size={13} />
          <span>{sideSheetLabel || 'Drawer'}</span>
          {isSideSheetOpen && <span className="navbar-sidesheet-dot" />}
        </button>
      )}

      <button
        type="button"
        className="gear-btn"
        onClick={onOpenSettings}
        title="Settings"
        aria-label="Settings"
        style={{ width: '30px', height: '30px', display: 'inline-flex', alignItems: 'center', justifyContent: 'center' }}
      >
        <Settings size={15} />
      </button>
    </div>
  </header>
);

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
        <span className="rail-vertical-label">PROJECTS ({projectsCount})</span>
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
