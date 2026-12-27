import React from 'react';
import {
  Activity,
  Camera,
  ChevronLeft,
  Code2,
  Cpu,
  FileBarChart2,
  GitCompare,
  Keyboard,
  Layers,
  Link2,
  Monitor,
  Network,
  ScanLine,
  SlidersHorizontal,
  Smartphone,
  Terminal,
} from 'lucide-react';
import type { WorkspaceMode } from './StudioNavbar';
import type { SideSheetKind } from '../common/ContextualSideSheet';
import type { OcrAndCorrectionScores } from '../../types/dag';

export type RightFlyoutKind = Exclude<SideSheetKind, 'file_audit'>;

export interface RightWorkspaceSidebarProps {
  workspaceMode: WorkspaceMode;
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
  onSelectWorkspaceMode,
  activeFlyout,
  onToggleFlyout,
  framesCount,
  totalLines,
  liveAnalyzerScores,
  isCaptureLoopRunning,
  hasTraceFrame,
  hasActiveBundleMap,
  onOpenActiveBundleMap,
}) => {
  const analyzerBadge = liveAnalyzerScores
    ? `${Math.round(liveAnalyzerScores.correction_score_pct)}%`
    : undefined;

  return (
    <nav
      className="right-workspace-sidebar"
      data-testid="right-workspace-sidebar"
      aria-label="Primary Workspaces and Lower-Level Views"
      style={{ width: `${RIGHT_SIDEBAR_WIDTH_PX}px` }}
    >
      {/* Primary Workspaces (moved from top mid-section) */}
      <div className="right-rail-section" role="tablist" aria-label="Workspace Modes">
        <div className="right-rail-section-label">VIEWS</div>

        <button
          type="button"
          role="tab"
          aria-selected={workspaceMode === 'capture_dag'}
          className={`right-rail-nav-btn accent-emerald ${workspaceMode === 'capture_dag' ? 'active' : ''}`}
          data-testid="right-nav-capture-dag"
          onClick={() => onSelectWorkspaceMode('capture_dag')}
          title="1. Capture & DAG Flow — Live viewport, DAG orchestration & verified lines"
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
          aria-selected={workspaceMode === 'ocr_inspector'}
          className={`right-rail-nav-btn accent-cyan ${workspaceMode === 'ocr_inspector' ? 'active' : ''}`}
          data-testid="right-nav-ocr-inspector"
          onClick={() => onSelectWorkspaceMode('ocr_inspector')}
          title="2. OCR Line Inspector — Frame canvas, bounding boxes & line-by-line verification"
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
          aria-selected={workspaceMode === 'analyzer_sandbox'}
          className={`right-rail-nav-btn accent-purple ${workspaceMode === 'analyzer_sandbox' ? 'active' : ''}`}
          data-testid="right-nav-analyzer-sandbox"
          onClick={() => onSelectWorkspaceMode('analyzer_sandbox')}
          title="3. Analyzer & Sandbox IDE — VFS tree, MD↔VFS Bridge, OCR Diff & TypeScript AST"
        >
          <span className="right-rail-active-bar" />
          <span className="right-rail-icon-wrap">
            <Code2 size={17} />
          </span>
          <span className="right-rail-label">Sandbox</span>
          {analyzerBadge && <span className="right-rail-badge">{analyzerBadge}</span>}
        </button>
      </div>

      <div className="right-rail-divider" />

      {/* Lower-Level Views Fly-Out Triggers */}
      <div className="right-rail-section" aria-label="Lower-Level Fly-Out Drawers">
        <div className="right-rail-section-label">FLYOUT</div>

        <button
          type="button"
          className={`right-rail-tool-btn ${activeFlyout === 'lower_views' ? 'active' : ''}`}
          data-testid="right-rail-flyout-lower-views"
          onClick={() => onToggleFlyout('lower_views')}
          title="Lower-Level Workspace Views & Sub-Panels (Fly-Out Drawer)"
        >
          <span className="right-rail-flyout-caret"><ChevronLeft size={10} /></span>
          <SlidersHorizontal size={16} />
          <span className="right-rail-label">Sub-Views</span>
        </button>

        <button
          type="button"
          className={`right-rail-tool-btn ${activeFlyout === 'live_viewport' ? 'active' : ''}`}
          data-testid="right-rail-flyout-live-viewport"
          onClick={() => onToggleFlyout('live_viewport')}
          title="Live Desktop Viewport & Single Frame Review (Fly-Out Drawer)"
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
          title="Verified Lines Database Viewer (Fly-Out Drawer)"
        >
          <span className="right-rail-flyout-caret"><ChevronLeft size={10} /></span>
          <Terminal size={16} />
          <span className="right-rail-label">Lines</span>
        </button>

        <button
          type="button"
          className={`right-rail-tool-btn ${activeFlyout === 'frame_trace' ? 'active' : ''}`}
          data-testid="right-rail-flyout-frame-trace"
          onClick={() => onToggleFlyout('frame_trace')}
          disabled={!hasTraceFrame}
          title={hasTraceFrame ? 'Captured Frame Event Trace (Fly-Out Drawer)' : 'Select a frame to inspect its capture trace'}
        >
          <span className="right-rail-flyout-caret"><ChevronLeft size={10} /></span>
          <Keyboard size={16} />
          <span className="right-rail-label">Trace</span>
        </button>

        {hasActiveBundleMap && onOpenActiveBundleMap && (
          <button
            type="button"
            className="right-rail-tool-btn accent-amber"
            data-testid="right-rail-open-bundle-map"
            onClick={onOpenActiveBundleMap}
            title="Open 3-pane Bundle _map.md Inspector"
          >
            <Layers size={16} />
            <span className="right-rail-label">Map</span>
          </button>
        )}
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
  workspaceMode,
  inspectorMode,
  onChangeInspectorMode,
  onSelectWorkspaceMode,
  onOpenAnalyzerSubView,
  onOpenFramesReport,
  onOpenOcrReport,
  onOpenHeadlessTelemetry,
  onOpenDeviceStudio,
  onOpenFrameTrace,
  onOpenActiveBundleMap,
  onOpenLiveViewportFlyout,
  onOpenVerifiedLinesFlyout,
  framesCount,
  totalLines,
  issueCount,
  hasTraceFrame,
  hasActiveBundleMap,
  liveAnalyzerScores,
  headlessMode,
}) => (
  <div className="lower-views-drawer" data-testid="lower-views-drawer-content">
    {/* Section 1: Capture & DAG Flow Lower-Level Views */}
    <div className="lower-views-group">
      <div className="lower-views-group-header">
        <Camera size={13} color="#34d399" />
        <span>Capture &amp; DAG Flow Sub-Views</span>
        {workspaceMode === 'capture_dag' && <span className="lower-views-active-tag">ACTIVE</span>}
      </div>
      <div className="lower-views-grid">
        <button
          type="button"
          className={`lower-view-card ${workspaceMode === 'capture_dag' && inspectorMode === 'live' ? 'active' : ''}`}
          data-testid="lower-view-live-viewport"
          onClick={() => {
            if (onOpenLiveViewportFlyout) onOpenLiveViewportFlyout('live');
            else { onSelectWorkspaceMode('capture_dag'); onChangeInspectorMode('live'); }
          }}
        >
          <Monitor size={14} color="#34d399" />
          <div>
            <div className="lower-view-title">Live Desktop Viewport</div>
            <div className="lower-view-desc">Real-time ADB mirror &amp; bounding boxes</div>
          </div>
        </button>
        <button
          type="button"
          className={`lower-view-card ${workspaceMode === 'capture_dag' && inspectorMode === 'single' ? 'active' : ''}`}
          data-testid="lower-view-single-frame"
          onClick={() => {
            if (onOpenLiveViewportFlyout) onOpenLiveViewportFlyout('single');
            else { onSelectWorkspaceMode('capture_dag'); onChangeInspectorMode('single'); }
          }}
        >
          <Camera size={14} color="#38bdf8" />
          <div>
            <div className="lower-view-title">Single Frame Review</div>
            <div className="lower-view-desc">{framesCount.toLocaleString()} captured PNG frame(s)</div>
          </div>
        </button>
        <button
          type="button"
          className={`lower-view-card ${workspaceMode === 'capture_dag' ? 'active' : ''}`}
          data-testid="lower-view-toggle-dag"
          onClick={() => onSelectWorkspaceMode('capture_dag')}
        >
          <Activity size={14} color="#a78bfa" />
          <div>
            <div className="lower-view-title">Comprehensive DAG Canvas</div>
            <div className="lower-view-desc">Full G1..G5 + R triggers, actions &amp; stores</div>
          </div>
        </button>
        <button
          type="button"
          className="lower-view-card"
          data-testid="lower-view-toggle-lines"
          onClick={() => onOpenVerifiedLinesFlyout?.()}
        >
          <Terminal size={14} color="#60a5fa" />
          <div>
            <div className="lower-view-title">Verified Lines Database</div>
            <div className="lower-view-desc">{totalLines.toLocaleString()} lines · {issueCount} issue(s)</div>
          </div>
        </button>
      </div>
    </div>

    {/* Section 2: OCR Line Inspector Lower-Level Views */}
    <div className="lower-views-group">
      <div className="lower-views-group-header">
        <ScanLine size={13} color="#38bdf8" />
        <span>OCR Line Inspector Sub-Views</span>
        {workspaceMode === 'ocr_inspector' && <span className="lower-views-active-tag cyan">ACTIVE</span>}
      </div>
      <div className="lower-views-grid">
        <button
          type="button"
          className={`lower-view-card ${workspaceMode === 'ocr_inspector' ? 'active' : ''}`}
          data-testid="lower-view-full-ocr-inspector"
          onClick={() => onSelectWorkspaceMode('ocr_inspector')}
        >
          <ScanLine size={14} color="#00ff9d" />
          <div>
            <div className="lower-view-title">Full OCR Line Inspector</div>
            <div className="lower-view-desc">Side-by-side PNG crop &amp; gutter verification</div>
          </div>
        </button>
        <button
          type="button"
          className="lower-view-card"
          data-testid="lower-view-frames-report"
          onClick={onOpenFramesReport}
        >
          <FileBarChart2 size={14} color="#34d399" />
          <div>
            <div className="lower-view-title">Frames Coverage Report</div>
            <div className="lower-view-desc">Gaps, overlaps &amp; page sequence audit</div>
          </div>
        </button>
        <button
          type="button"
          className="lower-view-card"
          data-testid="lower-view-ocr-report"
          onClick={onOpenOcrReport}
        >
          <FileBarChart2 size={14} color="#38bdf8" />
          <div>
            <div className="lower-view-title">OCR Diagnostics Report</div>
            <div className="lower-view-desc">Line accuracy, confidence &amp; anomalies</div>
          </div>
        </button>
        <button
          type="button"
          className="lower-view-card"
          data-testid="lower-view-frame-trace"
          disabled={!hasTraceFrame}
          onClick={onOpenFrameTrace}
        >
          <Keyboard size={14} color="#a78bfa" />
          <div>
            <div className="lower-view-title">Frame Event Trace</div>
            <div className="lower-view-desc">{hasTraceFrame ? 'Keystrokes & timing for active frame' : 'Select a frame first'}</div>
          </div>
        </button>
      </div>
    </div>

    {/* Section 3: Analyzer & Sandbox IDE Lower-Level Views */}
    <div className="lower-views-group">
      <div className="lower-views-group-header">
        <Code2 size={13} color="#a78bfa" />
        <span>Analyzer &amp; Sandbox IDE Sub-Views</span>
        {liveAnalyzerScores && (
          <span className="lower-views-active-tag purple">
            {liveAnalyzerScores.correction_score_pct.toFixed(1)}%
          </span>
        )}
      </div>
      <div className="lower-views-grid">
        <button
          type="button"
          className="lower-view-card"
          data-testid="lower-view-analyzer-bridge"
          onClick={() => onOpenAnalyzerSubView('bridge')}
        >
          <Link2 size={14} color="#f59e0b" />
          <div>
            <div className="lower-view-title">MD ↔ VFS Bridge</div>
            <div className="lower-view-desc">Root-cause audit &amp; attribute reconciliation</div>
          </div>
        </button>
        <button
          type="button"
          className="lower-view-card"
          data-testid="lower-view-analyzer-editor"
          onClick={() => onOpenAnalyzerSubView('editor')}
        >
          <Code2 size={14} color="#38bdf8" />
          <div>
            <div className="lower-view-title">VFS Code Editor</div>
            <div className="lower-view-desc">Edit &amp; compile files with TS AST checker</div>
          </div>
        </button>
        <button
          type="button"
          className="lower-view-card"
          data-testid="lower-view-analyzer-diff"
          onClick={() => onOpenAnalyzerSubView('diff')}
        >
          <GitCompare size={14} color="#34d399" />
          <div>
            <div className="lower-view-title">OCR Correction Diff</div>
            <div className="lower-view-desc">Before/after specialist &amp; AST repairs</div>
          </div>
        </button>
        <button
          type="button"
          className="lower-view-card"
          data-testid="lower-view-analyzer-lineage"
          onClick={() => onOpenAnalyzerSubView('lineage')}
        >
          <Network size={14} color="#c084fc" />
          <div>
            <div className="lower-view-title">Hierarchical Lineage Map</div>
            <div className="lower-view-desc">Part → File → Gutter → Source Frame graph</div>
          </div>
        </button>
      </div>
    </div>

    {/* Section 4: Studio Hardware, Telemetry & Bundle Map */}
    <div className="lower-views-group">
      <div className="lower-views-group-header">
        <Smartphone size={13} color="#60a5fa" />
        <span>Device, Telemetry &amp; Map</span>
      </div>
      <div className="lower-views-grid">
        <button
          type="button"
          className="lower-view-card"
          data-testid="lower-view-device-studio"
          onClick={() => onOpenDeviceStudio('device')}
        >
          <Smartphone size={14} color="#38bdf8" />
          <div>
            <div className="lower-view-title">Pixel &amp; ADB Hardware Studio</div>
            <div className="lower-view-desc">Opens Settings tab for Pixel view, Wireless ADB &amp; Kiosk</div>
          </div>
        </button>
        <button
          type="button"
          className="lower-view-card"
          data-testid="lower-view-headless-telemetry"
          onClick={onOpenHeadlessTelemetry}
        >
          <Cpu size={14} color="#c084fc" />
          <div>
            <div className="lower-view-title">Headless Telemetry</div>
            <div className="lower-view-desc">{headlessMode ? 'Headless mode active' : 'Coverage & speed summary'}</div>
          </div>
        </button>
        {hasActiveBundleMap && onOpenActiveBundleMap && (
          <button
            type="button"
            className="lower-view-card"
            data-testid="lower-view-bundle-map"
            onClick={onOpenActiveBundleMap}
          >
            <Layers size={14} color="#f59e0b" />
            <div>
              <div className="lower-view-title">Bundle _map.md Inspector</div>
              <div className="lower-view-desc">Captured map frames, OCR &amp; map.json</div>
            </div>
          </button>
        )}
      </div>
    </div>
  </div>
);
