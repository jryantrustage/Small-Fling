import React from 'react';
import { Download, Eye, EyeOff, FileText, FolderKanban, Maximize2, Monitor, Smartphone, Trash2, Zap } from 'lucide-react';
import { LiveResponsiveViewport } from '../LiveResponsiveViewport';
import type { AlignmentData, DeviceInfoData, MultipartBundleState, ProjectData } from '../../types';

export interface StartupLivePreviewWorkspaceProps {
  apiBase: string;
  streamKey: number;
  backendConnected: boolean;
  isCurrentDeviceConnected: boolean;
  devDisplayName: string;
  liveMode: 'desktop' | 'phone';
  onSwitchLiveMode: (mode: 'desktop' | 'phone') => void;
  alignmentData: AlignmentData;
  multipartState: MultipartBundleState;
  deviceInfo: DeviceInfoData | null;
  showBoundingBoxes: boolean;
  onToggleBoundingBoxes: () => void;
  isPreparingScreen: boolean;
  onPrepareScreen: () => void;
  isTransitioningNextPart: boolean;
  onTransitionNextPart: () => void;
  isAutoCreatingProject: boolean;
  isScanningFolderBundle: boolean;
  onAutoCreateProject: () => void;
  projects: ProjectData[];
  deletingProjectId: string | null;
  onSwitchProject: (id: string) => void;
  onExportMarkdown: (id: string, name: string) => void;
  onExportProject: (id: string, name: string) => void;
  onDeleteProject: (id: string, name: string) => void;
  onToggleHeadlessMode: () => void;
  onRefreshStream: () => void;
}

export const StartupLivePreviewWorkspace: React.FC<StartupLivePreviewWorkspaceProps> = ({
  apiBase, streamKey, backendConnected, isCurrentDeviceConnected, devDisplayName,
  liveMode, onSwitchLiveMode, alignmentData, multipartState, deviceInfo,
  showBoundingBoxes, onToggleBoundingBoxes, isPreparingScreen, onPrepareScreen,
  isTransitioningNextPart, onTransitionNextPart, isAutoCreatingProject, isScanningFolderBundle,
  onAutoCreateProject, projects, deletingProjectId, onSwitchProject, onExportMarkdown,
  onExportProject, onDeleteProject, onToggleHeadlessMode, onRefreshStream,
}) => (
  <main className="frame-inspector-panel startup-live-mobile-workspace" style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', background: '#090d16' }}>
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '10px', padding: '10px 16px', background: 'linear-gradient(180deg, #161b22 0%, #0d1117 100%)', borderBottom: '1px solid #30363d', flexShrink: 0 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
          <span style={{ width: '8px', height: '8px', borderRadius: '50%', background: isCurrentDeviceConnected ? '#00ff9d' : '#ef4444', boxShadow: isCurrentDeviceConnected ? '0 0 8px #00ff9d' : 'none' }} />
          <strong style={{ fontSize: '12.5px', color: '#f0f6fc' }}>LIVE {devDisplayName} PREVIEW</strong>
        </div>

        <div style={{ display: 'inline-flex', alignItems: 'center', background: '#0d1117', border: '1px solid #30363d', borderRadius: '4px', padding: '1px' }}>
          {(['desktop', 'phone'] as const).map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => onSwitchLiveMode(m)}
              style={{ padding: '2px 8px', height: '22px', fontSize: '10px', fontWeight: liveMode === m ? 700 : 500, background: liveMode === m ? '#2563eb' : 'transparent', color: liveMode === m ? '#fff' : '#8b949e', display: 'flex', alignItems: 'center', gap: '4px', border: 'none', cursor: 'pointer' }}
            >
              {m === 'desktop' ? <Monitor size={11} /> : <Smartphone size={11} />}
              <span>{m === 'desktop' ? 'DESKTOP (1080p)' : 'PHONE MIRROR'}</span>
            </button>
          ))}
        </div>

        {alignmentData.file_name ? (
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', background: 'rgba(56, 189, 248, 0.12)', border: '1px solid rgba(56, 189, 248, 0.35)', borderRadius: '6px', padding: '3px 9px', fontSize: '11.5px', color: '#38bdf8', fontFamily: 'monospace' }}>
            <FileText size={12} />
            <strong>{alignmentData.file_name}</strong>
            {(alignmentData.is_multipart || multipartState.is_multipart || alignmentData.file_name.toLowerCase().includes('part')) && (
              <span style={{ background: 'rgba(16, 185, 129, 0.2)', color: '#00ff9d', padding: '1px 6px', borderRadius: '4px', fontSize: '10px', fontWeight: 800 }}>
                PART {alignmentData.part_number || multipartState.current_part || 1}
                {(alignmentData.total_parts || multipartState.total_parts) ? ` OF ${alignmentData.total_parts || multipartState.total_parts}` : ''}
              </span>
            )}
          </div>
        ) : (
          <span style={{ fontSize: '11.5px', color: '#8b949e' }}>Verify mobile screen state below before initializing project</span>
        )}
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
        <button type="button" className="btn btn-sm btn-outline" onClick={onPrepareScreen} disabled={isPreparingScreen} title="Maximizes floating markdown editor window, switches to Edit Mode and Dark Mode" style={{ padding: '4px 9px', fontSize: '11px' }}>
          <Maximize2 size={11} color="var(--color-purple)" /><span>{isPreparingScreen ? 'Preparing...' : 'Maximize + Edit + Dark'}</span>
        </button>
        <button type="button" className="btn btn-sm btn-outline" onClick={onTransitionNextPart} disabled={isTransitioningNextPart} title="Clicks top-left Back Arrow to return to Teams folder list, opens the next part in sequence, and maximizes editor in Edit + Dark Mode" style={{ padding: '4px 9px', fontSize: '11px' }}>
          <span>{isTransitioningNextPart ? 'Opening Next...' : 'Exit & Next Part'}</span>
        </button>
        <button type="button" className="btn btn-sm btn-primary" data-testid="empty-state-auto-new-project-btn" disabled={isAutoCreatingProject || isScanningFolderBundle} onClick={onAutoCreateProject} style={{ padding: '4px 10px', fontSize: '11px' }} title="Auto-detects the active bundle name, creates the project without prompting, and runs the full DAG pipeline (P0 → P1 → P2 → P3)">
          <Zap size={11} /><span>{isAutoCreatingProject ? 'Detecting & Starting...' : 'Auto-Detect & Run Full DAG'}</span>
        </button>
        <button type="button" className={`live-ai-boxes-btn ${showBoundingBoxes ? 'active' : ''}`} onClick={onToggleBoundingBoxes} style={{ padding: '4px 8px', height: '26px', fontSize: '10.5px' }} title="Toggle Content Framing Overlays on Live Mobile View">
          {showBoundingBoxes ? <Eye size={11} /> : <EyeOff size={11} />}<span>Framing</span>
        </button>
      </div>
    </div>

    {projects.length > 0 && (
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', padding: '6px 16px', background: '#0d1117', borderBottom: '1px solid #21262d', fontSize: '11px' }}>
        <span style={{ color: '#8b949e', fontWeight: 600 }}>Existing Projects:</span>
        {projects.map((p) => (
          <div key={p.id} style={{ display: 'inline-flex', alignItems: 'center', background: '#161b22', border: '1px solid #30363d', borderRadius: '6px', overflow: 'hidden', gap: '2px', paddingRight: '2px' }}>
            <button type="button" onClick={() => onSwitchProject(p.id)} style={{ display: 'flex', alignItems: 'center', gap: '5px', fontSize: '11px', padding: '3px 9px', border: 'none', background: 'transparent', color: '#e6edf3', cursor: 'pointer' }}>
              <FolderKanban size={11} color="#00ff9d" /><span>{p.name}</span><span style={{ color: '#8b949e' }}>({p.frame_count ?? 0}f)</span>
            </button>
            <button type="button" className="btn-download-action variant-markdown" onClick={(e) => { e.stopPropagation(); onExportMarkdown(p.id, p.name); }} title={`Download Markdown (.md) • Downloaded ${p.markdown_download_count ?? 0} time(s)`} style={{ padding: '2px 5px', fontSize: '9.5px' }}>
              <Download size={10} /><span>MD</span><span className="download-counter-badge">{p.markdown_download_count ?? 0}</span>
            </button>
            <button type="button" className="btn-download-action variant-project" onClick={(e) => { e.stopPropagation(); onExportProject(p.id, p.name); }} title={`Download Project Archive (.zip) • Downloaded ${p.project_download_count ?? 0} time(s)`} style={{ padding: '2px 5px', fontSize: '9.5px' }}>
              <Download size={10} /><span>ZIP</span><span className="download-counter-badge">{p.project_download_count ?? 0}</span>
            </button>
            <button type="button" className="btn-text-danger" onClick={(e) => { e.stopPropagation(); onDeleteProject(p.id, p.name); }} disabled={deletingProjectId === p.id} style={{ padding: '3px 6px', borderLeft: '1px solid #30363d', background: 'transparent' }}>
              <Trash2 size={11} />
            </button>
          </div>
        ))}
      </div>
    )}

    <div style={{ flex: 1, position: 'relative', overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
      <LiveResponsiveViewport
        streamUrl={`${apiBase}/api/device/stream?mode=${liveMode}&serial=${encodeURIComponent(deviceInfo?.active_serial || '')}&t=${streamKey}`}
        fallbackUrl={`${apiBase}/api/device/screen?mode=${liveMode}&serial=${encodeURIComponent(deviceInfo?.active_serial || '')}&t=${streamKey}`}
        paused={!backendConnected}
        liveMode={liveMode}
        onSwitchLiveMode={onSwitchLiveMode}
        alignmentData={alignmentData}
        showBoundingBoxes={showBoundingBoxes}
        deviceInfo={deviceInfo}
        metaResolution={alignmentData?.resolution}
        headlessMode={false}
        onToggleHeadlessMode={onToggleHeadlessMode}
        onRefreshStream={onRefreshStream}
        topCallout={
          <div className="gutter-line-callout top">
            <span className="gutter-callout-icon">▲</span>
            <span className="gutter-callout-label">TOP GUTTER:</span>
            <span className="gutter-callout-value">{alignmentData.first_line_number ? `Line #${alignmentData.first_line_number}` : 'Detecting...'}</span>
            {alignmentData.file_name && <span style={{ marginLeft: '12px', color: '#38bdf8', fontWeight: 700 }}>📄 {alignmentData.file_name}</span>}
          </div>
        }
        bottomCallout={
          <div className="gutter-line-callout bottom">
            <span className="gutter-callout-icon">▼</span>
            <span className="gutter-callout-label">BOTTOM GUTTER:</span>
            <span className="gutter-callout-value">{alignmentData.last_line_number ? `Line #${alignmentData.last_line_number}` : 'Detecting...'}</span>
          </div>
        }
      />
    </div>
  </main>
);
