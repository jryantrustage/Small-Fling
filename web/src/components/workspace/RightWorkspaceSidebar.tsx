import React from 'react';
import {
  Camera,
  ChevronLeft,
  Code2,
  Cpu,
  FileBarChart2,
  GitBranch,
  Keyboard,
  Layers,
  Monitor,
  MoreHorizontal,
  ScanLine,
  Smartphone,
  Terminal,
} from 'lucide-react';
import type { WorkspaceMode } from './StudioNavbar';
import type { LeftDrawerKind, RightDrawerKind } from '../common/ContextualSideSheet';
import type { OcrAndCorrectionScores } from '../../types/dag';

export type RightFlyoutKind = RightDrawerKind;

export interface RightWorkspaceSidebarProps {
  activeRightDrawer: RightDrawerKind | null;
  activeLeftDrawer: LeftDrawerKind | null;
  onFocusDagCanvas: () => void;
  onToggleRightDrawer: (kind: RightDrawerKind) => void;
  onToggleLeftDrawer?: (kind: LeftDrawerKind) => void;
  framesCount: number;
  totalLines: number;
  liveAnalyzerScores: OcrAndCorrectionScores | null;
  isCaptureLoopRunning: boolean;
  hasTraceFrame: boolean;
  hasActiveBundleMap: boolean;
}

export const RIGHT_SIDEBAR_WIDTH_PX = 72;

export const RightWorkspaceSidebar: React.FC<RightWorkspaceSidebarProps> = ({
  activeRightDrawer,
  activeLeftDrawer,
  onFocusDagCanvas,
  onToggleRightDrawer,
  framesCount,
  totalLines,
  liveAnalyzerScores,
  isCaptureLoopRunning,
}) => {
  const analyzerBadge = liveAnalyzerScores
    ? `${Math.round(liveAnalyzerScores.correction_score_pct)}%`
    : undefined;

  const isDagFocused = !activeRightDrawer && !activeLeftDrawer;

  return (
    <nav
      className="right-workspace-sidebar"
      data-testid="right-workspace-sidebar"
      aria-label="Center DAG & Right Pull-Out Drawers"
      style={{ width: `${RIGHT_SIDEBAR_WIDTH_PX}px` }}
    >
      {/* Center Stage Focus Button: Returns unobstructed view to Comprehensive DAG Canvas */}
      <div className="right-rail-section" aria-label="Center Stage">
        <div className="right-rail-section-label">STAGE</div>
        <button
          type="button"
          className={`right-rail-nav-btn accent-emerald ${isDagFocused ? 'active' : ''}`}
          data-testid="right-nav-capture-dag"
          onClick={onFocusDagCanvas}
          title="Focus Center Comprehensive DAG Canvas (tuck open drawers)"
        >
          <span className="right-rail-active-bar" />
          <span className="right-rail-icon-wrap">
            <GitBranch size={17} />
            {isCaptureLoopRunning && <span className="right-rail-pulse-dot" />}
          </span>
          <span className="right-rail-label">DAG Flow</span>
          {framesCount > 0 && <span className="right-rail-badge">{framesCount}f</span>}
        </button>
      </div>

      <div className="right-rail-divider" />

      {/* Right Pull-Out Drawers (slide out smoothly from under the Right Sidebar; all Full-Screen maximizable) */}
      <div className="right-rail-section" role="tablist" aria-label="Right Pull-Out Drawers">
        <div className="right-rail-section-label">DRAWERS</div>

        <button
          type="button"
          role="tab"
          aria-selected={activeRightDrawer === 'ocr_inspector'}
          className={`right-rail-nav-btn accent-cyan pullout-trigger ${activeRightDrawer === 'ocr_inspector' ? 'active' : ''}`}
          data-testid="right-nav-ocr-inspector"
          onClick={() => onToggleRightDrawer('ocr_inspector')}
          title="Pull out OCR Line Inspector — frame canvas & line-by-line verification (supports Full Screen)"
        >
          <span className="right-rail-flyout-caret"><ChevronLeft size={10} /></span>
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
          aria-selected={activeRightDrawer === 'analyzer_sandbox'}
          className={`right-rail-nav-btn accent-purple pullout-trigger ${activeRightDrawer === 'analyzer_sandbox' ? 'active' : ''}`}
          data-testid="right-nav-analyzer-sandbox"
          onClick={() => onToggleRightDrawer('analyzer_sandbox')}
          title="Pull out Analyzer & Sandbox IDE — VFS tree, Monaco editor, Diff & AST (supports Full Screen)"
        >
          <span className="right-rail-flyout-caret"><ChevronLeft size={10} /></span>
          <span className="right-rail-active-bar" />
          <span className="right-rail-icon-wrap">
            <Code2 size={17} />
          </span>
          <span className="right-rail-label">Sandbox</span>
          {analyzerBadge && <span className="right-rail-badge">{analyzerBadge}</span>}
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeRightDrawer === 'live_viewport'}
          className={`right-rail-nav-btn accent-emerald pullout-trigger ${activeRightDrawer === 'live_viewport' ? 'active' : ''}`}
          data-testid="right-rail-flyout-live-viewport"
          onClick={() => onToggleRightDrawer('live_viewport')}
          title="Pull out Live Desktop Viewport & Single Frame Review (supports Full Screen)"
        >
          <span className="right-rail-flyout-caret"><ChevronLeft size={10} /></span>
          <span className="right-rail-active-bar" />
          <span className="right-rail-icon-wrap">
            <Monitor size={16} />
          </span>
          <span className="right-rail-label">Live Cam</span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeRightDrawer === 'verified_lines'}
          className={`right-rail-nav-btn accent-cyan pullout-trigger ${activeRightDrawer === 'verified_lines' ? 'active' : ''}`}
          data-testid="right-rail-flyout-verified-lines"
          onClick={() => onToggleRightDrawer('verified_lines')}
          title="Pull out Verified Lines Database Viewer (supports Full Screen)"
        >
          <span className="right-rail-flyout-caret"><ChevronLeft size={10} /></span>
          <span className="right-rail-active-bar" />
          <span className="right-rail-icon-wrap">
            <Terminal size={16} />
          </span>
          <span className="right-rail-label">Lines</span>
        </button>
      </div>

      <div className="right-rail-divider" />

      <div className="right-rail-section" aria-label="Reports & Hardware Tools">
        <div className="right-rail-section-label">TOOLS</div>

        <button
          type="button"
          className={`right-rail-tool-btn ${activeRightDrawer === 'lower_views' || activeRightDrawer === 'frame_trace' ? 'active' : ''}`}
          data-testid="right-rail-flyout-lower-views"
          onClick={() => onToggleRightDrawer('lower_views')}
          title="Pull out Reports, Frame Trace, Headless Telemetry & Hardware Studio"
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
  onOpenActiveBundleMap,
  framesCount,
  totalLines,
  issueCount,
  hasTraceFrame,
  hasActiveBundleMap,
  headlessMode,
}) => (
  <div className="lower-views-drawer" data-testid="lower-views-drawer-content">
    {/* Group 1: Diagnostics & Audits */}
    <div className="lower-views-group">
      <div className="lower-views-group-header">
        <FileBarChart2 size={13} color="#38bdf8" />
        <span>Reports &amp; Diagnostics</span>
      </div>
      <div className="lower-views-grid single-col">
        <button
          type="button"
          className="lower-view-card"
          data-testid="lower-view-frames-report"
          onClick={onOpenFramesReport}
        >
          <Camera size={15} color="#34d399" />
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

        {hasActiveBundleMap && onOpenActiveBundleMap && (
          <button
            type="button"
            className="lower-view-card"
            data-testid="lower-view-bundle-map"
            onClick={onOpenActiveBundleMap}
          >
            <Layers size={15} color="#f59e0b" />
            <div>
              <div className="lower-view-title">Bundle _map.md Explorer</div>
              <div className="lower-view-desc">Opens in Left Pull-Out Drawer · map frames &amp; map.json</div>
            </div>
          </button>
        )}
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

    {/* Compact Sandbox Sub-Tab Shortcuts */}
    <div className="lower-views-group">
      <div className="lower-views-group-header">
        <Code2 size={13} color="#a78bfa" />
        <span>Jump into Sandbox Sub-Tab</span>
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
