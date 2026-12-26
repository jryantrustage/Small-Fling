import { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { Maximize2, Smartphone } from 'lucide-react';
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
import { ProjectsSidebarPanel } from './components/sidebar/ProjectsSidebarPanel';
import { BundleMapInspectorWorkspace } from './components/map/BundleMapInspectorWorkspace';
import { AlignmentDiagnosticsModal } from './components/AlignmentDiagnosticsModal';
import { DeviceStudioDrawer } from './components/DeviceStudioDrawer';
import { FrameTracePanel } from './components/FrameTracePanel';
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

  // Workspace mode, keep-alive, inspector & modal state
  const [workspaceMode, setWorkspaceMode] = useState<WorkspaceMode>('capture_dag');
  const [visitedWorkspaces, setVisitedWorkspaces] = useState({ ocr_inspector: false, analyzer_sandbox: false });
  const [pendingInspectorTarget, setPendingInspectorTarget] = useState<CrossSurfaceInspectorTarget | null>(null);
  const [pendingAnalyzerTarget, setPendingAnalyzerTarget] = useState<CrossSurfaceAnalyzerTarget | null>(null);
  const [syncedLineSelection, setSyncedLineSelection] = useState<CrossSurfaceLineSync | null>(null);
  const [liveAnalyzerScores, setLiveAnalyzerScores] = useState<OcrAndCorrectionScores | null>(null);
  const [showProjectDropdown, setShowProjectDropdown] = useState(false);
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
  const [settingsTab, setSettingsTab] = useState<StudioSettingsTab>('pipeline');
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
  const lastCapturedLine = lastCaptured?.bottom_line || telemetry?.current_bottom_line || 0;
  const devLines = lastCapturedLine > 0
    ? lastCapturedLine
    : telemetry?.capture_telemetry?.active_dpi
      ? Math.max(20, Math.round(49 * (160 / telemetry.capture_telemetry.active_dpi)))
      : (deviceInfo?.profile?.lines_per_page || (deviceModel === 'pixel_8' ? 40 : 49));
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

  const handleOpenInlineOcrInspector = (imageId?: string) => {
    if (imageId) {
      setOcrInspectImageId(imageId);
      if (imageId !== 'dag_node3_capture_temp') setSelectedFrameId(imageId);
    } else if (selectedFrameId) {
      setOcrInspectImageId(selectedFrameId);
    }
    setInspectorMode('ocr_inspect');
    layout.setInspectorMaximized(false);
    layout.setShowStudioDrawer(false);
    layout.setLinesMinimized(true);
    layout.setDagMinimized(true);
  };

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

  const { setShowStudioDrawer } = layout;
  const handleJumpToAnalyzerStable = useCallback((target: CrossSurfaceAnalyzerTarget) => {
    setPendingAnalyzerTarget(target);
    setWorkspaceMode('analyzer_sandbox');
    setShowStudioDrawer(false);
  }, [setShowStudioDrawer]);

  const handleInspectSourceGutterStable = useCallback((frameId: string, lineNumber: number, sourceLabel?: string) => {
    if (frameId) setSelectedFrameId(frameId);
    setPendingInspectorTarget({ frameId, lineNumber, sourceLabel });
    lineSyncSeqRef.current += 1;
    setSyncedLineSelection({ seq: lineSyncSeqRef.current, source: 'analyzer_reproduced_md', frameId: frameId || undefined, gutterLine: lineNumber });
    setWorkspaceMode('ocr_inspector');
    setShowStudioDrawer(false);
  }, [setShowStudioDrawer]);

  const handleOpenSidebarFileInAnalyzer = (entry: CodescanIndexEntry, partProjectId?: string, partNumber?: number) => {
    lifecycle.setSelectedBundleMap(null);
    layout.setShowStudioDrawer(false);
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

  return (
    <div className="studio-root" data-testid="matrix-capture-studio">
      <StudioNavbar
        apiBase={API_BASE}
        projectImportInputRef={projectImportInputRef}
        onImportProjectFile={(f) => { void lifecycle.handleImportProject(f); }}
        deviceModel={deviceModel}
        devLines={devLines}
        isCurrentDeviceConnected={isCurrentDeviceConnected}
        disableDeviceFallback={disableDeviceFallback}
        lockDeviceInput={hid.lockDeviceInput}
        onToggleDeviceDrawer={() => layout.handleToggleStudio('device')}
        workspaceMode={workspaceMode}
        onSelectWorkspaceMode={(mode) => {
          lifecycle.setSelectedBundleMap(null);
          setWorkspaceMode(mode);
          if (mode !== 'capture_dag') layout.setShowStudioDrawer(false);
        }}
        onClickOcrConnector={() => { lifecycle.setSelectedBundleMap(null); setWorkspaceMode('ocr_inspector'); layout.setShowStudioDrawer(false); }}
        onClickAnalyzerConnector={() => {
          lifecycle.setSelectedBundleMap(null);
          setPendingAnalyzerTarget({ viewMode: liveAnalyzerScores ? 'diff' : 'editor' });
          setWorkspaceMode('analyzer_sandbox');
          layout.setShowStudioDrawer(false);
        }}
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
            void lifecycle.handleAutoCreateProjectAndRunFullDag();
          } else if (canResumePipeline && pipelineActionMode === 'resume') {
            void lifecycle.handleStartStopCaptureLoop(true, { forceFreshRun: false });
          } else {
            void lifecycle.handleStartStopCaptureLoop(true, { forceFreshRun: true });
          }
        }}
        onOpenSettings={() => setShowConfigModal(true)}
      />

      <FlowDag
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
        onSelectNodeId={(nid) => { setSelectedNodeId(nid); if (nid === 'sandbox_ide') setWorkspaceMode('analyzer_sandbox'); }}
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
        isMinimized={layout.dagMinimized}
        onToggleMinimize={() => layout.setDagMinimized((p) => !p)}
        desktopKeyboardProhibited={desktopKeyboardProhibited}
        onToggleProhibitKeyboard={deviceActions.handleToggleProhibitKeyboard}
        desktopModeEnabled={desktopModeEnabled}
        onToggleDesktopMode={deviceActions.handleToggleDesktopMode}
        desktopVerification={desktopVerification}
        onOpenHeadlessTelemetry={() => setIsHeadlessTelemetryOpen(true)}
        onOpenAnalyzerSurface={(viewMode = 'diff') => { setPendingAnalyzerTarget({ viewMode }); setWorkspaceMode('analyzer_sandbox'); layout.setShowStudioDrawer(false); }}
        onOpenOcrInspector={() => { lifecycle.setSelectedBundleMap(null); setWorkspaceMode('ocr_inspector'); layout.setShowStudioDrawer(false); }}
        onOpenBundleMap={(bundleId, bundleName, mapFileName) => { lifecycle.setSelectedBundleMap({ bundleId, bundleName, mapFileName: mapFileName || `${bundleName}_map.md` }); layout.setShowStudioDrawer(false); }}
      />

      <BackendStatusBanners
        backendConnected={polling.backendConnected}
        connectionBannerKind={polling.connectionBannerKind}
        backendSupervisorStatus={polling.backendSupervisorStatus}
        backendUnreachableReason={polling.backendUnreachableReason}
        onRetryNow={() => { void polling.fetchData(); wsReconnectNowRef.current?.(); }}
      />

      <div className="studio-body">
        {showProjectDropdown ? (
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
            onCollapseSidebar={() => setShowProjectDropdown(false)}
            onOpenNewProject={() => { void lifecycle.handleAutoCreateProjectAndRunFullDag(); }}
            onTriggerImport={() => projectImportInputRef.current?.click()}
            onBundleDetect={() => { void lifecycle.handlePredetermineFolderBundle(false); }}
            onToggleAutoChain={lifecycle.handleToggleAutoChainMultipart}
            onToggleBundleExpanded={lifecycle.toggleBundleExpanded}
            onTogglePartExpanded={lifecycle.togglePartExpanded}
            onSelectBundleMap={(sel) => { lifecycle.setSelectedBundleMap(sel); layout.setShowStudioDrawer(false); }}
            onActivateBundlePart={lifecycle.handleActivateBundlePart}
            onSwitchProject={lifecycle.handleSwitchProject}
            onExportMarkdown={lifecycle.handleExportMarkdown}
            onExportBundleMarkdown={lifecycle.handleExportBundleMarkdown}
            onExportProject={lifecycle.handleExportProject}
            onExportBundle={lifecycle.handleExportBundle}
            onDeleteProject={lifecycle.handleDeleteProject}
            onDeleteBundle={lifecycle.handleDeleteBundle}
            onDeleteAllSessionProjects={lifecycle.handleDeleteAllSessionProjects}
            onVerifyPartCodescanIndex={lifecycle.handleVerifyPartCodescanIndex}
            onToggleSkipFile={lifecycle.handleToggleSkipFile}
            onSelectFile={(entry, partProjectId) => {
              lifecycle.setSelectedBundleMap(null);
              const pid = partProjectId || activeProjectRef.current?.id;
              if (pid) void lifecycle.handleLoadPartFileValidationDetails(pid, entry);
              if (entry.start_line > 0) {
                setSelectedLineNumbers(new Set([entry.start_line]));
                handleCrossSurfaceLineSyncStable({ source: 'ocr_inspector', gutterLine: entry.start_line });
              }
            }}
            onOpenFileInAnalyzer={handleOpenSidebarFileInAnalyzer}
            doesMultipartMatchBundleUI={boundDoesMultipartMatchBundleUI}
            normalizeBundleStemUI={normalizeBundleStemUI}
            bundleStemsMatchUI={bundleStemsMatchUI}
            stripTechStackSuffixUI={stripTechStackSuffixUI}
          />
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
        )}

        {lifecycle.selectedBundleMap && (
          <BundleMapInspectorWorkspace
            apiBase={API_BASE}
            bundleId={lifecycle.selectedBundleMap.bundleId}
            bundleName={lifecycle.selectedBundleMap.bundleName}
            mapFileName={lifecycle.selectedBundleMap.mapFileName}
            onClose={() => lifecycle.setSelectedBundleMap(null)}
            onSelectPart={(pno, fn, totP) => {
              const bmap = lifecycle.selectedBundleMap!;
              lifecycle.setSelectedBundleMap(null);
              void lifecycle.handleActivateBundlePart(pno, fn, bmap.bundleId, bmap.bundleName, totP);
            }}
          />
        )}

        {(visitedWorkspaces.ocr_inspector || workspaceMode === 'ocr_inspector') && (
          <div style={{ display: !lifecycle.selectedBundleMap && workspaceMode === 'ocr_inspector' ? 'flex' : 'none', flex: 1, minWidth: 0, minHeight: 0, height: '100%', overflow: 'hidden' }} data-testid="workspace-keepalive-ocr-inspector">
            <OcrLineInspectorWorkspace
              apiBase={API_BASE}
              projectId={activeProject?.id}
              isActive={workspaceMode === 'ocr_inspector'}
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
              onOpenTrace={(fid, e) => { e.stopPropagation(); setSelectedFrameId(fid); setTraceFrameId(fid); }}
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

        {(visitedWorkspaces.analyzer_sandbox || workspaceMode === 'analyzer_sandbox') && (
          <div style={{ display: !lifecycle.selectedBundleMap && workspaceMode === 'analyzer_sandbox' ? 'flex' : 'none', flex: 1, minWidth: 0, minHeight: 0, height: '100%', overflow: 'hidden' }} data-testid="workspace-keepalive-analyzer-sandbox">
            <AnalyzerSandboxWorkspace
              apiBase={API_BASE}
              projectId={activeProject?.id}
              isActive={workspaceMode === 'analyzer_sandbox'}
              onDocumentUpdated={polling.fetchData}
              initialTarget={pendingAnalyzerTarget}
              onClearInitialTarget={handleClearAnalyzerTarget}
              onScoresUpdated={handleScoresUpdatedStable}
              onInspectSourceGutter={handleInspectSourceGutterStable}
              syncedLineSelection={syncedLineSelection}
              onLineSelectionChange={handleCrossSurfaceLineSyncStable}
            />
          </div>
        )}

        <div style={{ display: !lifecycle.selectedBundleMap && workspaceMode === 'capture_dag' ? 'flex' : 'none', flexDirection: 'row', flex: 1, minWidth: 0, minHeight: 0, height: '100%', overflow: 'hidden' }} data-testid="workspace-keepalive-capture-dag">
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
              onAutoCreateProject={() => { void lifecycle.handleAutoCreateProjectAndRunFullDag({ headlessMode: true }); }}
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
              isWorkspaceActive={workspaceMode === 'capture_dag'}
              backendConnected={polling.backendConnected}
              streamKey={streamKey}
              onRefreshStream={() => setStreamKey(Date.now())}
              onStreamActivity={resetInspectorAgoTimer}
              inspectorAgoSec={inspectorAgoSec}
              devDisplayName={devDisplayName}
              deviceInfo={deviceInfo}
              devicePinInput={deviceActions.devicePinInput}
              alignmentData={alignmentData}
              telemetry={telemetry}
              multipartState={multipartState}
              headlessMode={headlessMode}
              headlessTelemetry={headlessTelemetry}
              onToggleHeadlessMode={() => { void lifecycle.handleToggleHeadlessMode(); }}
              onOpenHeadlessTelemetry={() => setIsHeadlessTelemetryOpen(true)}
              frames={frames}
              sortedFrames={sortedFrames}
              liveMapFrames={scopedLiveMapFrames}
              liveMapMeta={liveMapMeta && liveMapMeta.bundleId === activeBundleId ? liveMapMeta : null}
              isDagP0Active={lifecycle.isDagP0Active || activeMapIsCapturing}
              onOpenActiveBundleMap={() => {
                if (!activeBundleId) return;
                lifecycle.setSelectedBundleMap({
                  bundleId: activeBundleId,
                  bundleName: activeProject.bundle_name || activeProject.name || activeBundleId,
                  mapFileName:
                    (liveMapMeta && liveMapMeta.bundleId === activeBundleId ? liveMapMeta.mapFileName : '') ||
                    activeBundleMapSummary?.map_file_name ||
                    `${activeProject.bundle_name || activeProject.name}_map.md`,
                });
                layout.setShowStudioDrawer(false);
              }}
              activeFrame={activeFrame}
              activeFramePageNum={activeFramePageNum}
              effectiveSelectedFrameId={effectiveSelectedFrameId}
              selectedFrameIds={selectedFrameIds}
              selectedLineNumbers={selectedLineNumbers}
              sequentialRescanStatus={sequentialRescanStatus}
              onOpenFramesReport={() => setIsFramesReportOpen(true)}
              onSelectFrame={(f) => {
                setSelectedFrameId(f.frame_id);
                setOcrInspectImageId(f.frame_id);
                if (inspectorMode === 'live') setInspectorMode('single');
                layout.setInspectorMaximized(false);
                layout.setFramesMinimized(false);
              }}
              onDoubleClickFrame={(f, e) => { e.stopPropagation(); handleOpenInlineOcrInspector(f.frame_id); }}
              onOpenTrace={(fid, e) => { e.stopPropagation(); setSelectedFrameId(fid); setTraceFrameId(fid); }}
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
              onAutoCreateProject={() => { void lifecycle.handleAutoCreateProjectAndRunFullDag(); }}
              projects={projects}
              deletingProjectId={lifecycle.deletingProjectId}
              onSwitchProject={(id) => { void lifecycle.handleSwitchProject(id); }}
              onExportMarkdown={(id, name) => { void lifecycle.handleExportMarkdown(id, name); }}
              onExportProject={(id, name) => { void lifecycle.handleExportProject(id, name); }}
              onDeleteProject={(id, name) => { void lifecycle.handleDeleteProject(id, name); }}
              onToggleHeadlessMode={() => { void lifecycle.handleToggleHeadlessMode(); }}
              onRefreshStream={() => setStreamKey(Date.now())}
            />
          )}
        </div>

        {layout.showStudioDrawer && (
          layout.studioMinimized ? (
            <aside className="window-minimized-rail" onClick={() => layout.setStudioMinimized(false)} title="Click to restore Device Studio panel" style={{ borderLeft: '1px solid var(--border-color)', borderRight: 'none' }}>
              <Smartphone size={14} color="#58a6ff" />
              <span className="minimized-rail-label">DEVICE STUDIO ({deviceModel === 'pixel_8' ? 'PIXEL 8' : 'PIXEL 10'})</span>
              <Maximize2 size={12} style={{ marginTop: 'auto' }} />
            </aside>
          ) : (
            <>
              {!layout.studioMaximized && (
                <div className={`panel-resizer ${layout.isDraggingStudio ? 'dragging' : ''} ${layout.armedSplitter === 'studio' ? 'hover-armed' : ''}`} onMouseEnter={() => layout.handleSplitterMouseEnter('studio')} onMouseLeave={layout.handleSplitterMouseLeave} onMouseDown={layout.handleStudioResizer} title="Drag to resize Device Studio window">
                  <div className="panel-resizer-line" />
                  <div className="panel-resizer-pill" onMouseDown={layout.handleStudioResizer} />
                </div>
              )}
              <section className={`device-studio-panel ${layout.studioMaximized ? 'maximized' : ''}`} style={!layout.studioMaximized ? { width: `${layout.studioPanelWidth}px`, flexShrink: 0 } : undefined}>
                <DeviceStudioDrawer
                  isOpen={layout.showStudioDrawer}
                  onClose={layout.handleCloseStudio}
                  isIntegrated={true}
                  isMinimized={layout.studioMinimized}
                  onToggleMinimize={() => layout.setStudioMinimized((p) => !p)}
                  isMaximized={layout.studioMaximized}
                  onToggleMaximize={() => layout.setStudioMaximized((p) => !p)}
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
                  onOpenAlignmentModal={() => setShowAlignmentModal(true)}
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
              </section>
            </>
          )
        )}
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
        onInspectLiveScreen={() => { setShowAlignmentModal(false); layout.setStudioInitialTab('kiosk'); layout.setShowStudioDrawer(true); setLiveMode('desktop'); setStreamKey(Date.now()); }}
        onFixClassifier={deviceActions.handleFixClassifier}
        onFixAllClassifiers={deviceActions.handleFixAllClassifiers}
        fixingClassifierId={deviceActions.fixingClassifierId}
        isFixingAll={deviceActions.isFixingAll}
        dismissedItems={deviceActions.dismissedItems}
        onDismissItem={deviceActions.handleDismissItem}
      />

      <LiveMetaInfoPopover isOpen={showInspectorMetaPopover} onClose={() => setShowInspectorMetaPopover(false)} apiBase={API_BASE} streamKey={streamKey} onRefresh={() => setStreamKey(Date.now())} alignmentData={alignmentData} liveMode={liveMode} />

      {traceFrameId && (() => {
        const tf = frames.find((fr) => fr.frame_id === traceFrameId);
        return tf ? <FrameTracePanel frame={tf} eventsLog={eventsLog} onClose={() => setTraceFrameId(null)} /> : null;
      })()}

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
        onOpenStudio={() => layout.handleToggleStudio('telemetry')}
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
