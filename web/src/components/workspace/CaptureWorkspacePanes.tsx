import React, { useState } from 'react';
import {
  Activity,
  Camera,
  Cpu,
  Download,
  Eye,
  EyeOff,
  FileText,
  Info,
  Layers,
  Maximize2,
  Monitor,
  RefreshCw,
  RotateCw,
  Scan,
  Search,
  Smartphone,
  Trash2,
  X,
} from 'lucide-react';
import type {
  AlignmentData,
  DeviceInfoData,
  FrameBoundingBoxes,
  FrameData,
  LineData,
  MultipartBundleState,
  ProjectData,
} from '../../types';
import type { TelemetryData } from '../../TelemetryToaster';
import type { HeadlessTelemetryData } from '../HeadlessTelemetryModal';
import { WindowControls } from '../common/WindowControls';
import { VirtualizedFrameStrip } from '../VirtualizedFrameStrip';
import { buildFrameThumbnailUrl } from '../frames/LazyFrameCard';
import { LiveResponsiveViewport } from '../LiveResponsiveViewport';
import { ZeroGutterTelemetryOverlay, formatWrapCharShort } from '../frames/ZeroGutterTelemetryOverlay';
import { Dag4OcrFullInspectorModal } from '../dag/Dag4OcrFullInspectorModal';
import { VirtualizedLineViewer } from '../VirtualizedLineViewer';
import type { WorkspaceLayoutController } from '../../hooks/useWorkspaceLayout';
import type { FrameAndLineActionsController } from '../../hooks/useFrameAndLineActions';

export interface SequentialRescanStatus {
  is_running: boolean;
  current_index: number;
  total_frames: number;
  current_frame_id?: string;
  current_top_line?: number;
  current_bottom_line?: number;
  total_verified_lines?: number;
  status_message?: string;
}

export interface CaptureWorkspacePanesProps {
  apiBase: string;
  activeProject: ProjectData;
  isWorkspaceActive: boolean;
  backendConnected: boolean;
  streamKey: number;
  onRefreshStream: () => void;
  onStreamActivity?: () => void;
  inspectorAgoSec: number;
  devDisplayName: string;
  deviceInfo: DeviceInfoData | null;
  devicePinInput: string;
  alignmentData: AlignmentData;
  telemetry: TelemetryData;
  multipartState: MultipartBundleState;
  headlessMode: boolean;
  headlessTelemetry: HeadlessTelemetryData | null;
  onToggleHeadlessMode: () => void;
  onOpenHeadlessTelemetry: () => void;
  // Frames & lines data
  frames: FrameData[];
  sortedFrames: FrameData[];
  liveMapFrames?: FrameData[];
  liveMapMeta?: { bundleId: string; bundleName: string; mapFileName: string; eofLines: number } | null;
  isDagP0Active?: boolean;
  onOpenActiveBundleMap?: () => void;
  activeFrame: FrameData | null;
  activeFramePageNum: number;
  effectiveSelectedFrameId: string | null;
  selectedFrameIds: Set<string>;
  selectedLineNumbers: Set<number>;
  sequentialRescanStatus: SequentialRescanStatus;
  onOpenFramesReport: () => void;
  onSelectFrame: (frame: { frame_id: string }) => void;
  onDoubleClickFrame: (frame: { frame_id: string }, e: React.MouseEvent) => void;
  onOpenTrace: (fid: string, e: React.MouseEvent) => void;
  // Inspector panel
  inspectorMode: 'live' | 'single' | 'ocr_inspect';
  onChangeInspectorMode: (mode: 'live' | 'single' | 'ocr_inspect') => void;
  ocrInspectImageId: string;
  onOpenInlineOcrInspector: (imageId?: string) => void;
  onCloseInlineOcrInspector: () => void;
  onOcrInspectorRefresh: () => void;
  onSelectFrameId: (fid: string) => void;
  liveMode: 'desktop' | 'phone';
  onSwitchLiveMode: (mode: 'desktop' | 'phone') => void;
  showBoundingBoxes: boolean;
  onToggleBoundingBoxes: () => void;
  showInspectorMetaPopover: boolean;
  onToggleInspectorMetaPopover: (open?: boolean) => void;
  onAutoFixViewport: () => void;
  frameBoundingBoxes: Record<string, FrameBoundingBoxes>;
  documentData: { total_lines: number; issue_count: number; min_line: number; max_line: number; lines: LineData[] };
  filteredLines: LineData[];
  isExportingMarkdown: boolean;
  onExportMarkdown: () => void;
  onOpenOcrReport: () => void;
  currentProcessTopLine: number;
  isTelemetryExpanded: boolean;
  scrollToLineRef: React.MutableRefObject<((lineNumber: number) => void) | null>;
  layout: WorkspaceLayoutController;
  frameActions: FrameAndLineActionsController;
  projectsPaneContent?: React.ReactNode;
  projectsCount?: number;
}

export const CaptureWorkspacePanes: React.FC<CaptureWorkspacePanesProps> = ({
  apiBase,
  activeProject,
  isWorkspaceActive,
  backendConnected,
  streamKey,
  onRefreshStream,
  onStreamActivity,
  inspectorAgoSec,
  devDisplayName,
  deviceInfo,
  devicePinInput,
  alignmentData,
  telemetry,
  multipartState,
  headlessMode,
  headlessTelemetry,
  onToggleHeadlessMode,
  onOpenHeadlessTelemetry,
  frames,
  sortedFrames,
  liveMapFrames = [],
  liveMapMeta = null,
  isDagP0Active = false,
  onOpenActiveBundleMap,
  activeFrame,
  activeFramePageNum,
  effectiveSelectedFrameId,
  selectedFrameIds,
  selectedLineNumbers,
  sequentialRescanStatus,
  onOpenFramesReport,
  onSelectFrame,
  onDoubleClickFrame,
  onOpenTrace,
  inspectorMode,
  onChangeInspectorMode,
  ocrInspectImageId,
  onOpenInlineOcrInspector,
  onCloseInlineOcrInspector,
  onOcrInspectorRefresh,
  onSelectFrameId,
  liveMode,
  onSwitchLiveMode,
  showBoundingBoxes,
  onToggleBoundingBoxes,
  showInspectorMetaPopover,
  onToggleInspectorMetaPopover,
  onAutoFixViewport,
  frameBoundingBoxes,
  documentData,
  filteredLines,
  isExportingMarkdown,
  onExportMarkdown,
  onOpenOcrReport,
  currentProcessTopLine,
  isTelemetryExpanded,
  scrollToLineRef,
  layout,
  frameActions,
  projectsPaneContent,
  projectsCount = 0,
}) => {
  const {
    framesPanelWidth, setFramesPanelWidth, inspectorPercent, setInspectorPercent,
    captureLeftTab, setCaptureLeftTab,
    isDraggingFrames, isDraggingSplit, armedSplitter,
    handleSplitterMouseEnter: onSplitterMouseEnter, handleSplitterMouseLeave: onSplitterMouseLeave,
    handleFramesResizer: onFramesResizer, handleSplitResizer: onSplitResizer,
    framesMinimized, framesMaximized, inspectorMinimized, inspectorMaximized,
    linesMinimized, linesMaximized, showStudioDrawer, studioMinimized,
    restoreFrames: onRestoreFrames, minimizeFrames: onMinimizeFrames, toggleMaximizeFrames: onToggleMaximizeFrames,
    restoreInspector: onRestoreInspector, minimizeInspector: onMinimizeInspector, toggleMaximizeInspector: onToggleMaximizeInspector,
    focusOcrInspector: onFocusOcrInspector, handleTogglePhone: onTogglePhone,
    handleToggleFrames: onToggleFrames, handleToggleLines: onToggleLines,
    restoreLines: onRestoreLines, minimizeLines: onMinimizeLines, toggleMaximizeLines: onToggleMaximizeLines,
  } = layout;
  const onResetFramesPanelWidth = () => setFramesPanelWidth(280);
  const onResetInspectorPercent = () => setInspectorPercent(48);
  const onToggleStudio = () => layout.handleToggleStudio();
  const {
    isBatchDeletingFrames, reprocessingFrameId, deletingFrameId,
    handleToggleSelectAllFrames: onToggleSelectAllFrames,
    handleDeleteSelectedFrames: onDeleteSelectedFrames,
    handleStartSequentialRescanAllFrames: onStartSequentialRescan,
    handleCancelSequentialRescan: onCancelSequentialRescan,
    handleReprocessAllFailed: onReprocessAllFailed,
    handleToggleSelectFrame: onToggleSelectFrame,
    handleReprocessFrame: onReprocessFrame,
    handleUpdateFramePosition: onUpdateFramePosition,
    handleDeleteFrame: onDeleteFrame,
    isScanningOcr, scanStatusMsg, handleScanFrameOcr: onScanFrameOcr,
    selectedLine, isBatchDeletingLines,
    handleToggleSelectAllLines: onToggleSelectAllLines,
    handleToggleSelectLine: onToggleSelectLine,
    handleDeleteSelectedLines: onDeleteSelectedLines,
    filterMode, setFilterMode: onChangeFilterMode,
    searchQuery, setSearchQuery: onChangeSearchQuery,
    lazyFromLine, setLazyFromLine, lazyToLine, setLazyToLine,
    lazyFromInput, setLazyFromInput: onChangeLazyFromInput,
    lazyToInput, setLazyToInput: onChangeLazyToInput,
    lazyWindowSize, setLazyWindowSize: onChangeLazyWindowSize,
    followCurrentProcess, setFollowCurrentProcess: onChangeFollowCurrentProcess,
    isLoadingLazyLines, setIsLoadingLazyLines,
  } = frameActions;
  const onFetchLazyLines = (f?: number, t?: number, fol?: boolean) => { void frameActions.fetchLazyLines(f, t, fol); };
  const onVisibleRangeChange = (f: number, t: number, l: boolean) => { setLazyFromLine(f); setLazyToLine(t); setIsLoadingLazyLines(l); };
  const onSelectLine = (line: LineData) => {
    frameActions.setSelectedLine(line);
    if (line.frame_id && line.frame_id !== 'manual') onSelectFrameId(line.frame_id);
  };
  const [isInfoHovered, setIsInfoHovered] = useState(false);
  const [showHierarchyDetails, setShowHierarchyDetails] = useState(false);
  const [showLinesWindowBar, setShowLinesWindowBar] = useState(false);
  const [jumpingToWrapFrameId, setJumpingToWrapFrameId] = useState<string | null>(null);
  const [wrapJumpFeedback, setWrapJumpFeedback] = useState<string | null>(null);
  // 2-stage fallback per frame: 'full' -> 'thumb_fallback' (uses browser/disk cached WebP preview) -> 'missing'
  const [singleFrameStage, setSingleFrameStage] = useState<{ frameId: string; stage: 'thumb_fallback' | 'missing' } | null>(null);
  const [singleFrameRetryNonce, setSingleFrameRetryNonce] = useState<number>(0);

  const activeSingleFrameStage: 'full' | 'thumb_fallback' | 'missing' =
    activeFrame && singleFrameStage?.frameId === activeFrame.frame_id ? singleFrameStage.stage : 'full';

  const isShowingMapFrames = Boolean(sortedFrames.length === 0 && (liveMapFrames.length > 0 || (isDagP0Active && Boolean(activeProject.bundle_id))));
  const stripFrames = isShowingMapFrames ? liveMapFrames : sortedFrames;
  const latestFrame = stripFrames.length > 0 ? stripFrames[stripFrames.length - 1] : null;
  const liveWrapTelemetry =
    alignmentData?.wrap_telemetry?.is_zero_gutter
      ? alignmentData.wrap_telemetry
      : (alignmentData?.character_tracking_mode && latestFrame?.wrap_telemetry?.is_zero_gutter
        ? latestFrame.wrap_telemetry
        : null);

  // Compact hierarchy summary computation — guard against stale telemetry/alignment metadata from a prior/deleted project
  const normStem = (s?: string | null) =>
    String(s || '')
      .toLowerCase()
      .replace(/\.md$/i, '')
      .replace(/_part\d+$/i, '')
      .replace(/[^a-z0-9]/g, '');
  const activeProjBundleRaw = activeProject.bundle_name || activeProject.part_file_name || activeProject.name || '';
  const activeProjStem = normStem(activeProjBundleRaw);
  const matchesActiveProject = (cand?: string | null) => {
    if (!activeProjStem) return true;
    const cs = normStem(cand);
    return !cs || cs === activeProjStem || cs.startsWith(activeProjStem) || activeProjStem.startsWith(cs);
  };

  const rawH = telemetry.codescan_hierarchy;
  const hMatches = Boolean(rawH && matchesActiveProject(rawH.bundle?.name || rawH.part?.file_name));
  const h = hMatches ? rawH : undefined;
  const bundle = h?.bundle;
  const part = h?.part;
  const mpMatches = matchesActiveProject((multipartState as any).bundle_name || (multipartState as any).bundle_prefix);
  const alignMatches = matchesActiveProject(alignmentData.file_name);
  const bt = mpMatches ? multipartState.bundle_totals : undefined;
  const partNum = activeProject.part_number || part?.number || (mpMatches ? multipartState.current_part : 0) || (alignMatches ? alignmentData.part_number : 0) || 1;
  const totalParts = activeProject.total_parts || part?.total_parts || (mpMatches ? multipartState.total_parts : 0) || (alignMatches ? alignmentData.total_parts : 0) || 1;
  const predCur = mpMatches ? (multipartState.predetermined_parts || []).find((pt) => pt.part_number === partNum) : undefined;
  const rawAf = h?.active_file || (hMatches ? (telemetry.active_codescan_file || telemetry.capture_telemetry?.active_codescan_file) : undefined);
  const af = rawAf && rawAf.path ? {
    ...rawAf,
    expected_size: rawAf.expected_size ?? rawAf.size ?? 0,
    expected_lines: rawAf.expected_lines ?? rawAf.lines ?? 0,
    expected_chars: rawAf.expected_chars ?? rawAf.chars ?? 0,
  } : null;
  const procAcc = hMatches ? (telemetry.process_accuracy || part?.process_accuracy || af?.process_accuracy) : undefined;
  const steering = telemetry.ocr_steering_guide;
  const isMultipart = Boolean(totalParts > 1 || bundle?.is_multipart || (mpMatches && multipartState.is_multipart) || (alignMatches && alignmentData.is_multipart));
  const bundleName = activeProject.bundle_name || activeProject.name || bundle?.name || (mpMatches ? ((multipartState as any).bundle_name || (multipartState as any).bundle_prefix) : '') || (alignMatches ? alignmentData.file_name : '') || 'Markdown Scan';
  const filesCaptured = part?.files_captured ?? 0;
  const filesDeclared = part?.files_declared || activeProject.files_in_part || predCur?.files_in_part || 0;
  const bundleFilesCaptured = bundle?.bundle_files_captured ?? filesCaptured;
  const totalProjectFiles = bundle?.total_project_files || bt?.total_project_files || bt?.sum_files_across_parts || activeProject.total_project_files || predCur?.total_project_files || 0;
  const sizeKbCaptured = part?.size_kb_captured ?? 0;
  const sizeKbDeclared = part?.size_kb_declared || activeProject.part_size_kb || predCur?.part_size_kb || 0;
  const totalBundleSizeKb = bundle?.total_bundle_size_kb || bt?.total_bundle_size_kb || 0;
  const linesCaptured = part?.lines_captured || documentData.total_lines || telemetry.current_bottom_line || 0;
  const linesDeclared = part?.lines_declared || activeProject.declared_lines || predCur?.declared_lines || activeProject.target_total_lines || telemetry.target_total_lines || 0;
  const charsCaptured = part?.chars_captured ?? 0;
  const charsDeclared = part?.chars_declared || activeProject.declared_chars || predCur?.declared_chars || 0;
  const totalBundleChars = bundle?.total_bundle_chars || bt?.total_bundle_chars || 0;
  const partAcc = procAcc?.overall_accuracy_pct ?? part?.overall_accuracy_pct ?? 100;
  const fileAcc = af?.distinct_accuracy_pct ?? af?.process_accuracy?.overall_accuracy_pct ?? partAcc;
  const rescanTargets: any[] = steering?.rescan_targets || [];

  const handleUnlockPhone = async () => {
    try {
      await fetch(`${apiBase}/api/device/unlock-phone`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          serial: deviceInfo?.active_serial,
          phone_pin: '1213',
          handle_teams_auth_after: false,
        }),
      });
      onRefreshStream();
    } catch {}
  };

  const handleTeamsPinQuickAuth = async () => {
    const effTeamsPin = (devicePinInput || '2992').trim();
    try {
      const res = await fetch(`${apiBase}/api/device/auto-pin`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          serial: deviceInfo?.active_serial,
          pin: effTeamsPin,
          force: true,
          reset_lockout_guard: true,
          target_display: liveMode,
        }),
      });
      const data = await res.json().catch(() => null);
      if (liveMode === 'phone' && (!data || !data.details?.verified_cleared)) {
        await fetch(`${apiBase}/api/device/phone-keypad`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            action: 'teams_pin',
            pin: effTeamsPin,
            reset_lockout_guard: true,
            serial: deviceInfo?.active_serial,
          }),
        });
      }
      onRefreshStream();
    } catch {}
  };

  const handleJumpEditorToWrap = async (e: React.MouseEvent) => {
    e.stopPropagation();
    if (!activeFrame?.wrap_telemetry) return;
    const wt = activeFrame.wrap_telemetry;
    setJumpingToWrapFrameId(activeFrame.frame_id);
    setWrapJumpFeedback(`Jumping editor to ${wt.gutter_badge}...`);
    try {
      const res = await fetch(`${apiBase}/api/device/jump-to-wrap`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          frame_id: activeFrame.frame_id,
          parent_line: wt.parent_line,
          pd_from_parent: wt.pd_from_parent,
          top_text_anchor: wt.top_text_anchor || '',
          bottom_text_anchor: wt.bottom_text_anchor || '',
          overlap_up_arrows: wt.overlap_up_arrows ?? 2,
          serial: deviceInfo?.active_serial,
        }),
      });
      const data = await res.json().catch(() => null);
      setWrapJumpFeedback(
        data?.status === 'ok'
          ? `✓ ${data.message || `Positioned at ${wt.gutter_badge}`}`
          : `⚠ ${data?.message || 'Jump failed'}`
      );
      onRefreshStream();
    } catch {
      setWrapJumpFeedback('⚠ Failed to reach backend for wrap jump');
    } finally {
      setJumpingToWrapFrameId(null);
    }
  };

  const rescanPct = Math.round((sequentialRescanStatus.current_index / Math.max(1, sequentialRescanStatus.total_frames)) * 100);

  return (
    <>
      {framesMinimized || inspectorMaximized || linesMaximized ? (
        <aside
          className="window-minimized-rail"
          onClick={onRestoreFrames}
          title={`Click to restore Captured Frames panel${activeFrame ? ` (Selected: Pg ${activeFramePageNum} • Ln ${activeFrame.top_line}→${activeFrame.bottom_line})` : ` (${frames.length} frames)`}`}
        >
          <Camera size={15} color="#00ff9d" />
          {frames.length > 0 && (
            <span style={{ fontSize: '9px', fontWeight: 800, color: '#00ff9d', background: 'rgba(0, 255, 157, 0.15)', border: '1px solid rgba(0, 255, 157, 0.3)', borderRadius: '10px', padding: '2px 4px', lineHeight: 1 }}>
              {activeFrame ? `Pg ${activeFramePageNum}` : frames.length}
            </span>
          )}
          <span className="window-minimized-label">
            {activeFrame ? `CAPTURED FRAMES (Pg ${activeFramePageNum}/${frames.length} • Ln ${activeFrame.top_line})` : 'CAPTURED FRAMES'}
          </span>
          <Maximize2 size={12} style={{ marginTop: 'auto' }} />
        </aside>
      ) : (
        <>
          <aside className="frames-feed-panel capture-pane-1" data-testid="capture-pane-1-explorer" style={{ width: framesMaximized ? '100%' : `${framesPanelWidth}px`, flex: framesMaximized ? '1 1 100%' : 'none', flexShrink: framesMaximized ? 1 : 0 }}>
            {projectsPaneContent && (
              <div className="capture-left-pane-switcher" role="tablist" aria-label="Left Explorer Pane">
                <button
                  type="button"
                  role="tab"
                  aria-selected={captureLeftTab === 'projects'}
                  className={`capture-left-tab-btn ${captureLeftTab === 'projects' ? 'active' : ''}`}
                  data-testid="pane1-tab-projects"
                  onClick={() => setCaptureLeftTab('projects')}
                >
                  <span>Projects</span>
                  <span className="capture-left-tab-count">{projectsCount}</span>
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={captureLeftTab === 'frames'}
                  className={`capture-left-tab-btn ${captureLeftTab === 'frames' ? 'active' : ''}`}
                  data-testid="pane1-tab-frames"
                  onClick={() => setCaptureLeftTab('frames')}
                >
                  <span>{isShowingMapFrames ? 'Map Frames' : 'Frames'}</span>
                  <span className="capture-left-tab-count">{stripFrames.length}</span>
                </button>
              </div>
            )}

            {projectsPaneContent && captureLeftTab === 'projects' ? (
              <div className="capture-pane1-projects-host" data-testid="capture-pane1-projects-host">
                {projectsPaneContent}
              </div>
            ) : (
            <>
            <div className="panel-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0 }}>
                {!isShowingMapFrames && (
                  <input
                    type="checkbox"
                    checked={sortedFrames.length > 0 && selectedFrameIds.size === sortedFrames.length}
                    onChange={onToggleSelectAllFrames}
                    title="Select or deselect all frames"
                    style={{ cursor: 'pointer' }}
                  />
                )}
                {isShowingMapFrames ? (
                  <>
                    <Layers size={13} color="#f59e0b" style={{ flexShrink: 0 }} />
                    <span
                      data-testid="live-map-frames-header"
                      style={{ color: '#fcd34d', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}
                      title={liveMapMeta?.mapFileName || 'Bundle Map Captures'}
                    >
                      Map Captures ({liveMapFrames.length})
                    </span>
                  </>
                ) : (
                  <span>Captured Frames ({frames.length})</span>
                )}
                {!isShowingMapFrames && selectedFrameIds.size > 0 && (
                  <button type="button" className="btn btn-danger-group" onClick={onDeleteSelectedFrames} disabled={isBatchDeletingFrames} title="Delete selected frames">
                    <Trash2 size={10} /><span>Delete ({selectedFrameIds.size})</span>
                  </button>
                )}
              </div>
              <WindowControls
                windowName="Captured Frames Feed"
                onMinimize={onMinimizeFrames}
                onMaximize={onToggleMaximizeFrames}
                isMaximized={framesMaximized}
                onClose={onMinimizeFrames}
              />
            </div>

            <div className="panel-sub-bar">
              {isShowingMapFrames ? (
                <>
                  <span
                    style={{
                      fontSize: '10px',
                      fontFamily: 'var(--font-mono)',
                      color: '#fcd34d',
                      background: 'rgba(245, 158, 11, 0.14)',
                      border: '1px solid rgba(245, 158, 11, 0.4)',
                      borderRadius: '4px',
                      padding: '2px 6px',
                      overflow: 'hidden',
                      textOverflow: 'ellipsis',
                      whiteSpace: 'nowrap',
                      maxWidth: '150px',
                    }}
                    title={liveMapMeta?.mapFileName || `${bundleName}_map.md`}
                  >
                    {liveMapMeta?.mapFileName || `${bundleName}_map.md`}
                  </span>
                  {onOpenActiveBundleMap && (
                    <button
                      type="button"
                      className="btn btn-sm btn-outline"
                      data-testid="open-live-map-inspector-btn"
                      onClick={onOpenActiveBundleMap}
                      style={{ display: 'flex', alignItems: 'center', gap: '4px', padding: '3px 8px', fontSize: '10.5px', color: '#fcd34d', borderColor: 'rgba(245, 158, 11, 0.45)' }}
                      title="Open 3-pane Bundle Map Inspector (Image Captures + Stitched OCR + map.json)"
                    >
                      <Layers size={11} color="#f59e0b" /><span>Map Inspector</span>
                    </button>
                  )}
                </>
              ) : (
                <>
                  <button
                    type="button"
                    className="btn btn-sm btn-outline"
                    onClick={onStartSequentialRescan}
                    disabled={sequentialRescanStatus.is_running}
                    title="Sequentially rescan every captured frame from top to bottom with RapidOCR to align line numbers and reconstruct the master document"
                    style={{ display: 'flex', alignItems: 'center', gap: '4px', padding: '3px 8px', fontSize: '10.5px', color: '#00ff9d', borderColor: '#00ff9d55', background: sequentialRescanStatus.is_running ? 'rgba(0, 255, 157, 0.15)' : undefined }}
                  >
                    <Layers size={11} color="#00ff9d" className={sequentialRescanStatus.is_running ? 'spin' : ''} />
                    <span>
                      {sequentialRescanStatus.is_running
                        ? `Rescanning ${sequentialRescanStatus.current_index}/${sequentialRescanStatus.total_frames}...`
                        : (selectedFrameIds.size > 0 ? `Rescan (${selectedFrameIds.size})` : 'Rescan All Frames')}
                    </span>
                  </button>
                  <button
                    type="button"
                    className="btn btn-sm btn-outline"
                    onClick={onToggleHeadlessMode}
                    title={headlessMode
                      ? 'Headless Mode ACTIVE: Live image loading is bypassed & Node 4 uses RapidOCR Inspector Rescan engine. Click to switch to visual mode.'
                      : 'Visual Mode ACTIVE: Click to enable ultra-fast Headless Loop Mode (RapidOCR Inspector engine without image loading).'}
                    style={{ display: 'flex', alignItems: 'center', gap: '4px', padding: '3px 8px', fontSize: '10.5px', color: headlessMode ? '#c084fc' : '#94a3b8', borderColor: headlessMode ? 'rgba(167, 139, 250, 0.6)' : 'rgba(255, 255, 255, 0.15)', background: headlessMode ? 'rgba(167, 139, 250, 0.15)' : undefined }}
                  >
                    <Cpu size={11} color={headlessMode ? '#c084fc' : '#94a3b8'} />
                    <span>{headlessMode ? 'Headless: ON' : 'Headless: OFF'}</span>
                  </button>
                  {(headlessMode || headlessTelemetry?.status === 'RUNNING' || headlessTelemetry?.total_lines_reached) && (
                    <button
                      type="button"
                      className="btn btn-sm btn-outline"
                      onClick={onOpenHeadlessTelemetry}
                      title="Open Headless Telemetry & Document Coverage Summary Modal"
                      style={{ display: 'flex', alignItems: 'center', gap: '4px', padding: '3px 8px', fontSize: '10.5px', color: headlessTelemetry?.total_lines_reached ? '#00ff9d' : '#c084fc', borderColor: headlessTelemetry?.total_lines_reached ? 'rgba(0, 255, 157, 0.4)' : 'rgba(192, 132, 252, 0.4)', background: headlessTelemetry?.total_lines_reached ? 'rgba(0, 255, 157, 0.12)' : 'rgba(192, 132, 252, 0.12)' }}
                    >
                      <Activity size={11} color={headlessTelemetry?.total_lines_reached ? '#00ff9d' : '#c084fc'} />
                      <span>
                        {headlessTelemetry?.total_lines_reached
                          ? 'Summary (100% ✔)'
                          : `Telemetry ${headlessTelemetry?.completion_percent ? `(${headlessTelemetry.completion_percent}%)` : ''}`}
                      </span>
                    </button>
                  )}
                  {sequentialRescanStatus.is_running && (
                    <button type="button" className="btn btn-sm btn-outline" onClick={onCancelSequentialRescan} title="Cancel sequential rescan" style={{ padding: '3px 6px', fontSize: '10px', color: '#f85149', borderColor: '#f8514955' }}>
                      <X size={10} />
                    </button>
                  )}
                  <button type="button" className="btn btn-sm btn-outline" onClick={onOpenFramesReport} title="Open Captured Frames & Viewport Coverage Report Modal" style={{ display: 'flex', alignItems: 'center', gap: '4px', padding: '3px 8px', fontSize: '10.5px', color: '#00ff9d', borderColor: '#00ff9d55' }}>
                    <Camera size={11} color="#00ff9d" /><span>Report</span>
                  </button>
                  {frames.some((f) => f.status.startsWith('error')) && (
                    <button type="button" className="btn btn-sm btn-outline btn-warning-outline" onClick={onReprocessAllFailed}>
                      <RotateCw size={11} /> Retry Failed
                    </button>
                  )}
                </>
              )}
            </div>

            {sequentialRescanStatus.is_running && (
              <div style={{ padding: '6px 10px', background: 'rgba(0, 255, 157, 0.08)', borderBottom: '1px solid rgba(0, 255, 157, 0.2)', fontSize: '10.5px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', color: '#00ff9d', fontWeight: 600, marginBottom: '4px' }}>
                  <span>Frame {sequentialRescanStatus.current_index} of {sequentialRescanStatus.total_frames}</span>
                  <span>{rescanPct}%</span>
                </div>
                <div style={{ width: '100%', height: '4px', background: '#21262d', borderRadius: '2px', overflow: 'hidden' }}>
                  <div style={{ width: `${rescanPct}%`, height: '100%', background: '#00ff9d', transition: 'width 0.3s ease' }} />
                </div>
                <div style={{ color: '#8b949e', fontSize: '9.5px', marginTop: '3px', textOverflow: 'ellipsis', overflow: 'hidden', whiteSpace: 'nowrap' }}>
                  {sequentialRescanStatus.status_message}
                </div>
              </div>
            )}

            <VirtualizedFrameStrip
              frames={stripFrames}
              totalLines={isShowingMapFrames ? (liveMapMeta?.eofLines || 0) : (documentData.total_lines || documentData.max_line || 0)}
              selectedFrameId={effectiveSelectedFrameId || activeFrame?.frame_id || null}
              selectedFrameIds={selectedFrameIds}
              apiBase={apiBase}
              devDisplayName={devDisplayName}
              persistenceKey={`capture_dag_${activeProject.id || 'default'}${isShowingMapFrames ? '_map' : ''}`}
              isActive={isWorkspaceActive}
              reprocessingFrameId={reprocessingFrameId}
              deletingFrameId={deletingFrameId}
              onSelectFrame={onSelectFrame}
              onDoubleClickFrame={(f, e) => {
                if (isShowingMapFrames && onOpenActiveBundleMap) {
                  e.stopPropagation();
                  onOpenActiveBundleMap();
                } else {
                  onDoubleClickFrame(f, e);
                }
              }}
              onToggleSelectFrame={onToggleSelectFrame}
              onReprocessFrame={onReprocessFrame}
              onUpdateFramePosition={onUpdateFramePosition}
              onOpenTrace={onOpenTrace}
              onDeleteFrame={onDeleteFrame}
            />
            </>
            )}
          </aside>

          {!framesMaximized && !linesMaximized && !inspectorMinimized && (
            <div
              className={`panel-resizer ${isDraggingFrames ? 'dragging' : ''} ${armedSplitter === 'frames' ? 'hover-armed' : ''}`}
              onMouseEnter={() => onSplitterMouseEnter('frames')}
              onMouseLeave={onSplitterMouseLeave}
              onMouseDown={onFramesResizer}
              onDoubleClick={onResetFramesPanelWidth}
              role="separator"
            >
              <div className="panel-resizer-line" />
              <div className="panel-resizer-pill" onMouseDown={onFramesResizer} />
            </div>
          )}
        </>
      )}

      {inspectorMinimized || framesMaximized || linesMaximized ? (
        <aside className="window-minimized-rail" onClick={onRestoreInspector} title="Click to restore Live Viewport / Inspector">
          <Monitor size={15} color="#00ff9d" />
          <span className="window-minimized-label">LIVE VIEWPORT</span>
          <Maximize2 size={12} style={{ marginTop: 'auto' }} />
        </aside>
      ) : (
        <main className="frame-inspector-panel" style={{ flex: inspectorMaximized ? '1 1 100%' : `${inspectorPercent} 1 0`, minWidth: '220px' }}>
          <div className="panel-header">
            <div className="ui-segmented">
              <button type="button" className={`ui-segmented-btn ${inspectorMode === 'live' ? 'active' : ''}`} onClick={() => { onChangeInspectorMode('live'); onSwitchLiveMode('desktop'); onRefreshStream(); }} style={{ fontSize: '11px', padding: '3px 8px' }}>
                <Monitor size={11} /><span>Live Desktop</span>
              </button>
              <button
                type="button"
                className={`ui-segmented-btn ${inspectorMode === 'single' ? 'active' : ''}`}
                onClick={() => {
                  if (ocrInspectImageId && ocrInspectImageId !== 'dag_node3_capture_temp') {
                    onSelectFrameId(ocrInspectImageId);
                  }
                  onChangeInspectorMode('single');
                }}
                style={{ fontSize: '11px', padding: '3px 8px' }}
              >
                Single Frame{activeFrame ? ` (Pg ${activeFramePageNum})` : ''}
              </button>
              <button
                type="button"
                className={`ui-segmented-btn ${inspectorMode === 'ocr_inspect' ? 'active' : ''}`}
                onClick={() => onOpenInlineOcrInspector(effectiveSelectedFrameId || (latestFrame ? latestFrame.frame_id : 'dag_node3_capture_temp'))}
                style={{ fontSize: '11px', padding: '3px 8px' }}
                title="Open OCR Full Inspector inline (Double-click any captured frame to inspect directly)"
              >
                <FileText size={11} /><span>OCR Inspector{activeFrame ? ` (Pg ${activeFramePageNum})` : ''}</span>
              </button>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              {inspectorMode === 'live' && (
                <>
                  <div className="live-refreshed-badge"><span className="dot" /><span>{inspectorAgoSec <= 1 ? 'LIVE' : `${inspectorAgoSec}s ago`}</span></div>
                  <div style={{ position: 'relative', display: 'inline-flex' }} onMouseEnter={() => setIsInfoHovered(true)} onMouseLeave={() => setIsInfoHovered(false)}>
                    <button
                      type="button"
                      className={`live-info-btn ${showInspectorMetaPopover || isInfoHovered ? 'active' : ''}`}
                      onClick={() => onToggleInspectorMetaPopover()}
                      title="View live metadata details (Hover for quick attributes, Click for full details)"
                    >
                      <Info size={11} /><span>INFO</span>
                    </button>

                    {isInfoHovered && !showInspectorMetaPopover && (
                      <div
                        className="live-info-dynamic-hover-box"
                        style={{ position: 'absolute', top: 'calc(100% + 6px)', right: 0, width: '320px', background: 'linear-gradient(180deg, #131923 0%, #0d1117 100%)', border: '1.5px solid #58a6ff', borderRadius: '8px', boxShadow: '0 12px 32px rgba(0,0,0,0.85), 0 0 20px rgba(88, 166, 255, 0.3)', padding: '10px 12px', zIndex: 1200, display: 'flex', flexDirection: 'column', gap: '6px', fontFamily: 'var(--font-mono, monospace)', pointerEvents: 'auto' }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                            <Info size={13} color="#58a6ff" />
                            <span style={{ fontSize: '11px', fontWeight: 800, color: '#f0f6fc' }}>LIVE DESKTOP METADATA</span>
                          </div>
                          <span style={{ fontSize: '9px', color: '#00ff9d', fontWeight: 700 }}>{inspectorAgoSec <= 1 ? 'LIVE' : `${inspectorAgoSec}s ago`}</span>
                        </div>
                        <div style={{ fontSize: '10px', color: '#8b949e', display: 'flex', flexDirection: 'column', gap: '4px', background: 'rgba(0,0,0,0.3)', padding: '6px 8px', borderRadius: '5px' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between' }}><span>Display Mode:</span><strong style={{ color: '#fff' }}>Desktop 1080p @ 60Hz</strong></div>
                          <div style={{ display: 'flex', justifyContent: 'space-between' }}><span>Top Gutter:</span><strong style={{ color: '#22c55e' }}>▲ Line #{alignmentData?.first_line_number || telemetry.current_top_line || 1}</strong></div>
                          <div style={{ display: 'flex', justifyContent: 'space-between' }}><span>Bottom Gutter:</span><strong style={{ color: '#ef4444' }}>▼ Line #{alignmentData?.last_line_number || telemetry.current_bottom_line || 50}</strong></div>
                          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                            <span>Alignment:</span>
                            <strong style={{ color: alignmentData?.is_aligned ? '#00ff9d' : '#ffa657' }}>{alignmentData?.is_aligned ? 'TEAMS ALIGNED ✔' : 'AUTO-ALIGNING...'}</strong>
                          </div>
                        </div>
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: '2px' }}>
                          <button type="button" onClick={(e) => { e.stopPropagation(); onToggleInspectorMetaPopover(true); setIsInfoHovered(false); }} style={{ background: 'rgba(88, 166, 255, 0.15)', border: '1px solid #58a6ff', color: '#58a6ff', padding: '3px 8px', borderRadius: '4px', fontSize: '9.5px', fontWeight: 700, cursor: 'pointer' }}>Open Full Details</button>
                          <button type="button" onClick={(e) => { e.stopPropagation(); onAutoFixViewport(); }} style={{ background: 'rgba(0, 255, 157, 0.12)', border: '1px solid #00ff9d', color: '#00ff9d', padding: '3px 8px', borderRadius: '4px', fontSize: '9.5px', fontWeight: 700, cursor: 'pointer' }}>Auto-Fix Viewport</button>
                        </div>
                      </div>
                    )}
                  </div>
                  <button type="button" className="btn btn-sm btn-outline" onClick={onRefreshStream} style={{ padding: '2px 8px', fontSize: '10px' }}><RefreshCw size={11} /></button>
                </>
              )}
              {inspectorMode === 'single' && activeFrame && (
                <button type="button" className="btn-scan-ocr" onClick={onScanFrameOcr} disabled={isScanningOcr}>
                  <Scan size={13} className={isScanningOcr ? 'spinning' : ''} /><span>{isScanningOcr ? 'Scanning...' : 'OCR Scan'}</span>
                </button>
              )}
              {scanStatusMsg && <span className="scan-status-pill">{scanStatusMsg}</span>}
              <WindowControls
                windowName="Live Viewport & Inspector"
                onMinimize={onMinimizeInspector}
                isMinimized={inspectorMinimized}
                onMaximize={onToggleMaximizeInspector}
                isMaximized={inspectorMaximized}
                onClose={onTogglePhone}
              />
            </div>
          </div>

          <div style={{ background: 'var(--bg-surface)', borderBottom: '1px solid var(--border-color)', padding: '4px 10px', display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '10px', fontFamily: 'var(--font-mono, monospace)', lineHeight: 1.35 }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px', flexWrap: 'wrap' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px', minWidth: 0, flexWrap: 'wrap' }}>
                <span className={`ui-pill ${isMultipart ? 'ui-pill-info' : 'ui-pill-primary'}`} style={{ fontSize: '9.5px', padding: '0 5px' }}>
                  {isMultipart ? `Pt ${partNum}/${totalParts}` : 'Single MD'}
                </span>
                <span style={{ color: 'var(--text-main)', fontWeight: 600, maxWidth: '180px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={bundleName}>{bundleName}</span>
                <span style={{ color: 'var(--text-muted)' }}>
                  Ln <strong style={{ color: 'var(--color-primary)' }}>{linesCaptured.toLocaleString()}/{linesDeclared ? linesDeclared.toLocaleString() : '—'}</strong>
                </span>
                {af && af.path && (
                  <span style={{ color: 'var(--color-cyan)', maxWidth: '180px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', cursor: 'pointer' }} title={`Active file: ${af.path}`} onClick={() => setShowHierarchyDetails((p) => !p)}>
                    &middot; {af.short_name || af.path}
                  </span>
                )}
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexShrink: 0 }}>
                <span className={`ui-pill ${(af ? fileAcc : partAcc) >= 99 ? 'ui-pill-primary' : 'ui-pill-warning'}`} style={{ fontSize: '9.5px', padding: '0 5px' }}>
                  {Number(af ? fileAcc : partAcc).toFixed(1)}% acc
                </span>
                <button type="button" onClick={() => setShowHierarchyDetails((p) => !p)} className="ui-icon-btn" style={{ height: '20px', fontSize: '9.5px' }} title="Toggle bundle metrics, per-process accuracy, correlated captures, and OCR steering details">
                  {showHierarchyDetails ? 'Hide details' : `Details${rescanTargets.length > 0 ? ` (${rescanTargets.length})` : ''}`}
                </button>
              </div>
            </div>

            {showHierarchyDetails && (
              <div style={{ padding: '6px 8px', background: 'var(--bg-card)', border: '1px solid var(--border-color)', borderRadius: '6px', display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '9.5px', color: 'var(--text-secondary)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap', color: 'var(--text-muted)' }}>
                  {(filesDeclared > 0 || filesCaptured > 0 || totalProjectFiles > 0) && (
                    <span>Files: <strong style={{ color: 'var(--text-main)' }}>{filesCaptured}/{filesDeclared || filesCaptured}</strong>{totalProjectFiles > 0 ? ` (${bundleFilesCaptured}/${totalProjectFiles} total)` : ''}</span>
                  )}
                  {(sizeKbDeclared > 0 || totalBundleSizeKb > 0) && (
                    <span>Size: <strong style={{ color: 'var(--text-main)' }}>{sizeKbCaptured}/{sizeKbDeclared}KB</strong>{isMultipart && totalBundleSizeKb > 0 ? ` (${totalBundleSizeKb}KB bundle)` : ''}</span>
                  )}
                  {(charsDeclared > 0 || totalBundleChars > 0) && (
                    <span>Chars: <strong style={{ color: 'var(--text-main)' }}>{charsCaptured.toLocaleString()}/{(charsDeclared || totalBundleChars).toLocaleString()}</strong></span>
                  )}
                </div>
                {procAcc && (
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', color: 'var(--text-secondary)' }}>
                    <strong style={{ color: 'var(--color-purple)' }}>Accuracy:</strong>
                    <span>Capture <strong>{procAcc.capture_accuracy_pct ?? 100}%</strong></span>
                    <span>&middot; OCR <strong>{procAcc.ocr_accuracy_pct ?? 100}%</strong></span>
                    <span>&middot; Pos <strong>{procAcc.position_accuracy_pct ?? 100}%</strong></span>
                    <span>&middot; Asm <strong>{procAcc.assembly_accuracy_pct ?? 100}%</strong></span>
                  </div>
                )}
                {af && af.path && (
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px', flexWrap: 'wrap' }}>
                    <span>
                      <strong style={{ color: 'var(--color-cyan)' }}>Active File #{af.index || 1}/{af.total_in_part || filesDeclared || 1}:</strong> <code>{af.path}</code> &middot; {af.actual_size ?? 0}/{af.expected_size ?? 0}B &middot; {af.actual_lines ?? 0}/{af.expected_lines ?? 0} ln &middot; {af.actual_chars ?? 0}/{af.expected_chars ?? 0} ch
                    </span>
                    {af.source_frame_ids && af.source_frame_ids.length > 0 && (
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', flexWrap: 'wrap' }}>
                        <strong style={{ color: 'var(--color-purple)' }}>Frames:</strong>
                        {af.source_frame_ids.slice(-5).map((fid: string) => (
                          <button key={fid} type="button" onClick={() => { onSelectFrameId(fid); onChangeInspectorMode('single'); }} className="ui-icon-btn" style={{ height: '18px', fontSize: '9px', padding: '0 4px' }} title={`Open correlated screen capture ${fid}`}>
                            {fid}
                          </button>
                        ))}
                      </span>
                    )}
                  </div>
                )}
                {steering?.steering_prompt_hint && (
                  <div style={{ color: 'var(--text-muted)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={steering.steering_prompt_hint}>
                    <strong style={{ color: 'var(--color-primary)' }}>Steering:</strong> {steering.steering_prompt_hint}
                  </div>
                )}
              </div>
            )}
          </div>

          <div
            className={`inspector-view-container ${inspectorMode === 'live' ? 'live-mode' : ''} ${inspectorMode === 'ocr_inspect' ? 'ocr-inspect-mode' : ''}`}
            style={inspectorMode === 'ocr_inspect' ? { padding: 0, alignItems: 'stretch', justifyContent: 'stretch' } : undefined}
          >
            {inspectorMode === 'live' ? (
              <div style={{ display: 'flex', flexDirection: 'column', width: '100%', height: '100%', position: 'relative' }}>
                <div className="ui-compact-bar" style={{ padding: '4px 10px', flexWrap: 'wrap' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                    <div className="ui-segmented">
                      <button type="button" className={`ui-segmented-btn ${liveMode === 'desktop' ? 'active' : ''}`} onClick={() => onSwitchLiveMode('desktop')} title="Switch to External Desktop Mode Display (16:9 1080p landscape)" style={{ padding: '2px 7px', fontSize: '10px' }}>
                        <Monitor size={10} /><span>Desktop</span>
                      </button>
                      <button type="button" className={`ui-segmented-btn ${liveMode === 'phone' ? 'active' : ''}`} onClick={() => onSwitchLiveMode('phone')} title="Switch to Phone Display (9:20 portrait mirror)" style={{ padding: '2px 7px', fontSize: '10px' }}>
                        <Smartphone size={10} /><span>Phone</span>
                      </button>
                    </div>
                    <button type="button" className="ui-icon-btn" onClick={handleUnlockPhone} title="Wake Phone Screen (Display #0) & Unlock Android OS Lockscreen using Phone PIN 1213 (Never 2992)" style={{ height: '22px', fontSize: '10px', color: 'var(--color-cyan)' }}>
                      Unlock Phone (1213)
                    </button>
                    <button type="button" className="ui-icon-btn" onClick={handleTeamsPinQuickAuth} title={`Authenticate Microsoft Teams Passcode using configured Teams PIN (${devicePinInput || '2992'})`} style={{ height: '22px', fontSize: '10px', color: '#fbbf24' }}>
                      Teams PIN ({devicePinInput || '2992'})
                    </button>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <div className="actuator-progress-bar" style={{ fontSize: '10px' }}>
                      <Activity size={11} color={isShowingMapFrames ? '#f59e0b' : 'var(--color-primary)'} />
                      <span style={{ color: 'var(--text-muted)' }}>
                        {isShowingMapFrames
                          ? `Map Pg ${telemetry.current_page || liveMapFrames.length || 1} · Ln ${telemetry.current_bottom_line || latestFrame?.bottom_line || 0}${liveMapMeta?.eofLines ? `/${liveMapMeta.eofLines.toLocaleString()}` : ''}`
                          : `Pg ${telemetry.current_page || frames.length || 1} · Target Ln ${telemetry.current_bottom_line ? telemetry.current_bottom_line + 1 : (documentData.max_line ? documentData.max_line + 1 : 50)}/${activeProject.target_total_lines || telemetry.target_total_lines || 9953}`}
                      </span>
                    </div>
                    <button type="button" className={`live-ai-boxes-btn ${showBoundingBoxes ? 'active' : ''}`} onClick={onToggleBoundingBoxes} style={{ padding: '2px 7px', height: '22px', fontSize: '10px' }} title="Toggle Content Framing Overlays">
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
                    metaResolution={liveMode === 'phone' ? undefined : alignmentData?.resolution}
                    headlessMode={headlessMode}
                    onToggleHeadlessMode={onToggleHeadlessMode}
                    onRefreshStream={onRefreshStream}
                    onStreamActivity={onStreamActivity}
                    extraOverlay={liveMode === 'desktop' && liveWrapTelemetry ? <ZeroGutterTelemetryOverlay wrapTelemetry={liveWrapTelemetry} imageHasBakedStamp /> : null}
                    topCallout={
                      <div className="gutter-line-callout top">
                        <span className="gutter-callout-icon">▲</span>
                        <span className="gutter-callout-label">{liveMode === 'phone' ? 'PHONE DISPLAY:' : 'TOP GUTTER:'}</span>
                        <span className="gutter-callout-value">
                          {liveMode === 'phone'
                            ? 'Display #0 (Built-in Screen • Click to Tap)'
                            : liveWrapTelemetry
                              ? `0-Gutter Wrap · ${liveWrapTelemetry.gutter_badge} (Top ${liveWrapTelemetry.top_pd_badge})`
                              : ((alignmentData.first_line_number || telemetry.current_top_line || latestFrame?.top_line || 0)
                                ? `Line #${alignmentData.first_line_number || telemetry.current_top_line || latestFrame?.top_line}`
                                : 'Detecting...')}
                        </span>
                      </div>
                    }
                    bottomCallout={
                      <div className="gutter-line-callout bottom">
                        <span className="gutter-callout-icon">▼</span>
                        <span className="gutter-callout-label">{liveMode === 'phone' ? 'HID ROUTING:' : 'BOTTOM GUTTER:'}</span>
                        <span className="gutter-callout-value">
                          {liveMode === 'phone'
                            ? 'Active on Phone Display #0 (Portrait Mirror)'
                            : ((alignmentData.last_line_number || telemetry.current_bottom_line || latestFrame?.bottom_line || 0)
                              ? `Line #${alignmentData.last_line_number || telemetry.current_bottom_line || latestFrame?.bottom_line}`
                              : 'Detecting...')}
                        </span>
                      </div>
                    }
                  />
                </div>
              </div>
            ) : inspectorMode === 'ocr_inspect' ? (
              <div style={{ display: 'flex', flexDirection: 'column', width: '100%', height: '100%', position: 'relative', overflow: 'hidden' }}>
                <Dag4OcrFullInspectorModal
                  key={`ocr_inspect_${activeProject.id || 'none'}_${ocrInspectImageId}`}
                  isOpen={true}
                  inline={true}
                  onClose={onCloseInlineOcrInspector}
                  apiBase={apiBase}
                  initialImageId={ocrInspectImageId}
                  nodeExtractedText=""
                  nodeModelUsed="MiniCPM-V (Ollama)"
                  nodeLinesCount={0}
                  onRefresh={onOcrInspectorRefresh}
                  hasFramesPanel={true}
                  isFramesMinimized={framesMinimized || inspectorMaximized || linesMaximized}
                  onToggleFramesPanel={onToggleFrames}
                  hasLinesPanel={true}
                  isLinesPanelMinimized={linesMinimized || inspectorMaximized || framesMaximized}
                  onToggleLinesPanel={onToggleLines}
                  hasStudioPanel={true}
                  isStudioPanelOpen={showStudioDrawer && !studioMinimized}
                  onToggleStudioPanel={onToggleStudio}
                  selectedPageNum={activeFramePageNum}
                  totalPagesCount={stripFrames.length}
                  onFocusInspector={onFocusOcrInspector}
                />
              </div>
            ) : activeFrame ? (
              <div style={{ display: 'flex', flexDirection: 'column', width: '100%', height: '100%' }}>
                <div className="gutter-line-callout top" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: '6px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <span className="gutter-callout-icon">▲</span>
                    <span className="gutter-callout-label">{activeFrame.wrap_telemetry?.is_zero_gutter ? '0-GUTTER WRAP:' : 'TOP GUTTER:'}</span>
                    <span className="gutter-callout-value" style={activeFrame.wrap_telemetry?.is_zero_gutter ? { color: '#f472b6', fontWeight: 800 } : undefined}>
                      {activeFrame.wrap_telemetry?.is_zero_gutter
                        ? `${activeFrame.wrap_telemetry.gutter_badge} · Top ${activeFrame.wrap_telemetry.top_pd_badge} (W${activeFrame.wrap_telemetry.wrap_subpage})`
                        : (activeFrame.top_line > 0 ? `Line #${activeFrame.top_line}` : 'Detecting...')}
                    </span>
                    {activeFrame.wrap_telemetry?.is_zero_gutter && (
                      <button
                        type="button"
                        data-testid="jump-editor-to-wrap-btn"
                        disabled={jumpingToWrapFrameId === activeFrame.frame_id}
                        onClick={handleJumpEditorToWrap}
                        style={{ height: '20px', padding: '0 7px', borderRadius: '4px', border: '1px solid rgba(34, 211, 238, 0.5)', background: 'rgba(34, 211, 238, 0.14)', color: '#67e8f9', fontFamily: 'var(--font-mono)', fontSize: '10px', fontWeight: 700, cursor: 'pointer' }}
                        title={`Navigate Teams Markdown Editor to verified Line #${activeFrame.wrap_telemetry.parent_line} and replay +${activeFrame.wrap_telemetry.pd_from_parent} unified PageDown steps (with text-anchor lock)`}
                      >
                        {jumpingToWrapFrameId === activeFrame.frame_id ? 'Jumping...' : `Jump Editor → ${activeFrame.wrap_telemetry.gutter_badge}`}
                      </button>
                    )}
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '11px', fontFamily: 'monospace' }}>
                    {wrapJumpFeedback && activeFrame.wrap_telemetry?.is_zero_gutter && (
                      <span style={{ color: '#6ee7b7', fontSize: '10px', fontWeight: 600 }}>{wrapJumpFeedback}</span>
                    )}
                    <span style={{ background: 'rgba(0, 255, 157, 0.16)', border: '1px solid #00ff9d', color: '#00ff9d', borderRadius: '4px', padding: '1px 7px', fontWeight: 800 }}>
                      ✓ SELECTED: Pg {activeFramePageNum} / {stripFrames.length} (
                      {activeFrame.wrap_telemetry?.is_zero_gutter
                        ? `${activeFrame.wrap_telemetry.gutter_badge} · ${activeFrame.wrap_telemetry.top_pd_badge}`
                        : `Ln ${activeFrame.top_line} → ${activeFrame.bottom_line}`}
                      )
                    </span>
                    <span style={{ color: '#8b949e' }}>{activeFrame.filename || `${activeFrame.frame_id}.png`}</span>
                  </div>
                </div>
                <div className="source-image-wrapper fit" onDoubleClick={() => onOpenInlineOcrInspector(activeFrame.frame_id)} style={{ cursor: 'pointer' }} title="Double-click frame to open OCR Full Inspector inline">
                  {activeSingleFrameStage === 'missing' ? (
                    <div
                      data-testid="single-frame-missing-image"
                      style={{
                        display: 'flex',
                        flexDirection: 'column',
                        alignItems: 'center',
                        justifyContent: 'center',
                        gap: '10px',
                        padding: '28px 24px',
                        maxWidth: '520px',
                        borderRadius: '10px',
                        background: 'rgba(15, 23, 42, 0.85)',
                        border: '1px solid rgba(248, 81, 73, 0.35)',
                        textAlign: 'center',
                        fontFamily: 'var(--font-mono)',
                      }}
                    >
                      <Camera size={28} color="#f85149" />
                      <div style={{ fontSize: '12px', fontWeight: 700, color: '#f8fafc' }}>
                        Source PNG not found on disk (HTTP 404)
                      </div>
                      <div style={{ fontSize: '10.5px', color: '#94a3b8', wordBreak: 'break-all' }}>
                        {activeFrame.filename || `${activeFrame.frame_id}.png`}
                      </div>
                      <div style={{ fontSize: '10.5px', color: '#cbd5e1', lineHeight: 1.5 }}>
                        Pg {activeFramePageNum} · Ln {activeFrame.top_line}→{activeFrame.bottom_line}. The frame metadata is present in SQLite, but both the PNG in <code>server/storage/frames/</code> and any cached thumbnail are unavailable. Recapture this part via G3 or re-import its ZIP archive to restore full-resolution images.
                      </div>
                      <button
                        type="button"
                        className="btn btn-sm btn-outline"
                        onClick={(e) => {
                          e.stopPropagation();
                          setSingleFrameStage(null);
                          setSingleFrameRetryNonce((n) => n + 1);
                        }}
                        style={{ padding: '4px 12px', fontSize: '11px', color: '#58a6ff', borderColor: 'rgba(88, 166, 255, 0.45)' }}
                      >
                        <RefreshCw size={11} />
                        <span>Retry Load</span>
                      </button>
                    </div>
                  ) : (
                    <div style={{ position: 'relative', display: 'inline-block', lineHeight: 0, maxWidth: '100%', maxHeight: '100%' }}>
                      {activeSingleFrameStage === 'thumb_fallback' && (
                        <div
                          data-testid="single-frame-cached-thumb-banner"
                          style={{
                            position: 'absolute',
                            top: '8px',
                            left: '8px',
                            right: '8px',
                            zIndex: 6,
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'space-between',
                            gap: '8px',
                            padding: '5px 10px',
                            borderRadius: '6px',
                            background: 'rgba(15, 23, 42, 0.88)',
                            border: '1px solid rgba(245, 158, 11, 0.55)',
                            color: '#fde68a',
                            fontFamily: 'var(--font-mono)',
                            fontSize: '10.5px',
                            lineHeight: 1.3,
                          }}
                        >
                          <span>
                            Cached thumbnail preview (384×216) — source PNG missing from <code>server/storage/frames/</code> (recapture G3 to restore HD)
                          </span>
                          <button
                            type="button"
                            className="btn btn-sm btn-outline"
                            onClick={(e) => {
                              e.stopPropagation();
                              setSingleFrameStage(null);
                              setSingleFrameRetryNonce((n) => n + 1);
                            }}
                            style={{ padding: '2px 8px', fontSize: '10px', color: '#fde68a', borderColor: 'rgba(245, 158, 11, 0.5)', flexShrink: 0 }}
                          >
                            Retry HD
                          </button>
                        </div>
                      )}
                      <img
                        key={`frame_img_${activeFrame.frame_id}_${activeSingleFrameStage}_${singleFrameRetryNonce}`}
                        src={
                          activeSingleFrameStage === 'thumb_fallback'
                            ? buildFrameThumbnailUrl(apiBase, activeFrame.frame_id)
                            : `${apiBase}/api/frames/${activeFrame.frame_id}/image?t=${encodeURIComponent(activeFrame.created_at || '')}&r=${singleFrameRetryNonce}`
                        }
                        alt={activeFrame.frame_id}
                        style={
                          activeSingleFrameStage === 'thumb_fallback'
                            ? { minWidth: '640px', width: '100%', height: 'auto', objectFit: 'contain' }
                            : undefined
                        }
                        onLoad={() => {
                          if (activeSingleFrameStage === 'full' && singleFrameStage?.frameId === activeFrame.frame_id) {
                            setSingleFrameStage(null);
                          }
                        }}
                        onError={() => {
                          if (activeSingleFrameStage === 'full') {
                            setSingleFrameStage({ frameId: activeFrame.frame_id, stage: 'thumb_fallback' });
                          } else {
                            setSingleFrameStage({ frameId: activeFrame.frame_id, stage: 'missing' });
                          }
                        }}
                      />
                      {activeFrame.wrap_telemetry?.is_zero_gutter && <ZeroGutterTelemetryOverlay wrapTelemetry={activeFrame.wrap_telemetry} imageHasBakedStamp />}
                      {frameBoundingBoxes[activeFrame.frame_id] && (
                        <svg className="bbox-svg-overlay" viewBox="0 0 1920 1080" preserveAspectRatio="none">
                          {frameBoundingBoxes[activeFrame.frame_id].first_line && <rect x={frameBoundingBoxes[activeFrame.frame_id].first_line!.x} y={frameBoundingBoxes[activeFrame.frame_id].first_line!.y} width={frameBoundingBoxes[activeFrame.frame_id].first_line!.width} height={frameBoundingBoxes[activeFrame.frame_id].first_line!.height} className="bbox-rect-green" />}
                          {frameBoundingBoxes[activeFrame.frame_id].last_line && <rect x={frameBoundingBoxes[activeFrame.frame_id].last_line!.x} y={frameBoundingBoxes[activeFrame.frame_id].last_line!.y} width={frameBoundingBoxes[activeFrame.frame_id].last_line!.width} height={frameBoundingBoxes[activeFrame.frame_id].last_line!.height} className="bbox-rect-red" />}
                          {frameBoundingBoxes[activeFrame.frame_id].wrapped_lines?.map((wb, i) => <rect key={i} x={wb.x} y={wb.y} width={wb.width} height={wb.height} className="bbox-rect-yellow" />)}
                        </svg>
                      )}
                    </div>
                  )}
                </div>
                <div className="gutter-line-callout bottom" style={{ justifyContent: 'space-between' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <span className="gutter-callout-icon">▼</span>
                    <span className="gutter-callout-label">{activeFrame.wrap_telemetry?.is_zero_gutter ? 'WRAP NAVIGATION:' : 'BOTTOM GUTTER:'}</span>
                    <span className="gutter-callout-value">
                      {activeFrame.wrap_telemetry?.is_zero_gutter
                        ? `From Line #${activeFrame.wrap_telemetry.parent_line} → ${activeFrame.wrap_telemetry.pd_from_parent}× PD (${activeFrame.wrap_telemetry.step_unit === 'PD' ? `1×PD + ${activeFrame.wrap_telemetry.overlap_up_arrows ?? 2}×↑` : 'arrows'}) · ${formatWrapCharShort(activeFrame.wrap_telemetry.est_char_end || activeFrame.wrap_telemetry.est_chars_offset, activeFrame.wrap_telemetry.line_expected_chars || activeFrame.wrap_telemetry.declared_part_chars) || `Sub-page W${activeFrame.wrap_telemetry.wrap_subpage}`}${activeFrame.wrap_telemetry.stitch_overlap_rows != null ? ` · Stitch OVLP ${activeFrame.wrap_telemetry.stitch_overlap_rows}r` : ''}`
                        : (activeFrame.bottom_line > 0 ? `Line #${activeFrame.bottom_line}` : 'Detecting...')}
                    </span>
                  </div>
                  {activeFrame.wrap_telemetry?.is_zero_gutter && (activeFrame.wrap_telemetry.top_text_anchor || activeFrame.wrap_telemetry.bottom_text_anchor) && (
                    <span
                      style={{ fontSize: '10px', fontFamily: 'var(--font-mono)', color: '#94a3b8', maxWidth: '46%', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}
                      title={`Row-0 TOP: ${activeFrame.wrap_telemetry.top_text_anchor || '—'}\nRow-21 BTM → Next +1: ${activeFrame.wrap_telemetry.bottom_text_anchor || '—'}`}
                    >
                      {activeFrame.wrap_telemetry.top_text_anchor ? `TOP: "${activeFrame.wrap_telemetry.top_text_anchor.slice(0, 26)}"` : ''}
                      {activeFrame.wrap_telemetry.top_text_anchor && activeFrame.wrap_telemetry.bottom_text_anchor ? ' · ' : ''}
                      {activeFrame.wrap_telemetry.bottom_text_anchor ? `BTM→+1: "${activeFrame.wrap_telemetry.bottom_text_anchor.slice(0, 26)}"` : ''}
                    </span>
                  )}
                </div>
              </div>
            ) : (
              <div className="empty-inspector-state">
                <Scan size={36} color="#30363d" />
                <p>No frame selected.</p>
                <button type="button" className="btn btn-sm btn-primary" onClick={() => { onChangeInspectorMode('live'); onSwitchLiveMode('desktop'); }}>
                  <Monitor size={12} /><span>Switch to Live Desktop</span>
                </button>
              </div>
            )}
          </div>
        </main>
      )}

      {!inspectorMaximized && !framesMaximized && !linesMaximized && !inspectorMinimized && !linesMinimized && (
        <div
          className={`panel-resizer ${isDraggingSplit ? 'dragging' : ''} ${armedSplitter === 'split' ? 'hover-armed' : ''}`}
          onMouseEnter={() => onSplitterMouseEnter('split')}
          onMouseLeave={onSplitterMouseLeave}
          onMouseDown={onSplitResizer}
          onDoubleClick={onResetInspectorPercent}
          role="separator"
        >
          <div className="panel-resizer-line" />
          <div className="panel-resizer-pill" onMouseDown={onSplitResizer} />
        </div>
      )}

      {linesMinimized || inspectorMaximized || framesMaximized ? (
        <aside className="window-minimized-rail" onClick={onRestoreLines} title="Click to restore Verified Lines panel">
          <Search size={14} color="#00ff9d" />
          <span className="minimized-rail-label">VERIFIED LINES ({filteredLines.length})</span>
          <Maximize2 size={12} style={{ marginTop: 'auto' }} />
        </aside>
      ) : (
        <section className="line-inspector-panel" style={{ flex: linesMaximized ? '1 1 100%' : `${100 - inspectorPercent} 1 0`, minWidth: '240px' }}>
          <div className="panel-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <input type="checkbox" checked={filteredLines.length > 0 && selectedLineNumbers.size === filteredLines.length} onChange={onToggleSelectAllLines} title="Select or deselect all lines in current window" style={{ cursor: 'pointer' }} />
              <span>Verified Lines ({filteredLines.length} / {documentData.total_lines})</span>
              {selectedLineNumbers.size > 0 && (
                <button type="button" className="btn btn-danger-group" onClick={onDeleteSelectedLines} disabled={isBatchDeletingLines} title="Delete selected lines">
                  <Trash2 size={10} /><span>Delete ({selectedLineNumbers.size})</span>
                </button>
              )}
            </div>
            <WindowControls
              windowName="Verified Lines Panel"
              onMinimize={onMinimizeLines}
              onMaximize={onToggleMaximizeLines}
              isMaximized={linesMaximized}
              onClose={onMinimizeLines}
            />
          </div>

          <div className="panel-sub-bar" style={{ justifyContent: 'space-between', gap: '6px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flex: 1, minWidth: '180px' }}>
              <div className="ui-segmented">
                <button type="button" className={`ui-segmented-btn ${filterMode === 'all' ? 'active' : ''}`} onClick={() => onChangeFilterMode('all')} style={{ padding: '2px 7px', fontSize: '10.5px' }}>All ({documentData.total_lines})</button>
                <button type="button" className={`ui-segmented-btn ${filterMode === 'issues' ? 'active' : ''}`} onClick={() => onChangeFilterMode('issues')} style={{ padding: '2px 7px', fontSize: '10.5px' }}>Issues ({documentData.issue_count})</button>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '5px', flex: 1, minWidth: '100px' }}>
                <Search size={12} color="var(--text-muted)" />
                <input type="text" className="search-input" placeholder="Search lines..." value={searchQuery} onChange={(e) => onChangeSearchQuery(e.target.value)} style={{ padding: '3px 7px', fontSize: '10.5px' }} />
              </div>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '5px', flexShrink: 0 }}>
              <button type="button" className={`ui-icon-btn ${showLinesWindowBar ? 'active' : ''}`} onClick={() => setShowLinesWindowBar((p) => !p)} title="Toggle line window pagination and follow controls" style={{ height: '22px', fontSize: '10px', fontFamily: 'var(--font-mono)' }}>
                <span>Ln {lazyFromLine}–{lazyToLine}</span>
              </button>
              <button type="button" className="btn-download-action variant-markdown" onClick={onExportMarkdown} disabled={isExportingMarkdown || documentData.total_lines === 0} title={`Save entire contents of verified lines as Markdown (.md) file • Downloaded ${activeProject.markdown_download_count ?? 0} time(s)`} style={{ padding: '2px 7px', fontSize: '10px' }}>
                <Download size={10} /><span>{isExportingMarkdown ? 'Saving...' : 'Save MD'}</span>
                <span className="download-counter-badge">{activeProject.markdown_download_count ?? 0}</span>
              </button>
              <button type="button" className="ui-icon-btn" onClick={onOpenOcrReport} title="Open OCR Verified Lines & Precision Diagnostics Report Modal" style={{ height: '22px', fontSize: '10px', color: 'var(--color-cyan)' }}>
                <FileText size={10} /><span>Report</span>
              </button>
            </div>
          </div>

          {showLinesWindowBar && (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', background: 'var(--bg-surface)', borderBottom: '1px solid var(--border-color)', padding: '4px 10px', fontSize: '10.5px', gap: '8px', flexWrap: 'wrap' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
                <span style={{ color: 'var(--text-muted)', fontWeight: 600, fontSize: '10px' }}>WINDOW:</span>
                {([
                  { label: 'From', value: lazyFromInput, onChange: onChangeLazyFromInput, color: 'var(--color-cyan)', title: 'Start line number to lazy load from local DB', isFrom: true },
                  { label: 'To', value: lazyToInput, onChange: onChangeLazyToInput, color: 'var(--color-primary)', title: 'End line number to lazy load from local DB', isFrom: false },
                ] as const).map((fld) => (
                  <label key={fld.label} style={{ display: 'flex', alignItems: 'center', gap: '3px', color: 'var(--text-secondary)' }}>
                    <span style={{ fontSize: '10px', color: 'var(--text-muted)' }}>{fld.label}</span>
                    <input
                      type="number"
                      value={fld.value}
                      onChange={(e) => fld.onChange(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key !== 'Enter') return;
                        const f = parseInt(lazyFromInput, 10);
                        const t = parseInt(lazyToInput, 10);
                        if (fld.isFrom && !isNaN(f)) {
                          onChangeFollowCurrentProcess(false);
                          onFetchLazyLines(f, !isNaN(t) ? t : f + lazyWindowSize - 1, false);
                        } else if (!fld.isFrom && !isNaN(t)) {
                          onChangeFollowCurrentProcess(false);
                          onFetchLazyLines(!isNaN(f) ? f : Math.max(1, t - lazyWindowSize + 1), t, false);
                        }
                      }}
                      style={{ width: '56px', height: '20px', padding: '1px 4px', background: 'var(--bg-main)', border: '1px solid var(--border-color)', borderRadius: '3px', color: fld.color, fontSize: '10.5px', fontFamily: 'var(--font-mono)', fontWeight: 600 }}
                      title={fld.title}
                    />
                  </label>
                ))}
                <button
                  type="button"
                  className="ui-icon-btn"
                  onClick={() => {
                    const f = parseInt(lazyFromInput, 10);
                    const t = parseInt(lazyToInput, 10);
                    onChangeFollowCurrentProcess(false);
                    onFetchLazyLines(!isNaN(f) ? f : 1, !isNaN(t) ? t : 50, false);
                  }}
                  style={{ height: '20px', fontSize: '10px' }}
                  title="Load lines from local database"
                >
                  Go
                </button>
                <select
                  value={lazyWindowSize}
                  onChange={(e) => {
                    const newSz = parseInt(e.target.value, 10) || 50;
                    onChangeLazyWindowSize(newSz);
                    onFetchLazyLines(lazyFromLine, lazyFromLine + newSz - 1, false);
                  }}
                  style={{ height: '20px', padding: '0 4px', fontSize: '10px', background: 'var(--bg-main)', border: '1px solid var(--border-color)', borderRadius: '3px', color: 'var(--text-muted)', cursor: 'pointer' }}
                  title="Number of lines per lazy window"
                >
                  <option value="25">25 lines</option>
                  <option value="50">50 lines</option>
                  <option value="100">100 lines</option>
                </select>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                <button type="button" className="ui-icon-btn" onClick={() => { onChangeFollowCurrentProcess(false); onFetchLazyLines(Math.max(1, lazyFromLine - lazyWindowSize), Math.max(lazyWindowSize, lazyToLine - lazyWindowSize), false); }} disabled={lazyFromLine <= (documentData.min_line || 1)} style={{ height: '20px', fontSize: '10px' }} title="Previous page slice from local DB">Prev {lazyWindowSize}</button>
                <button type="button" className="ui-icon-btn" onClick={() => { onChangeFollowCurrentProcess(false); onFetchLazyLines(lazyFromLine + lazyWindowSize, lazyToLine + lazyWindowSize, false); }} disabled={lazyToLine >= (documentData.max_line || 1)} style={{ height: '20px', fontSize: '10px' }} title="Next page slice from local DB">Next {lazyWindowSize}</button>
                <button type="button" className="ui-icon-btn" onClick={() => { onChangeFollowCurrentProcess(false); const minL = documentData.min_line || 1; onFetchLazyLines(minL, minL + lazyWindowSize - 1, false); }} style={{ height: '20px', fontSize: '10px' }} title="Jump to first line in project">Top</button>
                <button type="button" className="ui-icon-btn" onClick={() => { onChangeFollowCurrentProcess(false); const maxL = documentData.max_line || 1; onFetchLazyLines(Math.max(1, maxL - lazyWindowSize + 1), maxL, false); }} style={{ height: '20px', fontSize: '10px' }} title="Jump to latest line in project">End</button>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <button
                  type="button"
                  className={`ui-pill ${followCurrentProcess ? 'ui-pill-primary' : ''}`}
                  onClick={() => {
                    const nextFollow = !followCurrentProcess;
                    onChangeFollowCurrentProcess(nextFollow);
                    if (nextFollow) onFetchLazyLines(undefined, undefined, true);
                  }}
                  style={{ cursor: 'pointer', fontSize: '9.5px' }}
                  title={followCurrentProcess
                    ? "Auto-following active capture position (showing current frame's lines from local DB). Click to detach."
                    : 'Manual window viewing. Click to auto-follow active capture / rescan position.'}
                >
                  <span style={{ width: '5px', height: '5px', borderRadius: '50%', background: followCurrentProcess ? 'var(--color-primary)' : 'var(--text-muted)' }} />
                  <span>{followCurrentProcess ? 'Following' : 'Follow'}</span>
                </button>
                {isLoadingLazyLines && <RefreshCw size={10} color="var(--color-cyan)" className="spin" />}
              </div>
            </div>
          )}

          <VirtualizedLineViewer
            apiBase={apiBase}
            projectId={activeProject.id}
            totalLines={documentData.total_lines}
            minLine={documentData.min_line || 1}
            maxLine={documentData.max_line || documentData.total_lines}
            initialLines={documentData.lines}
            frames={sortedFrames}
            selectedLine={selectedLine}
            selectedLineNumbers={selectedLineNumbers}
            filterMode={filterMode}
            searchQuery={searchQuery}
            followCurrentProcess={followCurrentProcess}
            currentProcessTopLine={currentProcessTopLine}
            isTelemetryExpanded={isTelemetryExpanded}
            scrollToLineRef={scrollToLineRef}
            onSelectLine={onSelectLine}
            onToggleSelectLine={onToggleSelectLine}
            onToggleSelectAllLines={onToggleSelectAllLines}
            onVisibleRangeChange={onVisibleRangeChange}
          />
        </section>
      )}
    </>
  );
};
