import React from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Code2,
  Database,
  FileCheck2,
  FolderKanban,
  FolderOpen,
  GitBranch,
  Loader2,
  Maximize2,
  Monitor,
  Network,
  PanelLeft,
  RefreshCw,
  RotateCcw,
  ScanLine,
  Settings,
  Square,
  Terminal,
} from 'lucide-react';
import type { VisiblePanesMap, WorkbenchPaneId } from '../../hooks/useWorkspaceLayout';
import type { ConnectionSyncState } from '../../hooks/useBackendPolling';
import { DeviceMonitorPill } from '../DeviceMonitorPill';
import type { AlertMapTarget, AlertPartTarget } from '../../utils/stallAlertLinks';
import type { OcrAndCorrectionScores } from '../../types/dag';
import type { ProjectBundleGroup, ProjectData } from '../../types';

export type WorkspaceMode = 'capture_dag' | 'ocr_inspector' | 'analyzer_sandbox';

const STATIC_PRIMARY_PANES: Array<{ id: WorkbenchPaneId; label: string; accent: string; icon: React.ReactNode; title: string }> = [
  { id: 'explorer', label: 'Explorer', accent: '#a78bfa', icon: <FolderKanban size={12} />, title: 'Toggle Projects & Frames Explorer pane (additive — never closes other panes)' },
  { id: 'dag', label: 'DAG', accent: '#34d399', icon: <GitBranch size={12} />, title: 'Toggle Comprehensive Live DAG Flow pane' },
  { id: 'live_cam', label: 'Capture', accent: '#10b981', icon: <Monitor size={12} />, title: 'Capture' },
  { id: 'ocr_inspector', label: 'OCR', accent: '#38bdf8', icon: <ScanLine size={12} />, title: 'Toggle OCR Line Inspector pane' },
  { id: 'analyzer_sandbox', label: 'Sandbox', accent: '#c084fc', icon: <Code2 size={12} />, title: 'Toggle Analyzer & Sandbox IDE pane' },
];

const STATIC_COMPANION_PANES: Array<{ id: WorkbenchPaneId; label: string; accent: string; icon: React.ReactNode; title: string }> = [
  { id: 'verified_lines', label: 'Lines', accent: '#22d3ee', icon: <Terminal size={12} />, title: 'Dock Verified Lines viewer alongside active panes' },
  { id: 'file_audit', label: 'Audit', accent: '#34d399', icon: <FileCheck2 size={12} />, title: 'Dock File Audit & Source PNG Proof alongside active panes' },
];

export interface StudioNavbarProps {
  apiBase: string;
  projectImportInputRef: React.RefObject<HTMLInputElement | null>;
  onImportProjectFile: (file: File) => void;
  isCurrentDeviceConnected: boolean;
  visiblePanes: VisiblePanesMap;
  soloPaneId: WorkbenchPaneId | null;
  onTogglePane: (paneId: WorkbenchPaneId) => void;
  onResetLayout: () => void;
  activeProjectName?: string;
  activePartLabel?: string;
  verifiedFilesCount?: number;
  totalFilesCount?: number;
  isCaptureLoopRunning: boolean;
  isAnyPipelineRunning?: boolean;
  isScanHaltedOrPaused?: boolean;
  canResumePipeline?: boolean;
  pipelineActionMode?: 'resume' | 'run';
  onChangePipelineActionMode?: (mode: 'resume' | 'run') => void;
  onAbortScan?: () => void;
  runningGroupCodes?: string[];
  platformMasterConfirmedCount?: number;
  framesCount: number;
  liveAnalyzerScores: OcrAndCorrectionScores | null;
  headlessMode: boolean;
  onToggleHeadlessMode: () => void;
  globalCurrentLine: number;
  globalTargetLines: number;
  globalPercent: number;
  wsConnected?: boolean;
  latencyMs?: number;
  onToggleTelemetry: () => void;
  onPrimaryPipelineAction: () => void;
  onOpenSettings: () => void;
  onOpenArchitectureDashboard?: () => void;
  onOpenMapAtTarget?: (target: AlertMapTarget) => void;
  onOpenPartAtLine?: (target: AlertPartTarget) => void;
}

export const StudioNavbar: React.FC<StudioNavbarProps> = ({
  apiBase,
  projectImportInputRef,
  onImportProjectFile,
  isCurrentDeviceConnected,
  visiblePanes,
  soloPaneId,
  onTogglePane,
  onResetLayout,
  activeProjectName,
  activePartLabel,
  verifiedFilesCount = 0,
  totalFilesCount = 0,
  isCaptureLoopRunning,
  isAnyPipelineRunning = false,
  isScanHaltedOrPaused = false,
  canResumePipeline = false,
  pipelineActionMode = 'resume',
  onChangePipelineActionMode,
  onAbortScan,
  runningGroupCodes = [],
  platformMasterConfirmedCount = 0,
  framesCount,
  globalCurrentLine,
  globalTargetLines,
  globalPercent,
  wsConnected = false,
  latencyMs = 0,
  onToggleTelemetry,
  onPrimaryPipelineAction,
  onOpenSettings,
  onOpenArchitectureDashboard,
  onOpenMapAtTarget,
  onOpenPartAtLine,
}) => {
  const allFilesVerified = totalFilesCount > 0 && verifiedFilesCount >= totalFilesCount;

  return (
  <header className="unified-top-navbar static-command-navbar">
    <div className="navbar-left">
      <div className="brand-group" style={{ display: 'flex', alignItems: 'center', gap: '7px', marginRight: '2px' }}>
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

      <button
        type="button"
        aria-pressed={Boolean(visiblePanes.platform_master)}
        className={`navbar-platform-master-btn ${visiblePanes.platform_master ? 'is-active' : ''}`}
        data-testid="navbar-platform-master-btn"
        onClick={() => onTogglePane('platform_master')}
        title="Platform Master Registry — Cumulative 100%-confirmed master files across all 7 platform repositories"
      >
        <span className="navbar-pm-dot" />
        <Database size={12} />
        <span>Platform Master</span>
        {platformMasterConfirmedCount > 0 && (
          <span className="navbar-pm-count-badge" data-testid="navbar-platform-master-count">
            {platformMasterConfirmedCount.toLocaleString()} ✔
          </span>
        )}
      </button>

      {activeProjectName && (
        <div
          className="navbar-active-proj-pill static-context-chip"
          data-testid="navbar-active-project-pill"
          title={`Active project: ${activeProjectName}${activePartLabel ? ` (${activePartLabel})` : ''}${framesCount > 0 ? ` · ${framesCount} frames` : ''}`}
        >
          <FolderOpen size={11} color="#a78bfa" />
          <span className="navbar-active-proj-name">{activeProjectName}</span>
          {activePartLabel && <span className="navbar-active-part-tag">{activePartLabel}</span>}
          {totalFilesCount > 0 && (
            <span
              className={`navbar-verify-badge compact ${allFilesVerified ? 'exact' : ''}`}
              data-testid="navbar-verified-files-badge"
            >
              {allFilesVerified && <CheckCircle2 size={10} />}
              <span>{verifiedFilesCount}/{totalFilesCount}</span>
            </span>
          )}
        </div>
      )}
    </div>

    {/* FIXED, STATIC Simultaneous Pane Controls — NEVER shifts, NEVER hides sibling controls */}
    <nav className="navbar-center static-pane-dock" data-testid="simultaneous-pane-bar" aria-label="Simultaneous Workspace Panes">
      <div className="static-pane-group" role="group" aria-label="Core Simultaneous Panes">
        {STATIC_PRIMARY_PANES.map((pane) => {
          const isOn = Boolean(visiblePanes[pane.id]);
          const isSolo = soloPaneId === pane.id;
          return (
            <button
              key={pane.id}
              type="button"
              aria-pressed={isOn}
              className={`static-pane-chip ${isOn ? 'is-on' : ''} ${isSolo ? 'is-solo' : ''}`}
              data-testid={`pane-toggle-${pane.id}`}
              style={{ ['--pane-accent' as any]: pane.accent }}
              onClick={() => onTogglePane(pane.id)}
              title={pane.title}
            >
              <span className="static-pane-dot" />
              {pane.icon}
              <span>{pane.label}</span>
            </button>
          );
        })}
      </div>

      <span className="static-pane-sep" aria-hidden="true" />

      <div className="static-pane-group" role="group" aria-label="Companion Simultaneous Panes">
        {STATIC_COMPANION_PANES.map((pane) => {
          const isOn = Boolean(visiblePanes[pane.id]);
          const isSolo = soloPaneId === pane.id;
          return (
            <button
              key={pane.id}
              type="button"
              aria-pressed={isOn}
              className={`static-pane-chip companion ${isOn ? 'is-on' : ''} ${isSolo ? 'is-solo' : ''}`}
              data-testid={`pane-toggle-${pane.id}`}
              style={{ ['--pane-accent' as any]: pane.accent }}
              onClick={() => onTogglePane(pane.id)}
              title={pane.title}
            >
              <span className="static-pane-dot" />
              {pane.icon}
              <span>{pane.label}</span>
            </button>
          );
        })}

        <button
          type="button"
          className="static-pane-reset-btn"
          data-testid="pane-layout-reset-btn"
          onClick={onResetLayout}
          title="Restore balanced simultaneous 5-pane layout (Explorer + DAG + Capture + OCR + Sandbox)"
          aria-label="Reset simultaneous layout"
        >
          <RotateCcw size={11} />
        </button>
      </div>
    </nav>

    <div className="navbar-right">
      <DeviceMonitorPill
        apiBase={apiBase}
        onOpenMapAtTarget={onOpenMapAtTarget}
        onOpenPartAtLine={onOpenPartAtLine}
      />

      <div
        className="global-progress-pill"
        data-testid="navbar-telemetry-pill"
        onClick={onToggleTelemetry}
        style={{ cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '5px' }}
        title={`Live Telemetry & Event Stream (${wsConnected ? 'WS Live' : 'Polling'}${latencyMs > 0 ? ` · ${latencyMs}ms` : ''}) — Click to expand`}
      >
        <span
          style={{
            width: '6px',
            height: '6px',
            borderRadius: '50%',
            background: wsConnected ? '#34d399' : '#fbbf24',
            boxShadow: wsConnected ? '0 0 6px #34d399' : 'none',
            flexShrink: 0,
          }}
        />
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

      {onOpenArchitectureDashboard && (
        <button
          type="button"
          className="navbar-arch-btn"
          data-testid="navbar-arch-dashboard-btn"
          onClick={onOpenArchitectureDashboard}
          title="Live Architecture & Data Persistence Dashboard (PostgreSQL / SQLite, Web UI, Pixel 8 Pro & Pixel 10 Pro XL)"
        >
          <Network size={12} />
          <span>Arch</span>
        </button>
      )}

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
  connectionSync?: ConnectionSyncState;
  onRetryNow: () => void;
}

export const BackendStatusBanners: React.FC<BackendStatusBannersProps> = ({
  backendConnected,
  connectionBannerKind,
  backendSupervisorStatus,
  backendUnreachableReason,
  connectionSync,
  onRetryNow,
}) => {
  const phase = connectionSync?.phase ?? (backendConnected ? 'connected' : 'retry_countdown');
  const countdownSeconds = connectionSync?.countdownSeconds ?? 0;
  const countdownTotal = Math.max(1, connectionSync?.countdownTotalSeconds ?? 5);
  const countdownFillPct = Math.max(0, Math.min(100, Math.round((countdownSeconds / countdownTotal) * 100)));
  const syncPct = Math.max(0, Math.min(100, Math.round(connectionSync?.syncProgressPct ?? 0)));
  const syncStageLabel = connectionSync?.syncStageLabel || 'Initializing and synchronizing server state...';
  const syncStepsCompleted = connectionSync?.syncStepsCompleted ?? 0;
  const syncStepsTotal = connectionSync?.syncStepsTotal ?? 5;
  const isSyncComplete = syncPct >= 100;

  return (
    <>
      {/* Phase 1: Startup — calm establishing state (NEVER shows a harsh failure wall on load) */}
      {phase === 'establishing' && (
        <div
          className="conn-banner establishing"
          data-testid="backend-establishing-banner"
          data-connection-phase="establishing"
          title={backendUnreachableReason || 'Establishing initial connection to Rehydrate server'}
        >
          <div className="conn-banner-row">
            <Loader2 size={13} className="spin" color="#38bdf8" />
            <span className="conn-banner-text">Establishing connection to server...</span>
            {backendSupervisorStatus && (backendSupervisorStatus === 'starting' || backendSupervisorStatus === 'restarting') && (
              <span className="conn-status-pill cyan">Server warming up</span>
            )}
          </div>
          <div className="conn-bottom-track">
            <div className="conn-bottom-shimmer" />
          </div>
        </div>
      )}

      {/* Phase 2: Interrupted — calm live countdown before automatic retry */}
      {phase === 'retry_countdown' && (
        <div
          className="conn-banner countdown"
          data-testid="backend-unreachable-banner"
          data-connection-phase="retry_countdown"
          title={backendUnreachableReason || 'Connection interrupted — automatic retry scheduled'}
        >
          <div className="conn-banner-row">
            <RefreshCw size={13} color="#fbbf24" />
            <span className="conn-banner-text">
              Connection interrupted &mdash; Attempting retry connection in{' '}
              <strong data-testid="backend-retry-countdown-value">{countdownSeconds}</strong>{' '}
              {countdownSeconds === 1 ? 'second' : 'seconds'}
            </span>
            <span className="conn-status-pill amber">
              Attempt #{Math.max(1, connectionSync?.retryAttempt ?? 1)}
            </span>
            <button
              type="button"
              className="conn-retry-btn"
              data-testid="backend-retry-now-btn"
              onClick={onRetryNow}
            >
              Retry Now
            </button>
          </div>
          <div className="conn-bottom-track">
            <div className="conn-bottom-fill amber" style={{ width: `${countdownFillPct}%` }} />
          </div>
        </div>
      )}

      {/* Phase 3: Countdown exceeded / post-handshake — determinate Data Initialization & State Sync Progress Bar */}
      {phase === 'initializing_sync' && (
        <div
          className={`conn-banner syncing ${isSyncComplete ? 'complete' : ''}`}
          data-testid="backend-sync-banner"
          data-connection-phase="initializing_sync"
        >
          <div className="conn-banner-row">
            {isSyncComplete ? (
              <CheckCircle2 size={13} color="#34d399" />
            ) : (
              <Loader2 size={13} className="spin" color="#34d399" />
            )}
            <span className="conn-banner-text" data-testid="backend-sync-stage-label">
              {syncStageLabel}
            </span>
            <div className="conn-sync-progress-wrap">
              <div
                className="conn-sync-progress-track"
                role="progressbar"
                aria-label="Initializing and synchronizing server state"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={syncPct}
                data-testid="backend-sync-progress-bar"
              >
                <div className="conn-sync-progress-fill" style={{ width: `${syncPct}%` }} />
              </div>
              <span className="conn-sync-pct" data-testid="backend-sync-pct">{syncPct}%</span>
              <span className="conn-status-pill emerald">
                {syncStepsCompleted}/{syncStepsTotal}
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Direct FastAPI Failover (Vite dev proxy unavailable while :8000 is healthy) */}
      {backendConnected && phase === 'connected' && connectionBannerKind === 'vite_failover' && (
        <div
          className="conn-banner failover"
          data-testid="vite-failover-banner"
        >
          <div className="conn-banner-row">
            <AlertTriangle size={13} color="#e3b341" />
            <span className="conn-banner-text">
              Vite dev server (port 5173) unreachable &mdash; Live failover active directly on FastAPI port 8000.
            </span>
            {backendUnreachableReason && (
              <span className="conn-detail-note">({backendUnreachableReason})</span>
            )}
          </div>
        </div>
      )}
    </>
  );
};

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
