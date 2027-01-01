import { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import {
  Camera,
  CheckCircle2,
  Code2,
  Database,
  FileBarChart2,
  FileCheck2,
  GitBranch,
  Keyboard,
  Layers,
  Link2,
  Monitor,
  ScanLine,
  Sparkles,
  Terminal,
  X,
} from 'lucide-react';
import { TelemetryToaster, type TelemetryData, type TelemetryEvent } from './TelemetryToaster';
import { FlowDag } from './FlowDag';
import { DagRightInspectorWorkspace } from './components/dag/DagRightInspectorWorkspace';
import { NODE_PLACEMENTS, PIPELINE_EDGES, type DagInspectionTarget } from './components/dag/ComprehensiveDagCanvas';
import { useConfirm, Modal } from './ConfirmModal';
import type {
  AlignmentData,
  BundleMapArtifact,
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
import type { MapDrawerOpenPayload } from './components/sidebar/SidebarBundleMapSection';
import { BundleMapInspectorWorkspace } from './components/map/BundleMapInspectorWorkspace';
import { MapOcrSlideoutDrawer } from './components/map/MapOcrSlideoutDrawer';
import type { MapDrawerViewMode } from './components/map/mapArtifactUtils';
import {
  PartFrameOcrSlideoutDrawer,
  type PartFrameDrawerOpenPayload,
  type PartFrameDrawerViewMode,
} from './components/frames/PartFrameOcrSlideoutDrawer';
import type { AlertMapTarget, AlertPartTarget } from './utils/stallAlertLinks';
import { AlignmentDiagnosticsModal } from './components/AlignmentDiagnosticsModal';
import { DeviceStudioDrawer } from './components/DeviceStudioDrawer';
import { FrameTracePanel } from './components/FrameTracePanel';
import { FileAuditSideSheetContent } from './components/common/FileAuditSideSheetContent';
import { SimultaneousWorkbench, type WorkbenchTileSpec } from './components/workspace/SimultaneousWorkbench';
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
  type DagStatusData,
  type OcrAndCorrectionScores,
  type PerformanceDiagnosis,
} from './types/dag';
import { discernNodePerformance } from './utils/dagDiagnostics';
import { HeadlessTelemetryModal, type HeadlessTelemetryData } from './components/HeadlessTelemetryModal';
import { OcrLineInspectorWorkspace } from './components/ocr/OcrLineInspectorWorkspace';
import { AnalyzerSandboxWorkspace } from './components/analyzer/AnalyzerSandboxWorkspace';
import { PlatformMasterView } from './components/PlatformMasterView';
import { api, apiJson } from './utils/apiClient';
import {
  saveOcrInspectorState,
  saveProjectSelectionChain,
  type ProjectChainedSelection,
} from './utils/workspaceStateStore';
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
import { useUnloadAndUriResume } from './hooks/useUnloadAndUriResume';
import { StudioSettingsModal, type StudioSettingsTab } from './components/settings/StudioSettingsModal';
import { HeadlessConsoleView } from './components/workspace/HeadlessConsoleView';
import { StartupLivePreviewWorkspace } from './components/workspace/StartupLivePreviewWorkspace';
import {
  UnloadProtectionModal,
  type UnloadActivityContext,
  type UnloadActivityItem,
  type UnloadImpactItem,
} from './components/workspace/UnloadProtectionModal';
import {
  ArchitectureDashboardModal,
  readHideArchDashboardOnLaunch,
  writeHideArchDashboardOnLaunch,
} from './components/workspace/ArchitectureDashboardModal';
import {
  BackendStatusBanners,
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
  const [hideArchDashboardOnStartup, setHideArchDashboardOnStartup] = useState<boolean>(() => readHideArchDashboardOnLaunch());
  const [showArchDashboardModal, setShowArchDashboardModal] = useState<boolean>(() => !readHideArchDashboardOnLaunch());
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
  const [mapArtifactsByBundle, setMapArtifactsByBundle] = useState<Record<string, BundleMapArtifact>>({});
  const [mapSlideoutState, setMapSlideoutState] = useState<{
    open: boolean;
    bundleId: string;
    bundleName: string;
    mapFileName: string;
    frameIndex: number;
    viewMode: MapDrawerViewMode;
    targetPageIndex?: number;
    targetLineNumber?: number;
    navigationNonce?: number;
  } | null>(null);
  const [partFrameSlideoutState, setPartFrameSlideoutState] = useState<{
    open: boolean;
    projectId?: string;
    bundleId?: string;
    partNumber: number;
    partFileName?: string;
    fileEntry?: CodescanIndexEntry | null;
    frames: FrameData[];
    frameIndex: number;
    viewMode: PartFrameDrawerViewMode;
    targetLineNumber?: number;
    navigationNonce?: number;
  } | null>(null);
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

  // Workspace mode kept for legacy lifecycle callbacks (all core panes remain live simultaneously)
  const [workspaceMode] = useState<WorkspaceMode>('capture_dag');
  const [pendingInspectorTarget, setPendingInspectorTarget] = useState<CrossSurfaceInspectorTarget | null>(null);
  const [pendingAnalyzerTarget, setPendingAnalyzerTarget] = useState<CrossSurfaceAnalyzerTarget | null>(null);
  const [syncedLineSelection, setSyncedLineSelection] = useState<CrossSurfaceLineSync | null>(null);
  const [liveAnalyzerScores, setLiveAnalyzerScores] = useState<OcrAndCorrectionScores | null>(null);
  const [inspectedFileAudit, setInspectedFileAudit] = useState<{ entry: CodescanIndexEntry; projectId?: string; partNumber?: number } | null>(null);
  const [selectedSidebarFileKey, setSelectedSidebarFileKey] = useState<string | null>(null);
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
  const [dagInspectionTarget, setDagInspectionTarget] = useState<DagInspectionTarget | null>(null);
  const [latestDagStatus, setLatestDagStatus] = useState<DagStatusData | null>(null);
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
  const [platformMasterConfirmedCount, setPlatformMasterConfirmedCount] = useState(0);
  const [platformRefreshSignal, setPlatformRefreshSignal] = useState(0);

  // Shared refs
  const isDocVisibleRef = useRef(true);
  const activeProjectRef = useRef(activeProject);
  const analyzingProjectIdRef = useRef<string | null>(null);
  const selectedFrameIdRef = useRef(selectedFrameId);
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
  useEffect(() => { selectedFrameIdRef.current = selectedFrameId; }, [selectedFrameId]);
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
    scrollToLineRef, analyzingProjectIdRef, fetchData: fetchDataProxy, addTelemetryEvent, confirm, showAlert,
  });

  const deviceActions = useDeviceActions({
    deviceInfo, setDeviceInfo, deviceModel, setDeviceModel,
    disableDeviceFallback, setDisableDeviceFallback, disabledDevices, setDisabledDevices,
    pixel8Ip, setPixel8Ip, pixel10Ip, setPixel10Ip,
    desktopKeyboardProhibited, setDesktopKeyboardProhibited, setDesktopModeEnabled,
    setDesktopVerification, setLiveMode, setAlignmentData, setStreamKey,
    addTelemetryEvent, fetchData: fetchDataProxy, showAlert,
  });

  const handleProjectSelectionRestored = useCallback((
    project: ProjectData,
    chain: ProjectChainedSelection,
    restoredFrameId: string | null
  ) => {
    setSelectedSidebarFileKey(chain.selectedFileKey ?? null);
    const csList = Array.isArray(project.codescan_index) ? project.codescan_index : [];
    const targetPathNorm = (chain.selectedFilePath || '').replace(/^\/+/, '').toLowerCase();
    const matchedEntry = targetPathNorm
      ? csList.find((e) => {
          const en = (e.normalized_path || e.path || e.short_name || '').replace(/^\/+/, '').toLowerCase();
          return en === targetPathNorm || en.endsWith(`/${targetPathNorm}`) || targetPathNorm.endsWith(`/${en}`);
        })
      : undefined;

    if (matchedEntry) {
      setInspectedFileAudit({ entry: matchedEntry, projectId: project.id, partNumber: project.part_number });
      const targetLine = chain.selectedLineNumber || (matchedEntry.start_line > 0 ? matchedEntry.start_line : 1);
      setPendingInspectorTarget({
        frameId: restoredFrameId || matchedEntry.source_frame_ids?.[0] || '',
        lineNumber: targetLine,
        sourceLabel: matchedEntry.normalized_path || matchedEntry.path || matchedEntry.short_name,
      });
      setPendingAnalyzerTarget({
        filePath: matchedEntry.normalized_path || matchedEntry.path || matchedEntry.short_name,
        fileLine: 1,
        bundleLine: targetLine,
        viewMode: 'bridge',
        projectId: project.id,
        partNumber: project.part_number,
      });
      lineSyncSeqRef.current += 1;
      setSyncedLineSelection({
        seq: lineSyncSeqRef.current,
        source: 'ocr_inspector',
        frameId: restoredFrameId || matchedEntry.source_frame_ids?.[0],
        gutterLine: targetLine,
      });
    } else {
      setInspectedFileAudit((prev) => (prev && prev.projectId === project.id ? prev : null));
      if (restoredFrameId || (chain.selectedLineNumber && chain.selectedLineNumber > 0)) {
        setPendingInspectorTarget({
          frameId: restoredFrameId || '',
          lineNumber: chain.selectedLineNumber || 1,
        });
      }
    }
  }, []);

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
    analyzingProjectIdRef,
    onProjectSelectionRestored: handleProjectSelectionRestored,
  });

  const polling = useBackendPolling({
    isDocVisibleRef, activeProjectRef, analyzingProjectIdRef, selectedFrameIdRef, deletedProjectIdsRef,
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
    fetchLazyLines: frameActions.fetchLazyLines,
    setMultipartState,
    handleDagStatusChange: (st: DagStatusData) => {
      setLatestDagStatus(st);
      lifecycle.handleDagStatusChange(st);
    },
  });

  const API_BASE = polling.activeApiBase;
  useEffect(() => { fetchDataRef.current = polling.fetchData; }, [polling.fetchData]);

  const hid = useDeviceHidSettings({ activeProject, setActiveProject, deviceInfo, onRefresh: polling.fetchData });

  useStudioWebSocket({
    activeApiBase: API_BASE, wsReconnectNowRef, activeProjectRef, analyzingProjectIdRef, deletedProjectIdsRef,
    deviceInfoRef, deviceModelRef, multipartStateRef,
    isPinDirtyRef: deviceActions.isPinDirtyRef, isCreatingProjectRef: lifecycle.isCreatingProjectRef,
    followCurrentProcess: frameActions.followCurrentProcess, addTelemetryEvent,
    fetchData: polling.fetchData, fetchLazyLines: frameActions.fetchLazyLines,
    fetchBundleMapSummaries: lifecycle.fetchBundleMapSummaries,
    syncAutoExpandFromDag: lifecycle.syncAutoExpandFromDag,
    handleDagStatusChange: (st: DagStatusData) => {
      setLatestDagStatus(st);
      lifecycle.handleDagStatusChange(st);
    },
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
        setPendingAnalyzerTarget({ viewMode: 'bridge', projectId: readyPid || undefined });
        layout.openPane('analyzer_sandbox');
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

  // Initial status fetches & keyboard shortcuts
  useEffect(() => {
    apiJson<any>('/api/dag/config/headless-mode').then((d) => { if (d && typeof d.headless_mode === 'boolean') setHeadlessMode(d.headless_mode); });
    apiJson<any>('/api/dag/headless/telemetry').then((d) => { if (d?.telemetry) setHeadlessTelemetry(d.telemetry); });
    apiJson<any>('/api/dag/multipart/status').then((d) => { if (d?.multipart_state) setMultipartState(d.multipart_state); });
    apiJson<any>('/api/dag/status').then((d) => { if (d && typeof d.capture_loop_running === 'boolean') setIsCaptureLoopRunning(d.capture_loop_running); });
  }, []);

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

  const { autoExpandBundleOnce, handleDagStatusChange } = lifecycle;

  const handleDagStatusChangeWithSnapshot = useCallback((st: DagStatusData) => {
    setLatestDagStatus(st);
    handleDagStatusChange(st);
  }, [handleDagStatusChange]);

  const handleInspectDagTarget = useCallback((target: DagInspectionTarget) => {
    setDagInspectionTarget(target);
    if (target.kind === 'node') {
      setSelectedNodeId(target.nodeId);
    }
    layout.openPane('dag_inspector');
  }, [layout]);

  useEffect(() => {
    apiJson<any>('/api/dag/status').then((d) => {
      if (d) {
        if (typeof d.capture_loop_running === 'boolean') setIsCaptureLoopRunning(d.capture_loop_running);
        handleDagStatusChangeWithSnapshot(d);
      }
    });
  }, [handleDagStatusChangeWithSnapshot]);

  // Safety reconciliation: whenever any pipeline/P0 running flag is active in React state,
  // periodically reconcile with GET /api/dag/status even if the DAG Flow pane is closed so
  // completed scans can never leave "+ New" or "Map" stuck disabled.
  const shouldReconcileDagStatus = Boolean(
    isCaptureLoopRunning ||
      lifecycle.isAnyDagRunning ||
      lifecycle.isDagP0Active ||
      lifecycle.isScanningFolderBundle ||
      lifecycle.isAutoCreatingProject
  );
  useEffect(() => {
    if (!shouldReconcileDagStatus) return;
    let cancelled = false;
    let inFlight = false;
    const poll = async () => {
      if (cancelled || inFlight || document.hidden) return;
      inFlight = true;
      try {
        const d = await apiJson<any>('/api/dag/status');
        if (!cancelled && d) {
          if (typeof d.capture_loop_running === 'boolean') setIsCaptureLoopRunning(d.capture_loop_running);
          handleDagStatusChangeWithSnapshot(d);
        }
      } catch {} finally {
        inFlight = false;
      }
    };
    const id = window.setInterval(() => { void poll(); }, 4000);
    return () => {
      cancelled = true;
      window.clearInterval(id);
    };
  }, [shouldReconcileDagStatus, handleDagStatusChangeWithSnapshot]);

  useEffect(() => {
    if (Array.isArray(multipartState.predetermined_parts) && multipartState.predetermined_parts.length > 0) {
      const activeGroup = projectGroups.find((g) => g.type === 'bundle' && g.is_active);
      if (activeGroup) autoExpandBundleOnce(activeGroup.bundle_id);
    }
  }, [multipartState.predetermined_parts, projectGroups, autoExpandBundleOnce]);

  // Keep top-level Platform Master badge count synced with cumulative master store
  useEffect(() => {
    let cancelled = false;
    apiJson<{ totals?: { confirmed_100pct_count?: number } }>('/api/platform/projects')
      .then((res) => {
        if (!cancelled && res?.totals && typeof res.totals.confirmed_100pct_count === 'number') {
          setPlatformMasterConfirmedCount(res.totals.confirmed_100pct_count);
        }
      })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [platformRefreshSignal, projects.length, activeProject?.id]);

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

  // Page-unload protection, live URI state sync (?project=...&part=...&line=...), and
  // startup Desktop Teams editor alignment check (auto-resume on match vs. switch-and-continue prompt).
  const effectiveUriLine = isCaptureLoopRunning
    ? Math.max(telemetry?.current_bottom_line || 0, globalCurrentLine)
    : (syncedLineSelection?.gutterLine || globalCurrentLine);

  const uriResume = useUnloadAndUriResume({
    backendConnected: Boolean(polling.backendConnected && polling.connectionSync.hasEverConnected),
    projects,
    activeProject,
    currentLine: effectiveUriLine,
    workspaceView: layout.soloPaneId || 'workbench',
    isCaptureLoopRunning,
    isAnyPipelineRunning,
    deviceSerial: deviceInfo?.active_serial || deviceInfo?.target_serial || null,
    scrollToLineRef,
    onSwitchToProject: lifecycle.handleSwitchProject,
    onCaptureStarted: () => setIsCaptureLoopRunning(true),
    onRefreshData: polling.fetchData,
    onFetchLazyLines: frameActions.fetchLazyLines,
    addTelemetryEvent,
  });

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

  const { setStudioInitialTab } = layout;

  const openSettingsAdbStudio = useCallback((tab: 'kiosk' | 'device' | 'processes' | 'telemetry' = 'device') => {
    setStudioInitialTab(tab);
    setSettingsTab('adb_studio');
    setShowConfigModal(true);
  }, [setStudioInitialTab]);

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
    const apid = analyzingProjectIdRef.current;
    const qs = apid ? `?project_id=${encodeURIComponent(apid)}` : '';
    apiJson<any>(`/api/document${qs}`).then((d) => { if (d) setDocumentData(d); });
    apiJson<any>(`/api/frames${qs}`).then((d) => { if (Array.isArray(d)) setFrames(d); else if (d?.frames) setFrames(d.frames); });
  }, []);

  const handleSelectFrameStable = useCallback((fid: string) => {
    setSelectedFrameId(fid);
    const pid = activeProjectRef.current?.id;
    if (pid) {
      saveProjectSelectionChain(pid, { selectedFrameId: fid });
      saveOcrInspectorState(pid, { selectedFrameId: fid });
    }
  }, []);
  const handleClearInspectorTarget = useCallback(() => setPendingInspectorTarget(null), []);
  const handleClearAnalyzerTarget = useCallback(() => setPendingAnalyzerTarget(null), []);
  const handleScoresUpdatedStable = useCallback((scores: OcrAndCorrectionScores | null) => setLiveAnalyzerScores(scores), []);

  const handleCrossSurfaceLineSyncStable = useCallback((payload: Omit<CrossSurfaceLineSync, 'seq'>) => {
    lineSyncSeqRef.current += 1;
    setSyncedLineSelection({ ...payload, seq: lineSyncSeqRef.current });
    if (payload.source !== 'ocr_inspector' && payload.frameId) setSelectedFrameId(payload.frameId);
    const pid = activeProjectRef.current?.id;
    if (pid) {
      saveProjectSelectionChain(pid, {
        ...(payload.frameId ? { selectedFrameId: payload.frameId } : {}),
        ...(payload.gutterLine && payload.gutterLine > 0 ? { selectedLineNumber: payload.gutterLine } : {}),
      });
    }
  }, []);

  const handleJumpToAnalyzerStable = useCallback((target: CrossSurfaceAnalyzerTarget) => {
    setPendingAnalyzerTarget(target);
    layout.openPane('analyzer_sandbox');
  }, [layout]);

  const handleInspectSourceGutterStable = useCallback((frameId: string, lineNumber: number, sourceLabel?: string) => {
    if (frameId) setSelectedFrameId(frameId);
    setPendingInspectorTarget({ frameId, lineNumber, sourceLabel });
    lineSyncSeqRef.current += 1;
    setSyncedLineSelection({ seq: lineSyncSeqRef.current, source: 'analyzer_reproduced_md', frameId: frameId || undefined, gutterLine: lineNumber });
    layout.openPane('ocr_inspector');
  }, [layout]);

  const handleMapArtifactChange = useCallback((bid: string, art: BundleMapArtifact) => {
    if (!bid || !art) return;
    setMapArtifactsByBundle((prev) => ({ ...prev, [bid]: art }));
  }, []);

  const handleOpenMapDrawer = useCallback((payload: MapDrawerOpenPayload) => {
    if (payload.artifact) {
      setMapArtifactsByBundle((prev) => ({ ...prev, [payload.bundleId]: payload.artifact! }));
    }
    setPartFrameSlideoutState(null);
    lifecycle.setSelectedBundleMap({
      bundleId: payload.bundleId,
      bundleName: payload.bundleName,
      mapFileName: payload.mapFileName,
    });
    layout.closePane('bundle_map');
    setMapSlideoutState((prev) => ({
      open: true,
      bundleId: payload.bundleId,
      bundleName: payload.bundleName,
      mapFileName: payload.mapFileName,
      frameIndex: Number.isFinite(payload.frameIndex) ? payload.frameIndex : 0,
      viewMode: payload.initialView || (prev && prev.bundleId === payload.bundleId ? prev.viewMode : 'image_ocr'),
    }));
  }, [layout, lifecycle]);

  const handleToggleMapDrawer = useCallback((payload: MapDrawerOpenPayload) => {
    if (payload.artifact) {
      setMapArtifactsByBundle((prev) => ({ ...prev, [payload.bundleId]: payload.artifact! }));
    }
    layout.closePane('bundle_map');
    const isClosingSame = Boolean(mapSlideoutState?.open && mapSlideoutState.bundleId === payload.bundleId);
    if (isClosingSame) {
      setMapSlideoutState(null);
      lifecycle.setSelectedBundleMap(null);
      return;
    }
    setPartFrameSlideoutState(null);
    lifecycle.setSelectedBundleMap({
      bundleId: payload.bundleId,
      bundleName: payload.bundleName,
      mapFileName: payload.mapFileName,
    });
    setMapSlideoutState({
      open: true,
      bundleId: payload.bundleId,
      bundleName: payload.bundleName,
      mapFileName: payload.mapFileName,
      frameIndex: Number.isFinite(payload.frameIndex) ? payload.frameIndex : 0,
      viewMode: payload.initialView || 'image_ocr',
    });
  }, [layout, lifecycle, mapSlideoutState]);

  const handleCloseMapDrawer = useCallback(() => {
    setMapSlideoutState(null);
    lifecycle.setSelectedBundleMap(null);
  }, [lifecycle]);

  const handleOpenPartFrameDrawer = useCallback((payload: PartFrameDrawerOpenPayload) => {
    setMapSlideoutState(null);
    lifecycle.setSelectedBundleMap(null);
    setPartFrameSlideoutState((prev) => ({
      open: true,
      projectId: payload.projectId,
      bundleId: payload.bundleId,
      partNumber: payload.partNumber,
      partFileName: payload.partFileName,
      fileEntry: payload.fileEntry ?? null,
      frames: payload.frames,
      frameIndex: Number.isFinite(payload.frameIndex) ? payload.frameIndex : 0,
      viewMode: payload.initialView || (prev?.open ? prev.viewMode : 'image_ocr'),
    }));
  }, [lifecycle]);

  const handleClosePartFrameDrawer = useCallback(() => {
    setPartFrameSlideoutState(null);
  }, []);

  const handleOpenBundleMapTile = useCallback((sel: SelectedBundleMapTarget) => {
    handleOpenMapDrawer({
      bundleId: sel.bundleId,
      bundleName: sel.bundleName,
      mapFileName: sel.mapFileName,
      frameIndex: 0,
      initialView: 'image_ocr',
    });
  }, [handleOpenMapDrawer]);

  const handleOpenMapAtTarget = useCallback((target: AlertMapTarget) => {
    const norm = (s?: string) => (s || '').toLowerCase().replace(/[^a-z0-9]+/g, '');
    const tgtToks = [
      norm(target.bundleId),
      norm((target.bundleId || '').replace(/^bundle_/i, '')),
      norm(target.bundleName),
      norm((target.mapFileName || '').replace(/_?map\.md$/i, '')),
    ].filter(Boolean);

    let resolvedBid = (target.bundleId || '').trim();
    let resolvedBname = (target.bundleName || '').trim();
    let resolvedMfn = (target.mapFileName || '').trim();

    // Match against known bundleMapSummaries first, then projects list
    if (!resolvedBid) {
      const matchedSum = Object.values(bundleMapSummaries).find((bm) => {
        const bmToks = [
          norm(bm.bundle_id),
          norm(bm.bundle_id.replace(/^bundle_/i, '')),
          norm(bm.bundle_name),
          norm(bm.map_file_name.replace(/_?map\.md$/i, '')),
        ].filter(Boolean);
        return tgtToks.some((t) => bmToks.includes(t));
      });
      if (matchedSum) {
        resolvedBid = matchedSum.bundle_id;
        resolvedBname = resolvedBname || matchedSum.bundle_name;
        resolvedMfn = resolvedMfn || matchedSum.map_file_name;
      }
    }
    if (!resolvedBid) {
      const matchedProj = projects.find((p) => {
        const pToks = [norm(p.bundle_id), norm(p.bundle_name), norm(p.name)].filter(Boolean);
        return tgtToks.some((t) => pToks.includes(t));
      });
      if (matchedProj) {
        resolvedBid = matchedProj.bundle_id || '';
        resolvedBname = resolvedBname || matchedProj.bundle_name || matchedProj.name;
      }
    }
    if (!resolvedBid && resolvedBname) {
      resolvedBid = `bundle_${norm(resolvedBname)}`;
    }
    if (!resolvedBid) return;
    if (!resolvedMfn && resolvedBname) {
      resolvedMfn = `${resolvedBname}_map.md`;
    }

    const nonce = Date.now();
    const cachedArt = mapArtifactsByBundle[resolvedBid] || null;
    const cachedFrames = cachedArt?.map_frames || [];
    let initialIdx = 0;
    if (cachedFrames.length > 0) {
      if (target.lineNumber && target.lineNumber > 0) {
        const byLine = cachedFrames.findIndex(
          (f) => f.top_line > 0 && f.bottom_line >= f.top_line && target.lineNumber! >= f.top_line && target.lineNumber! <= f.bottom_line
        );
        if (byLine >= 0) initialIdx = byLine;
      } else if (target.pageIndex && target.pageIndex > 0) {
        const byPg = cachedFrames.findIndex((f) => f.page_index === target.pageIndex);
        initialIdx = byPg >= 0 ? byPg : Math.max(0, Math.min(cachedFrames.length - 1, target.pageIndex - 1));
      }
    } else if (target.pageIndex && target.pageIndex > 0) {
      initialIdx = Math.max(0, target.pageIndex - 1);
    }

    setPartFrameSlideoutState(null);
    lifecycle.setSelectedBundleMap({
      bundleId: resolvedBid,
      bundleName: resolvedBname || resolvedBid,
      mapFileName: resolvedMfn,
    });
    layout.closePane('bundle_map');
    setMapSlideoutState({
      open: true,
      bundleId: resolvedBid,
      bundleName: resolvedBname || resolvedBid,
      mapFileName: resolvedMfn,
      frameIndex: initialIdx,
      viewMode: 'image_ocr',
      targetPageIndex: target.pageIndex,
      targetLineNumber: target.lineNumber,
      navigationNonce: nonce,
    });
  }, [bundleMapSummaries, projects, mapArtifactsByBundle, layout, lifecycle]);

  const handleOpenPartAtLine = useCallback(async (target: AlertPartTarget) => {
    const norm = (s?: string) => (s || '').toLowerCase().replace(/[^a-z0-9]+/g, '');
    const tgtToks = [
      norm(target.bundleId),
      norm((target.bundleId || '').replace(/^bundle_/i, '')),
      norm(target.bundleName),
      norm((target.partFileName || '').replace(/_part\d+\.md$/i, '')),
    ].filter(Boolean);

    let matchedProj = target.projectId ? projects.find((p) => p.id === target.projectId) : undefined;
    if (!matchedProj && target.partFileName) {
      const pfLow = target.partFileName.toLowerCase();
      matchedProj = projects.find((p) => (p.part_file_name || p.name || '').toLowerCase() === pfLow);
    }
    if (!matchedProj && target.partNumber) {
      matchedProj = projects.find((p) => {
        if ((p.part_number || 0) !== target.partNumber) return false;
        const pToks = [norm(p.bundle_id), norm(p.bundle_name), norm(p.name)].filter(Boolean);
        return tgtToks.length === 0 || tgtToks.some((t) => pToks.includes(t));
      });
    }
    if (!matchedProj && tgtToks.length > 0) {
      matchedProj = projects.find((p) => {
        const pToks = [norm(p.bundle_id), norm(p.bundle_name), norm(p.name)].filter(Boolean);
        return tgtToks.some((t) => pToks.includes(t));
      });
    }

    const effPid = target.projectId || matchedProj?.id || activeProjectRef.current?.id;
    const effPartNo = target.partNumber || matchedProj?.part_number || activeProjectRef.current?.part_number || 1;
    const effPartFn = target.partFileName || matchedProj?.part_file_name || matchedProj?.name || `Part ${effPartNo}`;
    const effBid = target.bundleId || matchedProj?.bundle_id;
    if (!effPid) return;

    // Strictly READ-ONLY frame fetch when inspecting a non-active part (never disrupts active capture!)
    let targetFrames: FrameData[] = effPid === activeProjectRef.current?.id ? [...frames] : [];
    if (targetFrames.length === 0) {
      try {
        const res = await fetch(`${API_BASE}/api/frames?project_id=${encodeURIComponent(effPid)}&include_boxes=false`);
        if (res.ok) {
          const data = await res.json();
          if (Array.isArray(data)) targetFrames = data;
          else if (Array.isArray(data?.frames)) targetFrames = data.frames;
        }
      } catch {
        targetFrames = [];
      }
    }

    let bestIdx = 0;
    if (target.lineNumber && target.lineNumber > 0 && targetFrames.length > 0) {
      const exact = targetFrames.findIndex(
        (f) => f.top_line > 0 && f.bottom_line >= f.top_line && target.lineNumber! >= f.top_line && target.lineNumber! <= f.bottom_line
      );
      if (exact >= 0) {
        bestIdx = exact;
      } else {
        let bestDist = Number.POSITIVE_INFINITY;
        targetFrames.forEach((f, i) => {
          const ref = f.top_line > 0 ? f.top_line : f.bottom_line;
          if (ref > 0) {
            const d = Math.abs(ref - target.lineNumber!);
            if (d < bestDist) {
              bestDist = d;
              bestIdx = i;
            }
          }
        });
      }
    }

    setMapSlideoutState(null);
    lifecycle.setSelectedBundleMap(null);
    setPartFrameSlideoutState({
      open: true,
      projectId: effPid,
      bundleId: effBid,
      partNumber: effPartNo,
      partFileName: effPartFn,
      fileEntry: null,
      frames: targetFrames,
      frameIndex: bestIdx,
      viewMode: 'image_ocr',
      targetLineNumber: target.lineNumber,
      navigationNonce: Date.now(),
    });
  }, [projects, frames, lifecycle]);

  const handleSelectSidebarFileSimultaneous = useCallback(async (entry: CodescanIndexEntry, partProjectId?: string, partNumber?: number) => {
    const targetProjectId = partProjectId || activeProjectRef.current?.id;
    if (partProjectId && partProjectId !== activeProjectRef.current?.id) {
      await lifecycle.handleSwitchProject(partProjectId, { skipRestoreSelection: true });
    }
    if (targetProjectId) void lifecycle.handleLoadPartFileValidationDetails(targetProjectId, entry);
    const filePath = entry.normalized_path || entry.path || entry.short_name;
    const stableFileKey = `${targetProjectId || 'part'}_${partNumber || activeProjectRef.current?.part_number || 1}_${filePath.toLowerCase()}`;
    setSelectedSidebarFileKey(stableFileKey);
    setInspectedFileAudit({ entry, projectId: targetProjectId, partNumber });
    const targetFrameId = entry.source_frame_ids?.[0] || undefined;
    const targetLine = entry.start_line > 0 ? entry.start_line : 1;
    if (targetProjectId) {
      saveProjectSelectionChain(targetProjectId, {
        selectedFileKey: stableFileKey,
        selectedFilePath: filePath,
        ...(targetFrameId ? { selectedFrameId: targetFrameId } : {}),
        selectedLineNumber: targetLine,
      });
    }
    if (entry.start_line > 0) {
      setSelectedLineNumbers(new Set([entry.start_line]));
      handleCrossSurfaceLineSyncStable({
        source: 'ocr_inspector',
        frameId: targetFrameId,
        gutterLine: entry.start_line,
      });
    }
    if (targetFrameId || entry.start_line > 0) {
      if (targetFrameId) setSelectedFrameId(targetFrameId);
      setPendingInspectorTarget({
        frameId: targetFrameId || '',
        lineNumber: targetLine,
        sourceLabel: filePath,
      });
    }
    setPendingAnalyzerTarget({
      filePath,
      fileLine: 1,
      bundleLine: entry.start_line > 0 ? entry.start_line : undefined,
      viewMode: 'bridge',
      projectId: targetProjectId,
      partNumber,
    });
    layout.openPane('analyzer_sandbox');
  }, [handleCrossSurfaceLineSyncStable, layout, lifecycle]);

  const handleOpenSidebarFileInAnalyzer = useCallback((entry: CodescanIndexEntry, partProjectId?: string, partNumber?: number) => {
    void handleSelectSidebarFileSimultaneous(entry, partProjectId, partNumber);
  }, [handleSelectSidebarFileSimultaneous]);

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

  const handleOpenTraceTile = useCallback((fid: string, e?: React.MouseEvent) => {
    e?.stopPropagation();
    setSelectedFrameId(fid);
    setTraceFrameId(fid);
    layout.openPane('frame_trace');
  }, [layout]);

  const handleOpenFileAuditTile = useCallback((entry: CodescanIndexEntry, partProjectId?: string, partNumber?: number) => {
    const pid = partProjectId || activeProjectRef.current?.id;
    if (pid) void lifecycle.handleLoadPartFileValidationDetails(pid, entry);
    setInspectedFileAudit({ entry, projectId: pid, partNumber });
    layout.openPane('file_audit');
    if (entry.start_line > 0) {
      setSelectedLineNumbers(new Set([entry.start_line]));
      handleCrossSurfaceLineSyncStable({ source: 'ocr_inspector', gutterLine: entry.start_line });
    }
  }, [handleCrossSurfaceLineSyncStable, layout, lifecycle]);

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

  const handleSidebarSelectFrame = useCallback((f: FrameData) => {
    setSelectedFrameId(f.frame_id);
    setOcrInspectImageId(f.frame_id);
    setInspectorMode('single');
    setPendingInspectorTarget({ frameId: f.frame_id, lineNumber: f.top_line || 1 });
    const pid = activeProjectRef.current?.id;
    if (pid) {
      saveProjectSelectionChain(pid, {
        selectedFrameId: f.frame_id,
        selectedLineNumber: f.top_line || 1,
        inspectorMode: 'single',
      });
      saveOcrInspectorState(pid, { selectedFrameId: f.frame_id, activeLineNumber: f.top_line || 1 });
    }
  }, []);

  const handleSidebarDoubleClickFrame = useCallback((f: FrameData, e: React.MouseEvent) => {
    e.stopPropagation();
    setSelectedFrameId(f.frame_id);
    setOcrInspectImageId(f.frame_id);
    setInspectorMode('single');
    setPendingInspectorTarget({ frameId: f.frame_id, lineNumber: f.top_line || 1 });
    const pid = activeProjectRef.current?.id;
    if (pid) {
      saveProjectSelectionChain(pid, {
        selectedFrameId: f.frame_id,
        selectedLineNumber: f.top_line || 1,
        inspectorMode: 'single',
      });
      saveOcrInspectorState(pid, { selectedFrameId: f.frame_id, activeLineNumber: f.top_line || 1 });
    }
    layout.openPane('ocr_inspector');
  }, [layout]);

  const capturingProject = useMemo(
    () =>
      (lifecycle.capturingProjectId
        ? projects.find((pr) => pr.id === lifecycle.capturingProjectId) || null
        : null) ||
      (lifecycle.isAnalyzingDuringCapture ? projects.find((pr) => pr.is_active) || null : null),
    [lifecycle.capturingProjectId, lifecycle.isAnalyzingDuringCapture, projects]
  );

  // While analyzing another project read-only, keep the Comprehensive DAG Flow locked onto the uninterrupted capturing project!
  const dagTargetProject = lifecycle.isAnalyzingDuringCapture && capturingProject ? capturingProject : activeProject;

  const unloadActivityContext = useMemo<UnloadActivityContext>(() => {
    const primaryProj = dagTargetProject || activeProject;
    const projectLabel =
      primaryProj?.part_file_name ||
      primaryProj?.bundle_name ||
      primaryProj?.name ||
      liveMapMeta?.mapFileName ||
      'Rehydrate Workspace';
    const partLabel = primaryProj?.part_number
      ? `Part ${primaryProj.part_number}${primaryProj.total_parts ? `/${primaryProj.total_parts}` : ''}`
      : '';
    const runningCodes = Array.from(
      new Set([
        ...(lifecycle.runningDagGroupCodes || []),
        ...(latestDagStatus?.running_group_codes || []),
      ].filter(Boolean))
    );
    const activeNodeId =
      latestDagStatus?.dag?.current_active_node ||
      latestDagStatus?.active_node ||
      '';
    const activeNodeObj = activeNodeId ? latestDagStatus?.dag?.nodes?.[activeNodeId] : null;
    const activeNodeLabel = String(activeNodeObj?.label || activeNodeId || '').trim();

    const lineProgressLabel =
      globalCurrentLine > 0 && globalTargetLines > 0
        ? `Ln ${globalCurrentLine.toLocaleString()} / ${globalTargetLines.toLocaleString()}`
        : globalCurrentLine > 0
        ? `Ln ${globalCurrentLine.toLocaleString()}`
        : '';

    const activities: UnloadActivityItem[] = [];

    const isLiveMapScanning = Boolean(liveMapMeta || lifecycle.isDagP0Active);
    if (isLiveMapScanning) {
      const mName = liveMapMeta?.mapFileName || `${primaryProj?.bundle_name || 'Bundle'}_map.md`;
      const mFrames = liveMapFrames.length;
      const mEof = liveMapMeta?.eofLines || 0;
      activities.push({
        id: 'map_scan',
        kind: 'map',
        badge: 'G1 MAP SCAN',
        title: `Scanning ${mName}`,
        detail: `Capturing & parsing bundle map screenshots${mEof > 0 ? ` across ${mEof.toLocaleString()} lines` : ''}.`,
        progressLabel: mFrames > 0 ? `${mFrames.toLocaleString()} pg` : 'Initializing',
      });
    }

    if (isCaptureLoopRunning) {
      const capProj = capturingProject || activeProject;
      const capName = capProj?.part_file_name || capProj?.name || projectLabel;
      const capFrames = frames.length || capProj?.frame_count || 0;
      activities.push({
        id: 'part_capture',
        kind: 'capture',
        badge: 'G3 CAPTURE',
        title: `Live Image Capture · ${capName}`,
        detail: `Capturing markdown pages on ${devDisplayName}${activeNodeLabel ? ` (${activeNodeLabel})` : ''}${capFrames > 0 ? ` · ${capFrames.toLocaleString()} frames recorded` : ''}.`,
        progressLabel: lineProgressLabel || `${capFrames.toLocaleString()} frames`,
        percent: globalPercent,
      });
    }

    if (lifecycle.isAnyDagRunning && !isCaptureLoopRunning && !isLiveMapScanning) {
      const groupsMap = latestDagStatus?.dag?.groups || {};
      const stageNote = Object.values(groupsMap)
        .map((g: any) => (g && (g.status === 'running' || g.status === 'active') ? g.stage || g.label : ''))
        .filter(Boolean)
        .join(' · ');
      activities.push({
        id: 'dag_pipeline',
        kind: 'dag',
        badge: runningCodes.length > 0 ? runningCodes.join(' · ') : 'DAG ACTIVE',
        title: activeNodeLabel ? `DAG Pipeline Running · ${activeNodeLabel}` : 'DAG Pipeline Execution Active',
        detail: stageNote || telemetry.status_message || 'Background OCR, marker detection, or reproduction nodes are actively running.',
        progressLabel: lineProgressLabel || undefined,
        percent: globalPercent > 0 ? globalPercent : undefined,
      });
    }

    if (sequentialRescanStatus.is_running) {
      const curIdx = sequentialRescanStatus.current_index || 0;
      const totFrames = sequentialRescanStatus.total_frames || 0;
      const pct = totFrames > 0 ? Math.min(100, Math.round((curIdx / totFrames) * 100)) : 0;
      activities.push({
        id: 'seq_rescan',
        kind: 'ocr',
        badge: 'OCR RESCAN',
        title: 'Sequential Frame OCR Rescan Underway',
        detail: `Re-running OCR verification on frame ${curIdx.toLocaleString()} of ${totFrames.toLocaleString()}${sequentialRescanStatus.current_top_line ? ` (Ln ${sequentialRescanStatus.current_top_line.toLocaleString()})` : ''}.`,
        progressLabel: totFrames > 0 ? `${curIdx}/${totFrames} (${pct}%)` : undefined,
        percent: pct,
      });
    }

    if (projectInitProgress?.status === 'running' || lifecycle.isScanningFolderBundle || lifecycle.isAutoCreatingProject) {
      activities.push({
        id: 'bundle_init',
        kind: 'map',
        badge: 'INITIALIZING',
        title: lifecycle.isScanningFolderBundle
          ? 'Scanning OneDrive Markdown Folder'
          : 'Initializing Bundle & Project Metadata',
        detail: projectInitProgress?.stage || 'Discovering bundle parts and hydrating SQLite project records.',
        progressLabel: projectInitProgress?.percent ? `${projectInitProgress.percent}%` : undefined,
        percent: projectInitProgress?.percent || undefined,
      });
    }

    if (lifecycle.isExportingMarkdown || lifecycle.isExportingProject) {
      activities.push({
        id: 'export_download',
        kind: 'export',
        badge: 'DOWNLOAD',
        title: lifecycle.isExportingMarkdown ? 'Exporting Stitched Markdown (.md)' : 'Exporting Project Archive (.zip)',
        detail: 'Browser download request is currently in flight — reloading will abort this download.',
      });
    }

    if (lifecycle.isAnalyzingDuringCapture) {
      activities.push({
        id: 'readonly_analysis',
        kind: 'analysis',
        badge: 'READ-ONLY VIEW',
        title: `Inspecting ${activeProject?.part_file_name || activeProject?.name || 'another part'}`,
        detail: `Viewing a separate part read-only while ${capturingProject?.part_file_name || capturingProject?.name || 'the active part'} captures in the background.`,
      });
    }

    const isViteFailover = polling.connectionBannerKind === 'vite_failover';
    if (isViteFailover) {
      activities.push({
        id: 'vite_failover',
        kind: 'failover',
        badge: 'FAILOVER MODE',
        title: 'Vite Dev Server Unreachable — Direct Backend Failover Active',
        detail: polling.backendUnreachableReason || 'Connected directly to FastAPI on port 8000 while Vite dev server reconnects.',
      });
    }

    const isActiveWork = Boolean(
      isAnyPipelineRunning ||
      lifecycle.isExportingMarkdown ||
      lifecycle.isExportingProject ||
      isLiveMapScanning
    );

    if (activities.length === 0) {
      activities.push({
        id: 'workspace_idle',
        kind: 'idle',
        badge: 'IDLE',
        title: 'Workspace Idle — No Active Pipeline Running',
        detail: primaryProj
          ? `Viewing ${projectLabel}${partLabel ? ` (${partLabel})` : ''}${lineProgressLabel ? ` at ${lineProgressLabel}` : ''}. Safe to reload at any time.`
          : 'No capture, OCR, or export job is currently running. Safe to reload.',
      });
    }

    const safeItems: string[] = [];
    if (isActiveWork) {
      safeItems.push(
        'Server-side capture loops, G1–G5 DAG stages, and ADB device automation continue running uninterrupted on FastAPI.'
      );
      safeItems.push(
        'All captured PNG frames, verified OCR lines, and _map.json snapshots are already persisted in SQLite and disk storage.'
      );
      safeItems.push(
        'Your URL (?session, project, part, line) stays synced so Rehydrate automatically reconnects and verifies Teams alignment on return.'
      );
    } else {
      safeItems.push('All SQLite projects, captured frames, OCR lines, and _map.json snapshots remain safely persisted.');
      safeItems.push('Pane layout, explorer tree expansions, and current project/line URL parameters are preserved.');
    }

    const impactItems: UnloadImpactItem[] = [];
    if (isViteFailover) {
      impactItems.push({
        severity: 'danger',
        text: 'Vite dev server is currently unreachable — reloading the page right now may fail to load the UI until port 5173 restarts.',
      });
    }
    if (lifecycle.isExportingMarkdown || lifecycle.isExportingProject) {
      impactItems.push({
        severity: 'danger',
        text: 'Your in-flight browser download (Markdown / ZIP export) will be aborted immediately before saving.',
      });
    }
    if (lifecycle.isAutoCreatingProject || lifecycle.isScanningFolderBundle) {
      impactItems.push({
        severity: 'warn',
        text: 'The pending UI initialization request will detach; wait for the new project card to appear once the page reloads.',
      });
    }
    if (isActiveWork) {
      impactItems.push({
        severity: 'warn',
        text: 'Live WebSocket telemetry, MJPEG device preview stream, and in-memory event log history will briefly disconnect and reconnect.',
      });
    } else {
      impactItems.push({
        severity: 'info',
        text: 'WebSocket telemetry and live device preview stream will briefly re-establish on reload (~1–2s).',
      });
    }
    if (mapSlideoutState?.open || partFrameSlideoutState?.open || showConfigModal) {
      impactItems.push({
        severity: 'warn',
        text: 'Open drawers, modals, and any unsaved inline OCR line edits or search filters will reset to default.',
      });
    } else {
      impactItems.push({
        severity: 'info',
        text: 'Unsaved in-memory filter inputs, ephemeral telemetry toasts, and modal drafts will reset.',
      });
    }

    const severity: UnloadActivityContext['severity'] =
      isViteFailover || lifecycle.isExportingMarkdown || lifecycle.isExportingProject || lifecycle.isScanHaltedOrPaused
        ? 'warning'
        : isActiveWork
        ? 'active'
        : 'idle';

    const headline = isViteFailover
      ? 'Live Failover Active — Reload May Fail Until Vite Returns'
      : isCaptureLoopRunning
      ? 'Live Markdown Capture Loop Running'
      : isLiveMapScanning
      ? 'Bundle _map.md Scan Underway'
      : sequentialRescanStatus.is_running
      ? 'Sequential OCR Frame Rescan Underway'
      : lifecycle.isAnyDagRunning
      ? 'DAG Processing Pipeline Running'
      : lifecycle.isExportingMarkdown || lifecycle.isExportingProject
      ? 'Browser Export Download In Progress'
      : 'Workspace Idle — Safe to Reload';

    return {
      isActiveWork,
      severity,
      headline,
      projectLabel,
      partLabel,
      lineProgressLabel,
      percent: isActiveWork ? globalPercent : 0,
      runningGroupCodes: runningCodes,
      activeNodeLabel,
      activities,
      safeItems,
      impactItems,
    };
  }, [
    dagTargetProject,
    activeProject,
    capturingProject,
    liveMapMeta,
    liveMapFrames.length,
    lifecycle.runningDagGroupCodes,
    lifecycle.isDagP0Active,
    lifecycle.isAnyDagRunning,
    lifecycle.isScanningFolderBundle,
    lifecycle.isAutoCreatingProject,
    lifecycle.isExportingMarkdown,
    lifecycle.isExportingProject,
    lifecycle.isAnalyzingDuringCapture,
    lifecycle.isScanHaltedOrPaused,
    latestDagStatus,
    globalCurrentLine,
    globalTargetLines,
    globalPercent,
    isCaptureLoopRunning,
    isAnyPipelineRunning,
    frames.length,
    devDisplayName,
    telemetry.status_message,
    sequentialRescanStatus,
    projectInitProgress,
    polling.connectionBannerKind,
    polling.backendUnreachableReason,
    mapSlideoutState?.open,
    partFrameSlideoutState?.open,
    showConfigModal,
  ]);

  const centerDagElement = (
    <FlowDag
      variant="center_canvas"
      apiBase={API_BASE}
      activeProjectId={dagTargetProject?.id}
      activeProject={dagTargetProject}
      onOpenSettings={(tab) => { if (tab) setSettingsTab(tab as StudioSettingsTab); setShowConfigModal(true); }}
      activeDeviceSerial={deviceInfo?.active_serial}
      currentTopLine={telemetry.current_top_line !== undefined ? telemetry.current_top_line : (documentData.min_line ?? 0)}
      currentBottomLine={telemetry.current_bottom_line !== undefined ? telemetry.current_bottom_line : (documentData.max_line ?? 0)}
      targetTotalLines={activeProject?.target_total_lines || telemetry.target_total_lines || 0}
      currentPage={telemetry.current_page || frames.length || 1}
      isOrchestrating={Boolean(telemetry.phase?.startsWith('DAG_') || projectInitProgress?.status === 'running' || isCaptureLoopRunning)}
      onRefresh={polling.fetchData}
      onDagStatusChange={handleDagStatusChangeWithSnapshot}
      selectedDag={selectedDag}
      onSelectDag={setSelectedDag}
      selectedNodeId={selectedNodeId}
      onSelectNodeId={(nid) => { setSelectedNodeId(nid); }}
      selectedConnector={dagInspectionTarget?.kind === 'connector' ? { from: dagInspectionTarget.from, to: dagInspectionTarget.to } : null}
      onInspectDagTarget={handleInspectDagTarget}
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
      onClose={() => layout.closePane('dag')}
      isMinimized={false}
      desktopKeyboardProhibited={desktopKeyboardProhibited}
      onToggleProhibitKeyboard={deviceActions.handleToggleProhibitKeyboard}
      desktopModeEnabled={desktopModeEnabled}
      onToggleDesktopMode={deviceActions.handleToggleDesktopMode}
      desktopVerification={desktopVerification}
      onOpenHeadlessTelemetry={() => setIsHeadlessTelemetryOpen(true)}
      onOpenAnalyzerSurface={(viewMode = 'diff') => { setPendingAnalyzerTarget({ viewMode }); layout.openPane('analyzer_sandbox'); }}
      onOpenOcrInspector={() => { layout.openPane('ocr_inspector'); }}
      onOpenBundleMap={(bundleId, bundleName, mapFileName) => { handleOpenBundleMapTile({ bundleId, bundleName, mapFileName: mapFileName || `${bundleName}_map.md` }); }}
      onOpenLiveViewport={() => { setInspectorMode('live'); layout.openPane('live_cam'); }}
      onOpenVerifiedLines={() => layout.openPane('verified_lines')}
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
      mapDrawerOpenBundleId={mapSlideoutState?.open ? mapSlideoutState.bundleId : null}
      mapDrawerFrameIndex={mapSlideoutState?.open ? mapSlideoutState.frameIndex : 0}
      mapArtifactsByBundle={mapArtifactsByBundle}
      onMapArtifactChange={handleMapArtifactChange}
      onToggleMapDrawer={handleToggleMapDrawer}
      onOpenMapDrawer={handleOpenMapDrawer}
      partFrameDrawerOpenProjectId={partFrameSlideoutState?.open ? partFrameSlideoutState.projectId || null : null}
      partFrameDrawerOpenFrameId={
        partFrameSlideoutState?.open
          ? partFrameSlideoutState.frames[partFrameSlideoutState.frameIndex]?.frame_id || null
          : null
      }
      onOpenPartFrameDrawer={handleOpenPartFrameDrawer}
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
      capturingProjectId={lifecycle.capturingProjectId}
      analyzingProjectId={lifecycle.analyzingProjectId}
      selectedFileKey={selectedSidebarFileKey}
      onSelectedFileKeyChange={(nextKey) => {
        setSelectedSidebarFileKey(nextKey);
        if (activeProjectRef.current?.id) {
          saveProjectSelectionChain(activeProjectRef.current.id, { selectedFileKey: nextKey });
        }
      }}
      onCollapseSidebar={() => layout.closePane('explorer')}
      onOpenNewProject={() => handleTriggerAutoNewProject()}
      onTriggerImport={() => projectImportInputRef.current?.click()}
      onBundleDetect={() => { void lifecycle.handlePredetermineFolderBundle(false); }}
      onToggleAutoChain={lifecycle.handleToggleAutoChainMultipart}
      onToggleBundleExpanded={lifecycle.toggleBundleExpanded}
      onTogglePartExpanded={lifecycle.togglePartExpanded}
      onSelectBundleMap={(sel) => handleOpenBundleMapTile(sel)}
      onActivateBundlePart={lifecycle.handleActivateBundlePart}
      onSwitchProject={(id) => { void lifecycle.handleSwitchProject(id); }}
      onExportMarkdown={lifecycle.handleExportMarkdown}
      onExportBundleMarkdown={lifecycle.handleExportBundleMarkdown}
      onExportProject={lifecycle.handleExportProject}
      onExportBundle={lifecycle.handleExportBundle}
      onDeleteProject={lifecycle.handleDeleteProject}
      onDeleteBundle={lifecycle.handleDeleteBundle}
      onDeleteAllSessionProjects={lifecycle.handleDeleteAllSessionProjects}
      onVerifyPartCodescanIndex={lifecycle.handleVerifyPartCodescanIndex}
      onToggleSkipFile={lifecycle.handleToggleSkipFile}
      onSelectFile={handleSelectSidebarFileSimultaneous}
      onOpenFileInAnalyzer={handleOpenSidebarFileInAnalyzer}
      apiBase={API_BASE}
      activePartFrames={sortedFrames}
      liveMapFrames={scopedLiveMapFrames}
      selectedFrameId={effectiveSelectedFrameId}
      reprocessingFrameId={frameActions.reprocessingFrameId}
      deletingFrameId={frameActions.deletingFrameId}
      sequentialRescanStatus={sequentialRescanStatus}
      onSelectFrame={handleSidebarSelectFrame}
      onDoubleClickFrame={handleSidebarDoubleClickFrame}
      onOpenFrameTrace={handleOpenTraceTile}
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

  const activeBundleMapTarget = lifecycle.selectedBundleMap || (activeBundleId && activeProject
    ? {
        bundleId: activeBundleId,
        bundleName: activeProject.bundle_name || activeProject.name || activeBundleId,
        mapFileName:
          (liveMapMeta && liveMapMeta.bundleId === activeBundleId ? liveMapMeta.mapFileName : '') ||
          activeBundleMapSummary?.map_file_name ||
          `${activeProject.bundle_name || activeProject.name}_map.md`,
      }
    : null);

  const traceFrameObj = traceFrameId ? frames.find((fr) => fr.frame_id === traceFrameId) || null : null;

  const effectiveDagInspectionTarget: DagInspectionTarget = dagInspectionTarget || {
    kind: 'node',
    nodeId: selectedNodeId || 'frame_acquire',
  };
  const dagInspectorTileMeta = useMemo(() => {
    if (effectiveDagInspectionTarget.kind === 'connector') {
      const spec = PIPELINE_EDGES.find(
        (e) => e.from === effectiveDagInspectionTarget.from && e.to === effectiveDagInspectionTarget.to
      );
      const fMeta = NODES_METADATA.find((n) => n.id === effectiveDagInspectionTarget.from);
      const tMeta = NODES_METADATA.find((n) => n.id === effectiveDagInspectionTarget.to);
      return {
        title: `DAG Connector · ${spec?.bridgeLabel || spec?.label || `${fMeta?.shortName || effectiveDagInspectionTarget.from} → ${tMeta?.shortName || effectiveDagInspectionTarget.to}`}`,
        badge: 'CONNECTOR',
        accent: spec?.accent || '#22d3ee',
        icon: <Link2 size={12} />,
      };
    }
    const nMeta = NODES_METADATA.find((n) => n.id === effectiveDagInspectionTarget.nodeId);
    const nPlace = NODE_PLACEMENTS.find((p) => p.id === effectiveDagInspectionTarget.nodeId);
    return {
      title: `DAG Node · ${nPlace?.groupCode || 'G'}.${nMeta?.step || '1'} ${nMeta?.shortName || effectiveDagInspectionTarget.nodeId}`,
      badge: `${nPlace?.groupCode || 'NODE'}.${nMeta?.step || '1'}`,
      accent: nMeta?.accentColor || '#38bdf8',
      icon: <GitBranch size={12} />,
    };
  }, [effectiveDagInspectionTarget]);

  const workbenchTiles: WorkbenchTileSpec[] = [
    {
      id: 'platform_master',
      row: 'top',
      title: 'Platform Master Registry',
      accent: '#2dd4bf',
      icon: <Database size={12} />,
      badge: platformMasterConfirmedCount > 0 ? `${platformMasterConfirmedCount.toLocaleString()} ✔` : '7 REPOS',
      content: (
        <PlatformMasterView
          activeProjectId={activeProject?.id}
          activeBundleName={activeProject?.bundle_name || activeProject?.name}
          refreshSignal={platformRefreshSignal}
          onMasterOverrideApplied={() => {
            setPlatformRefreshSignal((n) => n + 1);
            void polling.fetchData();
          }}
        />
      ),
    },
    {
      id: 'dag',
      row: 'top',
      title: 'Comprehensive DAG Flow',
      accent: '#34d399',
      icon: <GitBranch size={12} />,
      badge: isAnyPipelineRunning ? 'RUNNING' : (activePartLabel || 'LIVE'),
      content: centerDagElement,
    },
    {
      id: 'live_cam',
      row: 'top',
      title: inspectorMode === 'single' && activeFrame
        ? `Capture · Pg ${activeFramePageNum}`
        : 'Capture',
      accent: '#10b981',
      icon: <Monitor size={12} />,
      badge: inspectorMode === 'live' ? (isCurrentDeviceConnected ? 'LIVE' : 'IDLE') : `PG ${activeFramePageNum}`,
      headerActions: (
        <button
          type="button"
          className="sw-tile-btn"
          onClick={() => setIsFramesReportOpen(true)}
          title={`Captured Frames Diagnostics Report (${frames.length} frames)`}
          aria-label="Captured Frames Report"
        >
          <Camera size={11} />
        </button>
      ),
      content: activeProject ? (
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
      ),
    },
    {
      id: 'bundle_map',
      row: 'top',
      title: activeBundleMapTarget ? `Bundle Map · ${activeBundleMapTarget.bundleName}` : 'Bundle _map.md',
      accent: '#f59e0b',
      icon: <Layers size={12} />,
      badge: '_map.md',
      content: activeBundleMapTarget ? (
        <BundleMapInspectorWorkspace
          apiBase={API_BASE}
          bundleId={activeBundleMapTarget.bundleId}
          bundleName={activeBundleMapTarget.bundleName}
          mapFileName={activeBundleMapTarget.mapFileName}
          onClose={() => layout.closePane('bundle_map')}
          onSelectPart={(pno, fn, totP) => {
            void lifecycle.handleActivateBundlePart(pno, fn, activeBundleMapTarget.bundleId, activeBundleMapTarget.bundleName, totP);
          }}
        />
      ) : (
        <div className="pullout-empty-state">
          <p>No <code>_map.md</code> bundle index found for the active project yet.</p>
        </div>
      ),
    },
    {
      id: 'ocr_inspector',
      row: 'bottom',
      title: 'OCR Line Inspector',
      accent: '#38bdf8',
      icon: <ScanLine size={12} />,
      badge: `${sortedFrames.length}F · ${(documentData.total_lines || documentData.max_line || 0).toLocaleString()}L`,
      headerActions: (
        <button
          type="button"
          className="sw-tile-btn"
          onClick={() => setIsOcrReportOpen(true)}
          title="Open OCR Diagnostics & Quality Report"
          aria-label="OCR Diagnostics Report"
        >
          <FileBarChart2 size={11} />
        </button>
      ),
      content: (
        <OcrLineInspectorWorkspace
          apiBase={API_BASE}
          projectId={activeProject?.id}
          isActive={layout.visiblePanes.ocr_inspector}
          compactMode={true}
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
          onOpenTrace={handleOpenTraceTile}
          onDeleteFrame={frameActions.handleDeleteFrame}
          onDocumentUpdated={polling.fetchData}
          initialTarget={pendingInspectorTarget}
          onClearInitialTarget={handleClearInspectorTarget}
          onJumpToAnalyzer={handleJumpToAnalyzerStable}
          syncedLineSelection={syncedLineSelection}
          onLineSelectionChange={handleCrossSurfaceLineSyncStable}
        />
      ),
    },
    {
      id: 'analyzer_sandbox',
      row: 'bottom',
      title: 'Analyzer & Sandbox IDE',
      accent: '#c084fc',
      icon: <Code2 size={12} />,
      badge: liveAnalyzerScores ? `${Math.round(liveAnalyzerScores.correction_score_pct)}% AST` : 'IDE',
      content: (
        <AnalyzerSandboxWorkspace
          apiBase={API_BASE}
          projectId={activeProject?.id}
          isActive={layout.visiblePanes.analyzer_sandbox}
          compactMode={true}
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
            handleOpenFileAuditTile(syntheticEntry, activeProject?.id, activeProject?.part_number);
          }}
          syncedLineSelection={syncedLineSelection}
          onLineSelectionChange={handleCrossSurfaceLineSyncStable}
        />
      ),
    },
    {
      id: 'verified_lines',
      row: 'bottom',
      title: `Verified Lines (${documentData.total_lines.toLocaleString()})`,
      accent: '#22d3ee',
      icon: <Terminal size={12} />,
      badge: `${documentData.issue_count} ISSUES`,
      content: activeProject ? (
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
      ) : (
        <div className="pullout-empty-state">
          <p>Select or start a project to view reconstructed document lines.</p>
        </div>
      ),
    },
    {
      id: 'file_audit',
      row: 'bottom',
      title: inspectedFileAudit
        ? `File Audit · ${inspectedFileAudit.entry.short_name || inspectedFileAudit.entry.path}`
        : 'File Audit & Source PNG Proof',
      accent: '#34d399',
      icon: <FileCheck2 size={12} />,
      badge: inspectedFileAudit
        ? (inspectedFileAudit.entry.verification_status === 'matched' ? '100% ✔' : String(inspectedFileAudit.entry.verification_status || 'AUDIT').toUpperCase())
        : 'AUDIT',
      content: inspectedFileAudit ? (
        <FileAuditSideSheetContent
          apiBase={API_BASE}
          entry={inspectedFileAudit.entry}
          projectId={inspectedFileAudit.projectId}
          partNumber={inspectedFileAudit.partNumber}
          frames={sortedFrames}
          onOpenInAnalyzer={() => {
            handleOpenSidebarFileInAnalyzer(
              inspectedFileAudit.entry,
              inspectedFileAudit.projectId,
              inspectedFileAudit.partNumber
            );
          }}
          onInspectFrame={(fid, lineNum) => {
            handleInspectSourceGutterStable(
              fid,
              lineNum,
              inspectedFileAudit.entry.normalized_path || inspectedFileAudit.entry.path
            );
          }}
        />
      ) : (
        <div className="pullout-empty-state" data-testid="file-audit-empty-state">
          <p>Click any file inside a project part in the Left Explorer to inspect its source PNGs, exact line/byte counts, and <code>_map.md</code> attributes.</p>
        </div>
      ),
    },
    {
      id: 'frame_trace',
      row: 'bottom',
      title: traceFrameObj ? `Capture Trace · Pg ${traceFrameObj.page_index}` : 'Frame Capture Trace',
      accent: '#a78bfa',
      icon: <Keyboard size={12} />,
      badge: traceFrameId ? traceFrameId.slice(0, 8) : 'TRACE',
      content: traceFrameObj ? (
        <FrameTracePanel
          frame={traceFrameObj}
          eventsLog={eventsLog}
          embedded={true}
          onClose={() => { setTraceFrameId(null); layout.closePane('frame_trace'); }}
        />
      ) : (
        <div className="pullout-empty-state">
          <p>Click the Trace icon on any frame to inspect its capture &amp; OCR event timeline.</p>
        </div>
      ),
    },
    {
      id: 'dag_inspector',
      row: 'right',
      title: dagInspectorTileMeta.title,
      accent: dagInspectorTileMeta.accent,
      icon: dagInspectorTileMeta.icon,
      badge: dagInspectorTileMeta.badge,
      content: (
        <DagRightInspectorWorkspace
          apiBase={API_BASE}
          target={effectiveDagInspectionTarget}
          dagStatus={latestDagStatus}
          activeProjectId={dagTargetProject?.id}
          activeProject={dagTargetProject}
          activeDeviceSerial={deviceInfo?.active_serial}
          targetTotalLines={dagTargetProject?.target_total_lines || telemetry.target_total_lines || 0}
          desktopKeyboardProhibited={desktopKeyboardProhibited}
          onToggleProhibitKeyboard={deviceActions.handleToggleProhibitKeyboard}
          eventsLog={eventsLog}
          onSelectTarget={handleInspectDagTarget}
          onClose={() => layout.closePane('dag_inspector')}
          onRefresh={polling.fetchData}
          onOpenLiveViewport={() => { setInspectorMode('live'); layout.openPane('live_cam'); }}
          onOpenVerifiedLines={() => layout.openPane('verified_lines')}
          onOpenAnalyzerSurface={(viewMode = 'bridge') => { setPendingAnalyzerTarget({ viewMode }); layout.openPane('analyzer_sandbox'); }}
          onOpenBundleMap={
            activeBundleMapTarget
              ? () => handleOpenBundleMapTile(activeBundleMapTarget)
              : undefined
          }
        />
      ),
    },
  ];

  return (
    <div className="studio-root" data-testid="rehydrate-studio">
      <StudioNavbar
        apiBase={API_BASE}
        projectImportInputRef={projectImportInputRef}
        onImportProjectFile={(f) => { void lifecycle.handleImportProject(f); }}
        isCurrentDeviceConnected={isCurrentDeviceConnected}
        visiblePanes={layout.visiblePanes}
        soloPaneId={layout.soloPaneId}
        onTogglePane={layout.togglePane}
        onResetLayout={layout.resetSimultaneousLayout}
        activeProjectName={activeProject?.bundle_name || activeProject?.name}
        activePartLabel={activePartLabel}
        verifiedFilesCount={verifiedFilesCount}
        totalFilesCount={totalFilesCount}
        isCaptureLoopRunning={isCaptureLoopRunning}
        isAnyPipelineRunning={isAnyPipelineRunning}
        isScanHaltedOrPaused={lifecycle.isScanHaltedOrPaused}
        canResumePipeline={canResumePipeline}
        pipelineActionMode={pipelineActionMode}
        onChangePipelineActionMode={setPipelineActionMode}
        onAbortScan={() => { void lifecycle.handleAbortScan({ detachProject: true }); }}
        runningGroupCodes={lifecycle.runningDagGroupCodes}
        platformMasterConfirmedCount={platformMasterConfirmedCount}
        framesCount={frames.length}
        liveAnalyzerScores={liveAnalyzerScores}
        headlessMode={headlessMode}
        onToggleHeadlessMode={() => { void lifecycle.handleToggleHeadlessMode(); }}
        globalCurrentLine={globalCurrentLine}
        globalTargetLines={globalTargetLines}
        globalPercent={globalPercent}
        wsConnected={wsConnected}
        latencyMs={polling.latencyMs}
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
        onOpenArchitectureDashboard={() => setShowArchDashboardModal(true)}
        onOpenMapAtTarget={handleOpenMapAtTarget}
        onOpenPartAtLine={(tgt) => { void handleOpenPartAtLine(tgt); }}
      />

      <BackendStatusBanners
        backendConnected={polling.backendConnected}
        connectionBannerKind={polling.connectionBannerKind}
        backendSupervisorStatus={polling.backendSupervisorStatus}
        backendUnreachableReason={polling.backendUnreachableReason}
        connectionSync={polling.connectionSync}
        onRetryNow={() => { polling.triggerRetryNow(); }}
      />

      {uriResume.deferredViteReload && !uriResume.unloadPrompt && (
        <div
          className="deferred-vite-reload-banner"
          data-testid="deferred-vite-reload-banner"
          role="status"
        >
          <span>{uriResume.deferredViteReload.detail}</span>
          <div className="deferred-vite-reload-actions">
            <button
              type="button"
              className="deferred-vite-reload-btn"
              data-testid="deferred-vite-reload-now-btn"
              onClick={() => uriResume.requestSafeReload(uriResume.deferredViteReload?.detail)}
            >
              <span>Review &amp; Reload</span>
            </button>
            <button
              type="button"
              className="uri-resume-banner-close"
              onClick={uriResume.dismissDeferredViteReload}
              aria-label="Dismiss deferred reload notice"
            >
              <X size={12} />
            </button>
          </div>
        </div>
      )}

      {uriResume.resumeStatusBanner && (
        <div
          className={`uri-resume-status-banner ${uriResume.resumeStatusBanner.kind}`}
          data-testid="uri-resume-status-banner"
          role="status"
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0 }}>
            <Link2 size={13} />
            <span>{uriResume.resumeStatusBanner.message}</span>
          </div>
          <button
            type="button"
            className="uri-resume-banner-close"
            onClick={uriResume.dismissResumeStatusBanner}
            aria-label="Dismiss resume notification"
          >
            <X size={12} />
          </button>
        </div>
      )}

      {lifecycle.isAnalyzingDuringCapture && (
        <div
          className="analyzing-during-capture-banner"
          data-testid="analyzing-during-capture-banner"
          role="status"
        >
          <div className="analyzing-banner-left">
            <span className="analyzing-banner-pill capturing">
              <span className="analyzing-live-dot" />
              <span>CAPTURING</span>
            </span>
            <strong className="analyzing-banner-proj" data-testid="analyzing-banner-capturing-name">
              {capturingProject?.bundle_name || capturingProject?.name || lifecycle.capturingProjectId || 'Active Project'}
            </strong>
            <span className="analyzing-banner-sep">·</span>
            <span className="analyzing-banner-pill analyzing">ANALYZING (READ-ONLY)</span>
            <strong className="analyzing-banner-proj" data-testid="analyzing-banner-analyzing-name">
              {activeProject?.part_file_name || activeProject?.name || lifecycle.analyzingProjectId}
            </strong>
            <span className="analyzing-banner-note">
              DAG &amp; Capture continue uninterrupted while you browse and analyze.
            </span>
          </div>
          <button
            type="button"
            className="analyzing-banner-return-btn"
            data-testid="return-to-capturing-btn"
            onClick={() => { void lifecycle.handleReturnToCapturingProject(); }}
          >
            Return to Capturing
          </button>
        </div>
      )}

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
            {!layout.visiblePanes.analyzer_sandbox && (
              <button
                type="button"
                className="btn btn-sm btn-primary"
                onClick={() => {
                  setPendingAnalyzerTarget({ viewMode: 'bridge', projectId: reproductionReadyBanner.projectId || undefined });
                  layout.openPane('analyzer_sandbox');
                }}
                style={{ padding: '2px 9px', fontSize: '11px' }}
              >
                <Code2 size={11} />
                <span>View Verified Files</span>
              </button>
            )}
            {!layout.visiblePanes.ocr_inspector && (
              <button
                type="button"
                className="btn btn-sm btn-outline"
                onClick={() => {
                  layout.openPane('ocr_inspector');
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

      <div className="studio-body simultaneous-body" data-testid="studio-three-pane-body">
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
        ) : (
          <SimultaneousWorkbench
            layout={layout}
            explorerContent={projectsSidebarElement}
            tiles={workbenchTiles}
            leftSlideoutDrawer={
              mapSlideoutState?.open ? (
                <MapOcrSlideoutDrawer
                  apiBase={API_BASE}
                  bundleId={mapSlideoutState.bundleId}
                  bundleName={mapSlideoutState.bundleName}
                  mapFileName={mapSlideoutState.mapFileName}
                  artifact={mapArtifactsByBundle[mapSlideoutState.bundleId] || null}
                  selectedFrameIndex={mapSlideoutState.frameIndex}
                  targetPageIndex={mapSlideoutState.targetPageIndex}
                  targetLineNumber={mapSlideoutState.targetLineNumber}
                  navigationNonce={mapSlideoutState.navigationNonce}
                  viewMode={mapSlideoutState.viewMode}
                  leftOffsetPx={layout.visiblePanes.explorer ? layout.framesPanelWidth + 6 : 0}
                  onChangeFrameIndex={(nextIdx) => {
                    setMapSlideoutState((prev) => (prev ? { ...prev, frameIndex: nextIdx } : prev));
                  }}
                  onChangeViewMode={(nextMode) => {
                    setMapSlideoutState((prev) => (prev ? { ...prev, viewMode: nextMode } : prev));
                  }}
                  onArtifactChange={handleMapArtifactChange}
                  onClose={handleCloseMapDrawer}
                />
              ) : partFrameSlideoutState?.open ? (
                <PartFrameOcrSlideoutDrawer
                  apiBase={API_BASE}
                  projectId={partFrameSlideoutState.projectId}
                  partNumber={partFrameSlideoutState.partNumber}
                  partFileName={partFrameSlideoutState.partFileName}
                  fileEntry={partFrameSlideoutState.fileEntry}
                  frames={partFrameSlideoutState.frames}
                  selectedFrameIndex={partFrameSlideoutState.frameIndex}
                  targetLineNumber={partFrameSlideoutState.targetLineNumber}
                  navigationNonce={partFrameSlideoutState.navigationNonce}
                  viewMode={partFrameSlideoutState.viewMode}
                  leftOffsetPx={layout.visiblePanes.explorer ? layout.framesPanelWidth + 6 : 0}
                  totalProjectLines={documentData.total_lines || activeProject?.total_lines || 0}
                  reprocessingFrameId={frameActions.reprocessingFrameId}
                  deletingFrameId={frameActions.deletingFrameId}
                  onChangeFrameIndex={(nextIdx) => {
                    const curDrawer = partFrameSlideoutState;
                    if (!curDrawer) return;
                    const clamped = Math.max(0, Math.min(nextIdx, Math.max(0, curDrawer.frames.length - 1)));
                    const nextFrame = curDrawer.frames[clamped];
                    setPartFrameSlideoutState((prev) => (prev ? { ...prev, frameIndex: clamped } : prev));
                    if (nextFrame && curDrawer.projectId && curDrawer.projectId === activeProjectRef.current?.id) {
                      setSelectedFrameId(nextFrame.frame_id);
                      setOcrInspectImageId(nextFrame.frame_id);
                    }
                  }}
                  onChangeViewMode={(nextMode) => {
                    setPartFrameSlideoutState((prev) => (prev ? { ...prev, viewMode: nextMode } : prev));
                  }}
                  onClose={handleClosePartFrameDrawer}
                  onOpenFullOcrTab={(frame, lineNumber) => {
                    setSelectedFrameId(frame.frame_id);
                    setOcrInspectImageId(frame.frame_id);
                    setInspectorMode('single');
                    setPendingInspectorTarget({ frameId: frame.frame_id, lineNumber: lineNumber || frame.top_line || 1 });
                    setPartFrameSlideoutState(null);
                    layout.openPane('ocr_inspector');
                  }}
                  onJumpToAnalyzer={(target) => {
                    setPendingAnalyzerTarget(target);
                    layout.openPane('analyzer_sandbox');
                  }}
                  onOpenTrace={handleOpenTraceTile}
                  onReprocessFrame={frameActions.handleReprocessFrame}
                  onDeleteFrame={frameActions.handleDeleteFrame}
                  onDocumentUpdated={polling.fetchData}
                />
              ) : null
            }
          />
        )}
      </div>

      {frameActions.editingLine && (
        <Modal title={`Edit Line #${frameActions.editingLine.line_number}`} onClose={() => frameActions.setEditingLine(null)} onConfirm={frameActions.handleSaveLineEdit} confirmText="Save Line">
          <label style={{ fontSize: '11px', color: '#8b949e', fontFamily: 'monospace' }}>LINE TEXT (VERBATIM):</label>
          <textarea rows={4} style={{ width: '100%', background: '#0a0d12', border: '1px solid #30363d', borderRadius: '6px', padding: '10px', color: '#fff', fontFamily: 'monospace', fontSize: '12px' }} value={frameActions.editText} onChange={(e) => frameActions.setEditText(e.target.value)} />
        </Modal>
      )}

      <ArchitectureDashboardModal
        isOpen={showArchDashboardModal}
        apiBase={API_BASE}
        hideOnStartup={hideArchDashboardOnStartup}
        onChangeHideOnStartup={(hide) => {
          setHideArchDashboardOnStartup(hide);
          writeHideArchDashboardOnLaunch(hide);
        }}
        onClose={() => setShowArchDashboardModal(false)}
      />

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
        hideMinimizedBar={true}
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

      <UnloadProtectionModal
        prompt={uriResume.unloadPrompt}
        context={unloadActivityContext}
        onStay={uriResume.handleStayOnPage}
        onConfirmUnload={uriResume.handleConfirmUnload}
      />

      {uriResume.resumePrompt && (
        <Modal
          isOpen={true}
          variant="warning"
          width="580px"
          title={
            uriResume.resumePrompt.mismatch_reason === 'different_line'
              ? 'Continue from Teams Editor Position?'
              : 'Switch to Opened Teams Markdown File?'
          }
          subtitle="Desktop Teams Markdown editor differs from the URL resume position"
          confirmText={
            uriResume.resumePrompt.desktop_detected?.is_map_file
              ? 'Switch to Opened Map File'
              : `Switch & Continue at Line ${(uriResume.resumePrompt.recommended_resume_line || uriResume.resumePrompt.desktop_detected?.first_line || 1).toLocaleString()}`
          }
          cancelText="Keep URL Project (View Only)"
          loading={uriResume.isResolvingResumeAction}
          autoFocus="confirm"
          onConfirm={() => { void uriResume.handleConfirmSwitchToDesktop(); }}
          onClose={() => { void uriResume.handleKeepUriProjectOnly(); }}
        >
          <div className="uri-resume-modal-body" data-testid="uri-resume-mismatch-modal">
            <p className="uri-resume-modal-summary">{uriResume.resumePrompt.mismatch_summary}</p>
            <div className="uri-resume-compare-grid">
              <div className="uri-resume-compare-card url-side">
                <div className="uri-resume-card-eyebrow">
                  <Link2 size={11} />
                  <span>URL / Left-Off Position</span>
                </div>
                <div className="uri-resume-card-title">
                  {uriResume.resumePrompt.uri_target?.part_file_name ||
                    uriResume.resumePrompt.uri_target?.project_name ||
                    'Current URL Project'}
                </div>
                <div className="uri-resume-card-meta">
                  <span>
                    Part {uriResume.resumePrompt.uri_target?.part_number || 1}
                    {uriResume.resumePrompt.uri_target?.total_parts
                      ? ` / ${uriResume.resumePrompt.uri_target.total_parts}`
                      : ''}
                  </span>
                  <span>
                    Line {(uriResume.resumePrompt.uri_target?.line_number || 0).toLocaleString()}
                  </span>
                </div>
              </div>

              <div className="uri-resume-compare-card desktop-side">
                <div className="uri-resume-card-eyebrow">
                  <Monitor size={11} />
                  <span>Desktop Teams Editor (Live)</span>
                </div>
                <div className="uri-resume-card-title">
                  {uriResume.resumePrompt.desktop_detected?.file_name ||
                    uriResume.resumePrompt.desktop_detected?.project_name ||
                    'Opened Markdown File'}
                </div>
                <div className="uri-resume-card-meta">
                  <span>
                    Part {uriResume.resumePrompt.desktop_detected?.part_number || 1}
                    {uriResume.resumePrompt.desktop_detected?.total_parts
                      ? ` / ${uriResume.resumePrompt.desktop_detected.total_parts}`
                      : ''}
                  </span>
                  <span>
                    Lines {(uriResume.resumePrompt.desktop_detected?.first_line || 0).toLocaleString()}–
                    {(uriResume.resumePrompt.desktop_detected?.last_line || 0).toLocaleString()}
                  </span>
                </div>
                <div className="uri-resume-card-badge-row">
                  <span
                    className={`uri-resume-match-pill ${
                      uriResume.resumePrompt.desktop_detected?.matched_existing_project ? 'matched' : 'new-part'
                    }`}
                  >
                    {uriResume.resumePrompt.desktop_detected?.matched_existing_project
                      ? 'Matched Existing Project'
                      : uriResume.resumePrompt.desktop_detected?.matched_existing_bundle
                        ? 'Will Activate Bundle Part'
                        : 'New Markdown Document'}
                  </span>
                </div>
              </div>
            </div>
            <p className="uri-resume-modal-hint">
              Choosing <strong>Switch &amp; Continue</strong> activates the opened project/part and aligns capture directly
              with the Teams Markdown editor viewport without scrolling away.
            </p>
          </div>
        </Modal>
      )}
    </div>
  );
}

export default function App() {
  return <AppContent />;
}
