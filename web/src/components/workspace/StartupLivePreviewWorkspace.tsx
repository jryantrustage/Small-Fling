import React from 'react';
import { Eye, EyeOff, Maximize2, Monitor, Smartphone } from 'lucide-react';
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
  apiBase, streamKey, backendConnected, liveMode, onSwitchLiveMode, alignmentData,
  deviceInfo, showBoundingBoxes, onToggleBoundingBoxes, isPreparingScreen, onPrepareScreen,
  isTransitioningNextPart, onTransitionNextPart, onToggleHeadlessMode, onRefreshStream,
}) => (
  <main className="frame-inspector-panel startup-live-mobile-workspace" style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', background: '#090d16' }}>
    {/* Single Minimal Display Control Strip (no duplicate titles, project lists, or Start buttons) */}
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '6px', padding: '4px 8px', background: '#0d1117', borderBottom: '1px solid #21262d', flexShrink: 0 }}>
      <div className="ui-segmented">
        {(['desktop', 'phone'] as const).map((m) => (
          <button
            key={m}
            type="button"
            className={`ui-segmented-btn ${liveMode === m ? 'active' : ''}`}
            onClick={() => onSwitchLiveMode(m)}
            style={{ padding: '2px 7px', fontSize: '10px' }}
          >
            {m === 'desktop' ? <Monitor size={10} /> : <Smartphone size={10} />}
            <span>{m === 'desktop' ? 'Desktop' : 'Phone'}</span>
          </button>
        ))}
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '5px', flexWrap: 'wrap' }}>
        <button type="button" className="ui-icon-btn" onClick={onPrepareScreen} disabled={isPreparingScreen} title="Maximizes floating markdown editor window, switches to Edit Mode and Dark Mode" style={{ height: '21px', fontSize: '10px', padding: '0 6px' }}>
          <Maximize2 size={10} color="var(--color-purple)" /><span>{isPreparingScreen ? 'Preparing...' : 'Edit + Dark'}</span>
        </button>
        <button type="button" className="ui-icon-btn" onClick={onTransitionNextPart} disabled={isTransitioningNextPart} title="Return to Teams folder list and open the next part in sequence" style={{ height: '21px', fontSize: '10px', padding: '0 6px' }}>
          <span>{isTransitioningNextPart ? 'Opening...' : 'Next Part'}</span>
        </button>
        <button type="button" className={`live-ai-boxes-btn ${showBoundingBoxes ? 'active' : ''}`} onClick={onToggleBoundingBoxes} style={{ padding: '2px 6px', height: '21px', fontSize: '10px' }} title="Toggle Content Framing Overlays">
          {showBoundingBoxes ? <Eye size={10} /> : <EyeOff size={10} />}<span>Framing</span>
        </button>
      </div>
    </div>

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
            <span className="gutter-callout-label">TOP:</span>
            <span className="gutter-callout-value">{alignmentData.first_line_number ? `Ln #${alignmentData.first_line_number}` : 'Detecting...'}</span>
          </div>
        }
        bottomCallout={
          <div className="gutter-line-callout bottom">
            <span className="gutter-callout-icon">▼</span>
            <span className="gutter-callout-label">BOTTOM:</span>
            <span className="gutter-callout-value">{alignmentData.last_line_number ? `Ln #${alignmentData.last_line_number}` : 'Detecting...'}</span>
          </div>
        }
      />
    </div>
  </main>
);
