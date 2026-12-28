import { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { CheckCircle2, Code2, ScanLine, Sparkles, X } from 'lucide-react';
import { TelemetryToaster, type TelemetryData, type TelemetryEvent } from './TelemetryToaster';
import { FlowDag } from './FlowDag';
import { useConfirm, Modal } from './ConfirmModal';
import type {
  AlignmentData,
  BundleMapSummary,
  CodescanIndexEntry,
  DesktopVerificationInfo,
  DeviceInfoData,
  FrameBoundingBoxes,
  FrameData,
  LineData,
  MultipartBundleState,
  ProjectData,
  RecaptureItem,
  TokenStats,
} from './types';
import { ProjectsSidebarPanel, type SelectedBundleMapTarget } from './components/sidebar/ProjectsSidebarPanel';
import { ProjectHierarchyProgressPanel } from './components/sidebar/ProjectHierarchyProgressPanel';
import { BundleMapInspectorWorkspace } from './components/map/BundleMapInspectorWorkspace';
import { AlignmentDiagnosticsModal } from './components/AlignmentDiagnosticsModal';
import { DeviceStudioDrawer } from './components/DeviceStudioDrawer';
import { FrameTracePanel } from './components/FrameTracePanel';
import {
  ContextualSideSheet,
  type LeftDrawerKind,
  type RightDrawerKind,
  type SideSheetKind,
} from './components/common/ContextualSideSheet';
import { FileAuditSideSheetContent } from './components/common/FileAuditSideSheetContent';
import {
  LowerLevelViewsDrawerContent,
  RIGHT_SIDEBAR_WIDTH_PX,
  RightWorkspaceSidebar,
} from './components/workspace/RightWorkspaceSidebar';
import { GotoLineModal } from './components/GotoLineModal';
import { LiveMetaInfoPopover } from './components/LiveMetaInfoPopover';
import { useAgoTimer } from './hooks/useAgoTimer';
import { AiPerformancePromptModal } from './components/dag/AiPerformancePromptModal';
import { CapturedFramesReportModal } from './components/frames/CapturedFramesReportModal';
import { OcrDiagnosticsReportModal } from './components/ocr/OcrDiagnosticsReportModal';
import {
  NODES_METADATA,
  type CrossSurfaceAnalyzerTarget,
  type CrossSurfaceInspectorTarget,
  type CrossSurfaceLineSync,
  type OcrAndCorrectionScores,
  type PerformanceDiagnosis,
} from './types/dag';
import { discernNodePerformance } from './utils/dagDiagnostics';
import { HeadlessTelemetryModal, type HeadlessTelemetryData } from './components/HeadlessTelemetryModal';
import { OcrLineInspectorWorkspace } from './components/ocr/OcrLineInspectorWorkspace';
import { AnalyzerSandboxWorkspace } from './components/analyzer/AnalyzerSandboxWorkspace';
import { api, apiJson } from './utils/apiClient';
import { SESSION_CHANGED_EVENT } from './utils/sessionClient';
import {
  bundleStemsMatchUI,
  doesMultipartMatchBundleUI,
  groupProjectsIntoBundles,
  normalizeBundleStemUI,
  stripTechStackSuffixUI,
} from './utils/bundleNaming';
import { useBackendPolling, type ProjectInitProgressState } from './hooks/useBackendPolling';
import { useDeviceHidSettings } from './hooks/useDeviceHidSettings';
import { useDeviceActions } from './hooks/useDeviceActions';
import { useStudioWebSocket } from './hooks/useStudioWebSocket';
import { useProjectLifecycle } from './hooks/useProjectLifecycle';
import { useWorkspaceLayout } from './hooks/useWorkspaceLayout';
import { useFrameAndLineActions } from './hooks/useFrameAndLineActions';
import { StudioSettingsModal, type StudioSettingsTab } from './components/settings/StudioSettingsModal';
import { HeadlessConsoleView } from './components/workspace/HeadlessConsoleView';
import { StartupLivePreviewWorkspace } from './components/workspace/StartupLivePreviewWorkspace';
import {
  BackendStatusBanners,
  ProjectsCollapsedRail,
  StudioNavbar,
  type WorkspaceMode,
} from './components/workspace/StudioNavbar';
import {
  CaptureWorkspacePanes,
  type SequentialRescanStatus,
} from './components/workspace/CaptureWorkspacePanes';

function AppContent() {
  const { confirm, alert: showAlert } = useConfirm();

  // Core workspace & project state
  const [projects, setProjects] = useState<ProjectData[]>([]);
  const [activeProject, setActiveProject] = useState<ProjectData | null>(null);
  const [projectInitProgress, setProjectInitProgress] = useState<ProjectInitProgressState | null>(null);
  const [documentData, setDocumentData] = useState<{ total_lines: number; issue_count: number; min_line: number; max_line: number; lines: LineData[] }>({
    total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [],
  });
  const [frames, setFrames] = useState<FrameData[]>([]);
  const [liveMapFrames, setLiveMapFrames] = useState<FrameData[]>([]);
  const [liveMapMeta, setLiveMapMeta] = useState<{ bundleId: string; bundleName: string; mapFileName: string; eofLines: number } | null>(null);
  const [, setRecaptureQueue] = useState<RecaptureItem[]>([]);
  const [tokenStats, setTokenStats] = useState<TokenStats>({
    total_prompt_tokens: 0, total_candidates_tokens: 0, total_tokens: 0, total_api_calls: 0, estimated_cost_usd: 0,
  });
  const [telemetry, setTelemetry] = useState<TelemetryData>({});
  const [eventsLog, setEventsLog] = useState<TelemetryEvent[]>([]);
  const [bundleMapSummaries, setBundleMapSummaries] = useState<Record<string, BundleMapSummary>>({});
  const [multipartState, setMultipartState] = useState<MultipartBundleState>({
    auto_chain_enabled: true, is_multipart: false, base_prefix: '', current_part: null, total_parts: null,
    next_part_number: null, next_file_name: null, available_parts: [], exported_parts: [],
    transition_status: 'idle', last_transition_message: '', bundle_completed: false,
  });

  // Stream, device & alignment state
  const [streamKey, setStreamKey] = useState(0);
  const { secondsAgo: inspectorAgoSec, resetTimer: resetInspectorAgoTimer } = useAgoTimer(streamKey);
  const [alignmentData, setAlignmentData] = useState<AlignmentData>({
    is_aligned: false, status: 'checking', reason: 'Connecting to device stream...', file_name: '',
    boxes: {}, classifiers: { issues: [], has_issues: false, issue_count: 0 }, first_line_number: 0, last_line_number: 0,
  });
  const [showBoundingBoxes, setShowBoundingBoxes] = useState(true);
  const [showAlignmentModal, setShowAlignmentModal] = useState(false);
  const [showGotoModal, setShowGotoModal] = useState(false);
  const [showInspectorMetaPopover, setShowInspectorMetaPopover] = useState(false);
  const [isBannerDismissed, setIsBannerDismissed] = useState(() => localStorage.getItem('mc_banner_dismissed') === 'true');
  const [, setIsBannerMinimized] = useState(() => localStorage.getItem('mc_banner_minimized') === 'true');
  const [deviceInfo, setDeviceInfo] = useState<DeviceInfoData | null>(null);
  const [deviceModel, setDeviceModel] = useState<'pixel_10' | 'pixel_8'>(() => {
    try {
      const saved = localStorage.getItem('mc_target_device_model');
      return saved === 'pixel_8' || saved === 'pixel_10' ? saved : 'pixel_8';
    } catch { return 'pixel_8'; }
  });
  const [disableDeviceFallback, setDisableDeviceFallback] = useState(true);
  const [disabledDevices, setDisabledDevices] = useState<string[]>(['pixel_10']);
  const [pixel8Ip, setPixel8Ip] = useState(() => localStorage.getItem('mc_pixel_8_address') || '192.168.86.85:35681');
  const [pixel10Ip, setPixel10Ip] = useState(() => localStorage.getItem('mc_pixel_10_address') || '192.168.86.81:40061');
  const [desktopKeyboardProhibited, setDesktopKeyboardProhibited] = useState(true);
  const [desktopModeEnabled, setDesktopModeEnabled] = useState(true);
  const [desktopVerification, setDesktopVerification] = useState<DesktopVerificationInfo | null>(null);
  const [liveMode, setLiveMode] = useState<'desktop' | 'phone'>(() => {
    try { return (localStorage.getItem('mc_live_mode') as 'desktop' | 'phone') || 'desktop'; } catch { return 'desktop'; }
  });

  // Workspace mode (kept synced for keep-alive & legacy callbacks), drawer navigation history (for persistent Breadcrumb Back button)
  const [workspaceMode, setWorkspaceMode] = useState<WorkspaceMode>('capture_dag');
  const [navHistory, setNavHistory] = useState<Array<{
    leftDrawer: LeftDrawerKind | null;
    rightDrawer: RightDrawerKind | null;
    bundleMap: SelectedBundleMapTarget | null;
  }>>([]);
  const [visitedWorkspaces, setVisitedWorkspaces] = useState({ ocr_inspector: false, analyzer_sandbox: false });
  const [pendingInspectorTarget, setPendingInspectorTarget] = useState<CrossSurfaceInspectorTarget | null>(null);
  const [pendingAnalyzerTarget, setPendingAnalyzerTarget] = useState<CrossSurfaceAnalyzerTarget | null>(null);
  const [syncedLineSelection, setSyncedLineSelection] = useState<CrossSurfaceLineSync | null>(null);
  const [liveAnalyzerScores, setLiveAnalyzerScores] = useState<OcrAndCorrectionScores | null>(null);
  const [showProjectDropdown, setShowProjectDropdown] = useState(false);
  const [inspectedFileAudit, setInspectedFileAudit] = useState<{ entry: CodescanIndexEntry; projectId?: string; partNumber?: number } | null>(null);
  const [reproductionReadyBanner, setReproductionReadyBanner] = useState<{
    projectId: string;
    vfsFilesCount: number;
    compilableFiles: number;
    totalFiles: number;
    syntaxErrors: number;
    exact100Pct: boolean;
  } | null>(null);
  const autoNewPipelineTriggeredRef = useRef(false);
  const [, setShowDag] = useState(true);
  const [selectedDag, setSelectedDag] = useState<'all' | 'markdown_file_change' | 'initialize' | 'capture_entire_markdown' | 'position_navigation' | 'verify_assemble' | 'post_capture_analyzer'>('all');
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>('init_end');
  const [wsConnected, setWsConnected] = useState(false);

  const [inspectorMode, setInspectorMode] = useState<'live' | 'single' | 'ocr_inspect'>('live');
  const [ocrInspectImageId, setOcrInspectImageId] = useState('dag_node3_capture_temp');
  const [selectedFrameId, setSelectedFrameId] = useState<string | null>(null);
  const [traceFrameId, setTraceFrameId] = useState<string | null>(null);
  const [selectedFrameIds, setSelectedFrameIds] = useState<Set<string>>(new Set());
  const [selectedLineNumbers, setSelectedLineNumbers] = useState<Set<number>>(new Set());
  const [frameBoundingBoxes, setFrameBoundingBoxes] = useState<Record<string, FrameBoundingBoxes>>({});
  const [sequentialRescanStatus, setSequentialRescanStatus] = useState<SequentialRescanStatus>({ is_running: false, current_index: 0, total_frames: 0 });

  const [headlessMode, setHeadlessMode] = useState(false);
  const [forceWebUiInHeadless, setForceWebUiInHeadless] = useState(false);
  const [isHeadlessTelemetryOpen, setIsHeadlessTelemetryOpen] = useState(false);
  const [headlessTelemetry, setHeadlessTelemetry] = useState<HeadlessTelemetryData | null>(null);
  const [isCaptureLoopRunning, setIsCaptureLoopRunning] = useState(false);
  const [pipelineActionMode, setPipelineActionMode] = useState<'resume' | 'run'>('resume');
  const [pipelineMode, setPipelineMode] = useState<'cloud' | 'local'>('local');
  const [isSwitchingPipeline, setIsSwitchingPipeline] = useState(false);
  const [apiKeyInput, setApiKeyInput] = useState('');
  const [apiKeyConfigured, setApiKeyConfigured] = useState(false);
  const [showConfigModal, setShowConfigModal] = useState(false);
  const [settingsTab, setSettingsTab] = useState<StudioSettingsTab>('adb_studio');
  const [isFramesReportOpen, setIsFramesReportOpen] = useState(false);
  const [isOcrReportOpen, setIsOcrReportOpen] = useState(false);
  const [isPromptModalOpen, setIsPromptModalOpen] = useState(false);
  const [promptModalNodeId, setPromptModalNodeId] = useState('init_end');
  const [serverDiagnosisCache, setServerDiagnosisCache] = useState<Record<string, PerformanceDiagnosis>>({});
  const [isTelemetryExpanded, setIsTelemetryExpanded] = useState(false);
  const [telemetryActiveTab, setTelemetryActiveTab] = useState<'overview' | 'pacer' | 'tokens' | 'events'>('events');

  // Shared refs
  const isDocVisibleRef = useRef(true);
  const activeProjectRef = useRef(activeProject);
  const liveMapMetaRef = useRef(liveMapMeta);
  const liveMapFramesCountRef = useRef(0);
  const deviceInfoRef = useRef(deviceInfo);
  const deviceModelRef = useRef(deviceModel);
  const multipartStateRef = useRef(multipartState);
  const deletedProjectIdsRef = useRef<Set<string>>(new Set());
  const wsReconnectNowRef = useRef<(() => void) | null>(null);
  const projectImportInputRef = useRef<HTMLInputElement>(null);
  const scrollToLineRef = useRef<((lineNumber: number) => void) | null>(null);
  const lineSyncSeqRef = useRef(0);
  const fetchDataRef = useRef<() => Promise<void>>(async () => {});

  useEffect(() => { activeProjectRef.current = activeProject; }, [activeProject]);
  useEffect(() => { liveMapMetaRef.current = liveMapMeta; }, [liveMapMeta]);
  useEffect(() => { liveMapFramesCountRef.current = liveMapFrames.length; }, [liveMapFrames.length]);
  useEffect(() => { deviceInfoRef.current = deviceInfo; }, [deviceInfo]);
  useEffect(() => { deviceModelRef.current = deviceModel; }, [deviceModel]);
  useEffect(() => { multipartStateRef.current = multipartState; }, [multipartState]);

  const fetchDataProxy = useCallback(() => fetchDataRef.current(), []);

  const addTelemetryEvent = useCallback((category: TelemetryEvent['category'], message: string, data?: any, dag?: TelemetryEvent['dag']) => {
    let inferredDag = dag;
    if (!inferredDag) {
      const msg = message.toLowerCase();
      if (msg.includes('init') || msg.includes('calibrat') || msg.includes('ctrl+end') || msg.includes('ctrl+home') || msg.includes('workspace')) inferredDag = 'initialize';
      else if (msg.includes('node 5') || msg.includes('node 6') || msg.includes('position') || msg.includes('gutter ocr') || msg.includes('arrow_down') || (msg.includes('semaphore') && !msg.includes('3 and dag 4'))) inferredDag = 'position_navigation';
      else if (msg.includes('node 7') || msg.includes('node 8') || msg.includes('verification') || msg.includes('assemble') || msg.includes('qualifier') || msg.includes('semaphore between dag 3 and dag 4')) inferredDag = 'verify_assemble';
      else if (category === 'FRAME' || category === 'PACER' || msg.includes('frame') || msg.includes('capture') || msg.includes('ocr') || msg.includes('local_ai')) inferredDag = 'capture_entire_markdown';
      else inferredDag = 'system';
    }
    setEventsLog((prev) => [...prev.slice(-499), { id: `${Date.now()}-${Math.random()}`, timestamp: new Date().toLocaleTimeString(), ts: Date.now(), category, message, data, dag: inferredDag }]);
  }, []);

  // Derived frame sorting & active frame selection
  const sortedFrames = useMemo(
    () => [...frames].sort((a, b) => (a.page_index || 0) - (b.page_index || 0) || (a.created_at || '').localeCompare(b.created_at || '') || (a.top_line || 0) - (b.top_line || 0)),
    [frames]
  );

  const activeBundleId = activeProject?.bundle_id || '';
  const scopedLiveMapFrames = useMemo(() => {
    if (!activeBundleId || !liveMapMeta || liveMapMeta.bundleId !== activeBundleId) return [];
    return [...liveMapFrames].sort(
      (a, b) => (a.page_index || 0) - (b.page_index || 0) || (a.top_line || 0) - (b.top_line || 0) || (a.frame_id || '').localeCompare(b.frame_id || '')
    );
  }, [activeBundleId, liveMapFrames, liveMapMeta]);

  const effectiveDisplayFrames = useMemo(
    () => (sortedFrames.length > 0 ? sortedFrames : scopedLiveMapFrames),
    [sortedFrames, scopedLiveMapFrames]
  );

  const effectiveSelectedFrameId = useMemo(
    () =>
      (inspectorMode === 'ocr_inspect' && ocrInspectImageId && ocrInspectImageId !== 'dag_node3_capture_temp' && effectiveDisplayFrames.some((f) => f.frame_id === ocrInspectImageId)
        ? ocrInspectImageId
        : selectedFrameId) ||
      (ocrInspectImageId && ocrInspectImageId !== 'dag_node3_capture_temp' && effectiveDisplayFrames.some((f) => f.frame_id === ocrInspectImageId)
        ? ocrInspectImageId
        : null),
    [inspectorMode, ocrInspectImageId, selectedFrameId, effectiveDisplayFrames]
  );

  const activeFrame = useMemo(
    () => (effectiveSelectedFrameId ? effectiveDisplayFrames.find((f) => f.frame_id === effectiveSelectedFrameId) : null) || effectiveDisplayFrames[0] || null,
    [effectiveDisplayFrames, effectiveSelectedFrameId]
  );

  const activeFramePageNum = useMemo(() => {
    if (!activeFrame || effectiveDisplayFrames.length === 0) return 1;
    const idx = effectiveDisplayFrames.findIndex((f) => f.frame_id === activeFrame.frame_id);
    const hasPg1 = effectiveDisplayFrames.some((f) => f.page_index === 1);
    if (idx === 0 && (!activeFrame.page_index || activeFrame.page_index > 1) && !hasPg1) return 1;
    return activeFrame.page_index || (idx >= 0 ? idx + 1 : 1);
  }, [activeFrame, effectiveDisplayFrames]);

  // Domain hooks
  const layout = useWorkspaceLayout({ inspectorMode, setInspectorMode, setLiveMode, setStreamKey });

  const frameActions = useFrameAndLineActions({
    frames, setFrames, sortedFrames, activeFrame, selectedFrameId, setSelectedFrameId,
    ocrInspectImageId, setOcrInspectImageId, documentData, setDocumentData,
    setTokenStats, setTelemetry, selectedFrameIds, setSelectedFrameIds,
    selectedLineNumbers, setSelectedLineNumbers, sequentialRescanStatus, setSequentialRescanStatus,
    scrollToLineRef, fetchData: fetchDataProxy, addTelemetryEvent, confirm, showAlert,
  });

  const deviceActions = useDeviceActions({
    deviceInfo, setDeviceInfo, deviceModel, setDeviceModel,
    disableDeviceFallback, setDisableDeviceFallback, disabledDevices, setDisabledDevices,
    pixel8Ip, setPixel8Ip, pixel10Ip, setPixel10Ip,
    desktopKeyboardProhibited, setDesktopKeyboardProhibited, setDesktopModeEnabled,
    setDesktopVerification, setLiveMode, setAlignmentData, setStreamKey,
    addTelemetryEvent, fetchData: fetchDataProxy, showAlert,
  });

  const lifecycle = useProjectLifecycle({
    projects, setProjects, activeProject, setActiveProject, activeProjectRef, deletedProjectIdsRef,
    frames, setFrames, documentData, setDocumentData, setTokenStats,
    telemetry, setTelemetry, multipartState, setMultipartState, multipartStateRef,
    setAlignmentData, deviceInfo, workspaceMode, headlessMode, setHeadlessMode,
    setForceWebUiInHeadless, isCaptureLoopRunning, setIsCaptureLoopRunning,
    traceFrameId, setTraceFrameId, setSelectedFrameId, setSelectedFrameIds, setSelectedLineNumbers,
    setInspectorMode, setOcrInspectImageId, setShowDag, setSelectedDag,
    setProjectInitProgress, setSequentialRescanStatus, setStreamKey, setBundleMapSummaries,
    lazyWindowSize: frameActions.lazyWindowSize, fetchLazyLines: frameActions.fetchLazyLines,
    fetchData: fetchDataProxy, addTelemetryEvent, confirm, showAlert, projectImportInputRef,
  });

  const polling = useBackendPolling({
    isDocVisibleRef, activeProjectRef, deletedProjectIdsRef,
    isPinDirtyRef: deviceActions.isPinDirtyRef, wsReconnectNowRef,
    isCaptureLoopRunning, projectInitProgress,
    mergePreservingCodescanChecks: lifecycle.mergePreservingCodescanChecks,
    addTelemetryEvent, setProjects, setActiveProject, setBundleMapSummaries,
    setDocumentData, setTokenStats, setFrames, setSelectedFrameId, setRecaptureQueue,
    setApiKeyConfigured, setAutoEnterPin: deviceActions.setAutoEnterPin,
    setSavedDevicePin: deviceActions.setSavedDevicePin, setDevicePinInput: deviceActions.setDevicePinInput,
    isPhonePinDirtyRef: deviceActions.isPhonePinDirtyRef,
    setSavedPhoneUnlockPin: deviceActions.setSavedPhoneUnlockPin,
    setPhoneUnlockPinInput: deviceActions.setPhoneUnlockPinInput,
    setPipelineMode, setTelemetry, setIsCaptureLoopRunning, setStreamKey,
    setDeviceInfo, setDisableDeviceFallback, setDisabledDevices,
    setPixel8Ip, setPixel10Ip, setDeviceModel, setAlignmentData,
    setDesktopModeEnabled, setDesktopKeyboardProhibited, setDesktopVerification,
    setProjectInitProgress, setIsAutoCreatingProject: lifecycle.setIsAutoCreatingProject,
  });

  const API_BASE = polling.activeApiBase;
  useEffect(() => { fetchDataRef.current = polling.fetchData; }, [polling.fetchData]);

  const hid = useDeviceHidSettings({ activeProject, setActiveProject, deviceInfo, onRefresh: polling.fetchData });

  useStudioWebSocket({
    activeApiBase: API_BASE, wsReconnectNowRef, activeProjectRef, deletedProjectIdsRef,
    deviceInfoRef, deviceModelRef, multipartStateRef,
    isPinDirtyRef: deviceActions.isPinDirtyRef, isCreatingProjectRef: lifecycle.isCreatingProjectRef,
    followCurrentProcess: frameActions.followCurrentProcess, addTelemetryEvent,
    fetchData: polling.fetchData, fetchLazyLines: frameActions.fetchLazyLines,
    fetchBundleMapSummaries: lifecycle.fetchBundleMapSummaries,
    syncAutoExpandFromDag: lifecycle.syncAutoExpandFromDag,
    autoExpandPartChevrons: lifecycle.autoExpandPartChevrons,
    resetTransientPipelineUiState: lifecycle.resetTransientPipelineUiState,
    clearActiveWorkspaceState: lifecycle.clearActiveWorkspaceState,
    setWsConnected, setBackendConnected: polling.setBackendConnected,
    setFrames, setSelectedFrameId, setSelectedFrameIds, setAlignmentData, setTelemetry,
    setDocumentData, setTokenStats, setProjects, setActiveProject, setMultipartState,
    setInspectorMode, setOcrInspectImageId, setSequentialRescanStatus,
    setHeadlessTelemetry, setIsHeadlessTelemetryOpen, setHeadlessMode,
    setDeviceInfo, setDisableDeviceFallback, setDisabledDevices, setDeviceModel, setStreamKey,
    setDesktopKeyboardProhibited, setDesktopModeEnabled, setLiveMode, setDesktopVerification,
    setFrameBoundingBoxes, setProjectInitProgress,
    setIsAutoCreatingProject: lifecycle.setIsAutoCreatingProject,
    setShowDag, setSelectedDag, setEventsLog,
    autoExpandBundleOnce: lifecycle.autoExpandBundleOnce,
    setIsCaptureLoopRunning, setDagP0PartsByNum: lifecycle.setDagP0PartsByNum,
    setAutoEnterPin: deviceActions.setAutoEnterPin, setSavedDevicePin: deviceActions.setSavedDevicePin,
    setDevicePinInput: deviceActions.setDevicePinInput, setManualPinFeedback: deviceActions.setManualPinFeedback,
    setLiveAnalyzerScores,
    onAnalyzerWorkspaceReady: ({ projectId: readyPid, vfsFilesCount, compilationSummary, attributeAuditSummary }) => {
      const compFiles = Number(compilationSummary?.compilable_files ?? vfsFilesCount ?? 0);
      const totFiles = Number(compilationSummary?.total_files ?? vfsFilesCount ?? 0);
      const synErrs = Number(compilationSummary?.syntax_errors_count ?? 0);
      const exact100 = Boolean(
        attributeAuditSummary?.all_attributes_exact_100pct ||
        (totFiles > 0 && compFiles >= totFiles && synErrs === 0)
      );
      setReproductionReadyBanner({
        projectId: readyPid,
        vfsFilesCount,
        compilableFiles: compFiles,
        totalFiles: totFiles,
        syntaxErrors: synErrs,
        exact100Pct: exact100,
      });
      if (autoNewPipelineTriggeredRef.current) {
        autoNewPipelineTriggeredRef.current = false;
        lifecycle.setSelectedBundleMap(null);
        setShowProjectDropdown(false);
        layout.closeAllDrawers();
        setPendingAnalyzerTarget({ viewMode: 'bridge', projectId: readyPid || undefined });
        setWorkspaceMode('analyzer_sandbox');
      }
    },
    setBundleMapSummaries,
    onMapFrameCaptured: ({ bundleId, bundleName, mapFileName, frame, eofLines }) => {
      if (!bundleId || !frame?.frame_id) return;
      setLiveMapMeta((prev) => ({
        bundleId,
        bundleName: bundleName || prev?.bundleName || bundleId,
        mapFileName: mapFileName || prev?.mapFileName || '',
        eofLines: eofLines || (prev?.bundleId === bundleId ? prev.eofLines : 0),
      }));
      setLiveMapFrames((prev) => {
        const base = liveMapMetaRef.current && liveMapMetaRef.current.bundleId !== bundleId ? [] : prev;
        const idx = base.findIndex((f) => f.frame_id === frame.frame_id);
        const nextFrame: FrameData = {
          ...frame,
          filename: frame.filename || `${frame.frame_id}.png`,
          file_size: frame.file_size || 0,
          status: frame.status || 'captured',
          created_at: frame.created_at || new Date().toISOString(),
          extracted_line_count: frame.extracted_line_count ?? 0,
          is_map_frame: true,
        };
        if (idx >= 0) {
          const copy = [...base];
          copy[idx] = nextFrame;
          return copy;
        }
        return [...base, nextFrame];
      });
    },
    onLiveStreamActivity: resetInspectorAgoTimer,
  });

  // Hydrate live `_map.md` captured frames when viewing/reloading a project that has map captures & 0 part frames
  const activeBundleMapSummary = activeBundleId ? bundleMapSummaries[activeBundleId] : undefined;
  const activeMapFramesExpected = Math.max(
    Number(activeBundleMapSummary?.map_frames_captured || 0),
    multipartState.bundle_id === activeBundleId ? Number(multipartState.bundle_map_summary?.map_frames_captured || 0) : 0
  );
  const activeMapIsCapturing = Boolean(
    lifecycle.isDagP0Active ||
      activeBundleMapSummary?.live_capturing ||
      (multipartState.bundle_id === activeBundleId && multipartState.bundle_map_summary?.live_capturing)
  );

  useEffect(() => {
    if (!activeBundleId) {
      if (!lifecycle.isDagP0Active && !lifecycle.isAutoCreatingProject) {
        setLiveMapFrames([]);
        setLiveMapMeta(null);
      }
      return;
    }
    if (liveMapMetaRef.current && liveMapMetaRef.current.bundleId !== activeBundleId) {
      setLiveMapFrames([]);
      setLiveMapMeta(null);
    }
    if (frames.length > 0 && !activeMapIsCapturing) return;
    if (activeMapFramesExpected <= 0 && !activeMapIsCapturing) return;
    if (
      liveMapMetaRef.current?.bundleId === activeBundleId &&
      liveMapFramesCountRef.current >= activeMapFramesExpected &&
      liveMapFramesCountRef.current > 0
    ) {
      return;
    }

    let cancelled = false;
    const bName = activeProject?.bundle_name || activeBundleMapSummary?.bundle_name || '';
    const mFn = activeBundleMapSummary?.map_file_name || (multipartState.bundle_id === activeBundleId ? multipartState.map_file_name : '') || '';
    const qs = new URLSearchParams();
    if (bName) qs.set('bundle_name', bName);
    if (mFn) qs.set('map_file_name', mFn);
    apiJson<any>(`/api/projects/bundle/${encodeURIComponent(activeBundleId)}/map${qs.toString() ? `?${qs.toString()}` : ''}`)
      .then((art) => {
        if (cancelled || !art || !Array.isArray(art.map_frames)) return;
        const mapped: FrameData[] = art.map_frames.map((mf: any) => ({
          frame_id: String(mf.frame_id || ''),
          filename: String(mf.filename || `${mf.frame_id}.png`),
          top_line: Number(mf.top_line || 0),
          safe_bottom_line: Number(mf.safe_bottom_line || mf.bottom_line || 0),
          bottom_line: Number(mf.bottom_line || 0),
          page_index: Number(mf.page_index || 0),
          file_size: Number(mf.file_size || 0),
          status: 'captured',
          created_at: String(mf.captured_at || ''),
          extracted_line_count: Number(mf.lines_count || 0),
          model_used: 'map_capture',
          image_available: mf.exists !== false,
          is_map_frame: true,
          thumbnail_url: String(mf.thumbnail_url || ''),
          image_url: String(mf.image_url || ''),
          map_file_name: String(art.map_file_name || mFn || ''),
        }));
        setLiveMapMeta({
          bundleId: activeBundleId,
          bundleName: String(art.bundle_name || bName || activeBundleId),
          mapFileName: String(art.map_file_name || mFn || ''),
          eofLines: Number(art.map_eof_total_lines || art.map_end_line || 0),
        });
        setLiveMapFrames(mapped);
      })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [activeBundleId, activeProject?.bundle_name, activeBundleMapSummary?.bundle_name, activeBundleMapSummary?.map_file_name, activeMapFramesExpected, activeMapIsCapturing, frames.length, lifecycle.isDagP0Active, lifecycle.isAutoCreatingProject, multipartState.bundle_id, multipartState.map_file_name]);

  // Initial status fetches, shortcuts, keep-alive & lazy-lines auto-follow
  useEffect(() => {
    apiJson<any>('/api/dag/config/headless-mode').then((d) => { if (d && typeof d.headless_mode === 'boolean') setHeadlessMode(d.headless_mode); });
    apiJson<any>('/api/dag/headless/telemetry').then((d) => { if (d?.telemetry) setHeadlessTelemetry(d.telemetry); });
    apiJson<any>('/api/dag/multipart/status').then((d) => { if (d?.multipart_state) setMultipartState(d.multipart_state); });
    apiJson<any>('/api/dag/status').then((d) => { if (d && typeof d.capture_loop_running === 'boolean') setIsCaptureLoopRunning(d.capture_loop_running); });
  }, []);

  useEffect(() => {
    if (workspaceMode === 'ocr_inspector') setVisitedWorkspaces((p) => (p.ocr_inspector ? p : { ...p, ocr_inspector: true }));
    else if (workspaceMode === 'analyzer_sandbox') setVisitedWorkspaces((p) => (p.analyzer_sandbox ? p : { ...p, analyzer_sandbox: true }));
  }, [workspaceMode]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'g') { e.preventDefault(); setShowGotoModal(true); } };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  useEffect(() => {
    const onVis = () => { isDocVisibleRef.current = !document.hidden; if (!document.hidden) setStreamKey(Date.now()); };
    document.addEventListener('visibilitychange', onVis);
    return () => document.removeEventListener('visibilitychange', onVis);
  }, []);

  const currentProcessTopLine = sequentialRescanStatus.is_running
    ? (sequentialRescanStatus.current_top_line || 0)
    : (telemetry?.current_top_line || 0);

  const { fetchLazyLines, followCurrentProcess } = frameActions;
  useEffect(() => {
    if (followCurrentProcess && currentProcessTopLine > 0) {
      const h = setTimeout(() => { void fetchLazyLines(undefined, undefined, true); }, 250);
      return () => clearTimeout(h);
    }
  }, [followCurrentProcess, currentProcessTopLine, fetchLazyLines]);

  useEffect(() => {
    void fetchLazyLines(undefined, undefined, true);
  }, [fetchLazyLines, activeProject?.id]);

  // Derived lists & progress metrics
  const filteredLines = useMemo(
    () => (documentData.lines || []).filter((l) => {
      if (frameActions.filterMode === 'issues' && !['issue', 'gap', 'missing', 'unaligned', 'flagged'].includes(l.status)) return false;
      if (frameActions.searchQuery.trim()) {
        const q = frameActions.searchQuery.toLowerCase();
        return (l.text || '').toLowerCase().includes(q) || String(l.line_number).includes(q) || String(l.gutter_number || '').includes(q);
      }
      return true;
    }),
    [documentData.lines, frameActions.filterMode, frameActions.searchQuery]
  );

  const boundDoesMultipartMatchBundleUI = useCallback(
    (bundleName?: string | null, bundleId?: string | null) => doesMultipartMatchBundleUI(multipartState, bundleName, bundleId),
    [multipartState]
  );

  const projectGroups = useMemo(
    () => groupProjectsIntoBundles(projects, activeProject?.id, multipartState),
    [projects, activeProject?.id, multipartState]
  );

  const { autoExpandBundleOnce, resetTransientPipelineUiState, clearActiveWorkspaceState, setSelectedBundleMap, handleDagStatusChange } = lifecycle;
  const { fetchData } = polling;

  useEffect(() => {
    apiJson<any>('/api/dag/status').then((d) => {
      if (d) {
        if (typeof d.capture_loop_running === 'boolean') setIsCaptureLoopRunning(d.capture_loop_running);
        handleDagStatusChange(d);
      }
    });
  }, [handleDagStatusChange]);

  useEffect(() => {
    if (Array.isArray(multipartState.predetermined_parts) && multipartState.predetermined_parts.length > 0) {
      const activeGroup = projectGroups.find((g) => g.type === 'bundle' && g.is_active);
      if (activeGroup) autoExpandBundleOnce(activeGroup.bundle_id);
    }
  }, [multipartState.predetermined_parts, projectGroups, autoExpandBundleOnce]);

  const handleSessionSwitched = useCallback(() => {
    setSelectedBundleMap(null);
    resetTransientPipelineUiState();
    clearActiveWorkspaceState({ clearMultipart: true, clearTelemetry: true, clearAlignment: false });
    deletedProjectIdsRef.current.clear();
    void fetchData();
  }, [clearActiveWorkspaceState, fetchData, resetTransientPipelineUiState, setSelectedBundleMap]);

  useEffect(() => {
    const onSessChanged = () => {
      handleSessionSwitched();
    };
    window.addEventListener(SESSION_CHANGED_EVENT, onSessChanged);
    return () => window.removeEventListener(SESSION_CHANGED_EVENT, onSessChanged);
  }, [handleSessionSwitched]);

  const isAnyPipelineRunning = Boolean(
    isCaptureLoopRunning ||
      lifecycle.isAnyDagRunning ||
      lifecycle.isDagP0Active ||
      lifecycle.isScanningFolderBundle ||
      lifecycle.isAutoCreatingProject ||
      sequentialRescanStatus.is_running ||
      projectInitProgress?.status === 'running'
  );

  const isP8Available = Boolean(deviceInfo?.pixel_8_available ?? deviceInfo?.devices?.some((d) => d.displayName === 'Pixel 8' || d.model.toLowerCase().includes('pixel_8') || (pixel8Ip && d.serial === pixel8Ip)));
  const isP10Available = Boolean(deviceInfo?.pixel_10_available ?? deviceInfo?.devices?.some((d) => d.displayName === 'Pixel 10' || d.model.toLowerCase().includes('pixel_10') || (pixel10Ip && d.serial === pixel10Ip)));
  const isCurrentDeviceConnected = Boolean(deviceInfo?.connected && (deviceModel === 'pixel_8' ? isP8Available : isP10Available));
  const devDisplayName = deviceModel === 'pixel_8' ? 'PIXEL 8' : 'PIXEL 10';
  const lastCaptured = sortedFrames[sortedFrames.length - 1];
  const globalCurrentLine = sortedFrames.length > 0
    ? Math.max(lastCaptured?.bottom_line || 0, documentData.max_line || 0)
    : Math.max(documentData.max_line || 0, activeProject?.max_line || activeProject?.line_count || 0);
  const globalTargetLines = activeProject
    ? (activeProject.target_total_lines || (activeProject.status === 'completed' ? globalCurrentLine : 0))
    : (telemetry.target_total_lines || headlessTelemetry?.target_total_lines || 0);
  const globalPercent = globalTargetLines > 0 ? Math.min(100, Math.round((globalCurrentLine / globalTargetLines) * 100)) : 0;
  const canResumePipeline = Boolean(
    activeProject &&
      globalCurrentLine > 0 &&
      (lifecycle.isScanHaltedOrPaused || globalTargetLines <= 0 || globalCurrentLine < globalTargetLines)
  );

  // Compact top-level UI callbacks
  const handleSwitchLiveMode = (mode: 'desktop' | 'phone') => {
    setLiveMode(mode);
    try { localStorage.setItem('mc_live_mode', mode); } catch {}
    setStreamKey(Date.now());
    fetch(`${API_BASE}/api/device/hid-target`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ target_mode: mode, serial: deviceInfo?.active_serial }),
    }).catch(() => {});
  };

  const { closeRightFlyout, setStudioInitialTab } = layout;

  const openSettingsAdbStudio = useCallback((tab: 'kiosk' | 'device' | 'processes' | 'telemetry' = 'device') => {
    setStudioInitialTab(tab);
    setSettingsTab('adb_studio');
    setShowConfigModal(true);
    closeRightFlyout();
  }, [closeRightFlyout, setStudioInitialTab]);

  const handleOpenInlineOcrInspector = useCallback((imageId?: string) => {
    if (imageId) {
      setOcrInspectImageId(imageId);
      if (imageId !== 'dag_node3_capture_temp') setSelectedFrameId(imageId);
    } else if (selectedFrameId) {
      setOcrInspectImageId(selectedFrameId);
    }
    setInspectorMode('ocr_inspect');
    layout.setInspectorMaximized(false);
    layout.setLinesMinimized(true);
    layout.setDagMinimized(true);
  }, [layout, selectedFrameId]);

  const handleCloseInlineOcrInspector = () => {
    if (ocrInspectImageId && ocrInspectImageId !== 'dag_node3_capture_temp') setSelectedFrameId(ocrInspectImageId);
    setInspectorMode(selectedFrameId || (ocrInspectImageId && ocrInspectImageId !== 'dag_node3_capture_temp') ? 'single' : 'live');
    layout.setInspectorMaximized(false);
    layout.setFramesMinimized(false);
  };

  const handleOcrInspectorRefresh = useCallback(() => {
    apiJson<any>('/api/document').then((d) => { if (d) setDocumentData(d); });
    apiJson<any>('/api/frames').then((d) => { if (d?.frames) setFrames(d.frames); });
  }, []);

  const handleSelectFrameStable = useCallback((fid: string) => setSelectedFrameId(fid), []);
  const handleClearInspectorTarget = useCallback(() => setPendingInspectorTarget(null), []);
  const handleClearAnalyzerTarget = useCallback(() => setPendingAnalyzerTarget(null), []);
  const handleScoresUpdatedStable = useCallback((scores: OcrAndCorrectionScores | null) => setLiveAnalyzerScores(scores), []);

  const handleCrossSurfaceLineSyncStable = useCallback((payload: Omit<CrossSurfaceLineSync, 'seq'>) => {
    lineSyncSeqRef.current += 1;
    setSyncedLineSelection({ ...payload, seq: lineSyncSeqRef.current });
    if (payload.source !== 'ocr_inspector' && payload.frameId) setSelectedFrameId(payload.frameId);
  }, []);

  const pushCurrentLocationToHistory = useCallback(() => {
    const curr = {
      leftDrawer: layout.leftDrawerKind,
      rightDrawer: layout.rightFlyoutKind,
      bundleMap: lifecycle.selectedBundleMap,
    };
    setNavHistory((prev) => {
      const top = prev[prev.length - 1];
      if (
        top &&
        top.leftDrawer === curr.leftDrawer &&
        top.rightDrawer === curr.rightDrawer &&
        (top.bundleMap?.bundleId || null) === (curr.bundleMap?.bundleId || null)
      ) {
        return prev;
      }
      return [...prev.slice(-11), curr];
    });
  }, [layout.leftDrawerKind, layout.rightFlyoutKind, lifecycle.selectedBundleMap]);

  const focusDagCanvas = useCallback(() => {
    if (layout.leftDrawerKind || layout.rightFlyoutKind || lifecycle.selectedBundleMap) {
      pushCurrentLocationToHistory();
    }
    lifecycle.setSelectedBundleMap(null);
    layout.closeAllDrawers();
    setShowProjectDropdown(false);
    setWorkspaceMode('capture_dag');
  }, [layout, lifecycle, pushCurrentLocationToHistory]);

  const openRightDrawerWithHistory = useCallback((kind: RightDrawerKind, opts?: { maximized?: boolean }) => {
    if (layout.rightFlyoutKind !== kind || layout.leftDrawerKind) {
      pushCurrentLocationToHistory();
    }
    if (kind === 'ocr_inspector') {
      setVisitedWorkspaces((v) => (v.ocr_inspector ? v : { ...v, ocr_inspector: true }));
      setWorkspaceMode('ocr_inspector');
    } else if (kind === 'analyzer_sandbox') {
      setVisitedWorkspaces((v) => (v.analyzer_sandbox ? v : { ...v, analyzer_sandbox: true }));
      setWorkspaceMode('analyzer_sandbox');
    }
    lifecycle.setSelectedBundleMap(null);
    setShowProjectDropdown(false);
    layout.openRightFlyout(kind, opts);
  }, [layout, lifecycle, pushCurrentLocationToHistory]);

  const toggleRightDrawerWithHistory = useCallback((kind: RightDrawerKind) => {
    if (layout.rightFlyoutKind === kind) {
      focusDagCanvas();
      return;
    }
    openRightDrawerWithHistory(kind);
  }, [focusDagCanvas, layout.rightFlyoutKind, openRightDrawerWithHistory]);

  const navigateToWorkspace = useCallback((nextMode: WorkspaceMode) => {
    if (nextMode === 'capture_dag') {
      focusDagCanvas();
    } else if (nextMode === 'ocr_inspector') {
      openRightDrawerWithHistory('ocr_inspector');
    } else if (nextMode === 'analyzer_sandbox') {
      openRightDrawerWithHistory('analyzer_sandbox');
    }
  }, [focusDagCanvas, openRightDrawerWithHistory]);

  const openBundleMapWithHistory = useCallback((sel: SelectedBundleMapTarget) => {
    if (layout.leftDrawerKind !== 'bundle_map' || lifecycle.selectedBundleMap?.bundleId !== sel.bundleId) {
      pushCurrentLocationToHistory();
    }
    lifecycle.setSelectedBundleMap(sel);
    setShowProjectDropdown(false);
    layout.openLeftDrawer('bundle_map');
  }, [layout, lifecycle, pushCurrentLocationToHistory]);

  const toggleLeftDrawerWithHistory = useCallback((kind: LeftDrawerKind) => {
    if (layout.leftDrawerKind === kind) {
      focusDagCanvas();
      return;
    }
    pushCurrentLocationToHistory();
    if (kind === 'bundle_map' && !lifecycle.selectedBundleMap && activeBundleId && activeProject) {
      lifecycle.setSelectedBundleMap({
        bundleId: activeBundleId,
        bundleName: activeProject.bundle_name || activeProject.name || activeBundleId,
        mapFileName:
          (liveMapMeta && liveMapMeta.bundleId === activeBundleId ? liveMapMeta.mapFileName : '') ||
          activeBundleMapSummary?.map_file_name ||
          `${activeProject.bundle_name || activeProject.name}_map.md`,
      });
    }
    setShowProjectDropdown(false);
    layout.openLeftDrawer(kind);
  }, [activeBundleId, activeBundleMapSummary?.map_file_name, activeProject, focusDagCanvas, layout, lifecycle, liveMapMeta, pushCurrentLocationToHistory]);

  const handleNavigateBack = useCallback(() => {
    setNavHistory((prev) => {
      if (prev.length === 0) return prev;
      const target = prev[prev.length - 1];
      lifecycle.setSelectedBundleMap(target.bundleMap);
      setShowProjectDropdown(false);
      if (target.leftDrawer) {
        layout.openLeftDrawer(target.leftDrawer);
        setWorkspaceMode('capture_dag');
      } else if (target.rightDrawer) {
        layout.openRightFlyout(target.rightDrawer);
        if (target.rightDrawer === 'ocr_inspector') setWorkspaceMode('ocr_inspector');
        else if (target.rightDrawer === 'analyzer_sandbox') setWorkspaceMode('analyzer_sandbox');
        else setWorkspaceMode('capture_dag');
      } else {
        layout.closeAllDrawers();
        setWorkspaceMode('capture_dag');
      }
      return prev.slice(0, -1);
    });
  }, [layout, lifecycle]);

  const previousViewLabel = useMemo(() => {
    if (navHistory.length === 0) return null;
    const prev = navHistory[navHistory.length - 1];
    if (prev.leftDrawer === 'bundle_map') return 'Bundle Map';
    if (prev.leftDrawer === 'file_audit') return 'File Audit';
    if (prev.leftDrawer === 'hierarchy_progress') return 'Progress';
    if (prev.rightDrawer === 'ocr_inspector') return 'OCR';
    if (prev.rightDrawer === 'analyzer_sandbox') return 'Sandbox';
    if (prev.rightDrawer === 'live_viewport') return 'Live Cam';
    if (prev.rightDrawer === 'verified_lines') return 'Lines';
    if (prev.rightDrawer === 'lower_views') return 'More';
    if (prev.rightDrawer === 'frame_trace') return 'Trace';
    return 'DAG Flow';
  }, [navHistory]);

  const handleJumpToAnalyzerStable = useCallback((target: CrossSurfaceAnalyzerTarget) => {
    setPendingAnalyzerTarget(target);
    openRightDrawerWithHistory('analyzer_sandbox');
  }, [openRightDrawerWithHistory]);

  const handleInspectSourceGutterStable = useCallback((frameId: string, lineNumber: number, sourceLabel?: string) => {
    if (frameId) setSelectedFrameId(frameId);
    setPendingInspectorTarget({ frameId, lineNumber, sourceLabel });
    lineSyncSeqRef.current += 1;
    setSyncedLineSelection({ seq: lineSyncSeqRef.current, source: 'analyzer_reproduced_md', frameId: frameId || undefined, gutterLine: lineNumber });
    openRightDrawerWithHistory('ocr_inspector');
  }, [openRightDrawerWithHistory]);

  const handleOpenSidebarFileInAnalyzer = (entry: CodescanIndexEntry, partProjectId?: string, partNumber?: number) => {
    lifecycle.setSelectedBundleMap(null);
    const targetProjectId = partProjectId || activeProjectRef.current?.id;
    if (partProjectId && partProjectId !== activeProjectRef.current?.id) void lifecycle.handleSwitchProject(partProjectId);
    if (entry.start_line > 0) setSelectedLineNumbers(new Set([entry.start_line]));
    handleJumpToAnalyzerStable({
      filePath: entry.normalized_path || entry.path || entry.short_name,
      fileLine: 1,
      bundleLine: entry.start_line > 0 ? entry.start_line : undefined,
      viewMode: 'bridge',
      projectId: targetProjectId,
      partNumber,
    });
  };

  const handleOpenPromptModal = useCallback(async (nodeId: string) => {
    setPromptModalNodeId(nodeId);
    setIsPromptModalOpen(true);
    try {
      const res = await api(`/api/dag/nodes/${nodeId}/root-cause`);
      if (res.ok) {
        const data = await res.json();
        if (data.status === 'success') {
          setServerDiagnosisCache((prev) => ({
            ...prev,
            [nodeId]: { ...data, promptDataUri: 'data:text/markdown;charset=utf-8,' + encodeURIComponent(data.markdown_prompt || '') },
          }));
        }
      }
    } catch {}
  }, []);

  const handleTogglePipelineMode = async (mode: 'cloud' | 'local') => {
    if (mode === 'cloud' && !apiKeyConfigured) {
      await showAlert({ title: 'Gemini Cloud Key Required', message: 'A Cloud API key has not been configured. Please enter your Gemini API key under Secrets to activate Cloud Pipeline, or continue with Local Pipeline.', variant: 'warning' });
      setSettingsTab('secrets');
      return;
    }
    setIsSwitchingPipeline(true);
    try {
      const res = await api('/api/pipeline/mode', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode }) });
      if (res.ok) setPipelineMode((await res.json()).pipeline_mode);
      else {
        const err = await res.json().catch(() => ({}));
        await showAlert({ title: 'Pipeline Mode Error', message: err.detail || 'Failed to switch pipeline mode', variant: 'danger' });
      }
    } finally { setIsSwitchingPipeline(false); }
  };

  const handleSaveApiKey = async () => {
    const res = await api('/api/config', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ gemini_api_key: apiKeyInput.trim() }) });
    if (res.ok) { setApiKeyConfigured(Boolean(apiKeyInput.trim())); setShowConfigModal(false); await polling.fetchData(); }
    else await showAlert({ title: 'Invalid API Key', message: 'The provided key could not be verified.', variant: 'danger' });
  };

  const documentSummary = {
    total_lines: documentData?.total_lines || 0,
    min_line: documentData?.min_line || 0,
    max_line: documentData?.max_line || 0,
    total_frames: frames.length,
    issue_count: documentData?.issue_count || 0,
    verified_overlap_lines: (documentData?.lines || []).filter((l) => l.status === 'verified_overlap').length,
  };

  const handleTriggerAutoNewProject = useCallback((opts?: { headlessMode?: boolean }) => {
    autoNewPipelineTriggeredRef.current = true;
    setReproductionReadyBanner(null);
    void lifecycle.handleAutoCreateProjectAndRunFullDag(opts);
  }, [lifecycle]);

  const handleOpenTraceInSideSheet = useCallback((fid: string, e?: React.MouseEvent) => {
    e?.stopPropagation();
    setSelectedFrameId(fid);
    setTraceFrameId(fid);
    openRightDrawerWithHistory('frame_trace');
  }, [openRightDrawerWithHistory]);

  const handleOpenFileAuditSideSheet = useCallback((entry: CodescanIndexEntry, partProjectId?: string, partNumber?: number) => {
    const pid = partProjectId || activeProjectRef.current?.id;
    if (pid) void lifecycle.handleLoadPartFileValidationDetails(pid, entry);
    setInspectedFileAudit({ entry, projectId: pid, partNumber });
    if (layout.leftDrawerKind !== 'file_audit') {
      pushCurrentLocationToHistory();
    }
    layout.openLeftDrawer('file_audit');
    if (entry.start_line > 0) {
      setSelectedLineNumbers(new Set([entry.start_line]));
      handleCrossSurfaceLineSyncStable({ source: 'ocr_inspector', gutterLine: entry.start_line });
    }
  }, [handleCrossSurfaceLineSyncStable, layout, lifecycle, pushCurrentLocationToHistory]);

  const handleToggleProjectsPane = useCallback(() => {
    if (activeProject && !(headlessMode && !forceWebUiInHeadless)) {
      layout.handleToggleFrames();
    } else {
      setShowProjectDropdown((p) => !p);
    }
  }, [activeProject, forceWebUiInHeadless, headlessMode, layout]);

  const isCapturePane1Visible = Boolean(
    activeProject &&
      !(headlessMode && !forceWebUiInHeadless) &&
      !layout.framesMinimized &&
      !layout.inspectorMaximized &&
      !layout.linesMaximized
  );

  const isProjectsPaneActive = Boolean(isCapturePane1Visible || showProjectDropdown);

  // Anchor offset for Left Pull-Out Drawer so it slides flush out from underneath the Left Sidebar edge
  const leftFlyoutAnchorPx = useMemo(() => {
    if (isCapturePane1Visible) return layout.framesPanelWidth;
    if (activeProject && !(headlessMode && !forceWebUiInHeadless) && layout.framesMinimized) return 44;
    if (!activeProject) return showProjectDropdown ? 300 : 46;
    return showProjectDropdown ? 300 : 0;
  }, [activeProject, forceWebUiInHeadless, headlessMode, isCapturePane1Visible, layout.framesMinimized, layout.framesPanelWidth, showProjectDropdown]);

  const leftDrawerMeta = useMemo(() => {
    const k = layout.leftDrawerKind;
    if (k === 'bundle_map') {
      const bm = lifecycle.selectedBundleMap;
      return {
        title: bm ? `Bundle Map · ${bm.bundleName}` : 'Bundle _map.md Explorer',
        subtitle: bm?.mapFileName || 'Captured _map.md frames, stitched OCR & map.json',
        accent: '#f59e0b',
        badge: '_map.md',
        defaultWidth: Math.min(980, Math.round(window.innerWidth * 0.62)),
      };
    }
    if (k === 'hierarchy_progress') {
      return {
        title: 'Session & Project Progress',
        subtitle: 'Fine-grain Session → Project → Part → File verification progress',
        accent: '#38bdf8',
        badge: `${projectGroups.length} BUNDLE${projectGroups.length === 1 ? '' : 'S'}`,
        defaultWidth: 560,
      };
    }
    if (!inspectedFileAudit) {
      return {
        title: 'File Audit & Source PNG Proof',
        subtitle: 'Select any file in the Left Sidebar to audit _map.md vs OCR attributes',
        accent: '#34d399',
        badge: 'AUDIT',
        defaultWidth: 520,
      };
    }
    const fName = inspectedFileAudit.entry.short_name || inspectedFileAudit.entry.normalized_path || inspectedFileAudit.entry.path;
    const isMatched = inspectedFileAudit.entry.verification_status === 'matched';
    return {
      title: `File Audit · ${fName}`,
      subtitle: inspectedFileAudit.entry.normalized_path || inspectedFileAudit.entry.path,
      accent: isMatched ? '#34d399' : '#f59e0b',
      badge: isMatched ? '100% ✔' : String(inspectedFileAudit.entry.verification_status || 'AUDIT').toUpperCase(),
      defaultWidth: 520,
    };
  }, [inspectedFileAudit, layout.leftDrawerKind, lifecycle.selectedBundleMap, projectGroups.length]);

  const rightFlyoutMeta = useMemo(() => {
    const k = layout.rightFlyoutKind;
    if (k === 'ocr_inspector') {
      return {
        title: 'OCR Line Inspector',
        subtitle: activeProject
          ? `${activeProject.name} · ${sortedFrames.length} frames · ${(documentData.total_lines || documentData.max_line || 0).toLocaleString()} lines`
          : 'Frame canvas & line-by-line OCR verification',
        accent: '#38bdf8',
        badge: `${sortedFrames.length}F`,
        defaultWidth: Math.min(1260, Math.round(window.innerWidth * 0.72)),
      };
    }
    if (k === 'analyzer_sandbox') {
      const pct = liveAnalyzerScores ? `${Math.round(liveAnalyzerScores.correction_score_pct)}%` : 'IDE';
      return {
        title: 'Analyzer & Sandbox IDE',
        subtitle: activeProject
          ? `${activeProject.name} · VFS file tree, Monaco Editor, OCR Diff & AST`
          : 'VFS file tree, Monaco Editor, OCR Diff & AST',
        accent: '#a78bfa',
        badge: pct,
        defaultWidth: Math.min(1280, Math.round(window.innerWidth * 0.74)),
      };
    }
    if (k === 'live_viewport') {
      return {
        title: inspectorMode === 'single' && activeFrame
          ? `Single Frame Review · Pg ${activeFramePageNum}`
          : inspectorMode === 'ocr_inspect'
            ? 'Inline OCR Inspector'
            : `Live Desktop Viewport (${devDisplayName})`,
        subtitle: activeFrame && inspectorMode === 'single'
          ? `Ln ${activeFrame.top_line} → ${activeFrame.bottom_line} · ${activeFrame.filename || activeFrame.frame_id}`
          : 'Real-time ADB mirror, bounding boxes & single frame inspection',
        accent: '#34d399',
        badge: inspectorMode === 'live' ? 'LIVE' : `PG ${activeFramePageNum}`,
        defaultWidth: 700,
      };
    }
    if (k === 'verified_lines') {
      return {
        title: `Verified Lines (${documentData.total_lines.toLocaleString()})`,
        subtitle: activeProject ? `${activeProject.name} · SQLite document_lines` : 'Master reconstructed document lines',
        accent: '#22d3ee',
        badge: `${documentData.issue_count} ISSUES`,
        defaultWidth: 700,
      };
    }
    if (k === 'lower_views') {
      return {
        title: 'Reports, Trace & Hardware Tools',
        subtitle: 'Diagnostics reports, frame trace, headless telemetry & ADB studio',
        accent: '#a78bfa',
        badge: 'TOOLS',
        defaultWidth: 460,
      };
    }
    if (k === 'frame_trace' && traceFrameId) {
      const tf = frames.find((fr) => fr.frame_id === traceFrameId);
      return {
        title: `Capture Trace · Frame ${traceFrameId.slice(0, 8)}`,
        subtitle: tf ? `Pg ${tf.page_index} · Ln ${tf.top_line} → ${tf.bottom_line}` : 'Frame event trace',
        accent: '#a78bfa',
        badge: tf ? `Pg ${tf.page_index}` : 'TRACE',
        defaultWidth: 540,
      };
    }
    return {
      title: `Device & Kiosk Studio (${devDisplayName})`,
      subtitle: isCurrentDeviceConnected ? 'Connected · Live ADB & Telemetry' : 'Device controls, wireless ADB & telemetry',
      accent: '#38bdf8',
      badge: devDisplayName,
      defaultWidth: 520,
    };
  }, [activeFrame, activeFramePageNum, activeProject, devDisplayName, documentData.issue_count, documentData.max_line, documentData.total_lines, frames, inspectorMode, isCurrentDeviceConnected, layout.rightFlyoutKind, liveAnalyzerScores, sortedFrames.length, traceFrameId]);

  const activeBreadcrumbDrawer = useMemo(() => {
    if (layout.leftDrawerKind) {
      return {
        kind: layout.leftDrawerKind as SideSheetKind,
        side: 'left' as const,
        label: layout.leftDrawerKind === 'file_audit'
          ? (inspectedFileAudit?.entry.short_name ? `Audit · ${inspectedFileAudit.entry.short_name}` : 'File Audit')
          : layout.leftDrawerKind === 'bundle_map'
            ? 'Bundle Map'
            : 'Progress',
        maximized: layout.leftDrawerMaximized,
        onToggleMax: layout.toggleLeftDrawerMaximize,
      };
    }
    if (layout.rightFlyoutKind) {
      return {
        kind: layout.rightFlyoutKind as SideSheetKind,
        side: 'right' as const,
        label: layout.rightFlyoutKind === 'ocr_inspector'
          ? 'OCR Inspector'
          : layout.rightFlyoutKind === 'analyzer_sandbox'
            ? 'Sandbox IDE'
            : layout.rightFlyoutKind === 'live_viewport'
              ? 'Live Cam'
              : layout.rightFlyoutKind === 'verified_lines'
                ? 'Lines'
                : layout.rightFlyoutKind === 'frame_trace'
                  ? 'Trace'
                  : 'Tools',
        maximized: layout.rightDrawerMaximized,
        onToggleMax: layout.toggleRightDrawerMaximize,
      };
    }
    return null;
  }, [inspectedFileAudit, layout]);

  const activePartCodescanIndex = activeProject?.codescan_index || [];
  const verifiedFilesCount = activePartCodescanIndex.filter((e) => e.verification_status === 'matched').length;
  const totalFilesCount = activePartCodescanIndex.length || activeProject?.files_in_part || 0;
  const activePartLabel = activeProject
    ? (activeProject.total_parts && activeProject.total_parts > 1
        ? `Pt ${activeProject.part_number || 1}/${activeProject.total_parts}`
        : activeProject.part_number
          ? `Pt ${activeProject.part_number}`
          : undefined)
    : undefined;

  const handleOpenActiveBundleMap = useCallback(() => {
    if (!activeBundleId || !activeProject) return;
    openBundleMapWithHistory({
      bundleId: activeBundleId,
      bundleName: activeProject.bundle_name || activeProject.name || activeBundleId,
      mapFileName:
        (liveMapMeta && liveMapMeta.bundleId === activeBundleId ? liveMapMeta.mapFileName : '') ||
        activeBundleMapSummary?.map_file_name ||
        `${activeProject.bundle_name || activeProject.name}_map.md`,
    });
  }, [activeBundleId, activeBundleMapSummary?.map_file_name, activeProject, liveMapMeta, openBundleMapWithHistory]);

  const handleSidebarSelectFrame = useCallback((f: FrameData) => {
    setSelectedFrameId(f.frame_id);
    setOcrInspectImageId(f.frame_id);
    if (layout.rightFlyoutKind === 'ocr_inspector') {
      setPendingInspectorTarget({ frameId: f.frame_id, lineNumber: f.top_line || 1 });
    } else {
      setInspectorMode('single');
      openRightDrawerWithHistory('live_viewport');
    }
  }, [layout.rightFlyoutKind, openRightDrawerWithHistory]);

  const handleSidebarDoubleClickFrame = useCallback((f: FrameData, e: React.MouseEvent) => {
    e.stopPropagation();
    setSelectedFrameId(f.frame_id);
    setPendingInspectorTarget({ frameId: f.frame_id, lineNumber: f.top_line || 1 });
    openRightDrawerWithHistory('ocr_inspector');
  }, [openRightDrawerWithHistory]);

  const centerDagElement = (
    <FlowDag
      variant="center_canvas"
      apiBase={API_BASE}
      activeProjectId={activeProject?.id}
      activeProject={activeProject}
      onOpenSettings={(tab) => { if (tab) setSettingsTab(tab as StudioSettingsTab); setShowConfigModal(true); }}
      activeDeviceSerial={deviceInfo?.active_serial}
      currentTopLine={telemetry.current_top_line !== undefined ? telemetry.current_top_line : (documentData.min_line ?? 0)}
      currentBottomLine={telemetry.current_bottom_line !== undefined ? telemetry.current_bottom_line : (documentData.max_line ?? 0)}
      targetTotalLines={activeProject?.target_total_lines || telemetry.target_total_lines || 0}
      currentPage={telemetry.current_page || frames.length || 1}
      isOrchestrating={Boolean(telemetry.phase?.startsWith('DAG_') || projectInitProgress?.status === 'running' || isCaptureLoopRunning)}
      onRefresh={polling.fetchData}
      onDagStatusChange={lifecycle.handleDagStatusChange}
      selectedDag={selectedDag}
      onSelectDag={setSelectedDag}
      selectedNodeId={selectedNodeId}
      onSelectNodeId={(nid) => { setSelectedNodeId(nid); if (nid === 'sandbox_ide') openRightDrawerWithHistory('analyzer_sandbox'); }}
      projectInitProgress={projectInitProgress}
      onDismissInitProgress={() => setProjectInitProgress(null)}
      onRetryInit={async () => {
        setProjectInitProgress((curr) => (curr ? { ...curr, percent: 15, stage: 'Retrying DAG Group: Initialize...', status: 'running', error: undefined } : null));
        try {
          const activeSer = deviceInfo?.active_serial || deviceInfo?.target_serial;
          await api('/api/dag/groups/initialize/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ project_id: activeProject?.id, serial: activeSer }) });
        } catch {}
      }}
      eventsLog={eventsLog}
      onClose={() => setShowDag(false)}
      isMinimized={false}
      desktopKeyboardProhibited={desktopKeyboardProhibited}
      onToggleProhibitKeyboard={deviceActions.handleToggleProhibitKeyboard}
      desktopModeEnabled={desktopModeEnabled}
      onToggleDesktopMode={deviceActions.handleToggleDesktopMode}
      desktopVerification={desktopVerification}
      onOpenHeadlessTelemetry={() => setIsHeadlessTelemetryOpen(true)}
      onOpenAnalyzerSurface={(viewMode = 'diff') => { setPendingAnalyzerTarget({ viewMode }); openRightDrawerWithHistory('analyzer_sandbox'); }}
      onOpenOcrInspector={() => { openRightDrawerWithHistory('ocr_inspector'); }}
      onOpenBundleMap={(bundleId, bundleName, mapFileName) => { openBundleMapWithHistory({ bundleId, bundleName, mapFileName: mapFileName || `${bundleName}_map.md` }); }}
      onOpenLiveViewport={() => { setInspectorMode('live'); openRightDrawerWithHistory('live_viewport'); }}
      onOpenVerifiedLines={() => openRightDrawerWithHistory('verified_lines')}
    />
  );

  const projectsSidebarElement = (
    <ProjectsSidebarPanel
      projectGroups={projectGroups}
      activeProject={activeProject}
      multipartState={multipartState}
      alignmentData={alignmentData}
      telemetry={telemetry}
      bundleMapSummaries={bundleMapSummaries}
      dagP0PartsByNum={lifecycle.dagP0PartsByNum}
      expandedBundleIds={lifecycle.expandedBundleIds}
      expandedPartKeys={lifecycle.expandedPartKeys}
      selectedBundleMap={lifecycle.selectedBundleMap}
      isImportingProject={lifecycle.isImportingProject}
      isExportingMarkdown={lifecycle.isExportingMarkdown}
      isExportingProject={lifecycle.isExportingProject}
      isScanningFolderBundle={lifecycle.isScanningFolderBundle || lifecycle.isDagP0Active}
      isAutoCreatingProject={lifecycle.isAutoCreatingProject}
      deletingProjectId={lifecycle.deletingProjectId}
      isDeletingAllProjects={lifecycle.isDeletingAllProjects}
      verifyingCodescanProjectId={lifecycle.verifyingCodescanProjectId}
      loadingValidationProjectId={lifecycle.loadingValidationProjectId}
      isCaptureLoopRunning={isCaptureLoopRunning}
      onCollapseSidebar={() => {
        if (activeProject && !(headlessMode && !forceWebUiInHeadless)) {
          layout.minimizeFrames();
        } else {
          setShowProjectDropdown(false);
        }
      }}
      onOpenNewProject={() => handleTriggerAutoNewProject()}
      onTriggerImport={() => projectImportInputRef.current?.click()}
      onBundleDetect={() => { void lifecycle.handlePredetermineFolderBundle(false); }}
      onToggleAutoChain={lifecycle.handleToggleAutoChainMultipart}
      onToggleBundleExpanded={lifecycle.toggleBundleExpanded}
      onTogglePartExpanded={lifecycle.togglePartExpanded}
      onSelectBundleMap={(sel) => openBundleMapWithHistory(sel)}
      onActivateBundlePart={lifecycle.handleActivateBundlePart}
      onSwitchProject={(id) => { void lifecycle.handleSwitchProject(id); setShowProjectDropdown(false); }}
      onExportMarkdown={lifecycle.handleExportMarkdown}
      onExportBundleMarkdown={lifecycle.handleExportBundleMarkdown}
      onExportProject={lifecycle.handleExportProject}
      onExportBundle={lifecycle.handleExportBundle}
      onDeleteProject={lifecycle.handleDeleteProject}
      onDeleteBundle={lifecycle.handleDeleteBundle}
      onDeleteAllSessionProjects={lifecycle.handleDeleteAllSessionProjects}
      onVerifyPartCodescanIndex={lifecycle.handleVerifyPartCodescanIndex}
      onToggleSkipFile={lifecycle.handleToggleSkipFile}
      onSelectFile={(entry, partProjectId, partNumber) => handleOpenFileAuditSideSheet(entry, partProjectId, partNumber)}
      onOpenFileInAnalyzer={(entry, partProjectId, partNumber) => {
        setShowProjectDropdown(false);
        layout.closeLeftDrawer();
        handleOpenSidebarFileInAnalyzer(entry, partProjectId, partNumber);
      }}
      activeLeftDrawer={layout.leftDrawerKind}
      onToggleLeftDrawer={toggleLeftDrawerWithHistory}
      hasInspectedFileAudit={Boolean(inspectedFileAudit)}
      hasActiveBundleMap={Boolean(activeBundleId)}
      apiBase={API_BASE}
      activePartFrames={sortedFrames}
      liveMapFrames={scopedLiveMapFrames}
      selectedFrameId={effectiveSelectedFrameId}
      reprocessingFrameId={frameActions.reprocessingFrameId}
      deletingFrameId={frameActions.deletingFrameId}
      sequentialRescanStatus={sequentialRescanStatus}
      onSelectFrame={handleSidebarSelectFrame}
      onDoubleClickFrame={handleSidebarDoubleClickFrame}
      onOpenFrameTrace={handleOpenTraceInSideSheet}
      onReprocessFrame={frameActions.handleReprocessFrame}
      onDeleteFrame={frameActions.handleDeleteFrame}
      onStartSequentialRescan={frameActions.handleStartSequentialRescanAllFrames}
      onCancelSequentialRescan={frameActions.handleCancelSequentialRescan}
      onOpenFramesReport={() => setIsFramesReportOpen(true)}
      onReprocessAllFailed={frameActions.handleReprocessAllFailed}
      doesMultipartMatchBundleUI={boundDoesMultipartMatchBundleUI}
      normalizeBundleStemUI={normalizeBundleStemUI}
      bundleStemsMatchUI={bundleStemsMatchUI}
      stripTechStackSuffixUI={stripTechStackSuffixUI}
    />
  );

  return (
    <div className="studio-root" data-testid="rehydrate-studio">
      <StudioNavbar
        apiBase={API_BASE}
        projectImportInputRef={projectImportInputRef}
        onImportProjectFile={(f) => { void lifecycle.handleImportProject(f); }}
        isCurrentDeviceConnected={isCurrentDeviceConnected}
        isProjectsOpen={isProjectsPaneActive}
        onToggleProjects={handleToggleProjectsPane}
        workspaceMode={workspaceMode}
        isBundleMapOpen={layout.leftDrawerKind === 'bundle_map'}
        bundleMapLabel={lifecycle.selectedBundleMap?.mapFileName || lifecycle.selectedBundleMap?.bundleName}
        activeDrawerKind={activeBreadcrumbDrawer?.kind ?? null}
        activeDrawerSide={activeBreadcrumbDrawer?.side ?? null}
        activeDrawerLabel={activeBreadcrumbDrawer?.label ?? null}
        isActiveDrawerMaximized={Boolean(activeBreadcrumbDrawer?.maximized)}
        onFocusDagCanvas={focusDagCanvas}
        onToggleActiveDrawerMaximize={activeBreadcrumbDrawer?.onToggleMax}
        previousViewLabel={previousViewLabel}
        onNavigateBack={navHistory.length > 0 ? handleNavigateBack : undefined}
        activeProjectName={activeProject?.bundle_name || activeProject?.name}
        activePartLabel={activePartLabel}
        verifiedFilesCount={verifiedFilesCount}
        totalFilesCount={totalFilesCount}
        onOpenLowerViewsFlyout={() => toggleRightDrawerWithHistory('lower_views')}
        isCaptureLoopRunning={isCaptureLoopRunning}
        isAnyPipelineRunning={isAnyPipelineRunning}
        isScanHaltedOrPaused={lifecycle.isScanHaltedOrPaused}
        canResumePipeline={canResumePipeline}
        pipelineActionMode={pipelineActionMode}
        onChangePipelineActionMode={setPipelineActionMode}
        onAbortScan={() => { void lifecycle.handleAbortScan({ detachProject: true }); }}
        runningGroupCodes={lifecycle.runningDagGroupCodes}
        onSessionSwitched={handleSessionSwitched}
        onSessionDataCleared={(opts) => {
          if (opts?.deletedAllSessions) {
            setProjects([]);
            setActiveProject(null);
            setBundleMapSummaries({});
          }
          handleSessionSwitched();
        }}
        framesCount={frames.length}
        liveAnalyzerScores={liveAnalyzerScores}
        headlessMode={headlessMode}
        onToggleHeadlessMode={() => { void lifecycle.handleToggleHeadlessMode(); }}
        globalCurrentLine={globalCurrentLine}
        globalTargetLines={globalTargetLines}
        globalPercent={globalPercent}
        onToggleTelemetry={() => setIsTelemetryExpanded((p) => !p)}
        onPrimaryPipelineAction={() => {
          if (isAnyPipelineRunning) {
            void lifecycle.handleStopAllPipelines();
          } else if (!activeProject) {
            handleTriggerAutoNewProject();
          } else if (canResumePipeline && pipelineActionMode === 'resume') {
            void lifecycle.handleStartStopCaptureLoop(true, { forceFreshRun: false });
          } else {
            void lifecycle.handleStartStopCaptureLoop(true, { forceFreshRun: true });
          }
        }}
        onOpenSettings={() => setShowConfigModal(true)}
      />

      <BackendStatusBanners
        backendConnected={polling.backendConnected}
        connectionBannerKind={polling.connectionBannerKind}
        backendSupervisorStatus={polling.backendSupervisorStatus}
        backendUnreachableReason={polling.backendUnreachableReason}
        onRetryNow={() => { void polling.fetchData(); wsReconnectNowRef.current?.(); }}
      />

      {reproductionReadyBanner && (
        <div
          className={`reproduction-complete-banner ${reproductionReadyBanner.exact100Pct ? 'exact' : 'partial'}`}
          data-testid="reproduction-complete-banner"
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0 }}>
            {reproductionReadyBanner.exact100Pct ? <CheckCircle2 size={15} color="#34d399" /> : <Sparkles size={15} color="#38bdf8" />}
            <span style={{ fontWeight: 700, color: '#f8fafc' }}>
              {reproductionReadyBanner.exact100Pct
                ? '100% File Reproduction Verified Across Images, OCR Inspector & Sandbox AST'
                : 'Analyzer & Sandbox IDE Reproduction Ready'}
            </span>
            <span className="repro-banner-chip">
              {reproductionReadyBanner.compilableFiles}/{reproductionReadyBanner.totalFiles} files compilable
            </span>
            <span className="repro-banner-chip">
              {reproductionReadyBanner.syntaxErrors} AST error{reproductionReadyBanner.syntaxErrors === 1 ? '' : 's'}
            </span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexShrink: 0 }}>
            {layout.rightFlyoutKind !== 'analyzer_sandbox' && (
              <button
                type="button"
                className="btn btn-sm btn-primary"
                onClick={() => {
                  setPendingAnalyzerTarget({ viewMode: 'bridge', projectId: reproductionReadyBanner.projectId || undefined });
                  openRightDrawerWithHistory('analyzer_sandbox');
                }}
                style={{ padding: '2px 9px', fontSize: '11px' }}
              >
                <Code2 size={11} />
                <span>View Verified Files</span>
              </button>
            )}
            {layout.rightFlyoutKind !== 'ocr_inspector' && (
              <button
                type="button"
                className="btn btn-sm btn-outline"
                onClick={() => {
                  openRightDrawerWithHistory('ocr_inspector');
                }}
                style={{ padding: '2px 9px', fontSize: '11px', color: '#00ff9d', borderColor: 'rgba(0, 255, 157, 0.4)' }}
              >
                <ScanLine size={11} />
                <span>Inspect Images</span>
              </button>
            )}
            <button
              type="button"
              className="ui-icon-btn"
              onClick={() => setReproductionReadyBanner(null)}
              title="Dismiss banner"
              aria-label="Dismiss banner"
              style={{ width: '22px', height: '22px', padding: 0, justifyContent: 'center' }}
            >
              <X size={12} />
            </button>
          </div>
        </div>
      )}

      <div className="studio-body three-pane-layout" data-testid="studio-three-pane-body">
        {/* Startup Hub (no active project): show Projects Sidebar or Collapsed Rail cleanly on the left */}
        {!activeProject && (
          showProjectDropdown ? (
            <div className="permanent-left-sidebar-wrap" style={{ width: '300px' }}>
              {projectsSidebarElement}
            </div>
          ) : (
            <ProjectsCollapsedRail
              projectGroups={projectGroups}
              projectsCount={projects.length}
              activeProject={activeProject}
              framesCount={frames.length}
              globalTargetLines={globalTargetLines}
              documentTotalLines={documentData.total_lines}
              onExpandSidebar={() => setShowProjectDropdown(true)}
              onSwitchProject={(id) => { void lifecycle.handleSwitchProject(id); }}
            />
          )
        )}

        {/* Permanent 3-Pane Core: Left Sidebar (z:85) + Center Comprehensive Live DAG Canvas (z:10) */}
        <div style={{ display: 'flex', flexDirection: 'row', flex: 1, minWidth: 0, minHeight: 0, height: '100%', overflow: 'hidden' }} data-testid="workspace-keepalive-capture-dag">
          {headlessMode && !forceWebUiInHeadless ? (
            <HeadlessConsoleView
              apiBase={API_BASE}
              activeProject={activeProject}
              alignmentData={alignmentData}
              telemetry={telemetry}
              headlessTelemetry={headlessTelemetry}
              multipartState={multipartState}
              documentTotalLines={documentData.total_lines}
              documentMaxLine={documentData.max_line}
              framesCount={frames.length}
              isAutoCreatingProject={lifecycle.isAutoCreatingProject}
              isScanningFolderBundle={lifecycle.isScanningFolderBundle}
              isCaptureLoopRunning={isCaptureLoopRunning}
              isTransitioningNextPart={lifecycle.isTransitioningNextPart}
              isPreparingScreen={lifecycle.isPreparingScreen}
              isExportingMarkdown={lifecycle.isExportingMarkdown}
              onAutoCreateProject={() => handleTriggerAutoNewProject({ headlessMode: true })}
              onToggleCaptureLoop={(start) => { void lifecycle.handleStartStopCaptureLoop(start); }}
              onSwitchToFullWebUi={() => setForceWebUiInHeadless(true)}
              onToggleHeadlessMode={() => { void lifecycle.handleToggleHeadlessMode(); }}
              onToggleAutoChain={(en) => { void lifecycle.handleToggleAutoChainMultipart(en); }}
              onTransitionNextPart={() => { void lifecycle.handleTransitionNextPart(true); }}
              onPrepareScreen={() => { void lifecycle.handlePrepareMarkdownEditor(); }}
              onExportMarkdown={(id, name) => { void lifecycle.handleExportMarkdown(id, name); }}
            />
          ) : activeProject ? (
            <CaptureWorkspacePanes
              apiBase={API_BASE}
              activeProject={activeProject}
              backendConnected={polling.backendConnected}
              streamKey={streamKey}
              onRefreshStream={() => setStreamKey(Date.now())}
              onStreamActivity={resetInspectorAgoTimer}
              inspectorAgoSec={inspectorAgoSec}
              deviceInfo={deviceInfo}
              devicePinInput={deviceActions.devicePinInput}
              alignmentData={alignmentData}
              telemetry={telemetry}
              multipartState={multipartState}
              headlessMode={headlessMode}
              onToggleHeadlessMode={() => { void lifecycle.handleToggleHeadlessMode(); }}
              frames={frames}
              sortedFrames={sortedFrames}
              liveMapFrames={scopedLiveMapFrames}
              liveMapMeta={liveMapMeta && liveMapMeta.bundleId === activeBundleId ? liveMapMeta : null}
              isDagP0Active={lifecycle.isDagP0Active || activeMapIsCapturing}
              activeFrame={activeFrame}
              activeFramePageNum={activeFramePageNum}
              effectiveSelectedFrameId={effectiveSelectedFrameId}
              selectedLineNumbers={selectedLineNumbers}
              inspectorMode={inspectorMode}
              onChangeInspectorMode={setInspectorMode}
              ocrInspectImageId={ocrInspectImageId}
              onOpenInlineOcrInspector={handleOpenInlineOcrInspector}
              onCloseInlineOcrInspector={handleCloseInlineOcrInspector}
              onOcrInspectorRefresh={handleOcrInspectorRefresh}
              onSelectFrameId={setSelectedFrameId}
              liveMode={liveMode}
              onSwitchLiveMode={handleSwitchLiveMode}
              showBoundingBoxes={showBoundingBoxes}
              onToggleBoundingBoxes={() => setShowBoundingBoxes((p) => !p)}
              showInspectorMetaPopover={showInspectorMetaPopover}
              onToggleInspectorMetaPopover={(open) => setShowInspectorMetaPopover((p) => (open !== undefined ? open : !p))}
              onAutoFixViewport={() => { void deviceActions.handleAutoFixViewport(); }}
              frameBoundingBoxes={frameBoundingBoxes}
              documentData={documentData}
              filteredLines={filteredLines}
              isExportingMarkdown={lifecycle.isExportingMarkdown}
              onExportMarkdown={() => { void lifecycle.handleExportMarkdown(); }}
              onOpenOcrReport={() => setIsOcrReportOpen(true)}
              currentProcessTopLine={currentProcessTopLine}
              isTelemetryExpanded={isTelemetryExpanded}
              scrollToLineRef={scrollToLineRef}
              layout={layout}
              frameActions={frameActions}
              projectsPaneContent={projectsSidebarElement}
              centerDagContent={centerDagElement}
              renderMode="center_dag"
            />
          ) : (
            <main className="center-dag-main-stage" data-testid="center-dag-main-stage">
              {centerDagElement}
            </main>
          )}
        </div>

        {/* Permanent Right Workspace Sidebar (z:85): Stage Focus + Right Pull-Out Drawer Triggers */}
        <RightWorkspaceSidebar
          activeRightDrawer={layout.rightFlyoutKind}
          activeLeftDrawer={layout.leftDrawerKind}
          onFocusDagCanvas={focusDagCanvas}
          onToggleRightDrawer={toggleRightDrawerWithHistory}
          onToggleLeftDrawer={toggleLeftDrawerWithHistory}
          framesCount={frames.length}
          totalLines={documentData.total_lines || documentData.max_line || 0}
          liveAnalyzerScores={liveAnalyzerScores}
          isCaptureLoopRunning={isCaptureLoopRunning}
          hasTraceFrame={Boolean(traceFrameId && frames.some((fr) => fr.frame_id === traceFrameId))}
          hasActiveBundleMap={Boolean(activeBundleId)}
        />

        {/* LEFT PULL-OUT DRAWER — slides smoothly out from UNDER the Left Sidebar; supports Full-Screen Maximize & Minimize */}
        <ContextualSideSheet
          isOpen={Boolean(layout.leftDrawerKind)}
          kind={layout.leftDrawerKind}
          side="left"
          anchorOffsetPx={leftFlyoutAnchorPx}
          oppositeOffsetPx={RIGHT_SIDEBAR_WIDTH_PX}
          testId="left-pullout-drawer"
          title={leftDrawerMeta.title}
          subtitle={leftDrawerMeta.subtitle}
          accentColor={leftDrawerMeta.accent}
          badgeText={leftDrawerMeta.badge}
          defaultWidth={leftDrawerMeta.defaultWidth}
          isMaximized={layout.leftDrawerMaximized}
          onToggleMaximize={layout.toggleLeftDrawerMaximize}
          onSetMaximized={layout.setLeftDrawerMaximized}
          onClose={focusDagCanvas}
          onSelectKind={(nextK: SideSheetKind) => {
            if (nextK === 'file_audit' || nextK === 'bundle_map' || nextK === 'hierarchy_progress') {
              toggleLeftDrawerWithHistory(nextK);
            }
          }}
          availableKinds={[
            { kind: 'file_audit', label: 'File Audit', available: true },
            { kind: 'bundle_map', label: 'Bundle Map', available: Boolean(activeBundleId || lifecycle.selectedBundleMap) },
            { kind: 'hierarchy_progress', label: 'Progress', available: true },
          ]}
        >
          {layout.leftDrawerKind === 'file_audit' && (
            inspectedFileAudit ? (
              <FileAuditSideSheetContent
                apiBase={API_BASE}
                entry={inspectedFileAudit.entry}
                projectId={inspectedFileAudit.projectId}
                partNumber={inspectedFileAudit.partNumber}
                frames={sortedFrames}
                onOpenInAnalyzer={() => {
                  layout.closeLeftDrawer();
                  handleOpenSidebarFileInAnalyzer(
                    inspectedFileAudit.entry,
                    inspectedFileAudit.projectId,
                    inspectedFileAudit.partNumber
                  );
                }}
                onInspectFrame={(fid, lineNum) => {
                  layout.closeLeftDrawer();
                  handleInspectSourceGutterStable(
                    fid,
                    lineNum,
                    inspectedFileAudit.entry.normalized_path || inspectedFileAudit.entry.path
                  );
                }}
              />
            ) : (
              <div className="pullout-empty-state" data-testid="file-audit-empty-state">
                <p>Click any file inside a project part in the Left Sidebar to audit its source PNGs, exact line/byte counts, and <code>_map.md</code> attributes.</p>
              </div>
            )
          )}

          {layout.leftDrawerKind === 'bundle_map' && (() => {
            const bm = lifecycle.selectedBundleMap || (activeBundleId && activeProject
              ? {
                  bundleId: activeBundleId,
                  bundleName: activeProject.bundle_name || activeProject.name || activeBundleId,
                  mapFileName:
                    (liveMapMeta && liveMapMeta.bundleId === activeBundleId ? liveMapMeta.mapFileName : '') ||
                    activeBundleMapSummary?.map_file_name ||
                    `${activeProject.bundle_name || activeProject.name}_map.md`,
                }
              : null);
            return bm ? (
              <BundleMapInspectorWorkspace
                apiBase={API_BASE}
                bundleId={bm.bundleId}
                bundleName={bm.bundleName}
                mapFileName={bm.mapFileName}
                onClose={focusDagCanvas}
                onSelectPart={(pno, fn, totP) => {
                  focusDagCanvas();
                  void lifecycle.handleActivateBundlePart(pno, fn, bm.bundleId, bm.bundleName, totP);
                }}
              />
            ) : (
              <div className="pullout-empty-state">
                <p>No <code>_map.md</code> bundle index found for the active project yet.</p>
              </div>
            );
          })()}

          {layout.leftDrawerKind === 'hierarchy_progress' && (
            <div className="pullout-progress-drawer-wrap" data-testid="left-drawer-hierarchy-progress">
              <ProjectHierarchyProgressPanel
                refreshSignal={`${projectGroups.length}:${activeProject?.id || ''}:${activeProject?.frame_count || 0}:${activeProject?.line_count || 0}:${telemetry.current_page || 0}:${telemetry.current_bottom_line || 0}`}
                projectsCount={projectGroups.length}
                onSelectProject={(id) => { void lifecycle.handleSwitchProject(id); }}
              />
            </div>
          )}
        </ContextualSideSheet>

        {/* RIGHT PULL-OUT DRAWER — slides smoothly out from UNDER the Right Sidebar; supports Full-Screen Maximize & Minimize */}
        <ContextualSideSheet
          isOpen={Boolean(layout.rightFlyoutKind)}
          kind={layout.rightFlyoutKind}
          side="right"
          anchorOffsetPx={RIGHT_SIDEBAR_WIDTH_PX}
          oppositeOffsetPx={leftFlyoutAnchorPx}
          testId="right-pullout-drawer"
          title={rightFlyoutMeta.title}
          subtitle={rightFlyoutMeta.subtitle}
          accentColor={rightFlyoutMeta.accent}
          badgeText={rightFlyoutMeta.badge}
          defaultWidth={rightFlyoutMeta.defaultWidth}
          isMaximized={layout.rightDrawerMaximized}
          onToggleMaximize={layout.toggleRightDrawerMaximize}
          onSetMaximized={layout.setRightDrawerMaximized}
          onClose={() => {
            const closingKind = layout.rightFlyoutKind;
            focusDagCanvas();
            if (closingKind === 'frame_trace') setTraceFrameId(null);
          }}
          onSelectKind={(nextK: SideSheetKind) => {
            if (
              nextK === 'ocr_inspector' ||
              nextK === 'analyzer_sandbox' ||
              nextK === 'live_viewport' ||
              nextK === 'verified_lines' ||
              nextK === 'lower_views' ||
              nextK === 'frame_trace'
            ) {
              openRightDrawerWithHistory(nextK);
            }
          }}
          availableKinds={[
            { kind: 'ocr_inspector', label: 'OCR', available: true },
            { kind: 'analyzer_sandbox', label: 'Sandbox', available: true },
            { kind: 'live_viewport', label: 'Live Cam', available: true },
            { kind: 'verified_lines', label: 'Lines', available: Boolean(activeProject) },
            { kind: 'lower_views', label: 'More', available: true },
            { kind: 'frame_trace', label: 'Trace', available: Boolean(traceFrameId && frames.some((fr) => fr.frame_id === traceFrameId)) },
          ]}
        >
          {(visitedWorkspaces.ocr_inspector || layout.rightFlyoutKind === 'ocr_inspector') && (
            <div
              style={{
                display: layout.rightFlyoutKind === 'ocr_inspector' ? 'flex' : 'none',
                flex: 1,
                minWidth: 0,
                minHeight: 0,
                height: '100%',
                overflow: 'hidden',
              }}
              data-testid="workspace-keepalive-ocr-inspector"
            >
              <OcrLineInspectorWorkspace
                apiBase={API_BASE}
                projectId={activeProject?.id}
                isActive={layout.rightFlyoutKind === 'ocr_inspector'}
                frames={sortedFrames}
                totalLines={documentData.total_lines || documentData.max_line || 0}
                selectedFrameId={selectedFrameId}
                selectedFrameIds={selectedFrameIds}
                reprocessingFrameId={frameActions.reprocessingFrameId}
                deletingFrameId={frameActions.deletingFrameId}
                onSelectFrame={handleSelectFrameStable}
                onToggleSelectFrame={frameActions.handleToggleSelectFrame}
                onReprocessFrame={frameActions.handleReprocessFrame}
                onUpdateFramePosition={frameActions.handleUpdateFramePosition}
                onOpenTrace={handleOpenTraceInSideSheet}
                onDeleteFrame={frameActions.handleDeleteFrame}
                onDocumentUpdated={polling.fetchData}
                initialTarget={pendingInspectorTarget}
                onClearInitialTarget={handleClearInspectorTarget}
                onJumpToAnalyzer={handleJumpToAnalyzerStable}
                syncedLineSelection={syncedLineSelection}
                onLineSelectionChange={handleCrossSurfaceLineSyncStable}
              />
            </div>
          )}

          {(visitedWorkspaces.analyzer_sandbox || layout.rightFlyoutKind === 'analyzer_sandbox') && (
            <div
              style={{
                display: layout.rightFlyoutKind === 'analyzer_sandbox' ? 'flex' : 'none',
                flex: 1,
                minWidth: 0,
                minHeight: 0,
                height: '100%',
                overflow: 'hidden',
              }}
              data-testid="workspace-keepalive-analyzer-sandbox"
            >
              <AnalyzerSandboxWorkspace
                apiBase={API_BASE}
                projectId={activeProject?.id}
                isActive={layout.rightFlyoutKind === 'analyzer_sandbox'}
                onDocumentUpdated={polling.fetchData}
                initialTarget={pendingAnalyzerTarget}
                onClearInitialTarget={handleClearAnalyzerTarget}
                onScoresUpdated={handleScoresUpdatedStable}
                onInspectSourceGutter={handleInspectSourceGutterStable}
                onOpenFileAudit={(vfsFile) => {
                  const targetNorm = (vfsFile.normalized_path || vfsFile.path || '').replace(/^\/+/, '').toLowerCase();
                  const csList = activeProject?.codescan_index || [];
                  const matchedEntry = csList.find((e) => {
                    const en = (e.normalized_path || e.path || '').replace(/^\/+/, '').toLowerCase();
                    return en === targetNorm || en.endsWith(`/${targetNorm}`) || targetNorm.endsWith(`/${en}`);
                  });
                  const syntheticEntry: CodescanIndexEntry = matchedEntry || {
                    file_number: 0,
                    path: vfsFile.path,
                    normalized_path: vfsFile.normalized_path || vfsFile.path,
                    short_name: (vfsFile.normalized_path || vfsFile.path).split('/').pop() || vfsFile.path,
                    type: vfsFile.ext || '',
                    size: vfsFile.expected_size || vfsFile.actual_size || 0,
                    lines: vfsFile.expected_lines || vfsFile.actual_lines || 0,
                    chars: vfsFile.expected_chars || vfsFile.actual_chars || 0,
                    start_line: vfsFile.start_md_line || 1,
                    end_line: vfsFile.end_md_line || vfsFile.start_md_line || 1,
                    actual_size: vfsFile.actual_size,
                    actual_lines: vfsFile.actual_lines,
                    actual_chars: vfsFile.actual_chars,
                    markers_paired: vfsFile.markers_paired ?? true,
                    start_marker_detected: vfsFile.has_start_marker ?? true,
                    source_frame_ids: vfsFile.source_frame_ids,
                    mismatch_reasons: vfsFile.mismatch_reasons,
                    verification_status: vfsFile.all_metrics_match === false ? 'mismatch' : 'matched',
                  };
                  handleOpenFileAuditSideSheet(syntheticEntry, activeProject?.id, activeProject?.part_number);
                }}
                syncedLineSelection={syncedLineSelection}
                onLineSelectionChange={handleCrossSurfaceLineSyncStable}
              />
            </div>
          )}

          {layout.rightFlyoutKind === 'live_viewport' && (
            activeProject ? (
              <CaptureWorkspacePanes
                apiBase={API_BASE}
                activeProject={activeProject}
                backendConnected={polling.backendConnected}
                streamKey={streamKey}
                onRefreshStream={() => setStreamKey(Date.now())}
                onStreamActivity={resetInspectorAgoTimer}
                inspectorAgoSec={inspectorAgoSec}
                deviceInfo={deviceInfo}
                devicePinInput={deviceActions.devicePinInput}
                alignmentData={alignmentData}
                telemetry={telemetry}
                multipartState={multipartState}
                headlessMode={headlessMode}
                onToggleHeadlessMode={() => { void lifecycle.handleToggleHeadlessMode(); }}
                frames={frames}
                sortedFrames={sortedFrames}
                liveMapFrames={scopedLiveMapFrames}
                liveMapMeta={liveMapMeta && liveMapMeta.bundleId === activeBundleId ? liveMapMeta : null}
                isDagP0Active={lifecycle.isDagP0Active || activeMapIsCapturing}
                activeFrame={activeFrame}
                activeFramePageNum={activeFramePageNum}
                effectiveSelectedFrameId={effectiveSelectedFrameId}
                selectedLineNumbers={selectedLineNumbers}
                inspectorMode={inspectorMode}
                onChangeInspectorMode={setInspectorMode}
                ocrInspectImageId={ocrInspectImageId}
                onOpenInlineOcrInspector={handleOpenInlineOcrInspector}
                onCloseInlineOcrInspector={handleCloseInlineOcrInspector}
                onOcrInspectorRefresh={handleOcrInspectorRefresh}
                onSelectFrameId={setSelectedFrameId}
                liveMode={liveMode}
                onSwitchLiveMode={handleSwitchLiveMode}
                showBoundingBoxes={showBoundingBoxes}
                onToggleBoundingBoxes={() => setShowBoundingBoxes((p) => !p)}
                showInspectorMetaPopover={showInspectorMetaPopover}
                onToggleInspectorMetaPopover={(open) => setShowInspectorMetaPopover((p) => (open !== undefined ? open : !p))}
                onAutoFixViewport={() => { void deviceActions.handleAutoFixViewport(); }}
                frameBoundingBoxes={frameBoundingBoxes}
                documentData={documentData}
                filteredLines={filteredLines}
                isExportingMarkdown={lifecycle.isExportingMarkdown}
                onExportMarkdown={() => { void lifecycle.handleExportMarkdown(); }}
                onOpenOcrReport={() => setIsOcrReportOpen(true)}
                currentProcessTopLine={currentProcessTopLine}
                isTelemetryExpanded={isTelemetryExpanded}
                scrollToLineRef={scrollToLineRef}
                layout={layout}
                frameActions={frameActions}
                renderMode="live_viewport_drawer"
                onOpenAdbStudioSettings={() => openSettingsAdbStudio('device')}
              />
            ) : (
              <StartupLivePreviewWorkspace
                apiBase={API_BASE}
                streamKey={streamKey}
                backendConnected={polling.backendConnected}
                isCurrentDeviceConnected={isCurrentDeviceConnected}
                devDisplayName={devDisplayName}
                liveMode={liveMode}
                onSwitchLiveMode={handleSwitchLiveMode}
                alignmentData={alignmentData}
                multipartState={multipartState}
                deviceInfo={deviceInfo}
                showBoundingBoxes={showBoundingBoxes}
                onToggleBoundingBoxes={() => setShowBoundingBoxes((p) => !p)}
                isPreparingScreen={lifecycle.isPreparingScreen}
                onPrepareScreen={() => { void lifecycle.handlePrepareMarkdownEditor(); }}
                isTransitioningNextPart={lifecycle.isTransitioningNextPart}
                onTransitionNextPart={() => { void lifecycle.handleTransitionNextPart(false); }}
                isAutoCreatingProject={lifecycle.isAutoCreatingProject}
                isScanningFolderBundle={lifecycle.isScanningFolderBundle}
                onAutoCreateProject={() => handleTriggerAutoNewProject()}
                projects={projects}
                deletingProjectId={lifecycle.deletingProjectId}
                onSwitchProject={(id) => { void lifecycle.handleSwitchProject(id); }}
                onExportMarkdown={(id, name) => { void lifecycle.handleExportMarkdown(id, name); }}
                onExportProject={(id, name) => { void lifecycle.handleExportProject(id, name); }}
                onDeleteProject={(id, name) => { void lifecycle.handleDeleteProject(id, name); }}
                onToggleHeadlessMode={() => { void lifecycle.handleToggleHeadlessMode(); }}
                onRefreshStream={() => setStreamKey(Date.now())}
              />
            )
          )}

          {layout.rightFlyoutKind === 'verified_lines' && activeProject && (
            <CaptureWorkspacePanes
              apiBase={API_BASE}
              activeProject={activeProject}
              backendConnected={polling.backendConnected}
              streamKey={streamKey}
              onRefreshStream={() => setStreamKey(Date.now())}
              onStreamActivity={resetInspectorAgoTimer}
              inspectorAgoSec={inspectorAgoSec}
              deviceInfo={deviceInfo}
              devicePinInput={deviceActions.devicePinInput}
              alignmentData={alignmentData}
              telemetry={telemetry}
              multipartState={multipartState}
              headlessMode={headlessMode}
              onToggleHeadlessMode={() => { void lifecycle.handleToggleHeadlessMode(); }}
              frames={frames}
              sortedFrames={sortedFrames}
              liveMapFrames={scopedLiveMapFrames}
              liveMapMeta={liveMapMeta && liveMapMeta.bundleId === activeBundleId ? liveMapMeta : null}
              isDagP0Active={lifecycle.isDagP0Active || activeMapIsCapturing}
              activeFrame={activeFrame}
              activeFramePageNum={activeFramePageNum}
              effectiveSelectedFrameId={effectiveSelectedFrameId}
              selectedLineNumbers={selectedLineNumbers}
              inspectorMode={inspectorMode}
              onChangeInspectorMode={setInspectorMode}
              ocrInspectImageId={ocrInspectImageId}
              onOpenInlineOcrInspector={handleOpenInlineOcrInspector}
              onCloseInlineOcrInspector={handleCloseInlineOcrInspector}
              onOcrInspectorRefresh={handleOcrInspectorRefresh}
              onSelectFrameId={setSelectedFrameId}
              liveMode={liveMode}
              onSwitchLiveMode={handleSwitchLiveMode}
              showBoundingBoxes={showBoundingBoxes}
              onToggleBoundingBoxes={() => setShowBoundingBoxes((p) => !p)}
              showInspectorMetaPopover={showInspectorMetaPopover}
              onToggleInspectorMetaPopover={(open) => setShowInspectorMetaPopover((p) => (open !== undefined ? open : !p))}
              onAutoFixViewport={() => { void deviceActions.handleAutoFixViewport(); }}
              frameBoundingBoxes={frameBoundingBoxes}
              documentData={documentData}
              filteredLines={filteredLines}
              isExportingMarkdown={lifecycle.isExportingMarkdown}
              onExportMarkdown={() => { void lifecycle.handleExportMarkdown(); }}
              onOpenOcrReport={() => setIsOcrReportOpen(true)}
              currentProcessTopLine={currentProcessTopLine}
              isTelemetryExpanded={isTelemetryExpanded}
              scrollToLineRef={scrollToLineRef}
              layout={layout}
              frameActions={frameActions}
              renderMode="verified_lines_drawer"
            />
          )}

          {layout.rightFlyoutKind === 'lower_views' && (
            <LowerLevelViewsDrawerContent
              workspaceMode={workspaceMode}
              inspectorMode={inspectorMode}
              onChangeInspectorMode={(m) => {
                setInspectorMode(m);
                openRightDrawerWithHistory('live_viewport');
              }}
              onSelectWorkspaceMode={(mode) => navigateToWorkspace(mode)}
              onOpenAnalyzerSubView={(viewMode) => {
                setPendingAnalyzerTarget({ viewMode, projectId: activeProject?.id });
                openRightDrawerWithHistory('analyzer_sandbox');
              }}
              onOpenFramesReport={() => {
                layout.closeRightFlyout();
                setIsFramesReportOpen(true);
              }}
              onOpenOcrReport={() => {
                layout.closeRightFlyout();
                setIsOcrReportOpen(true);
              }}
              onOpenHeadlessTelemetry={() => {
                layout.closeRightFlyout();
                setIsHeadlessTelemetryOpen(true);
              }}
              onOpenDeviceStudio={(tab) => openSettingsAdbStudio(tab)}
              onOpenFrameTrace={() => {
                if (traceFrameId) openRightDrawerWithHistory('frame_trace');
              }}
              onOpenActiveBundleMap={handleOpenActiveBundleMap}
              onOpenLiveViewportFlyout={(m) => {
                setInspectorMode(m);
                openRightDrawerWithHistory('live_viewport');
              }}
              onOpenVerifiedLinesFlyout={() => openRightDrawerWithHistory('verified_lines')}
              framesCount={frames.length}
              totalLines={documentData.total_lines || documentData.max_line || 0}
              issueCount={documentData.issue_count || 0}
              hasTraceFrame={Boolean(traceFrameId && frames.some((fr) => fr.frame_id === traceFrameId))}
              hasActiveBundleMap={Boolean(activeBundleId)}
              liveAnalyzerScores={liveAnalyzerScores}
              headlessMode={headlessMode}
            />
          )}

          {layout.rightFlyoutKind === 'frame_trace' && traceFrameId && (() => {
            const tf = frames.find((fr) => fr.frame_id === traceFrameId);
            return tf ? (
              <FrameTracePanel
                frame={tf}
                eventsLog={eventsLog}
                embedded={true}
                onClose={() => { setTraceFrameId(null); focusDagCanvas(); }}
              />
            ) : (
              <div style={{ padding: '20px', fontSize: '12px', color: '#8b949e' }}>Frame trace unavailable.</div>
            );
          })()}
        </ContextualSideSheet>
      </div>

      {frameActions.editingLine && (
        <Modal title={`Edit Line #${frameActions.editingLine.line_number}`} onClose={() => frameActions.setEditingLine(null)} onConfirm={frameActions.handleSaveLineEdit} confirmText="Save Line">
          <label style={{ fontSize: '11px', color: '#8b949e', fontFamily: 'monospace' }}>LINE TEXT (VERBATIM):</label>
          <textarea rows={4} style={{ width: '100%', background: '#0a0d12', border: '1px solid #30363d', borderRadius: '6px', padding: '10px', color: '#fff', fontFamily: 'monospace', fontSize: '12px' }} value={frameActions.editText} onChange={(e) => frameActions.setEditText(e.target.value)} />
        </Modal>
      )}

      <StudioSettingsModal
        isOpen={showConfigModal}
        settingsTab={settingsTab}
        onChangeTab={(tab) => {
          setSettingsTab(tab);
          if (tab === 'security') void deviceActions.handleCheckPinPromptStatus();
          if (tab === 'device') void hid.handleExtractDeviceHardwareSpecs();
        }}
        onClose={() => { deviceActions.resetDevicePinDraft(); setShowConfigModal(false); }}
        activeProject={activeProject}
        deviceInfo={deviceInfo}
        deviceModel={deviceModel}
        isCurrentDeviceConnected={isCurrentDeviceConnected}
        adbStudioContent={
          <DeviceStudioDrawer
            isOpen={true}
            onClose={() => setShowConfigModal(false)}
            isIntegrated={true}
            embeddedInModal={true}
            isMinimized={false}
            onToggleMinimize={() => setShowConfigModal(false)}
            isMaximized={false}
            onToggleMaximize={() => {}}
            apiBase={API_BASE}
            initialTab={layout.studioInitialTab}
            deviceInfo={deviceInfo}
            deviceModel={deviceModel}
            onSelectDevice={deviceActions.handleSelectDevice}
            onSelectSerial={deviceActions.handleSelectSerial}
            onConnectAdbIp={deviceActions.handleConnectAdbIp}
            isConnectingIp={deviceActions.isConnectingIp}
            connectStatusMsg={deviceActions.connectStatusMsg}
            onPairAdb={deviceActions.handlePairAdb}
            isPairing={deviceActions.isPairing}
            pairStatusMsg={deviceActions.pairStatusMsg}
            pixel8Ip={pixel8Ip}
            setPixel8Ip={setPixel8Ip}
            pixel10Ip={pixel10Ip}
            setPixel10Ip={setPixel10Ip}
            alignmentData={alignmentData}
            onTriggerAlignmentCheck={deviceActions.handleTriggerAlignmentCheck}
            onOpenAlignmentModal={() => { setShowConfigModal(false); setShowAlignmentModal(true); }}
            liveMode={liveMode}
            onSwitchLiveMode={(m) => { setLiveMode(m); setStreamKey(Date.now()); }}
            streamKey={streamKey}
            onRefreshStream={() => setStreamKey(Date.now())}
            showBoundingBoxes={showBoundingBoxes}
            onToggleBoundingBoxes={() => setShowBoundingBoxes((p) => !p)}
            onCloseKeyboard={deviceActions.handleCloseKeyboard}
            isClosingKeyboard={deviceActions.isClosingKeyboard}
            telemetry={telemetry}
            tokenStats={tokenStats}
            documentSummary={documentSummary}
            wsConnected={wsConnected}
            latencyMs={polling.latencyMs}
            eventsLog={eventsLog}
            onClearEvents={() => setEventsLog([])}
            onShowToast={(type, msg) => addTelemetryEvent(type.toUpperCase() as TelemetryEvent['category'], msg)}
            projectInitProgress={projectInitProgress}
            onDismissInitProgress={() => setProjectInitProgress(null)}
            desktopModeEnabled={desktopModeEnabled}
            onToggleDesktopMode={deviceActions.handleToggleDesktopMode}
            desktopKeyboardProhibited={desktopKeyboardProhibited}
            onToggleProhibitKeyboard={deviceActions.handleToggleProhibitKeyboard}
            desktopVerification={desktopVerification}
            onVerifyDesktopMode={deviceActions.handleVerifyDesktopMode}
            disableDeviceFallback={disableDeviceFallback}
            disabledDevices={disabledDevices}
            onToggleDisableFallback={deviceActions.handleToggleDisableFallback}
            onToggleDisableDeviceModel={deviceActions.handleToggleDisableDeviceModel}
          />
        }
        pipelineMode={pipelineMode}
        isSwitchingPipeline={isSwitchingPipeline}
        onTogglePipelineMode={handleTogglePipelineMode}
        tokenStats={tokenStats}
        apiKeyInput={apiKeyInput}
        onApiKeyInputChange={setApiKeyInput}
        apiKeyConfigured={apiKeyConfigured}
        onSaveApiKey={handleSaveApiKey}
        autoEnterPin={deviceActions.autoEnterPin}
        onToggleAutoEnterPin={deviceActions.handleToggleAutoEnterPin}
        savedDevicePin={deviceActions.savedDevicePin}
        devicePinInput={deviceActions.devicePinInput}
        onDevicePinInputChange={deviceActions.handleDevicePinInputChange}
        savedPhoneUnlockPin={deviceActions.savedPhoneUnlockPin}
        phoneUnlockPinInput={deviceActions.phoneUnlockPinInput}
        onPhoneUnlockPinInputChange={deviceActions.handlePhoneUnlockPinInputChange}
        isSavingPhonePin={deviceActions.isSavingPhonePin}
        onSavePhoneUnlockPin={deviceActions.handleSavePhoneUnlockPin}
        showPinPassword={deviceActions.showPinPassword}
        onToggleShowPinPassword={() => deviceActions.setShowPinPassword((p) => !p)}
        isSavingPin={deviceActions.isSavingPin}
        onSaveDevicePin={deviceActions.handleSaveDevicePin}
        isCheckingPinPrompt={deviceActions.isCheckingPinPrompt}
        pinPromptStatus={deviceActions.pinPromptStatus}
        onCheckPinPromptStatus={deviceActions.handleCheckPinPromptStatus}
        isEnteringPinManually={deviceActions.isEnteringPinManually}
        onManualEnterPin={deviceActions.handleManualEnterPin}
        isResettingPinGuard={deviceActions.isResettingPinGuard}
        onResetTeamsPinGuard={deviceActions.handleResetTeamsPinGuard}
        manualPinFeedback={deviceActions.manualPinFeedback}
        hid={hid}
      />

      <GotoLineModal
        isOpen={showGotoModal}
        onClose={() => { setShowGotoModal(false); deviceActions.setNavStatus(''); }}
        deviceInfo={deviceInfo}
        deviceModel={deviceModel}
        alignmentData={alignmentData}
        showBoundingBoxes={showBoundingBoxes}
        onToggleBoundingBoxes={() => setShowBoundingBoxes((p) => !p)}
        onSelectSerial={deviceActions.handleSelectSerial}
        onSelectDevice={deviceActions.handleSelectDevice}
        onConnectAdbIp={deviceActions.handleConnectAdbIp}
        isConnectingIp={deviceActions.isConnectingIp}
        connectStatusMsg={deviceActions.connectStatusMsg}
        onCloseKeyboard={deviceActions.handleCloseKeyboard}
        isClosingKeyboard={deviceActions.isClosingKeyboard}
        gotoTargetLine={deviceActions.gotoTargetLine}
        setGotoTargetLine={deviceActions.setGotoTargetLine}
        onGotoLine={deviceActions.handleGotoLine}
        isNavigating={deviceActions.isNavigating}
        navStatus={deviceActions.navStatus}
        onSendControlHome={() => deviceActions.handleSendControlKey('home')}
        onSendControlEnd={() => deviceActions.handleSendControlKey('end')}
        apiBase={API_BASE}
        streamKey={streamKey}
      />

      <AlignmentDiagnosticsModal
        isOpen={showAlignmentModal}
        alignmentData={alignmentData}
        isCheckingAlignment={deviceActions.isCheckingAlignment}
        onClose={() => setShowAlignmentModal(false)}
        onTriggerCheck={deviceActions.handleTriggerAlignmentCheck}
        onInspectLiveScreen={() => { setShowAlignmentModal(false); openSettingsAdbStudio('kiosk'); setLiveMode('desktop'); setStreamKey(Date.now()); }}
        onFixClassifier={deviceActions.handleFixClassifier}
        onFixAllClassifiers={deviceActions.handleFixAllClassifiers}
        fixingClassifierId={deviceActions.fixingClassifierId}
        isFixingAll={deviceActions.isFixingAll}
        dismissedItems={deviceActions.dismissedItems}
        onDismissItem={deviceActions.handleDismissItem}
      />

      <LiveMetaInfoPopover isOpen={showInspectorMetaPopover} onClose={() => setShowInspectorMetaPopover(false)} apiBase={API_BASE} streamKey={streamKey} onRefresh={() => setStreamKey(Date.now())} alignmentData={alignmentData} liveMode={liveMode} />

      <TelemetryToaster
        telemetry={telemetry}
        tokenStats={tokenStats}
        documentSummary={documentSummary}
        wsConnected={wsConnected}
        backendConnected={polling.backendConnected}
        latencyMs={polling.latencyMs}
        pipelineMode={pipelineMode}
        deviceModel={deviceModel}
        eventsLog={eventsLog}
        onClearEvents={() => setEventsLog([])}
        isExpanded={isTelemetryExpanded}
        onExpandedChange={setIsTelemetryExpanded}
        activeTab={telemetryActiveTab}
        onActiveTabChange={setTelemetryActiveTab}
        isAlignmentDismissed={isBannerDismissed}
        isAligned={alignmentData.is_aligned}
        onReturnAlignmentOverlay={() => {
          setIsBannerDismissed(false);
          setIsBannerMinimized(false);
          localStorage.setItem('mc_banner_dismissed', 'false');
          localStorage.setItem('mc_banner_minimized', 'false');
          addTelemetryEvent('SYSTEM', 'Alignment Alert Overlay returned');
        }}
        onOpenStudio={() => openSettingsAdbStudio('telemetry')}
        selectedDag={selectedDag}
        onSelectDag={setSelectedDag}
        selectedNodeId={selectedNodeId}
        onSelectNodeId={setSelectedNodeId}
        apiBase={API_BASE}
        onRefresh={polling.fetchData}
        onOpenPromptModal={handleOpenPromptModal}
        hideMinimizedBar={inspectorMode === 'live' && !showBoundingBoxes}
      />

      {isPromptModalOpen && (
        <AiPerformancePromptModal
          isOpen={isPromptModalOpen}
          onClose={() => setIsPromptModalOpen(false)}
          nodeMeta={NODES_METADATA.find((n) => n.id === promptModalNodeId) || NODES_METADATA[0]}
          diagnosis={serverDiagnosisCache[promptModalNodeId] || discernNodePerformance(
            NODES_METADATA.find((n) => n.id === promptModalNodeId) || NODES_METADATA[0],
            { isError: true, isDone: false, isRunning: false, isActive: false, statusLabel: 'ERROR', metricLabel: '', evaluator: '', healingStep: null, telemetryInsight: '', color: '#f85149', startedAt: null, finishedAt: null, durationMs: null, nodeError: 'Node encountered error' },
            { active_node: promptModalNodeId, target_total_lines: 0, current_top_line: 1, current_bottom_line: 59, current_page: 1, is_keyboard_guarded: true, arrow_step_count: 48, verification_trigger_fired: false, ocr_worker_active: true, ocr_latency_ms: 45 },
            deviceInfo?.active_serial
          )}
        />
      )}

      <CapturedFramesReportModal isOpen={isFramesReportOpen} onClose={() => setIsFramesReportOpen(false)} frames={frames} totalVerifiedLines={documentData.total_lines} />
      <OcrDiagnosticsReportModal isOpen={isOcrReportOpen} onClose={() => setIsOcrReportOpen(false)} documentData={documentData} frames={frames} />
      <HeadlessTelemetryModal isOpen={isHeadlessTelemetryOpen} onClose={() => setIsHeadlessTelemetryOpen(false)} telemetry={headlessTelemetry} apiBase={API_BASE} onInspectLines={() => setInspectorMode('ocr_inspect')} onOpenOcrReport={() => setIsOcrReportOpen(true)} />
    </div>
  );
}

export default function App() {
  return <AppContent />;
}
