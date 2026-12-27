import React from 'react';
import {
  Camera,
  ChevronLeft,
  Code2,
  Cpu,
  FileBarChart2,
  Keyboard,
  Layers,
  Monitor,
  MoreHorizontal,
  ScanLine,
  Smartphone,
  Terminal,
} from 'lucide-react';
import type { WorkspaceMode } from './StudioNavbar';
import type { SideSheetKind } from '../common/ContextualSideSheet';
import type { OcrAndCorrectionScores } from '../../types/dag';

export type RightFlyoutKind = Exclude<SideSheetKind, 'file_audit'>;

export interface RightWorkspaceSidebarProps {
  workspaceMode: WorkspaceMode;
  isBundleMapOpen?: boolean;
  onSelectWorkspaceMode: (mode: WorkspaceMode) => void;
  activeFlyout: RightFlyoutKind | null;
  onToggleFlyout: (kind: RightFlyoutKind) => void;
  framesCount: number;
  totalLines: number;
  liveAnalyzerScores: OcrAndCorrectionScores | null;
  isCaptureLoopRunning: boolean;
  hasTraceFrame: boolean;
  hasActiveBundleMap: boolean;
  onOpenActiveBundleMap?: () => void;
}

export const RIGHT_SIDEBAR_WIDTH_PX = 68;

export const RightWorkspaceSidebar: React.FC<RightWorkspaceSidebarProps> = ({
  workspaceMode,
  isBundleMapOpen = false,
  onSelectWorkspaceMode,
  activeFlyout,
  onToggleFlyout,
  framesCount,
  totalLines,
  liveAnalyzerScores,
  isCaptureLoopRunning,
  hasActiveBundleMap,
  onOpenActiveBundleMap,
}) => {
  const analyzerBadge = liveAnalyzerScores
    ? `${Math.round(liveAnalyzerScores.correction_score_pct)}%`
    : undefined;

  const isCaptureActive = !isBundleMapOpen && workspaceMode === 'capture_dag';
  const isOcrActive = !isBundleMapOpen && workspaceMode === 'ocr_inspector';
  const isSandboxActive = !isBundleMapOpen && workspaceMode === 'analyzer_sandbox';

  return (
    <nav
      className="right-workspace-sidebar"
      data-testid="right-workspace-sidebar"
      aria-label="Primary Workspaces and Fly-Out Tools"
      style={{ width: `${RIGHT_SIDEBAR_WIDTH_PX}px` }}
    >
      {/* Primary Mutually-Exclusive Workspaces */}
      <div className="right-rail-section" role="tablist" aria-label="Workspace Modes">
        <div className="right-rail-section-label">VIEWS</div>

        <button
          type="button"
          role="tab"
          aria-selected={isCaptureActive}
          className={`right-rail-nav-btn accent-emerald ${isCaptureActive ? 'active' : ''}`}
          data-testid="right-nav-capture-dag"
          onClick={() => onSelectWorkspaceMode('capture_dag')}
          title="Capture & DAG Flow — Comprehensive pipeline graph"
        >
          <span className="right-rail-active-bar" />
          <span className="right-rail-icon-wrap">
            <Camera size={17} />
            {isCaptureLoopRunning && <span className="right-rail-pulse-dot" />}
          </span>
          <span className="right-rail-label">Capture</span>
          {framesCount > 0 && <span className="right-rail-badge">{framesCount}f</span>}
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={isOcrActive}
          className={`right-rail-nav-btn accent-cyan ${isOcrActive ? 'active' : ''}`}
          data-testid="right-nav-ocr-inspector"
          onClick={() => onSelectWorkspaceMode('ocr_inspector')}
          title="OCR Line Inspector — Frame canvas & line-by-line verification"
        >
          <span className="right-rail-active-bar" />
          <span className="right-rail-icon-wrap">
            <ScanLine size={17} />
          </span>
          <span className="right-rail-label">OCR</span>
          {totalLines > 0 && (
            <span className="right-rail-badge">
              {totalLines >= 1000 ? `${(totalLines / 1000).toFixed(1)}k` : `${totalLines}L`}
            </span>
          )}
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={isSandboxActive}
          className={`right-rail-nav-btn accent-purple ${isSandboxActive ? 'active' : ''}`}
          data-testid="right-nav-analyzer-sandbox"
          onClick={() => onSelectWorkspaceMode('analyzer_sandbox')}
          title="Analyzer & Sandbox IDE — VFS tree, Bridge, Diff & AST"
        >
          <span className="right-rail-active-bar" />
          <span className="right-rail-icon-wrap">
            <Code2 size={17} />
          </span>
          <span className="right-rail-label">Sandbox</span>
          {analyzerBadge && <span className="right-rail-badge">{analyzerBadge}</span>}
        </button>

        {hasActiveBundleMap && onOpenActiveBundleMap && (
          <button
            type="button"
            role="tab"
            aria-selected={Boolean(isBundleMapOpen)}
            className={`right-rail-nav-btn accent-amber ${isBundleMapOpen ? 'active' : ''}`}
            data-testid="right-rail-open-bundle-map"
            onClick={onOpenActiveBundleMap}
            title="Bundle _map.md Inspector — Map frames, OCR & map.json"
          >
            <span className="right-rail-active-bar" />
            <span className="right-rail-icon-wrap">
              <Layers size={17} />
            </span>
            <span className="right-rail-label">Map</span>
          </button>
        )}
      </div>

      <div className="right-rail-divider" />

      {/* Minimal Non-Redundant Fly-Out Drawers */}
      <div className="right-rail-section" aria-label="Fly-Out Tools">
        <div className="right-rail-section-label">TOOLS</div>

        <button
          type="button"
          className={`right-rail-tool-btn ${activeFlyout === 'live_viewport' ? 'active' : ''}`}
          data-testid="right-rail-flyout-live-viewport"
          onClick={() => onToggleFlyout('live_viewport')}
          title="Live Desktop Viewport & Single Frame Review"
        >
          <span className="right-rail-flyout-caret"><ChevronLeft size={10} /></span>
          <Monitor size={16} />
          <span className="right-rail-label">Live Cam</span>
        </button>

        <button
          type="button"
          className={`right-rail-tool-btn ${activeFlyout === 'verified_lines' ? 'active' : ''}`}
          data-testid="right-rail-flyout-verified-lines"
          onClick={() => onToggleFlyout('verified_lines')}
          title="Verified Lines Database Viewer"
        >
          <span className="right-rail-flyout-caret"><ChevronLeft size={10} /></span>
          <Terminal size={16} />
          <span className="right-rail-label">Lines</span>
        </button>

        <button
          type="button"
          className={`right-rail-tool-btn ${activeFlyout === 'lower_views' ? 'active' : ''}`}
          data-testid="right-rail-flyout-lower-views"
          onClick={() => onToggleFlyout('lower_views')}
          title="Reports, Trace, Telemetry & Hardware Studio"
        >
          <span className="right-rail-flyout-caret"><ChevronLeft size={10} /></span>
          <MoreHorizontal size={16} />
          <span className="right-rail-label">More</span>
        </button>
      </div>
    </nav>
  );
};

export interface LowerLevelViewsDrawerContentProps {
  workspaceMode: WorkspaceMode;
  inspectorMode: 'live' | 'single' | 'ocr_inspect';
  onChangeInspectorMode: (mode: 'live' | 'single' | 'ocr_inspect') => void;
  onSelectWorkspaceMode: (mode: WorkspaceMode) => void;
  onOpenAnalyzerSubView: (viewMode: 'bridge' | 'editor' | 'diff' | 'lineage') => void;
  onOpenFramesReport: () => void;
  onOpenOcrReport: () => void;
  onOpenHeadlessTelemetry: () => void;
  onOpenDeviceStudio: (tab: 'kiosk' | 'device' | 'processes' | 'telemetry') => void;
  onOpenFrameTrace: () => void;
  onOpenActiveBundleMap?: () => void;
  onOpenLiveViewportFlyout?: (mode: 'live' | 'single') => void;
  onOpenVerifiedLinesFlyout?: () => void;
  framesCount: number;
  totalLines: number;
  issueCount: number;
  hasTraceFrame: boolean;
  hasActiveBundleMap: boolean;
  liveAnalyzerScores: OcrAndCorrectionScores | null;
  headlessMode: boolean;
}

export const LowerLevelViewsDrawerContent: React.FC<LowerLevelViewsDrawerContentProps> = ({
  onOpenAnalyzerSubView,
  onOpenFramesReport,
  onOpenOcrReport,
  onOpenHeadlessTelemetry,
  onOpenDeviceStudio,
  onOpenFrameTrace,
  framesCount,
  totalLines,
  issueCount,
  hasTraceFrame,
  headlessMode,
}) => (
  <div className="lower-views-drawer" data-testid="lower-views-drawer-content">
    {/* Group 1: Diagnostics & Audits (Unique non-rail tools) */}
    <div className="lower-views-group">
      <div className="lower-views-group-header">
        <FileBarChart2 size={13} color="#38bdf8" />
        <span>Reports &amp; Frame Trace</span>
      </div>
      <div className="lower-views-grid single-col">
        <button
          type="button"
          className="lower-view-card"
          data-testid="lower-view-frames-report"
          onClick={onOpenFramesReport}
        >
          <FileBarChart2 size={15} color="#34d399" />
          <div>
            <div className="lower-view-title">Frames Coverage Report</div>
            <div className="lower-view-desc">{framesCount.toLocaleString()} frame(s) · gaps, overlaps &amp; sequence audit</div>
          </div>
        </button>

        <button
          type="button"
          className="lower-view-card"
          data-testid="lower-view-ocr-report"
          onClick={onOpenOcrReport}
        >
          <FileBarChart2 size={15} color="#38bdf8" />
          <div>
            <div className="lower-view-title">OCR Diagnostics Report</div>
            <div className="lower-view-desc">{totalLines.toLocaleString()} line(s) · {issueCount} issue(s)</div>
          </div>
        </button>

        <button
          type="button"
          className="lower-view-card"
          data-testid="lower-view-frame-trace"
          disabled={!hasTraceFrame}
          onClick={onOpenFrameTrace}
        >
          <Keyboard size={15} color="#a78bfa" />
          <div>
            <div className="lower-view-title">Frame Event Trace</div>
            <div className="lower-view-desc">{hasTraceFrame ? 'Keystrokes & timing for active frame' : 'Select a frame to inspect its trace'}</div>
          </div>
        </button>
      </div>
    </div>

    {/* Group 2: System & Hardware */}
    <div className="lower-views-group">
      <div className="lower-views-group-header">
        <Smartphone size={13} color="#60a5fa" />
        <span>System &amp; Hardware</span>
      </div>
      <div className="lower-views-grid single-col">
        <button
          type="button"
          className="lower-view-card"
          data-testid="lower-view-headless-telemetry"
          onClick={onOpenHeadlessTelemetry}
        >
          <Cpu size={15} color="#c084fc" />
          <div>
            <div className="lower-view-title">Headless Telemetry</div>
            <div className="lower-view-desc">{headlessMode ? 'Headless speed mode active' : 'Coverage, throughput & speed summary'}</div>
          </div>
        </button>

        <button
          type="button"
          className="lower-view-card"
          data-testid="lower-view-device-studio"
          onClick={() => onOpenDeviceStudio('device')}
        >
          <Smartphone size={15} color="#38bdf8" />
          <div>
            <div className="lower-view-title">Pixel &amp; ADB Hardware Studio</div>
            <div className="lower-view-desc">Settings tab for Pixel view, Wireless ADB &amp; Kiosk</div>
          </div>
        </button>
      </div>
    </div>

    {/* Compact Analyzer Sub-Tab Shortcuts */}
    <div className="lower-views-group">
      <div className="lower-views-group-header">
        <Code2 size={13} color="#a78bfa" />
        <span>Sandbox Sub-Tabs</span>
      </div>
      <div className="lower-views-pill-row">
        <button type="button" className="lower-views-mini-pill" data-testid="lower-view-analyzer-bridge" onClick={() => onOpenAnalyzerSubView('bridge')}>Bridge</button>
        <button type="button" className="lower-views-mini-pill" data-testid="lower-view-analyzer-editor" onClick={() => onOpenAnalyzerSubView('editor')}>Editor</button>
        <button type="button" className="lower-views-mini-pill" data-testid="lower-view-analyzer-diff" onClick={() => onOpenAnalyzerSubView('diff')}>OCR Diff</button>
        <button type="button" className="lower-views-mini-pill" data-testid="lower-view-analyzer-lineage" onClick={() => onOpenAnalyzerSubView('lineage')}>Lineage</button>
      </div>
    </div>
  </div>
);
