import { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import {
  Scan, Settings, Search, Coins, Layers, RotateCw, RefreshCw, AlertCircle, FolderKanban, Plus, Trash2,
  Camera, Cloud, Zap, Smartphone, Key, Cpu,
  Monitor, ChevronRight, ChevronDown, FolderOpen, PanelLeft, PanelLeftClose, Info, Eye, EyeOff, Sliders, Maximize2, Activity,
  Check, FileText, X,
  Lock, ShieldCheck, ShieldAlert, ToggleLeft, ToggleRight, AlertTriangle,
  Upload, Download
} from 'lucide-react';
import { TelemetryToaster, type TelemetryData, type TelemetryEvent } from './TelemetryToaster';
import { FlowDag } from './FlowDag';
import { useConfirm, Modal } from './ConfirmModal';
import type {
  ProjectData, ProjectBundleGroup, LineData, FrameData, RecaptureItem, TokenStats, FrameBoundingBoxes, AlignmentData, DeviceInfoData,
  DeviceProfile, DeviceHardwareSpecs, DesktopVerificationInfo, MultipartBundleState, CodescanIndexEntry, CodescanIndexSummary,
  DirectoryStructureData, P0PartVerificationData
} from './types';
import { PartCodescanFilesList } from './components/sidebar/PartCodescanFilesList';
import { AlignmentDiagnosticsModal } from './components/AlignmentDiagnosticsModal';
import { DeviceStudioDrawer } from './components/DeviceStudioDrawer';
import { FrameTracePanel } from './components/FrameTracePanel';
import { GotoLineModal } from './components/GotoLineModal';
import { LiveMetaInfoPopover } from './components/LiveMetaInfoPopover';
import { LiveResponsiveViewport } from './components/LiveResponsiveViewport';
import { useAgoTimer } from './hooks/useAgoTimer';
import { AiPerformancePromptModal } from './components/dag/AiPerformancePromptModal';
import { CapturedFramesReportModal } from './components/frames/CapturedFramesReportModal';
import { OcrDiagnosticsReportModal } from './components/ocr/OcrDiagnosticsReportModal';
import { NODES_METADATA, type DagStatusData, type PerformanceDiagnosis, type CrossSurfaceInspectorTarget, type CrossSurfaceAnalyzerTarget, type CrossSurfaceLineSync, type OcrAndCorrectionScores } from './types/dag';
import { discernNodePerformance } from './utils/dagDiagnostics';
import { Dag4OcrFullInspectorModal } from './components/dag/Dag4OcrFullInspectorModal';
import { SurfaceFlowConnector } from './components/dag/SurfaceFlowConnector';
import { VirtualizedFrameStrip } from './components/VirtualizedFrameStrip';
import { VirtualizedLineViewer } from './components/VirtualizedLineViewer';
import { HeadlessTelemetryModal, type HeadlessTelemetryData } from './components/HeadlessTelemetryModal';
import { WindowControls } from './components/common/WindowControls';
import { OcrLineInspectorWorkspace } from './components/ocr/OcrLineInspectorWorkspace';
import { AnalyzerSandboxWorkspace } from './components/analyzer/AnalyzerSandboxWorkspace';
import { loadOcrInspectorState } from './utils/workspaceStateStore';

const env = import.meta.env;
const CONFIGURED_API_BASE = (() => {
  const u = env.VITE_API_BASE_URL;
  if (!u || u === 'http://127.0.0.1:8000' || u === 'http://localhost:8000') {
    return '';
  }
  return u || '';
})();
const getDirectBackendBase = (): string => {
  if (typeof window === 'undefined') return 'http://127.0.0.1:8000';
  const host = window.location.hostname || '127.0.0.1';
  const proto = window.location.protocol === 'https:' ? 'https:' : 'http:';
  return `${proto}//${host}:8000`;
};
let runtimeApiBase = CONFIGURED_API_BASE;
const getActiveApiBase = () => runtimeApiBase;
const setActiveApiBase = (next: string) => {
  runtimeApiBase = next;
};
const POLL_INTERVAL_MS = Number(env.VITE_POLL_INTERVAL_MS) || 1200;
const api = async (p: string, o?: RequestInit) => fetch(`${runtimeApiBase}${p}`, o);
const apiJson = async <T,>(p: string, o?: RequestInit): Promise<T | null> => {
  try {
    const res = await api(p, o);
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
};

function startDrag(onMove: (e: MouseEvent) => void, onUp?: () => void) {
  const handleMove = (e: MouseEvent) => onMove(e);
  const handleUp = () => {
    window.removeEventListener('mousemove', handleMove);
    window.removeEventListener('mouseup', handleUp);
    onUp?.();
  };
  window.addEventListener('mousemove', handleMove);
  window.addEventListener('mouseup', handleUp);
}

function AppContent() {
  const { confirm, alert: showAlert } = useConfirm();
  const [projects, setProjects] = useState<ProjectData[]>([]);
  const [activeProject, setActiveProject] = useState<ProjectData | null>(null);
  const [_isSidebarOpen, _setIsSidebarOpen] = useState(false);
  const [showNewProjectModal, setShowNewProjectModal] = useState(false);
  const [newProject, setNewProject] = useState({ name: '', desc: '', target: 0, deviceProfileId: 'auto', lockDevice: true });
  const [projectInitProgress, setProjectInitProgress] = useState<{
    active: boolean;
    percent: number;
    stage: string;
    status: 'running' | 'completed' | 'error';
    totalLines?: number;
    error?: string;
    projectName?: string;
  } | null>(null);
  const [documentData, setDocumentData] = useState<{ total_lines: number; issue_count: number; min_line: number; max_line: number; lines: LineData[] }>({ total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [] });
  // Lazy-loaded verified lines state
  const [lazyFromLine, setLazyFromLine] = useState<number>(1);
  const [lazyToLine, setLazyToLine] = useState<number>(60);
  const [lazyFromInput, setLazyFromInput] = useState<string>('1');
  const [lazyToInput, setLazyToInput] = useState<string>('60');
  const [lazyWindowSize, setLazyWindowSize] = useState<number>(50);
  const [followCurrentProcess, setFollowCurrentProcess] = useState<boolean>(true);
  const [isLoadingLazyLines, setIsLoadingLazyLines] = useState<boolean>(false);
  const [frames, setFrames] = useState<FrameData[]>([]);
  const [_recaptureQueue, setRecaptureQueue] = useState<RecaptureItem[]>([]);
  const [tokenStats, setTokenStats] = useState<TokenStats>({ total_prompt_tokens: 0, total_candidates_tokens: 0, total_tokens: 0, total_api_calls: 0, estimated_cost_usd: 0 });
  const [telemetry, setTelemetry] = useState<TelemetryData>({});
  const [latencyMs, setLatencyMs] = useState(0);
  const [eventsLog, setEventsLog] = useState<TelemetryEvent[]>([]);
  const [traceFrameId, setTraceFrameId] = useState<string | null>(null);
  const [streamKey, setStreamKey] = useState(0);
  const { secondsAgo: inspectorAgoSec } = useAgoTimer(streamKey);
  const [isTelemetryExpanded, setIsTelemetryExpanded] = useState(false);
  const [workspaceMode, setWorkspaceMode] = useState<'capture_dag' | 'ocr_inspector' | 'analyzer_sandbox'>('capture_dag');
  const [visitedWorkspaces, setVisitedWorkspaces] = useState<{ ocr_inspector: boolean; analyzer_sandbox: boolean }>({
    ocr_inspector: false,
    analyzer_sandbox: false,
  });
  const [pendingInspectorTarget, setPendingInspectorTarget] = useState<CrossSurfaceInspectorTarget | null>(null);
  const [pendingAnalyzerTarget, setPendingAnalyzerTarget] = useState<CrossSurfaceAnalyzerTarget | null>(null);
  const [syncedLineSelection, setSyncedLineSelection] = useState<CrossSurfaceLineSync | null>(null);
  const lineSyncSeqRef = useRef<number>(0);
  const [liveAnalyzerScores, setLiveAnalyzerScores] = useState<OcrAndCorrectionScores | null>(null);

  useEffect(() => {
    if (workspaceMode === 'ocr_inspector') {
      setVisitedWorkspaces((prev) => (prev.ocr_inspector ? prev : { ...prev, ocr_inspector: true }));
    } else if (workspaceMode === 'analyzer_sandbox') {
      setVisitedWorkspaces((prev) => (prev.analyzer_sandbox ? prev : { ...prev, analyzer_sandbox: true }));
    }
  }, [workspaceMode]);
  const [showProjectDropdown, setShowProjectDropdown] = useState(false);
  const [_showDag, setShowDag] = useState(true);
  const [selectedDag, setSelectedDag] = useState<'all' | 'markdown_file_change' | 'initialize' | 'capture_entire_markdown' | 'position_navigation' | 'verify_assemble' | 'post_capture_analyzer'>('all');
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>('init_end');
  const [showGotoModal, setShowGotoModal] = useState(false);
  const [gotoTargetLine, setGotoTargetLine] = useState<number | string>('');
  const [isNavigating, setIsNavigating] = useState(false);
  const [navStatus, setNavStatus] = useState('');
  const [alignmentData, setAlignmentData] = useState<AlignmentData>({ is_aligned: false, status: 'checking', reason: 'Connecting to device stream...', file_name: '', boxes: {}, classifiers: { issues: [], has_issues: false, issue_count: 0 }, first_line_number: 0, last_line_number: 0 });
  const [showBoundingBoxes, setShowBoundingBoxes] = useState(true);
  const [isCheckingAlignment, setIsCheckingAlignment] = useState(false);
  const [showAlignmentModal, setShowAlignmentModal] = useState(false);
  const [isBannerDismissed, setIsBannerDismissed] = useState(() => localStorage.getItem('mc_banner_dismissed') === 'true');
  const [_isBannerMinimized, setIsBannerMinimized] = useState(() => localStorage.getItem('mc_banner_minimized') === 'true');
  const [dismissedItems, setDismissedItems] = useState<string[]>(() => {
    try { return JSON.parse(localStorage.getItem('mc_dismissed_alignment_items') || '[]'); } catch { return []; }
  });
  const [fixingClassifierId, setFixingClassifierId] = useState<string | null>(null);
  const [isFixingAll, setIsFixingAll] = useState(false);
  const [isPromptModalOpen, setIsPromptModalOpen] = useState(false);
  const [promptModalNodeId, setPromptModalNodeId] = useState<string>('init_end');
  const [serverDiagnosisCache, setServerDiagnosisCache] = useState<Record<string, PerformanceDiagnosis>>({});

  const handleOpenPromptModal = useCallback(async (nodeId: string) => {
    setPromptModalNodeId(nodeId);
    setIsPromptModalOpen(true);
    try {
      const res = await api(`/api/dag/nodes/${nodeId}/root-cause`);
      if (res.ok) {
        const data = await res.json();
        if (data.status === 'success') {
          const prompt = data.markdown_prompt || '';
          setServerDiagnosisCache(prev => ({
            ...prev,
            [nodeId]: {
              ...data,
              promptDataUri: 'data:text/markdown;charset=utf-8,' + encodeURIComponent(prompt)
            }
          }));
        }
      }
    } catch {}
  }, []);
  const [framesPanelWidth, setFramesPanelWidth] = useState(() => {
    try { return Number(localStorage.getItem('mc_frames_panel_width')) || 280; } catch { return 280; }
  });
  const [isDraggingFrames, setIsDraggingFrames] = useState(false);
  const [inspectorPercent, setInspectorPercent] = useState(() => {
    try { return Number(localStorage.getItem('mc_inspector_split_percent')) || 48; } catch { return 48; }
  });
  const [isDraggingSplit, setIsDraggingSplit] = useState(false);
  const [selectedFrameId, setSelectedFrameId] = useState<string | null>(null);
  const [selectedLine, setSelectedLine] = useState<LineData | null>(null);
  const [editingLine, setEditingLine] = useState<LineData | null>(null);
  const [editText, setEditText] = useState('');
  const [showConfigModal, setShowConfigModal] = useState(false);
  const [isFramesReportOpen, setIsFramesReportOpen] = useState(false);
  const [isOcrReportOpen, setIsOcrReportOpen] = useState(false);
  const [settingsTab, setSettingsTab] = useState<'pipeline' | 'secrets' | 'security' | 'device'>('pipeline');
  const [deviceProfiles, setDeviceProfiles] = useState<DeviceProfile[]>([]);
  const [extractedSpecs, setExtractedSpecs] = useState<DeviceHardwareSpecs | null>(null);
  const [isLoadingSpecs, setIsLoadingSpecs] = useState(false);
  const [selectedProfileId, setSelectedProfileId] = useState<string>('custom');
  const [deviceModelInput, setDeviceModelInput] = useState('pixel_8');
  const [deviceNameInput, setDeviceNameInput] = useState('Pixel 8 Pro');
  const [targetDpiInput, setTargetDpiInput] = useState<number>(220);
  const [displayWidthInput, setDisplayWidthInput] = useState<number>(1920);
  const [displayHeightInput, setDisplayHeightInput] = useState<number>(1080);
  const [displayIdInput, setDisplayIdInput] = useState<number>(8);
  const [linesPerPageInput, setLinesPerPageInput] = useState<number>(49);
  const [stepSizeInput, setStepSizeInput] = useState<number>(48);
  const [settleDelayInput, setSettleDelayInput] = useState<number>(50);
  const [scrollPaddingLinesInput, setScrollPaddingLinesInput] = useState<number>(4);
  const [arrowCountInitInput, setArrowCountInitInput] = useState<number>(56);
  const [arrowCountStepInput, setArrowCountStepInput] = useState<number>(28);
  const [hidDispatchMethod, setHidDispatchMethod] = useState<string>('accelerated_batch');
  const [lockDeviceInput, setLockDeviceInput] = useState<boolean>(false);
  const [hidCtrlKey, setHidCtrlKey] = useState<number>(113);
  const [hidHomeKey, setHidHomeKey] = useState<number>(122);
  const [hidEndKey, setHidEndKey] = useState<number>(123);
  const [hidDownKey, setHidDownKey] = useState<number>(20);
  const [hidRepeatDelay, setHidRepeatDelay] = useState<number>(15);
  const [hidActionSettle, setHidActionSettle] = useState<number>(50);

  const updateLinesAndPadding = (lpp: number, pad: number) => {
    setLinesPerPageInput(lpp);
    setScrollPaddingLinesInput(pad);
    const step = Math.max(1, lpp + pad);
    const init = step * 2;
    setStepSizeInput(step);
    setArrowCountStepInput(step);
    setArrowCountInitInput(init);
  };
  const [deviceConfigFeedback, setDeviceConfigFeedback] = useState<{ success: boolean; message: string } | null>(null);
  const [isApplyingCharacteristics, setIsApplyingCharacteristics] = useState(false);
  const [isSavingDeviceProfile, setIsSavingDeviceProfile] = useState(false);
  const [apiKeyInput, setApiKeyInput] = useState('');
  const [apiKeyConfigured, setApiKeyConfigured] = useState(false);
  const [autoEnterPin, setAutoEnterPin] = useState(false);
  const [devicePinInput, setDevicePinInput] = useState('2992');
  const [showPinPassword, setShowPinPassword] = useState(false);
  const [isSavingPin, setIsSavingPin] = useState(false);
  const [isCheckingPinPrompt, setIsCheckingPinPrompt] = useState(false);
  const [pinPromptStatus, setPinPromptStatus] = useState<{ active: boolean; details?: string; checkedAt?: number } | null>(null);
  const [isEnteringPinManually, setIsEnteringPinManually] = useState(false);
  const [manualPinFeedback, setManualPinFeedback] = useState<{ success: boolean; message: string; timestamp: number } | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [filterMode, setFilterMode] = useState<'all' | 'issues'>('all');
  const [isScanningOcr, setIsScanningOcr] = useState(false);
  const [scanStatusMsg, setScanStatusMsg] = useState('');
  const [frameBoundingBoxes, setFrameBoundingBoxes] = useState<Record<string, FrameBoundingBoxes>>({});
  const [wsConnected, setWsConnected] = useState(false);
  const [backendConnected, setBackendConnected] = useState(true);
  const [backendUnreachableReason, setBackendUnreachableReason] = useState<string>('');
  const [activeApiBase, setActiveApiBaseState] = useState<string>(CONFIGURED_API_BASE);
  const [connectionBannerKind, setConnectionBannerKind] = useState<'none' | 'vite_failover' | 'fastapi_down' | 'both_down'>('none');
  const API_BASE = activeApiBase;
  const consecutivePollFailuresRef = useRef<number>(0);
  const lastProxyRecoveryProbeRef = useRef<number>(0);
  const pollTickCounterRef = useRef<number>(0);
  const wsReconnectNowRef = useRef<(() => void) | null>(null);
  const activatePartAbortRef = useRef<AbortController | null>(null);
  const isViteDevServerAlive = useCallback(async (): Promise<boolean> => {
    try {
      const opts: RequestInit = { method: 'HEAD', cache: 'no-store' };
      if (typeof AbortSignal !== 'undefined' && typeof (AbortSignal as any).timeout === 'function') {
        opts.signal = (AbortSignal as any).timeout(1500);
      }
      // Probe Vite itself (not proxied to FastAPI) so slow/saturated API requests never trigger false Vite failover
      const r = await fetch('/@vite/client', opts);
      return r.ok || r.status < 500;
    } catch {
      return false;
    }
  }, []);

  const [backendSupervisorStatus, setBackendSupervisorStatus] = useState<string | null>(null);
  const [liveMode, setLiveMode] = useState<'desktop' | 'phone'>(() => {
    try {
      return (localStorage.getItem('mc_live_mode') as 'desktop' | 'phone') || 'desktop';
    } catch {
      return 'desktop';
    }
  });

  const handleSwitchLiveMode = (mode: 'desktop' | 'phone') => {
    setLiveMode(mode);
    try {
      localStorage.setItem('mc_live_mode', mode);
    } catch {}
    setStreamKey(Date.now());
    fetch(`${API_BASE}/api/device/hid-target`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ target_mode: mode, serial: deviceInfo?.active_serial }),
    }).catch(() => {});
  };
  const [inspectorMode, setInspectorMode] = useState<'live' | 'single' | 'ocr_inspect'>('live');
  const [ocrInspectImageId, setOcrInspectImageId] = useState<string>('dag_node3_capture_temp');

  const handleOpenInlineOcrInspector = (imageId?: string) => {
    if (imageId) {
      setOcrInspectImageId(imageId);
      if (imageId !== 'dag_node3_capture_temp') {
        setSelectedFrameId(imageId);
      }
    } else if (selectedFrameId) {
      setOcrInspectImageId(selectedFrameId);
    }
    setInspectorMode('ocr_inspect');
    setInspectorMaximized(false);
    // Auto-close Android device drawer and minimize lines panel so OCR inspector coordinates overlay has full width
    setShowStudioDrawer(false);
    setLinesMinimized(true);
    setDagMinimized(true);
  };

  const handleCloseInlineOcrInspector = () => {
    if (ocrInspectImageId && ocrInspectImageId !== 'dag_node3_capture_temp') {
      setSelectedFrameId(ocrInspectImageId);
    }
    setInspectorMode(selectedFrameId || (ocrInspectImageId && ocrInspectImageId !== 'dag_node3_capture_temp') ? 'single' : 'live');
    setInspectorMaximized(false);
    setFramesMinimized(false);
  };

  const handleOcrInspectorRefresh = useCallback(() => {
    apiJson<any>('/api/document').then(d => { if (d) setDocumentData(d); });
    apiJson<any>('/api/frames').then(d => { if (d?.frames) setFrames(d.frames); });
  }, []);
  const [isExportingMarkdown, setIsExportingMarkdown] = useState(false);
  const [isExportingProject, setIsExportingProject] = useState(false);
  const [isImportingProject, setIsImportingProject] = useState(false);
  const projectImportInputRef = useRef<HTMLInputElement>(null);
  const sidebarImportInputRef = useRef<HTMLInputElement>(null);
  const [showInspectorMetaPopover, setShowInspectorMetaPopover] = useState(false);
  const [showHierarchyDetails, setShowHierarchyDetails] = useState(false);
  const [showLinesWindowBar, setShowLinesWindowBar] = useState(false);
  const [isInfoHovered, setIsInfoHovered] = useState(false);
  const [reprocessingFrameId, setReprocessingFrameId] = useState<string | null>(null);
  const [pipelineMode, setPipelineMode] = useState<'cloud' | 'local'>('local');
  const [deviceModel, setDeviceModel] = useState<'pixel_10' | 'pixel_8'>(() => {
    try {
      const saved = localStorage.getItem('mc_target_device_model');
      return (saved === 'pixel_8' || saved === 'pixel_10') ? saved : 'pixel_8';
    } catch {
      return 'pixel_8';
    }
  });
  const [disableDeviceFallback, setDisableDeviceFallback] = useState<boolean>(true);
  const [disabledDevices, setDisabledDevices] = useState<string[]>(['pixel_10']);
  const [deviceInfo, setDeviceInfo] = useState<DeviceInfoData | null>(null);
  const [showStudioDrawer, setShowStudioDrawer] = useState(() => {
    try {
      const saved = localStorage.getItem('mc_show_studio_drawer');
      return saved !== null ? saved === 'true' : true;
    } catch {
      return true;
    }
  });
  const [studioInitialTab, setStudioInitialTab] = useState<'kiosk' | 'device' | 'processes' | 'telemetry'>('kiosk');

  const handleCloseStudio = () => {
    setShowStudioDrawer(false);
    try { localStorage.setItem('mc_show_studio_drawer', 'false'); } catch {}
  };
  const [pixel8Ip, setPixel8Ip] = useState(() => localStorage.getItem('mc_pixel_8_address') || '192.168.86.85:35681');
  const [pixel10Ip, setPixel10Ip] = useState(() => localStorage.getItem('mc_pixel_10_address') || '192.168.86.81:40061');
  const [isConnectingIp, setIsConnectingIp] = useState(false);
  const [connectStatusMsg, setConnectStatusMsg] = useState('');
  const [pairCodeInput, setPairCodeInput] = useState('');
  const [isPairing, setIsPairing] = useState(false);
  const [pairStatusMsg, setPairStatusMsg] = useState('');
  const [isSwitchingPipeline, setIsSwitchingPipeline] = useState(false);
  const [deletingFrameId, setDeletingFrameId] = useState<string | null>(null);
  const [isClosingKeyboard, setIsClosingKeyboard] = useState(false);
  const [desktopKeyboardProhibited, setDesktopKeyboardProhibited] = useState<boolean>(true);
  const [desktopModeEnabled, setDesktopModeEnabled] = useState<boolean>(true);
  const [_isTogglingDesktopMode, setIsTogglingDesktopMode] = useState<boolean>(false);
  const [_isTogglingKeyboardProhibit, setIsTogglingKeyboardProhibit] = useState<boolean>(false);
  const [desktopVerification, setDesktopVerification] = useState<DesktopVerificationInfo | null>(null);
  const [showDesktopDiag, setShowDesktopDiag] = useState<boolean>(false);
  const desktopDiagRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (desktopDiagRef.current && !desktopDiagRef.current.contains(event.target as Node)) {
        setShowDesktopDiag(false);
      }
    }
    if (showDesktopDiag) {
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, [showDesktopDiag]);

  // Window & Panel Management States
  const [dagMinimized, setDagMinimized] = useState(false);
  const [studioMinimized, setStudioMinimized] = useState(false);
  const [framesMinimized, setFramesMinimized] = useState(false);
  const [framesMaximized, setFramesMaximized] = useState(false);
  const [linesMinimized, setLinesMinimized] = useState(false);
  const [linesMaximized, setLinesMaximized] = useState(false);
  const [inspectorMinimized, setInspectorMinimized] = useState(false);
  const [inspectorMaximized, setInspectorMaximized] = useState(false);
  const [studioPanelWidth, setStudioPanelWidth] = useState(() => {
    try { return Number(localStorage.getItem('mc_studio_panel_width')) || 460; } catch { return 460; }
  });
  const [isDraggingStudio, setIsDraggingStudio] = useState(false);
  const [studioMaximized, setStudioMaximized] = useState(false);
  const [telemetryActiveTab, setTelemetryActiveTab] = useState<'overview' | 'pacer' | 'tokens' | 'events'>('events');
  const [showLayoutMenu, setShowLayoutMenu] = useState(false);
  const layoutMenuRef = useRef<HTMLDivElement>(null);

  // Unified Window Navigation Handlers
  const handleTogglePhone = useCallback(() => {
    setInspectorMaximized(false);
    setFramesMaximized(false);
    setLinesMaximized(false);
    if (inspectorMinimized) {
      setInspectorMinimized(false);
      setInspectorMode('live');
      setLiveMode('desktop');
      setStreamKey(Date.now());
    } else if (inspectorMode !== 'live') {
      setInspectorMode('live');
      setLiveMode('desktop');
      setStreamKey(Date.now());
    } else {
      setInspectorMode('single');
    }
  }, [inspectorMinimized, inspectorMode]);

  const handleToggleStudio = useCallback((tab?: 'kiosk' | 'device' | 'processes' | 'telemetry') => {
    setInspectorMaximized(false);
    setFramesMaximized(false);
    setLinesMaximized(false);
    if (!showStudioDrawer) {
      if (tab) setStudioInitialTab(tab);
      setShowStudioDrawer(true);
      setStudioMinimized(false);
      try { localStorage.setItem('mc_show_studio_drawer', 'true'); } catch {}
    } else if (studioMinimized) {
      if (tab) setStudioInitialTab(tab);
      setStudioMinimized(false);
    } else {
      // Already open & un-minimized
      if (tab && studioInitialTab !== tab) {
        setStudioInitialTab(tab);
      } else {
        setShowStudioDrawer(false);
        try { localStorage.setItem('mc_show_studio_drawer', 'false'); } catch {}
      }
    }
  }, [showStudioDrawer, studioMinimized, studioInitialTab]);

  const handleToggleFrames = useCallback(() => {
    setInspectorMaximized(false);
    setLinesMaximized(false);
    if (framesMaximized) {
      setFramesMaximized(false);
    } else if (framesMinimized) {
      setFramesMinimized(false);
    } else {
      setFramesMinimized(true);
    }
  }, [framesMaximized, framesMinimized]);

  const handleToggleLines = useCallback(() => {
    setInspectorMaximized(false);
    setFramesMaximized(false);
    if (linesMaximized) {
      setLinesMaximized(false);
    } else if (linesMinimized) {
      setLinesMinimized(false);
    } else {
      setLinesMinimized(true);
    }
  }, [linesMaximized, linesMinimized]);

  // Stable cross-surface callbacks for OCR Inspector & Analyzer Sandbox (prevents poll-triggered re-fetches)
  const handleSelectFrameStable = useCallback((fid: string) => setSelectedFrameId(fid), []);
  const handleClearInspectorTarget = useCallback(() => setPendingInspectorTarget(null), []);
  const handleClearAnalyzerTarget = useCallback(() => setPendingAnalyzerTarget(null), []);
  const handleScoresUpdatedStable = useCallback((scores: OcrAndCorrectionScores | null) => {
    setLiveAnalyzerScores(scores);
  }, []);
  const handleCrossSurfaceLineSyncStable = useCallback(
    (payload: Omit<CrossSurfaceLineSync, 'seq'>) => {
      lineSyncSeqRef.current += 1;
      const nextSync: CrossSurfaceLineSync = {
        ...payload,
        seq: lineSyncSeqRef.current,
      };
      setSyncedLineSelection(nextSync);
      if (payload.source !== 'ocr_inspector' && payload.frameId) {
        setSelectedFrameId(payload.frameId);
      }
    },
    []
  );
  const handleJumpToAnalyzerStable = useCallback((target: CrossSurfaceAnalyzerTarget) => {
    setPendingAnalyzerTarget(target);
    setWorkspaceMode('analyzer_sandbox');
    setShowStudioDrawer(false);
  }, []);
  const handleInspectSourceGutterStable = useCallback((frameId: string, lineNumber: number, sourceLabel?: string) => {
    if (frameId) setSelectedFrameId(frameId);
    setPendingInspectorTarget({ frameId, lineNumber, sourceLabel });
    lineSyncSeqRef.current += 1;
    setSyncedLineSelection({
      seq: lineSyncSeqRef.current,
      source: 'analyzer_reproduced_md',
      frameId: frameId || undefined,
      gutterLine: lineNumber,
    });
    setWorkspaceMode('ocr_inspector');
    setShowStudioDrawer(false);
  }, []);

  // Group Edit / Selection States
  const [selectedFrameIds, setSelectedFrameIds] = useState<Set<string>>(new Set());
  const [isBatchDeletingFrames, setIsBatchDeletingFrames] = useState(false);
  const [selectedLineNumbers, setSelectedLineNumbers] = useState<Set<number>>(new Set());
  const [isBatchDeletingLines, setIsBatchDeletingLines] = useState(false);
  const deletedProjectIdsRef = useRef<Set<string>>(new Set());
  const [deletingProjectId, setDeletingProjectId] = useState<string | null>(null);

  // Auto-Fix & Calibrate States
  const [_isAutoFixingViewport, setIsAutoFixingViewport] = useState(false);
  const [sequentialRescanStatus, setSequentialRescanStatus] = useState<{
    is_running: boolean;
    current_index: number;
    total_frames: number;
    current_frame_id?: string;
    current_top_line?: number;
    current_bottom_line?: number;
    total_verified_lines?: number;
    status_message?: string;
  }>({
    is_running: false,
    current_index: 0,
    total_frames: 0
  });

  const handleStartSequentialRescanAllFrames = async () => {
    if (sequentialRescanStatus.is_running) return;
    try {
      const res = await fetch(`${API_BASE}/api/ocr/rescan-all-frames`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          frame_ids: selectedFrameIds.size > 0 ? Array.from(selectedFrameIds) : undefined,
          clear_existing: false
        })
      });
      if (res.ok) {
        setSequentialRescanStatus(p => ({ ...p, is_running: true }));
      }
    } catch (e) {
      console.error('Failed to start sequential frame rescan', e);
    }
  };

  const handleCancelSequentialRescan = async () => {
    try {
      await fetch(`${API_BASE}/api/ocr/cancel-rescan-all-frames`, { method: 'POST' });
    } catch (e) {
      console.error(e);
    }
  };

  const [headlessMode, setHeadlessMode] = useState<boolean>(false);
  const [forceWebUiInHeadless, setForceWebUiInHeadless] = useState<boolean>(false);
  const [isHeadlessTelemetryOpen, setIsHeadlessTelemetryOpen] = useState<boolean>(false);
  const [headlessTelemetry, setHeadlessTelemetry] = useState<HeadlessTelemetryData | null>(null);
  const [isCaptureLoopRunning, setIsCaptureLoopRunning] = useState<boolean>(false);

  // Multi-Part Markdown & Screen Preparation State
  const [multipartState, setMultipartState] = useState<MultipartBundleState>({
    auto_chain_enabled: true,
    is_multipart: false,
    base_prefix: '',
    current_part: null,
    total_parts: null,
    next_part_number: null,
    next_file_name: null,
    available_parts: [],
    exported_parts: [],
    transition_status: 'idle',
    last_transition_message: '',
    bundle_completed: false
  });
  const [isPreparingScreen, setIsPreparingScreen] = useState<boolean>(false);
  const [isTransitioningNextPart, setIsTransitioningNextPart] = useState<boolean>(false);
  const [isScanningFolderBundle, setIsScanningFolderBundle] = useState<boolean>(false);
  const [startupProjectName, setStartupProjectName] = useState<string>('');
  const [startupNameTouched, setStartupNameTouched] = useState<boolean>(false);

  // Auto-fill startup project name when alignment detects a filename on the live mobile screen
  useEffect(() => {
    if (!activeProject && !startupNameTouched && alignmentData?.file_name) {
      setStartupProjectName(alignmentData.file_name);
    }
  }, [activeProject, startupNameTouched, alignmentData?.file_name]);

  const handleToggleHeadlessMode = async () => {
    try {
      const nextVal = !headlessMode;
      const res = await fetch(`${API_BASE}/api/dag/config/headless-mode`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ headless_mode: nextVal })
      });
      if (res.ok) {
        const d = await res.json();
        if (d && typeof d.headless_mode === 'boolean') {
          setHeadlessMode(d.headless_mode);
          if (d.headless_mode) {
            setForceWebUiInHeadless(false);
          }
        }
      }
    } catch (e) {
      console.error('Failed to toggle headless mode', e);
    }
  };

  const handlePrepareMarkdownEditor = async () => {
    setIsPreparingScreen(true);
    try {
      const activeSer = deviceInfo?.active_serial || deviceInfo?.target_serial;
      const res = await api('/api/device/prepare-markdown-editor', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ serial: activeSer })
      });
      if (res.ok) {
        const d = await res.json();
        if (d.alignment) setAlignmentData(d.alignment);
        if (d.multipart_state) setMultipartState(d.multipart_state);
        if (d.detected_file_name && !startupNameTouched) {
          setStartupProjectName(d.detected_file_name);
        }
        setStreamKey(Date.now());
      }
    } catch (e) {
      console.error('Failed to prepare markdown editor', e);
    } finally {
      setIsPreparingScreen(false);
    }
  };

  const handleToggleAutoChainMultipart = async (enabled: boolean) => {
    try {
      const res = await api('/api/dag/multipart/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ auto_chain_enabled: enabled })
      });
      if (res.ok) {
        const d = await res.json();
        if (d.multipart_state) setMultipartState(d.multipart_state);
      }
    } catch (e) {
      console.error('Failed to update multipart config', e);
    }
  };

  const handleTransitionNextPart = async (autoStartLoop: boolean = true) => {
    setIsTransitioningNextPart(true);
    try {
      const activeSer = deviceInfo?.active_serial || deviceInfo?.target_serial;
      const res = await api('/api/dag/multipart/transition-next', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ serial: activeSer, auto_start_loop: autoStartLoop })
      });
      if (res.ok) {
        const d = await res.json();
        if (d.multipart_state) setMultipartState(d.multipart_state);
        if (d.project) setActiveProject(d.project);
        setStreamKey(Date.now());
      }
    } catch (e) {
      console.error('Failed to transition to next markdown part', e);
    } finally {
      setIsTransitioningNextPart(false);
    }
  };

  const handlePredetermineFolderBundle = async (reopenEditor: boolean = true) => {
    setIsScanningFolderBundle(true);
    try {
      const activeSer = deviceInfo?.active_serial || deviceInfo?.target_serial;
      const res = await api('/api/dag/groups/markdown_file_change/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          mode: 'scan_folder',
          serial: activeSer,
          project_id: activeProject?.id,
          reopen_editor: reopenEditor,
          force_rescan: true,
          inspect_part_contents: true
        })
      });
      if (res.ok) {
        const d = await res.json();
        if (d.multipart_state) setMultipartState(d.multipart_state);
        if (Array.isArray(d.projects)) {
          d.projects.forEach((p: any) => {
            if (p?.id) deletedProjectIdsRef.current.delete(p.id);
          });
          setProjects(d.projects);
        }
        if (d.project) {
          if (d.project.id) deletedProjectIdsRef.current.delete(d.project.id);
          setActiveProject(d.project);
          const bid = d.project.bundle_id || (
            (d.base_prefix || d.folder_name || d.project.name)
              ? `bundle_${String(d.base_prefix || d.folder_name || d.project.name).trim().toLowerCase().replace(/[^a-z0-9]+/g, '_')}`
              : ''
          );
          if (bid) {
            setExpandedBundleIds(prev => {
              const next = new Set(prev);
              next.add(bid);
              return next;
            });
          }
        }
        const partsCount = d.predetermined_parts?.length || d.multipart_state?.predetermined_parts?.length || 0;
        const bt = d.bundle_totals || d.multipart_state?.bundle_totals || {};
        if (partsCount > 0) {
          const btSuffix = bt.total_project_files
            ? ` • Total Project Files: ${bt.total_project_files} | Size: ${bt.total_bundle_size_kb ?? 0} KB | Lines: ${(bt.total_bundle_lines ?? 0).toLocaleString()} | Chars: ${(bt.total_bundle_chars ?? 0).toLocaleString()}`
            : '';
          addTelemetryEvent(
            'SYSTEM',
            `DAG Node 0 (Bundle & Map Detect): Hydrated ${partsCount} markdown part(s) (MD 1 / ${partsCount})${btSuffix} ✔`,
            d,
            'markdown_file_change'
          );
        }
        setStreamKey(Date.now());
        await fetchData();
      } else {
        const errObj = await res.json().catch(() => ({}));
        const errMsg = errObj?.detail?.message || errObj?.detail || errObj?.error || `HTTP ${res.status}`;
        addTelemetryEvent('ERROR', `DAG Node 0 (Bundle Detect) failed: ${errMsg}`, errObj, 'markdown_file_change');
      }
    } catch (e) {
      console.error('Failed to predetermine folder bundle via markdown_file_change DAG group', e);
    } finally {
      setIsScanningFolderBundle(false);
    }
  };

  const handleStartStopCaptureLoop = async (start: boolean) => {
    try {
      const activeSer = deviceInfo?.active_serial || deviceInfo?.target_serial;
      if (start) {
        const maxFrameBot = frames.reduce((m, f) => Math.max(m, f.bottom_line || 0), 0);
        const lastBot = Math.max(telemetry?.current_bottom_line || 0, documentData.max_line || 0, maxFrameBot);
        const res = await api('/api/dag/loop/start', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            serial: activeSer,
            headless_mode: headlessMode,
            resume_from_line: lastBot > 0 ? lastBot + 1 : undefined,
          })
        });
        if (res.ok) setIsCaptureLoopRunning(true);
      } else {
        const res = await api('/api/dag/loop/stop', { method: 'POST' });
        if (res.ok) setIsCaptureLoopRunning(false);
      }
    } catch (e) {
      console.error('Failed to toggle capture loop', e);
    }
  };

  useEffect(() => {
    apiJson<any>('/api/dag/config/headless-mode').then(d => {
      if (d && typeof d.headless_mode === 'boolean') {
        setHeadlessMode(d.headless_mode);
      }
    }).catch(() => {});

    apiJson<any>('/api/dag/headless/telemetry').then(d => {
      if (d && d.telemetry) {
        setHeadlessTelemetry(d.telemetry);
      }
    }).catch(() => {});

    apiJson<any>('/api/dag/multipart/status').then(d => {
      if (d && d.multipart_state) {
        setMultipartState(d.multipart_state);
      }
    }).catch(() => {});

    apiJson<any>('/api/dag/status').then(d => {
      if (d && typeof d.capture_loop_running === 'boolean') {
        setIsCaptureLoopRunning(d.capture_loop_running);
      }
    }).catch(() => {});
  }, []);

  const fetchLazyLines = useCallback(async (from?: number, to?: number, follow?: boolean) => {
    try {
      setIsLoadingLazyLines(true);
      const params = new URLSearchParams();
      if (follow) {
        params.set('follow_current', 'true');
      } else {
        if (from !== undefined && from > 0) params.set('from_line', String(from));
        if (to !== undefined && to > 0) params.set('to_line', String(to));
      }
      params.set('limit', String(lazyWindowSize));

      const res = await api(`/api/document/lines?${params.toString()}`);
      if (res.ok) {
        const d = await res.json();
        if (d && Array.isArray(d.lines)) {
          setDocumentData(prev => ({
            ...prev,
            total_lines: d.total_lines ?? prev.total_lines,
            min_line: d.min_line ?? prev.min_line,
            max_line: d.max_line ?? prev.max_line,
            lines: d.lines
          }));
          if (d.from_line) {
            setLazyFromLine(d.from_line);
            setLazyFromInput(String(d.from_line));
            if (!follow && scrollToLineRef.current) {
              scrollToLineRef.current(d.from_line);
            }
          }
          if (d.to_line) {
            setLazyToLine(d.to_line);
            setLazyToInput(String(d.to_line));
          }
        }
      }
    } catch (e) {
      console.error('[App] fetchLazyLines error:', e);
    } finally {
      setIsLoadingLazyLines(false);
    }
  }, [lazyWindowSize]);

  const currentProcessTopLine = sequentialRescanStatus.is_running
    ? (sequentialRescanStatus.current_top_line || 0)
    : (telemetry?.current_top_line || 0);

  useEffect(() => {
    if (followCurrentProcess && currentProcessTopLine > 0) {
      const handler = setTimeout(() => {
        fetchLazyLines(undefined, undefined, true);
      }, 250);
      return () => clearTimeout(handler);
    }
  }, [followCurrentProcess, currentProcessTopLine, fetchLazyLines]);

  useEffect(() => {
    fetchLazyLines(undefined, undefined, true);
  }, [fetchLazyLines, activeProject?.id]);


  const selectedFrameIdRef = useRef<string | null>(null);
  useEffect(() => { selectedFrameIdRef.current = selectedFrameId; }, [selectedFrameId]);
  useEffect(() => {
    if (deviceInfo?.pixel_8_address) {
      setPixel8Ip(deviceInfo.pixel_8_address);
      localStorage.setItem('mc_pixel_8_address', deviceInfo.pixel_8_address);
    }
    if (deviceInfo?.pixel_10_address) {
      setPixel10Ip(deviceInfo.pixel_10_address);
      localStorage.setItem('mc_pixel_10_address', deviceInfo.pixel_10_address);
    }
  }, [deviceInfo]);
  const deviceDropdownRef = useRef<HTMLDivElement>(null);

  const [expandedBundleIds, setExpandedBundleIds] = useState<Set<string>>(new Set());
  const toggleBundleExpanded = useCallback((bundleId: string, e?: React.MouseEvent) => {
    e?.stopPropagation();
    setExpandedBundleIds(prev => {
      const next = new Set(prev);
      if (next.has(bundleId)) {
        next.delete(bundleId);
      } else {
        next.add(bundleId);
      }
      return next;
    });
  }, []);

  const [expandedPartKeys, setExpandedPartKeys] = useState<Set<string>>(new Set());
  const manuallyCollapsedPartKeysRef = useRef<Set<string>>(new Set());
  const multipartStateRef = useRef(multipartState);
  useEffect(() => { multipartStateRef.current = multipartState; }, [multipartState]);
  const [dagP0PartsByNum, setDagP0PartsByNum] = useState<Record<number, any>>({});
  const lastP0ActiveRunRef = useRef<boolean>(false);

  const togglePartExpanded = useCallback((partKey: string, e?: React.MouseEvent) => {
    e?.stopPropagation();
    setExpandedPartKeys(prev => {
      const next = new Set(prev);
      if (next.has(partKey)) {
        next.delete(partKey);
        manuallyCollapsedPartKeysRef.current.add(partKey);
      } else {
        next.add(partKey);
        manuallyCollapsedPartKeysRef.current.delete(partKey);
      }
      return next;
    });
  }, []);

  const autoExpandPartChevrons = useCallback((target: { bundleId?: string | null; partNumber?: number | null; projectId?: string | null }) => {
    const pno = Number(target.partNumber || 0);
    const resolvedBundleId = String(
      target.bundleId ||
      activeProjectRef.current?.bundle_id ||
      multipartStateRef.current?.bundle_id ||
      ''
    ).trim();
    const resolvedProjectId = String(target.projectId || '').trim();
    const candidateKeys: string[] = [];
    if (resolvedBundleId && pno > 0) {
      candidateKeys.push(`bundle_${resolvedBundleId}_part_${pno}`);
    }
    if (resolvedProjectId) {
      candidateKeys.push(`single_${resolvedProjectId}`);
    }
    if (candidateKeys.length === 0) return;

    if (resolvedBundleId) {
      setExpandedBundleIds(prev => {
        if (prev.has(resolvedBundleId)) return prev;
        const next = new Set(prev);
        next.add(resolvedBundleId);
        return next;
      });
    }
    setExpandedPartKeys(prev => {
      let changed = false;
      const next = new Set(prev);
      for (const k of candidateKeys) {
        if (!manuallyCollapsedPartKeysRef.current.has(k) && !next.has(k)) {
          next.add(k);
          changed = true;
        }
      }
      return changed ? next : prev;
    });
  }, []);

  const syncAutoExpandFromDag = useCallback((dagObj: any) => {
    if (!dagObj || typeof dagObj !== 'object') return;
    const mfcStatus = dagObj?.groups?.markdown_file_change?.status;
    const isP0Active = mfcStatus === 'active' || mfcStatus === 'running';
    if (isP0Active && !lastP0ActiveRunRef.current) {
      manuallyCollapsedPartKeysRef.current.clear();
    }
    lastP0ActiveRunRef.current = isP0Active;

    const pmsNode = dagObj?.nodes?.part_metadata_scan || {};
    const dsNode = dagObj?.nodes?.part_directory_structure || {};
    const idxNode = dagObj?.nodes?.part_codescan_index || {};
    const mfcGroup = dagObj?.groups?.markdown_file_change || {};

    const pmsRows: any[] = Array.isArray(mfcGroup.p0_parts_summary) && mfcGroup.p0_parts_summary.length > 0
      ? mfcGroup.p0_parts_summary
      : Array.isArray(pmsNode.p0_parts_summary) && pmsNode.p0_parts_summary.length > 0
      ? pmsNode.p0_parts_summary
      : Array.isArray(pmsNode.parts_metadata)
      ? pmsNode.parts_metadata
      : [];
    const dsRows: any[] = Array.isArray(dsNode.parts_directory_structure) ? dsNode.parts_directory_structure : [];
    const idxRows: any[] = Array.isArray(idxNode.parts_index_summary) ? idxNode.parts_index_summary : [];

    if (pmsRows.length > 0 || dsRows.length > 0 || idxRows.length > 0) {
      setDagP0PartsByNum(prev => {
        const merged: Record<number, any> = { ...prev };
        for (const row of pmsRows) {
          const pno = Number(row?.part_number || 0);
          if (pno > 0) {
            merged[pno] = { ...(merged[pno] || {}), ...row };
          }
        }
        for (const dsRow of dsRows) {
          const pno = Number(dsRow?.part_number || 0);
          if (pno > 0) {
            merged[pno] = {
              ...(merged[pno] || {}),
              directory_structure: {
                ...(merged[pno]?.directory_structure || {}),
                has_directory_structure: Boolean(dsRow.has_directory_structure || dsRow.dir_file_count > 0),
                file_count: Number(dsRow.dir_file_count || dsRow.file_ranges?.length || 0),
                ranged_file_count: Number(dsRow.ranged_file_count || 0),
                raw_tree: dsRow.raw_tree || merged[pno]?.directory_structure?.raw_tree || '',
                file_ranges: Array.isArray(dsRow.file_ranges) && dsRow.file_ranges.length > 0
                  ? dsRow.file_ranges
                  : merged[pno]?.directory_structure?.file_ranges || [],
                verification_status: dsRow.verification_status || merged[pno]?.directory_structure?.verification_status,
                match_pct: dsRow.match_pct ?? merged[pno]?.directory_structure?.match_pct,
              },
            };
          }
        }
        for (const idxRow of idxRows) {
          const pno = Number(idxRow?.part_number || 0);
          if (pno > 0) {
            merged[pno] = {
              ...(merged[pno] || {}),
              p0_verification: idxRow.p0_verification || merged[pno]?.p0_verification,
              codescan_index: Array.isArray(idxRow.entries) && idxRow.entries.length > 0
                ? idxRow.entries
                : merged[pno]?.codescan_index,
              preamble_frames_saved: Number(idxRow.preamble_frames_saved ?? merged[pno]?.preamble_frames_saved ?? 0),
            };
          }
        }
        return merged;
      });
    }

    // Auto-flip chevrons (> -> v) for every part that completed Directory Structure OCR intake (Node 0c)
    for (const dsRow of dsRows) {
      const pno = Number(dsRow?.part_number || 0);
      const hasFiles = Number(dsRow?.dir_file_count || 0) > 0 || (Array.isArray(dsRow?.file_ranges) && dsRow.file_ranges.length > 0);
      if (pno > 0 && hasFiles) {
        autoExpandPartChevrons({
          bundleId: dsRow.bundle_id,
          partNumber: pno,
          projectId: dsRow.project_id,
        });
      }
    }
  }, [autoExpandPartChevrons]);

  const handleDagStatusChange = useCallback((status: DagStatusData) => {
    if (status?.dag) {
      syncAutoExpandFromDag(status.dag);
    }
  }, [syncAutoExpandFromDag]);

  const [expandedStripPartNum, setExpandedStripPartNum] = useState<number | null>(null);
  const [verifyingCodescanProjectId, setVerifyingCodescanProjectId] = useState<string | null>(null);

  const handleVerifyPartCodescanIndex = useCallback(async (projectId: string, e?: React.MouseEvent) => {
    e?.stopPropagation();
    if (!projectId) return;
    setVerifyingCodescanProjectId(projectId);
    try {
      const res = await api(`/api/projects/${encodeURIComponent(projectId)}/codescan-index/verify`, {
        method: 'POST',
      });
      if (res.ok) {
        const data = await res.json();
        const updatedIdx: CodescanIndexEntry[] = Array.isArray(data.codescan_index) ? data.codescan_index : [];
        const updatedSum: CodescanIndexSummary | undefined = data.codescan_index_summary;
        setProjects(prev =>
          prev.map(p =>
            p.id === projectId
              ? { ...p, codescan_index: updatedIdx, codescan_index_summary: updatedSum }
              : p
          )
        );
        setActiveProject(prev =>
          prev && prev.id === projectId
            ? { ...prev, codescan_index: updatedIdx, codescan_index_summary: updatedSum }
            : prev
        );
        setTelemetry(prev => {
          const curActiveId = activeProjectRef.current?.id;
          if (curActiveId && curActiveId !== projectId) return prev;
          return {
            ...prev,
            codescan_index: updatedIdx,
            codescan_index_summary: updatedSum,
            codescan_index_project_id: projectId,
          };
        });
      }
    } catch {}
    setVerifyingCodescanProjectId(null);
  }, []);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (layoutMenuRef.current && !layoutMenuRef.current.contains(e.target as Node)) {
        setShowLayoutMenu(false);
      }
    };
    if (showLayoutMenu) {
      document.addEventListener('mousedown', handleClickOutside);
      return () => document.removeEventListener('mousedown', handleClickOutside);
    }
  }, [showLayoutMenu]);

  const isDocVisibleRef = useRef(true);
  const isFetchingRef = useRef(false);
  const activeProjectRef = useRef(activeProject);
  useEffect(() => { activeProjectRef.current = activeProject; }, [activeProject]);
  const deviceInfoRef = useRef(deviceInfo);
  useEffect(() => { deviceInfoRef.current = deviceInfo; }, [deviceInfo]);
  const deviceModelRef = useRef(deviceModel);
  useEffect(() => { deviceModelRef.current = deviceModel; }, [deviceModel]);
  const scrollToLineRef = useRef<((lineNumber: number) => void) | null>(null);
  const [armedSplitter, setArmedSplitter] = useState<'frames' | 'split' | 'studio' | null>(null);
  const splitterHoverTimerRef = useRef<number | null>(null);

  const handleSplitterMouseEnter = useCallback((which: 'frames' | 'split' | 'studio') => {
    if (splitterHoverTimerRef.current) window.clearTimeout(splitterHoverTimerRef.current);
    splitterHoverTimerRef.current = window.setTimeout(() => {
      setArmedSplitter(which);
    }, 80);
  }, []);

  const handleSplitterMouseLeave = useCallback(() => {
    if (splitterHoverTimerRef.current) {
      window.clearTimeout(splitterHoverTimerRef.current);
      splitterHoverTimerRef.current = null;
    }
    setArmedSplitter(null);
  }, []);

  const addTelemetryEvent = useCallback((category: TelemetryEvent['category'], message: string, data?: any, dag?: TelemetryEvent['dag']) => {
    let inferredDag = dag;
    if (!inferredDag) {
      const msg = message.toLowerCase();
      if (msg.includes('init') || msg.includes('calibrat') || msg.includes('ctrl+end') || msg.includes('ctrl+home') || msg.includes('workspace')) {
        inferredDag = 'initialize';
      } else if (msg.includes('node 5') || msg.includes('node 6') || msg.includes('position') || msg.includes('gutter ocr') || msg.includes('arrow_down') || (msg.includes('semaphore') && !msg.includes('3 and dag 4'))) {
        inferredDag = 'position_navigation';
      } else if (msg.includes('node 7') || msg.includes('node 8') || msg.includes('verification') || msg.includes('assemble') || msg.includes('qualifier') || msg.includes('semaphore between dag 3 and dag 4')) {
        inferredDag = 'verify_assemble';
      } else if (category === 'FRAME' || category === 'PACER' || msg.includes('frame') || msg.includes('capture') || msg.includes('ocr') || msg.includes('local_ai')) {
        inferredDag = 'capture_entire_markdown';
      } else {
        inferredDag = 'system';
      }
    }
    setEventsLog(prev => [...prev.slice(-499), { id: `${Date.now()}-${Math.random()}`, timestamp: new Date().toLocaleTimeString(), ts: Date.now(), category, message, data, dag: inferredDag }]);
  }, []);

  const handleDismissItem = async (itemId: string, dismissed: boolean) => {
    setDismissedItems(prev => {
      const next = dismissed ? Array.from(new Set([...prev, itemId])) : prev.filter(x => x !== itemId);
      try { localStorage.setItem('mc_dismissed_alignment_items', JSON.stringify(next)); } catch {}
      return next;
    });
    try {
      await api('/api/device/alignment/dismiss-item', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ item_id: itemId, dismissed }) });
    } catch {}
  };

  const handleTriggerAlignmentCheck = async () => {
    setIsCheckingAlignment(true);
    try {
      const res = await api('/api/device/alignment/check', { method: 'POST' });
      if (res.ok) setAlignmentData(await res.json());
    } finally { setIsCheckingAlignment(false); }
  };

  const applyClassifierResult = (resData: any, label: string) => {
    if (resData.alignment) setAlignmentData(resData.alignment);
    setStreamKey(Date.now());
    const count = resData.fixes_applied?.length ?? 1;
    addTelemetryEvent('SYSTEM', `Fixed ${count} ${label} issue(s) ✔`);
  };

  const handleFixClassifier = async (id: string) => {
    setFixingClassifierId(id);
    try {
      const res = await api(`/api/classifiers/${id}/fix`, { method: 'POST' });
      if (res.ok) applyClassifierResult(await res.json(), id);
    } finally { setFixingClassifierId(null); }
  };

  const handleFixAllClassifiers = async () => {
    setIsFixingAll(true);
    try {
      const res = await api('/api/classifiers/fix-all', { method: 'POST' });
      if (res.ok) applyClassifierResult(await res.json(), 'batch');
    } finally { setIsFixingAll(false); }
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'g') { e.preventDefault(); setShowGotoModal(true); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  useEffect(() => {
    const onVis = () => { isDocVisibleRef.current = !document.hidden; if (!document.hidden) setStreamKey(Date.now()); };
    document.addEventListener('visibilitychange', onVis);
    return () => document.removeEventListener('visibilitychange', onVis);
  }, []);

  const handleFramesResizer = (e: React.MouseEvent) => {
    e.preventDefault();
    setIsDraggingFrames(true);
    const startX = e.clientX, startW = framesPanelWidth;
    startDrag(
      m => { const w = Math.max(180, Math.min(600, startW + (m.clientX - startX))); setFramesPanelWidth(w); },
      () => { setIsDraggingFrames(false); try { localStorage.setItem('mc_frames_panel_width', String(framesPanelWidth)); } catch {} }
    );
  };

  const handleSplitResizer = (e: React.MouseEvent) => {
    e.preventDefault();
    setIsDraggingSplit(true);
    const startX = e.clientX, startPct = inspectorPercent;
    startDrag(
      m => { const p = Math.max(20, Math.min(80, startPct + ((m.clientX - startX) / (window.innerWidth - framesPanelWidth - (showStudioDrawer && !studioMinimized ? studioPanelWidth : 0) - 60)) * 100)); setInspectorPercent(p); },
      () => { setIsDraggingSplit(false); try { localStorage.setItem('mc_inspector_split_percent', String(inspectorPercent)); } catch {} }
    );
  };

  const handleStudioResizer = (e: React.MouseEvent) => {
    e.preventDefault();
    setIsDraggingStudio(true);
    const startX = e.clientX, startW = studioPanelWidth;
    startDrag(
      m => { const w = Math.max(320, Math.min(850, startW - (m.clientX - startX))); setStudioPanelWidth(w); },
      () => { setIsDraggingStudio(false); try { localStorage.setItem('mc_studio_panel_width', String(studioPanelWidth)); } catch {} }
    );
  };

  const handleSelectSerial = async (serial: string) => {
    try {
      const res = await api('/api/device/select', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ serial }) });
      if (res.ok) {
        const d = await res.json();
        const info = d.device_info || d;
        setDeviceInfo(info);
        if (typeof info?.disable_device_fallback === 'boolean') setDisableDeviceFallback(info.disable_device_fallback);
        if (Array.isArray(info?.disabled_devices)) setDisabledDevices(info.disabled_devices);
        if (info?.active_model) {
          const m = info.active_model.toLowerCase();
          const targetMod = m.includes('pixel_8') ? 'pixel_8' : 'pixel_10';
          const disList: string[] = Array.isArray(info.disabled_devices) ? info.disabled_devices : disabledDevices;
          if (!disList.includes(targetMod)) {
            setDeviceModel(targetMod);
            try { localStorage.setItem('mc_target_device_model', targetMod); } catch {}
          }
        }
        setStreamKey(Date.now());
      }
    } catch {}
  };

  const handleToggleDisableFallback = async (disable: boolean) => {
    setDisableDeviceFallback(disable);
    try {
      const res = await api('/api/device/fallback-policy', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ disable_device_fallback: disable })
      });
      if (res.ok) {
        const data = await res.json();
        if (data.device_info) setDeviceInfo(data.device_info);
        addTelemetryEvent(
          'SYSTEM',
          disable
            ? `Dedicated Device Mode ENABLED: Locked to ${deviceModel === 'pixel_8' ? 'Pixel 8' : 'Pixel 10'} (Auto-Fallback Disabled)`
            : 'Auto-Fallback Mode ENABLED between connected devices'
        );
      }
    } catch (err: any) {
      addTelemetryEvent('ERROR', `Failed to update fallback policy: ${err.message}`);
    }
  };

  const handleToggleDisableDeviceModel = async (model: 'pixel_8' | 'pixel_10', disabled?: boolean) => {
    const nextDisabled = disabled !== undefined ? disabled : !disabledDevices.includes(model);
    setDisabledDevices(prev => {
      const s = new Set(prev);
      if (nextDisabled) s.add(model);
      else s.delete(model);
      return Array.from(s);
    });
    try {
      const res = await api('/api/device/fallback-policy', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ toggle_device_disabled: model, disabled: nextDisabled })
      });
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data.disabled_devices)) setDisabledDevices(data.disabled_devices);
        if (data.device_info) {
          setDeviceInfo(data.device_info);
          if (data.device_info.active_model) {
            const nextMod = data.device_info.active_model.toLowerCase().includes('pixel_8') ? 'pixel_8' : 'pixel_10';
            setDeviceModel(nextMod);
            try { localStorage.setItem('mc_target_device_model', nextMod); } catch {}
          }
        }
        const devLabel = model === 'pixel_8' ? 'Pixel 8' : 'Pixel 10';
        addTelemetryEvent(
          'SYSTEM',
          nextDisabled
            ? `${devLabel} DISABLED in Small-Fling (Reserved for other app — will never auto-connect or fallback)`
            : `${devLabel} ENABLED in Small-Fling`
        );
      }
    } catch (err: any) {
      addTelemetryEvent('ERROR', `Failed to toggle device availability: ${err.message}`);
    }
  };

  const handleCloseKeyboard = async () => {
    setIsClosingKeyboard(true);
    try {
      const res = await api('/api/device/keyboard/close', { method: 'POST' });
      if (res.ok) addTelemetryEvent('SYSTEM', 'IME virtual keyboard dismissed via ADB');
    } finally { setIsClosingKeyboard(false); }
  };

  const handleToggleProhibitKeyboard = async (prohibit?: boolean) => {
    const nextVal = prohibit !== undefined ? prohibit : !desktopKeyboardProhibited;
    setIsTogglingKeyboardProhibit(true);
    try {
      const res = await api('/api/device/kiosk/keyboard-prohibit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prohibit: nextVal, serial: deviceInfo?.active_serial })
      });
      if (res.ok) {
        const data = await res.json();
        const effectiveVal = typeof data.desktop_keyboard_prohibited === 'boolean' ? data.desktop_keyboard_prohibited : nextVal;
        setDesktopKeyboardProhibited(effectiveVal);
        addTelemetryEvent(
          'SYSTEM',
          effectiveVal
            ? 'Desktop soft keyboard PROHIBITED at OS level (will never appear when clicking nodes)'
            : 'Desktop soft keyboard ALLOWED'
        );
      }
    } catch (err: any) {
      addTelemetryEvent('ERROR', `Failed to toggle keyboard prohibition: ${err.message}`);
    } finally {
      setIsTogglingKeyboardProhibit(false);
    }
  };

  const handleVerifyDesktopMode = async () => {
    try {
      const res = await api('/api/device/kiosk/desktop-mode/verify');
      if (res.ok) {
        const data = await res.json();
        setDesktopVerification(data);
        if (typeof data.desktop_mode_enabled === 'boolean') {
          setDesktopModeEnabled(data.desktop_mode_enabled);
        }
        addTelemetryEvent('SYSTEM', `Desktop Verification: ${data.message || 'Hardware checked'}`);
      }
    } catch (e: any) {
      addTelemetryEvent('ERROR', `Desktop verification error: ${e.message}`);
    }
  };

  const handleToggleDesktopMode = async (enable: boolean) => {
    setIsTogglingDesktopMode(true);
    try {
      const res = await api('/api/device/kiosk/desktop-mode', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enable, enabled: enable, serial: deviceInfo?.active_serial })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        const effectiveVal = typeof data.desktop_mode_enabled === 'boolean' ? data.desktop_mode_enabled : enable;
        setDesktopModeEnabled(effectiveVal);
        setDesktopVerification(data);
        if (effectiveVal) {
          if (data.hardware_connected) {
            setLiveMode('desktop');
            addTelemetryEvent('SYSTEM', `Desktop Mode ENABLED & CONNECTED: Display #${data.external_display_id || 11} (${data.resolution || 'DP Alt Mode'}). Mouse routed to monitor.`);
          } else {
            addTelemetryEvent('SYSTEM', 'Desktop Mode ARMED on Pixel 8: Developer options verified. Ready to plug in USB-C DP Alt Mode cable!');
          }
        } else {
          setLiveMode('phone');
          addTelemetryEvent('SYSTEM', 'Phone Screen Mode ENABLED: Mouse routed to phone (Display 0), kiosk unlocked, keyboard enabled for authentication.');
        }
        setStreamKey(Date.now());
        await fetchData();
      } else {
        addTelemetryEvent('ERROR', `Failed to toggle desktop mode: ${data.detail || res.statusText || 'Server error'}`);
      }
    } catch (err: any) {
      addTelemetryEvent('ERROR', `Failed to toggle desktop mode: ${err.message}`);
    } finally {
      setIsTogglingDesktopMode(false);
    }
  };

  const handleSelectDevice = async (dev: 'pixel_10' | 'pixel_8') => {
    if (disabledDevices.includes(dev)) {
      addTelemetryEvent('ERROR', `${dev === 'pixel_8' ? 'Pixel 8' : 'Pixel 10'} is currently disabled in Small-Fling. Enable it first in the Device drawer if you wish to select it.`);
      return;
    }
    setDeviceModel(dev);
    try {
      localStorage.setItem('mc_target_device_model', dev);
      const matchedDevice = deviceInfo?.devices?.find(d =>
        dev === 'pixel_8'
          ? (d.displayName === 'Pixel 8' || d.model.toLowerCase().includes('pixel_8') || d.raw?.toLowerCase().includes('husky') || (pixel8Ip && d.serial === pixel8Ip))
          : (d.displayName === 'Pixel 10' || d.model.toLowerCase().includes('pixel_10') || d.raw?.toLowerCase().includes('mustang') || (pixel10Ip && d.serial === pixel10Ip))
      );
      // Prioritize active connected matchedDevice serial over stale IP
      const targetSerial = matchedDevice?.serial || (dev === 'pixel_8' ? pixel8Ip : pixel10Ip);
      if (targetSerial && targetSerial.includes(':')) {
        if (dev === 'pixel_10') {
          setPixel10Ip(targetSerial);
          localStorage.setItem('mc_pixel_10_address', targetSerial);
        } else {
          setPixel8Ip(targetSerial);
          localStorage.setItem('mc_pixel_8_address', targetSerial);
        }
      }
      await api('/api/device/select', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          device_model: dev,
          serial: targetSerial || undefined,
          disable_device_fallback: disableDeviceFallback,
          disabled_devices: disabledDevices
        })
      });
      const info = await apiJson<DeviceInfoData>('/api/device/info');
      if (info) {
        setDeviceInfo(info);
        if (typeof info.disable_device_fallback === 'boolean') setDisableDeviceFallback(info.disable_device_fallback);
        if (Array.isArray(info.disabled_devices)) setDisabledDevices(info.disabled_devices);
      }
      setStreamKey(Date.now());
    } catch {}
  };

  const handleConnectAdbIp = async (ipTarget?: string, model?: 'pixel_8' | 'pixel_10') => {
    const targetModel = model || deviceModel;
    const target = (ipTarget || (targetModel === 'pixel_8' ? pixel8Ip : pixel10Ip)).trim();
    if (!target) return;
    setIsConnectingIp(true);
    const devLabel = targetModel === 'pixel_8' ? 'Pixel 8' : 'Pixel 10';
    setConnectStatusMsg(`⏳ Connecting to ${devLabel} (${target})...`);
    try {
      const res = await api('/api/device/connect-ip', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ip: target, device_model: targetModel })
      });
      const d = await res.json().catch(() => ({}));
      const isOk = res.ok && d.status === 'ok' && d.connected !== false;
      const effectiveAddr = d.address || d.detected_connect_address || target;
      if (effectiveAddr && !effectiveAddr.endsWith(':5555')) {
        if (targetModel === 'pixel_8') {
          setPixel8Ip(effectiveAddr);
          localStorage.setItem('mc_pixel_8_address', effectiveAddr);
        } else {
          setPixel10Ip(effectiveAddr);
          localStorage.setItem('mc_pixel_10_address', effectiveAddr);
        }
      }

      if (isOk) {
        setConnectStatusMsg(`✔ Connected to ${devLabel} (${d.address || target})`);
        if (d.device_info) {
          setDeviceInfo(d.device_info);
        } else {
          const info = await apiJson<DeviceInfoData>('/api/device/info');
          if (info) setDeviceInfo(info);
        }
        addTelemetryEvent('SYSTEM', `Connected to ${devLabel} at ${d.address || target} ✔`);
      } else {
        const rawNote = d.output && !String(d.detail || '').includes(d.output) ? ` [ADB: ${d.output}]` : '';
        setConnectStatusMsg(`✕ ${d.detail || d.output || 'Connection failed'}${rawNote}`);
      }
    } catch (e: any) {
      setConnectStatusMsg(`✕ Connect failed: ${e.message}`);
    } finally {
      setIsConnectingIp(false);
    }
  };

  const handlePairAdb = async (ipToPair?: string, codeToPair?: string, model?: 'pixel_8' | 'pixel_10') => {
    const targetModel = model || deviceModel;
    const target = (ipToPair || (targetModel === 'pixel_8' ? (deviceInfo?.pixel_8_pairing_address || pixel8Ip) : (deviceInfo?.pixel_10_pairing_address || pixel10Ip))).trim();
    const code = (codeToPair || pairCodeInput).trim();
    if (!code) {
      setPairStatusMsg('✕ Please enter the 6-digit pairing code shown on the phone.');
      return;
    }
    setIsPairing(true);
    const devLabel = targetModel === 'pixel_8' ? 'Pixel 8' : 'Pixel 10';
    setPairStatusMsg(`⏳ Pairing ${devLabel} at ${target || 'auto-detected port'}...`);
    try {
      const res = await api('/api/device/pair-ip', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ip: target, code, device_model: targetModel })
      });
      const d = await res.json().catch(() => ({}));
      const isPaired = res.ok && d.status === 'ok' && d.paired === true;

      const realConnectAddr = d.connect_address || d.detected_connect_address;
      if (realConnectAddr && !realConnectAddr.endsWith(':5555')) {
        if (targetModel === 'pixel_8') {
          setPixel8Ip(realConnectAddr);
          localStorage.setItem('mc_pixel_8_address', realConnectAddr);
        } else {
          setPixel10Ip(realConnectAddr);
          localStorage.setItem('mc_pixel_10_address', realConnectAddr);
        }
      }

      if (isPaired) {
        setPairCodeInput('');
        if (d.device_info) {
          setDeviceInfo(d.device_info);
        } else {
          const info = await apiJson<DeviceInfoData>('/api/device/info');
          if (info) setDeviceInfo(info);
        }
        if (d.connected) {
          setPairStatusMsg(`✔ Paired (${d.pair_address || target}) & Connected to ${devLabel} (${d.connect_address})!`);
          setConnectStatusMsg(`✔ Connected to ${devLabel} (${d.connect_address})`);
          addTelemetryEvent('SYSTEM', `Paired & connected ${devLabel} at ${d.connect_address} ✔`);
        } else {
          setPairStatusMsg(`⚠ Paired ${devLabel} (${d.pair_address || target}), but connect to ${d.connect_address || 'device'} needs retry: ${d.connect_output || 'Tap Connect'}`);
        }
      } else {
        const rawNote = d.output && !String(d.detail || '').includes(d.output) ? ` [ADB: ${d.output}]` : '';
        setPairStatusMsg(`✕ ${d.detail || d.output || 'Pairing failed — check the 6-digit code and port on the phone'}${rawNote}`);
        addTelemetryEvent('ERROR', `${devLabel} pairing failed: ${d.detail || d.output || 'Unknown error'}`);
      }
    } catch (e: any) {
      setPairStatusMsg(`✕ Network error during pairing: ${e.message}`);
    } finally {
      setIsPairing(false);
    }
  };

  const isFetchingDeviceRef = useRef(false);
  const fetchData = useCallback(async () => {
    if (!isDocVisibleRef.current || isFetchingRef.current) return;
    isFetchingRef.current = true;
    const t0 = performance.now();
    const tick = pollTickCounterRef.current++;
    const fetchHeavyMeta = tick === 0 || tick % 4 === 0 || isCaptureLoopRunning;

    const timedApi = (url: string) => {
      const opts: RequestInit = {};
      if (typeof AbortSignal !== 'undefined' && typeof (AbortSignal as any).timeout === 'function') {
        opts.signal = (AbortSignal as any).timeout(8000);
      }
      return api(url, opts);
    };

    try {
      const wasOffline = consecutivePollFailuresRef.current >= 2;
      // Offline circuit-breaker: when backend is already known unreachable, probe ONLY /api/health
      // instead of firing 7-10 parallel requests that flood Vite with ECONNREFUSED proxy errors.
      if (wasOffline) {
        let probeRes: Response | null = null;
        let probeFailureDetail = '';
        let probeSupervisorStatus: string | null = null;
        try {
          const probeOpts: RequestInit = {};
          if (typeof AbortSignal !== 'undefined' && typeof (AbortSignal as any).timeout === 'function') {
            probeOpts.signal = (AbortSignal as any).timeout(2500);
          }
          probeRes = await api('/api/health', probeOpts);
          if (!probeRes.ok) {
            probeFailureDetail = `/api/health -> HTTP ${probeRes.status}`;
            try {
              const errJson = await probeRes.clone().json();
              if (typeof errJson?.supervisor_status === 'string') {
                probeSupervisorStatus = errJson.supervisor_status;
              }
            } catch {}
          }
        } catch (err: any) {
          probeFailureDetail = `/api/health -> ${err?.name || 'NetworkError'}: ${err?.message || 'fetch failed'}`;
        }

        if (!probeRes || !probeRes.ok) {
          const elapsedMs = Math.round(performance.now() - t0);
          setLatencyMs(elapsedMs);
          setBackendSupervisorStatus(probeSupervisorStatus);
          const hadHttpProxyError = probeFailureDetail.includes('-> HTTP 502') || probeFailureDetail.includes('-> HTTP 503') || probeFailureDetail.includes('-> HTTP 504');
          const hadTimeoutError = probeFailureDetail.includes('AbortError') || probeFailureDetail.includes('TimeoutError');
          const usingSameOriginProxy = getActiveApiBase() === '' && CONFIGURED_API_BASE === '';
          let failedOverToDirect = false;
          let directProbeAlsoFailed = false;

          if (usingSameOriginProxy && !hadHttpProxyError && !hadTimeoutError) {
            // Confirm Vite itself is actually unreachable before failing over directly to port 8000
            const viteStillAlive = await isViteDevServerAlive();
            if (!viteStillAlive) {
              const directBase = getDirectBackendBase();
              try {
                const directOpts: RequestInit = {};
                if (typeof AbortSignal !== 'undefined' && typeof (AbortSignal as any).timeout === 'function') {
                  directOpts.signal = (AbortSignal as any).timeout(2500);
                }
                const directRes = await fetch(`${directBase}/api/health`, directOpts);
                if (directRes.ok) {
                  failedOverToDirect = true;
                  setActiveApiBase(directBase);
                  setActiveApiBaseState(directBase);
                  consecutivePollFailuresRef.current = 0;
                  lastProxyRecoveryProbeRef.current = Date.now();
                  setBackendConnected(true);
                  setConnectionBannerKind('vite_failover');
                  const portLabel = typeof window !== 'undefined' && window.location.port ? window.location.port : '5173';
                  const failoverNote = `Vite dev server (port ${portLabel}) unreachable — connected directly to ${directBase}`;
                  setBackendUnreachableReason(failoverNote);
                  addTelemetryEvent('SYSTEM', failoverNote);
                  wsReconnectNowRef.current?.();
                } else {
                  directProbeAlsoFailed = true;
                }
              } catch {
                directProbeAlsoFailed = true;
              }
            }
          } else if (getActiveApiBase() !== CONFIGURED_API_BASE) {
            setActiveApiBase(CONFIGURED_API_BASE);
            setActiveApiBaseState(CONFIGURED_API_BASE);
          }

          if (!failedOverToDirect) {
            consecutivePollFailuresRef.current += 1;
            const statusSuffix = probeSupervisorStatus ? `, supervisor=${probeSupervisorStatus}` : '';
            const diagSummary = `${probeFailureDetail} (${elapsedMs}ms, attempt #${consecutivePollFailuresRef.current}${statusSuffix})`;
            setBackendConnected(false);
            setConnectionBannerKind(directProbeAlsoFailed ? 'both_down' : 'fastapi_down');
            setBackendUnreachableReason(diagSummary);
            return;
          }
        } else {
          // /api/health just recovered! Reset failure counter and wake WebSocket immediately before full refresh.
          consecutivePollFailuresRef.current = 0;
          setBackendSupervisorStatus(null);
          setBackendConnected(true);
          setConnectionBannerKind('none');
          setBackendUnreachableReason('');
          addTelemetryEvent('SYSTEM', 'FastAPI backend recovered — restored live connection');
          wsReconnectNowRef.current?.();
        }
      }

      const coreSpecs: Array<{ key: string; url: string }> = [
        { key: 'projects', url: '/api/projects' },
        { key: 'document', url: '/api/document?summary_only=true' },
        { key: 'telemetry', url: '/api/telemetry' },
      ];
      if (fetchHeavyMeta || wasOffline) {
        coreSpecs.push(
          { key: 'frames', url: '/api/frames' },
          { key: 'queue', url: '/api/recapture-queue' },
          { key: 'config', url: '/api/config' },
          { key: 'mode', url: '/api/pipeline/mode' },
        );
      }

      const settled = await Promise.allSettled(coreSpecs.map((s) => timedApi(s.url)));
      const elapsedMs = Math.round(performance.now() - t0);
      setLatencyMs(elapsedMs);

      const resByKey: Record<string, Response | null> = {};
      const failureDetails: string[] = [];
      let detectedSupervisorStatus: string | null = null;
      let okCount = 0;

      for (let i = 0; i < coreSpecs.length; i++) {
        const spec = coreSpecs[i];
        const outcome = settled[i];
        if (outcome.status === 'fulfilled') {
          resByKey[spec.key] = outcome.value;
          if (outcome.value.ok) {
            okCount++;
          } else {
            failureDetails.push(`${spec.url} -> HTTP ${outcome.value.status}`);
            if (outcome.value.status === 503 && !detectedSupervisorStatus) {
              try {
                const errJson = await outcome.value.clone().json();
                if (typeof errJson?.supervisor_status === 'string') {
                  detectedSupervisorStatus = errJson.supervisor_status;
                }
              } catch {}
            }
          }
        } else {
          resByKey[spec.key] = null;
          const errName = (outcome.reason as any)?.name || 'NetworkError';
          const errMsg = (outcome.reason as any)?.message || String(outcome.reason || 'fetch failed');
          failureDetails.push(`${spec.url} -> ${errName}: ${errMsg}`);
        }
      }

      if (okCount > 0) {
        const recoveredFromFailure = consecutivePollFailuresRef.current >= 2;
        consecutivePollFailuresRef.current = 0;
        setBackendSupervisorStatus(null);
        setBackendConnected(true);
        if (recoveredFromFailure) {
          wsReconnectNowRef.current?.();
          setStreamKey(Date.now());
        }

        // If running in direct port-8000 failover mode, periodically check if Vite proxy (port 5173) recovered
        if (getActiveApiBase() !== CONFIGURED_API_BASE) {
          const now = Date.now();
          if (now - lastProxyRecoveryProbeRef.current >= 3000) {
            lastProxyRecoveryProbeRef.current = now;
            const probeOpts: RequestInit = {};
            if (typeof AbortSignal !== 'undefined' && typeof (AbortSignal as any).timeout === 'function') {
              probeOpts.signal = (AbortSignal as any).timeout(2000);
            }
            fetch(`${CONFIGURED_API_BASE}/api/health`, probeOpts)
              .then((r) => {
                if (r.ok) {
                  setActiveApiBase(CONFIGURED_API_BASE);
                  setActiveApiBaseState(CONFIGURED_API_BASE);
                  setConnectionBannerKind('none');
                  setBackendUnreachableReason('');
                  addTelemetryEvent('SYSTEM', 'Vite web server proxy recovered — restored primary connection');
                }
              })
              .catch(() => {});
          }
        } else {
          setConnectionBannerKind('none');
          setBackendUnreachableReason('');
        }
      } else {
        const hadHttpProxyError = failureDetails.some((d) => d.includes('-> HTTP 502') || d.includes('-> HTTP 503') || d.includes('-> HTTP 504'));
        const hadTimeoutError = failureDetails.some((d) => d.includes('AbortError') || d.includes('TimeoutError'));
        const usingSameOriginProxy = getActiveApiBase() === '' && CONFIGURED_API_BASE === '';
        let failedOverToDirect = false;
        let directProbeAlsoFailed = false;

        // Only fail over to port 8000 when Vite itself (/@vite/client) is genuinely unreachable,
        // NOT when an API call timed out or browser sockets were saturated by heavy work.
        if (usingSameOriginProxy && !hadHttpProxyError && !hadTimeoutError) {
          const viteStillAlive = await isViteDevServerAlive();
          if (!viteStillAlive) {
            const directBase = getDirectBackendBase();
            try {
              const probeOpts: RequestInit = {};
              if (typeof AbortSignal !== 'undefined' && typeof (AbortSignal as any).timeout === 'function') {
                probeOpts.signal = (AbortSignal as any).timeout(2500);
              }
              const directRes = await fetch(`${directBase}/api/health`, probeOpts);
              if (directRes.ok) {
                failedOverToDirect = true;
                setActiveApiBase(directBase);
                setActiveApiBaseState(directBase);
                consecutivePollFailuresRef.current = 0;
                lastProxyRecoveryProbeRef.current = Date.now();
                setBackendConnected(true);
                setConnectionBannerKind('vite_failover');
                const portLabel = typeof window !== 'undefined' && window.location.port ? window.location.port : '5173';
                const failoverNote = `Vite dev server (port ${portLabel}) unreachable — connected directly to ${directBase}`;
                setBackendUnreachableReason(failoverNote);
                addTelemetryEvent('SYSTEM', failoverNote);
              } else {
                directProbeAlsoFailed = true;
              }
            } catch {
              directProbeAlsoFailed = true;
            }
          }
        } else if (getActiveApiBase() !== CONFIGURED_API_BASE) {
          // Direct failover itself failed — reset back to configured base so next tick checks both
          setActiveApiBase(CONFIGURED_API_BASE);
          setActiveApiBaseState(CONFIGURED_API_BASE);
        }

        if (!failedOverToDirect) {
          consecutivePollFailuresRef.current += 1;
          setBackendSupervisorStatus(detectedSupervisorStatus);
          const diagSummary = `${failureDetails.slice(0, 2).join(' | ')} (${elapsedMs}ms, attempt #${consecutivePollFailuresRef.current})`;
          console.warn('[Small-Fling API Poll Failure]', diagSummary);
          // Require 2 consecutive full-poll failures to avoid false-positive banners on transient socket resets
          if (consecutivePollFailuresRef.current >= 2) {
            setBackendConnected(false);
            setConnectionBannerKind(directProbeAlsoFailed ? 'both_down' : 'fastapi_down');
            setBackendUnreachableReason(diagSummary);
            if (consecutivePollFailuresRef.current === 2) {
              addTelemetryEvent(
                'ERROR',
                directProbeAlsoFailed
                  ? `Vite proxy and FastAPI unreachable: ${diagSummary}`
                  : `FastAPI unreachable: ${diagSummary}`
              );
            }
          }
        }
      }

      const projRes = resByKey['projects'];
      const docRes = resByKey['document'];
      const framesRes = resByKey['frames'];
      const queueRes = resByKey['queue'];
      const cfgRes = resByKey['config'];
      const modeRes = resByKey['mode'];
      const telRes = resByKey['telemetry'];

      if (projRes?.ok) {
        try {
          const pList = await projRes.json();
          if (Array.isArray(pList)) {
            const filtered = pList.filter((p: any) => p && !deletedProjectIdsRef.current.has(p.id));
            setProjects(filtered);
            const act = filtered.find((p: any) => p.is_active) || filtered[0] || null;
            setActiveProject(act);
            if (!act) {
              setFrames([]);
              setDocumentData({ total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [] });
            }
          }
        } catch {}
      }
      if (docRes?.ok) {
        try {
          const d = await docRes.json();
          if (d) {
            setDocumentData(prev => ({
              ...prev,
              total_lines: d.total_lines ?? prev.total_lines,
              issue_count: d.issue_count ?? prev.issue_count,
              min_line: d.min_line ?? prev.min_line,
              max_line: d.max_line ?? prev.max_line,
              lines: d.lines && d.lines.length > 0 ? d.lines : prev.lines
            }));
            if (d.token_stats) setTokenStats(d.token_stats);
          }
        } catch {}
      }
      if (framesRes?.ok) {
        try {
          const fList: FrameData[] = await framesRes.json();
          if (Array.isArray(fList)) {
            setFrames(prev => {
              if (
                prev.length === fList.length &&
                prev.length > 0 &&
                prev[0].frame_id === fList[0].frame_id &&
                prev[prev.length - 1].frame_id === fList[fList.length - 1].frame_id &&
                prev[prev.length - 1].bottom_line === fList[fList.length - 1].bottom_line &&
                prev[prev.length - 1].status === fList[fList.length - 1].status &&
                prev.every((pf, idx) => {
                  const nf = fList[idx];
                  return (
                    pf.frame_id === nf.frame_id &&
                    pf.status === nf.status &&
                    pf.top_line === nf.top_line &&
                    pf.bottom_line === nf.bottom_line &&
                    pf.extracted_line_count === nf.extracted_line_count &&
                    pf.custom_offset_y === nf.custom_offset_y
                  );
                })
              ) {
                return prev;
              }
              return fList;
            });
            setSelectedFrameId((curr) => {
              if (curr && (fList.some((f) => f.frame_id === curr) || curr.startsWith('frame_'))) {
                return curr;
              }
              const savedFid = loadOcrInspectorState(activeProjectRef.current?.id).selectedFrameId;
              if (savedFid && (fList.some((f) => f.frame_id === savedFid) || savedFid.startsWith('frame_'))) {
                return savedFid;
              }
              return fList[fList.length - 1]?.frame_id ?? null;
            });
          }
        } catch {}
      }
      if (queueRes?.ok) {
        try {
          const q = await queueRes.json();
          if (Array.isArray(q)) setRecaptureQueue(q);
        } catch {}
      }
      if (cfgRes?.ok) {
        try {
          const c = await cfgRes.json();
          setApiKeyConfigured(Boolean(c.api_key_configured ?? c.gemini_api_key_configured));
          if (typeof c.auto_enter_pin === 'boolean') setAutoEnterPin(c.auto_enter_pin);
          if (c.device_pin) setDevicePinInput(c.device_pin);
        } catch {}
      }
      if (modeRes?.ok) { try { const m = await modeRes.json(); setPipelineMode(m.pipeline_mode); } catch {} }
      if (telRes?.ok) {
        try {
          const telJson = await telRes.json();
          const telPayload = telJson?.telemetry ? telJson.telemetry : telJson;
          if (telPayload) setTelemetry(telPayload);
          if (typeof telJson?.capture_loop_running === 'boolean') {
            setIsCaptureLoopRunning(telJson.capture_loop_running);
          } else if (typeof telJson?.loop_diagnosis?.loop_running === 'boolean') {
            setIsCaptureLoopRunning(telJson.loop_diagnosis.loop_running);
          }
        } catch {}
      }
    } catch (pollErr: any) {
      consecutivePollFailuresRef.current += 1;
      const reason = `${pollErr?.name || 'Error'}: ${pollErr?.message || String(pollErr)}`;
      console.warn('[Small-Fling API Poll Exception]', reason);
      if (consecutivePollFailuresRef.current >= 2) {
        setBackendConnected(false);
        setBackendUnreachableReason(reason);
      }
    }
    finally { isFetchingRef.current = false; }

    const shouldPollDeviceMeta = (tick === 0 || tick % 2 === 0) && consecutivePollFailuresRef.current === 0;
    if (shouldPollDeviceMeta && !isFetchingDeviceRef.current) {
      isFetchingDeviceRef.current = true;
      Promise.allSettled([
        timedApi('/api/device/info'),
        timedApi('/api/device/alignment'),
        timedApi('/api/device/desktop-mode')
      ]).then(async ([devOutcome, alignOutcome, deskOutcome]) => {
        const devRes = devOutcome.status === 'fulfilled' ? devOutcome.value : null;
        const alignRes = alignOutcome.status === 'fulfilled' ? alignOutcome.value : null;
        const deskRes = deskOutcome.status === 'fulfilled' ? deskOutcome.value : null;
        if (devRes?.ok) {
          try {
            const devData = await devRes.json();
            setDeviceInfo(devData);
            if (typeof devData?.disable_device_fallback === 'boolean') {
              setDisableDeviceFallback(devData.disable_device_fallback);
            }
            if (Array.isArray(devData?.disabled_devices)) {
              setDisabledDevices(devData.disabled_devices);
            }
            if (devData?.pixel_8_address && !String(devData.pixel_8_address).endsWith(':5555')) {
              setPixel8Ip(devData.pixel_8_address);
              try { localStorage.setItem('mc_pixel_8_address', devData.pixel_8_address); } catch {}
            }
            if (devData?.pixel_10_address && !String(devData.pixel_10_address).endsWith(':5555')) {
              setPixel10Ip(devData.pixel_10_address);
              try { localStorage.setItem('mc_pixel_10_address', devData.pixel_10_address); } catch {}
            }
            if (devData?.active_model) {
              const m = String(devData.active_model).toLowerCase();
              const targetMod = m.includes('pixel_8') ? 'pixel_8' : 'pixel_10';
              const disList: string[] = Array.isArray(devData?.disabled_devices) ? devData.disabled_devices : [];
              if (!disList.includes(targetMod)) {
                setDeviceModel(targetMod);
              }
            }
          } catch {}
        }
        if (alignRes?.ok) { try { setAlignmentData(await alignRes.json()); } catch {} }
        if (deskRes?.ok) {
          try {
            const d = await deskRes.json();
            if (typeof d.desktop_mode_enabled === 'boolean') setDesktopModeEnabled(d.desktop_mode_enabled);
            if (typeof d.desktop_keyboard_prohibited === 'boolean') setDesktopKeyboardProhibited(d.desktop_keyboard_prohibited);
            setDesktopVerification(d);
          } catch {}
        }
      }).catch(() => {}).finally(() => {
        isFetchingDeviceRef.current = false;
      });
    }
  }, []);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, POLL_INTERVAL_MS);
    return () => clearInterval(interval);
  }, [fetchData]);

  // Telemetry-directed polling while project initialization is running
  useEffect(() => {
    if (!projectInitProgress?.active || projectInitProgress.status !== 'running') return;
    const t = setInterval(async () => {
      try {
        const d = await apiJson<any>('/api/dag/status');
        const p = d?.dag?.groups?.initialize?.progress;
        if (p) {
          setProjectInitProgress(curr => {
            if (!curr || curr.status === 'completed') return curr;
            return {
              ...curr,
              percent: Math.max(curr.percent, p.percent || curr.percent),
              stage: p.stage || curr.stage,
              status: p.status || curr.status,
              totalLines: p.total_lines ?? curr.totalLines,
              error: p.error
            };
          });
          if (p.status === 'completed' || p.percent === 100) {
            fetchData();
          }
        }
      } catch {}
    }, 800);
    return () => clearInterval(t);
  }, [projectInitProgress?.active, projectInitProgress?.status, fetchData]);

  const handleSwitchProject = async (id: string) => {
    try {
      const res = await api(`/api/projects/${encodeURIComponent(id)}/activate`, { method: 'POST' });
      if (res.ok) {
        const data = await res.json().catch(() => null);
        if (data?.project) {
          setActiveProject(data.project);
        }
        if (Array.isArray(data?.projects)) {
          setProjects(data.projects.filter((p: any) => p && !deletedProjectIdsRef.current.has(p.id)));
        }
        const nextFrames: FrameData[] = Array.isArray(data?.frames) ? data.frames : [];
        setFrames(nextFrames);
        setSelectedFrameIds(new Set());
        setSelectedLineNumbers(new Set());
        const sortedNext = [...nextFrames].sort(
          (a, b) =>
            (a.page_index || 0) - (b.page_index || 0) ||
            (a.created_at || '').localeCompare(b.created_at || '') ||
            (a.top_line || 0) - (b.top_line || 0)
        );
        const initialFrame = sortedNext[0] || null;
        setSelectedFrameId(initialFrame ? initialFrame.frame_id : null);
        setOcrInspectImageId(initialFrame ? initialFrame.frame_id : 'dag_node3_capture_temp');
        if (initialFrame) {
          setInspectorMode(curr => (curr === 'ocr_inspect' ? 'ocr_inspect' : 'single'));
          if (traceFrameId) {
            setTraceFrameId(initialFrame.frame_id);
          }
        } else {
          setInspectorMode('live');
          if (traceFrameId) {
            setTraceFrameId(null);
          }
        }
        if (data?.document) {
          setDocumentData({
            total_lines: data.document.total_lines ?? 0,
            issue_count: data.document.issue_count ?? 0,
            min_line: data.document.min_line ?? 0,
            max_line: data.document.max_line ?? 0,
            lines: Array.isArray(data.document.lines) ? data.document.lines : []
          });
          if (data.document.token_stats) {
            setTokenStats(data.document.token_stats);
          }
        }
        if (data?.telemetry) {
          setTelemetry(prev => ({ ...prev, ...data.telemetry }));
        }
        if (data?.token_stats) {
          setTokenStats(data.token_stats);
        }
        if (data?.multipart_state) {
          setMultipartState(prev => ({ ...prev, ...data.multipart_state }));
        }
        fetchLazyLines(1, Math.max(60, lazyWindowSize), false);
      }
    } catch (e) {
      console.error('[App] handleSwitchProject error:', e);
    }
    await fetchData();
  };

  const handleActivateBundlePart = async (
    partNumber: number,
    fileName?: string,
    bundleId?: string,
    bundleName?: string,
    totalParts?: number
  ) => {
    // Cancel any prior in-flight bundle part switch immediately so rapid sidebar browsing
    // never queues multiple concurrent POSTs or saturates browser HTTP/1.1 connections.
    activatePartAbortRef.current?.abort();
    const controller = new AbortController();
    activatePartAbortRef.current = controller;
    const timeoutId = window.setTimeout(() => controller.abort(), 12000);
    // Only navigate Microsoft Teams on the phone when actively scanning in Capture mode;
    // when browsing parts in OCR Inspector / Analyzer Sandbox or while idle, switch UI instantly!
    const shouldSwitchDevice = workspaceMode === 'capture_dag' && isCaptureLoopRunning;
    let hydratedDirectly = false;
    try {
      const res = await api('/api/dag/multipart/activate-part', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal: controller.signal,
        body: JSON.stringify({
          part_number: partNumber,
          file_name: fileName,
          bundle_id: bundleId,
          bundle_name: bundleName,
          total_parts: totalParts,
          serial: deviceInfo?.active_serial,
          switch_device_file: shouldSwitchDevice,
          resume_scan_if_running: isCaptureLoopRunning
        })
      });
      if (controller.signal.aborted) return;
      if (res.ok) {
        const data = await res.json().catch(() => null);
        if (controller.signal.aborted) return;
        hydratedDirectly = Boolean(data?.project);
        if (data?.project) setActiveProject(data.project);
        if (Array.isArray(data?.projects)) {
          setProjects(data.projects.filter((p: any) => p && !deletedProjectIdsRef.current.has(p.id)));
        }
        if (Array.isArray(data?.frames)) {
          const nextFrames: FrameData[] = data.frames;
          setFrames(nextFrames);
          setSelectedFrameIds(new Set());
          setSelectedLineNumbers(new Set());
          const sortedNext = [...nextFrames].sort(
            (a, b) =>
              (a.page_index || 0) - (b.page_index || 0) ||
              (a.created_at || '').localeCompare(b.created_at || '') ||
              (a.top_line || 0) - (b.top_line || 0)
          );
          const initialFrame = sortedNext[0] || null;
          setSelectedFrameId(initialFrame ? initialFrame.frame_id : null);
          setOcrInspectImageId(initialFrame ? initialFrame.frame_id : 'dag_node3_capture_temp');
          if (!initialFrame) {
            setInspectorMode('live');
          }
        }
        if (data?.document) {
          setDocumentData({
            total_lines: data.document.total_lines ?? 0,
            issue_count: data.document.issue_count ?? 0,
            min_line: data.document.min_line ?? 0,
            max_line: data.document.max_line ?? 0,
            lines: Array.isArray(data.document.lines) ? data.document.lines : []
          });
        }
        if (data?.telemetry) {
          setTelemetry(prev => ({ ...prev, ...data.telemetry }));
        }
        if (data?.multipart_state) {
          setMultipartState(prev => ({ ...prev, ...data.multipart_state }));
        }
        if (data?.message) {
          addTelemetryEvent('SYSTEM', data.message, null, 'markdown_file_change');
        }
      }
    } catch (e: any) {
      if (e?.name !== 'AbortError') {
        console.error('[App] handleActivateBundlePart error:', e);
      }
    } finally {
      window.clearTimeout(timeoutId);
      if (activatePartAbortRef.current === controller) {
        activatePartAbortRef.current = null;
      }
    }
    if (!hydratedDirectly && !controller.signal.aborted) {
      await fetchData();
    }
  };

  const isCreatingProjectRef = useRef(false);
  const handleCreateProject = async (overrideName?: string, autoStartLoop?: boolean) => {
    if (isCreatingProjectRef.current) return;
    const projName = (typeof overrideName === 'string' ? overrideName : newProject.name).trim();
    if (!projName) return;
    isCreatingProjectRef.current = true;

    setInspectorMode('live');
    setOcrInspectImageId('');
    setShowDag(true);
    setSelectedDag('all');
    setProjectInitProgress(null);
    addTelemetryEvent('SYSTEM', `Created project "${projName}" (Ready to run loop)`, null, 'initialize');
    setShowNewProjectModal(false);

    try {
      const selectedProf = deviceProfiles.find(p => p.id === newProject.deviceProfileId);
      const payload: any = {
        name: projName,
        description: newProject.desc || (alignmentData?.file_name ? `File: ${alignmentData.file_name}` : ''),
        target_total_lines: newProject.target,
        lock_device: newProject.lockDevice
      };
      if (selectedProf && selectedProf.id !== 'auto') {
        payload.device_model = selectedProf.model_name || selectedProf.id;
        payload.device_name = selectedProf.display_name || selectedProf.name;
        payload.target_dpi = selectedProf.target_dpi;
        payload.display_width = selectedProf.display_width;
        payload.display_height = selectedProf.display_height;
        payload.display_id = selectedProf.display_id;
        payload.lines_per_page = selectedProf.lines_per_page;
        payload.step_size = selectedProf.step_size;
        payload.scroll_padding_lines = selectedProf.scroll_padding_lines ?? 4;
        payload.arrow_count_init = selectedProf.arrow_count_init ?? ((selectedProf.lines_per_page + (selectedProf.scroll_padding_lines ?? 4)) * 2);
        payload.arrow_count_step = selectedProf.arrow_count_step ?? (selectedProf.lines_per_page + (selectedProf.scroll_padding_lines ?? 4));
        payload.hid_config = selectedProf.hid_config;
      }
      const res = await api('/api/projects', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      if (res.ok) {
        setNewProject({ name: '', desc: '', target: 0, deviceProfileId: 'auto', lockDevice: true });
        await fetchData();
        if (autoStartLoop) {
          await handleStartStopCaptureLoop(true);
        }
      } else {
        const errData = await res.json().catch(() => ({ detail: 'Failed to create project' }));
        setProjectInitProgress(prev => prev ? ({ ...prev, status: 'error', error: errData.detail || 'Failed to create project', stage: 'Project creation failed' }) : null);
      }
    } catch (e: any) {
      setProjectInitProgress(prev => prev ? ({ ...prev, status: 'error', error: e.message, stage: 'Network error creating project' }) : null);
    } finally {
      isCreatingProjectRef.current = false;
    }
  };

  const fetchDeviceProfiles = useCallback(async () => {
    try {
      const res = await api('/api/device/profiles');
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data)) {
          setDeviceProfiles(data);
        }
      }
    } catch {}
  }, []);

  useEffect(() => {
    fetchDeviceProfiles();
  }, [fetchDeviceProfiles]);

  useEffect(() => {
    if (activeProject) {
      if (activeProject.device_model) setDeviceModelInput(activeProject.device_model);
      if (activeProject.device_name) setDeviceNameInput(activeProject.device_name);
      if (activeProject.target_dpi) setTargetDpiInput(activeProject.target_dpi);
      if (activeProject.display_width) setDisplayWidthInput(activeProject.display_width);
      if (activeProject.display_height) setDisplayHeightInput(activeProject.display_height);
      if (activeProject.display_id !== undefined && activeProject.display_id !== null) setDisplayIdInput(activeProject.display_id);
      if (activeProject.lines_per_page) setLinesPerPageInput(activeProject.lines_per_page);
      if (activeProject.step_size) setStepSizeInput(activeProject.step_size);
      if (activeProject.scroll_padding_lines !== undefined && activeProject.scroll_padding_lines !== null) {
        setScrollPaddingLinesInput(activeProject.scroll_padding_lines);
      }
      if (activeProject.arrow_count_init !== undefined && activeProject.arrow_count_init !== null) {
        setArrowCountInitInput(activeProject.arrow_count_init);
      }
      if (activeProject.arrow_count_step !== undefined && activeProject.arrow_count_step !== null) {
        setArrowCountStepInput(activeProject.arrow_count_step);
      }
      if (activeProject.settle_delay_ms) setSettleDelayInput(activeProject.settle_delay_ms);
      setLockDeviceInput(Boolean(activeProject.lock_device));
      if (activeProject.hid_config) {
        const hc = activeProject.hid_config;
        if (hc.ctrl_key) setHidCtrlKey(hc.ctrl_key);
        if (hc.home_key) setHidHomeKey(hc.home_key);
        if (hc.end_key) setHidEndKey(hc.end_key);
        if (hc.down_key) setHidDownKey(hc.down_key);
        if (hc.repeat_delay_ms) setHidRepeatDelay(hc.repeat_delay_ms);
        if (hc.action_settle_ms) setHidActionSettle(hc.action_settle_ms);
        if (hc.dispatch_method) setHidDispatchMethod(hc.dispatch_method);
      }
    }
  }, [activeProject?.id]);

  const handleExtractDeviceHardwareSpecs = async () => {
    setIsLoadingSpecs(true);
    setDeviceConfigFeedback(null);
    try {
      const ser = deviceInfo?.active_serial || deviceInfo?.target_serial || '';
      const res = await api(`/api/device/extract-specs${ser ? `?serial=${encodeURIComponent(ser)}` : ''}`);
      if (res.ok) {
        const data = await res.json();
        if (data.specs) {
          const sp: DeviceHardwareSpecs = data.specs;
          setExtractedSpecs(sp);
          setDeviceModelInput(sp.model || 'unknown');
          setDeviceNameInput(`${sp.manufacturer || 'Android'} ${sp.model || 'Device'}`.trim());
          setTargetDpiInput(sp.active_dpi || 220);
          setDisplayWidthInput(sp.display_width || 1920);
          setDisplayHeightInput(sp.display_height || 1080);
          setDisplayIdInput(sp.display_id ?? 8);
          setLinesPerPageInput(sp.lines_per_page || 49);
          setStepSizeInput(sp.step_size || 48);
          if (sp.scroll_padding_lines !== undefined) setScrollPaddingLinesInput(sp.scroll_padding_lines);
          if (sp.arrow_count_init !== undefined) setArrowCountInitInput(sp.arrow_count_init);
          if (sp.arrow_count_step !== undefined) setArrowCountStepInput(sp.arrow_count_step);
          setSettleDelayInput(sp.settle_delay_ms || 50);
          if (sp.hid_config) {
            setHidCtrlKey(sp.hid_config.ctrl_key || 113);
            setHidHomeKey(sp.hid_config.home_key || 122);
            setHidEndKey(sp.hid_config.end_key || 123);
            setHidDownKey(sp.hid_config.down_key || 20);
            setHidRepeatDelay(sp.hid_config.repeat_delay_ms || 15);
            setHidActionSettle(sp.hid_config.action_settle_ms || 50);
            if (sp.hid_config.dispatch_method) setHidDispatchMethod(sp.hid_config.dispatch_method);
          }
          setDeviceConfigFeedback({ success: true, message: `Hardware specs live-extracted from ${sp.model} (${sp.active_dpi} DPI, ${sp.display_width}x${sp.display_height})` });
        }
      } else {
        const err = await res.json().catch(() => ({ detail: 'Failed to extract specs' }));
        setDeviceConfigFeedback({ success: false, message: err.detail || 'Failed to extract hardware specs' });
      }
    } catch (e: any) {
      setDeviceConfigFeedback({ success: false, message: e.message || 'Error extracting hardware specs' });
    } finally {
      setIsLoadingSpecs(false);
    }
  };

  const handleApplyCharacteristicsToDevice = async () => {
    setIsApplyingCharacteristics(true);
    setDeviceConfigFeedback(null);
    try {
      const ser = deviceInfo?.active_serial || deviceInfo?.target_serial || '';
      const res = await api('/api/device/apply-characteristics', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          serial: ser,
          target_dpi: Number(targetDpiInput),
          display_id: Number(displayIdInput),
          width: Number(displayWidthInput),
          height: Number(displayHeightInput),
          device_model: deviceModelInput,
          lines_per_page: Number(linesPerPageInput),
          step_size: Number(stepSizeInput),
          scroll_padding_lines: Number(scrollPaddingLinesInput),
          arrow_count_init: Number(arrowCountInitInput),
          arrow_count_step: Number(arrowCountStepInput),
          settle_delay_ms: Number(settleDelayInput),
          hid_config: {
            ctrl_key: Number(hidCtrlKey),
            home_key: Number(hidHomeKey),
            end_key: Number(hidEndKey),
            down_key: Number(hidDownKey),
            repeat_delay_ms: Number(hidRepeatDelay),
            action_settle_ms: Number(hidActionSettle),
            scroll_padding_lines: Number(scrollPaddingLinesInput),
            arrow_count_init: Number(arrowCountInitInput),
            arrow_count_step: Number(arrowCountStepInput),
            dispatch_method: hidDispatchMethod
          }
        })
      });
      if (res.ok) {
        const data = await res.json();
        setDeviceConfigFeedback({ success: true, message: `Characteristics applied: ${data.active_dpi} DPI, ${data.lines_per_page} LPP, factor ${data.dpi_factor}x ✔` });
        await fetchData();
      } else {
        const err = await res.json().catch(() => ({ detail: 'Failed to apply characteristics' }));
        setDeviceConfigFeedback({ success: false, message: err.detail || 'Failed to apply characteristics' });
      }
    } catch (e: any) {
      setDeviceConfigFeedback({ success: false, message: e.message || 'Error applying characteristics' });
    } finally {
      setIsApplyingCharacteristics(false);
    }
  };

  const handleSaveProjectDeviceSettings = async () => {
    if (!activeProject) {
      setDeviceConfigFeedback({ success: false, message: 'No active project selected' });
      return;
    }
    setDeviceConfigFeedback(null);
    try {
      const res = await api(`/api/projects/${activeProject.id}/device-settings`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          device_model: deviceModelInput,
          device_name: deviceNameInput,
          device_serial: deviceInfo?.active_serial || '',
          target_dpi: Number(targetDpiInput),
          display_width: Number(displayWidthInput),
          display_height: Number(displayHeightInput),
          display_id: Number(displayIdInput),
          lines_per_page: Number(linesPerPageInput),
          step_size: Number(stepSizeInput),
          scroll_padding_lines: Number(scrollPaddingLinesInput),
          arrow_count_init: Number(arrowCountInitInput),
          arrow_count_step: Number(arrowCountStepInput),
          settle_delay_ms: Number(settleDelayInput),
          lock_device: Boolean(lockDeviceInput),
          hid_config: {
            ctrl_key: Number(hidCtrlKey),
            home_key: Number(hidHomeKey),
            end_key: Number(hidEndKey),
            down_key: Number(hidDownKey),
            repeat_delay_ms: Number(hidRepeatDelay),
            action_settle_ms: Number(hidActionSettle),
            scroll_padding_lines: Number(scrollPaddingLinesInput),
            arrow_count_init: Number(arrowCountInitInput),
            arrow_count_step: Number(arrowCountStepInput),
            dispatch_method: hidDispatchMethod
          }
        })
      });
      if (res.ok) {
        const data = await res.json();
        if (data.project) {
          setActiveProject(data.project);
        }
        setDeviceConfigFeedback({ success: true, message: `Project device settings saved (${lockDeviceInput ? '🔒 LOCKED to ' + (deviceNameInput || deviceModelInput) : '🔓 UNLOCKED / Dynamic'})` });
        await fetchData();
      } else {
        const err = await res.json().catch(() => ({ detail: 'Failed to save project device settings' }));
        setDeviceConfigFeedback({ success: false, message: err.detail || 'Failed to update settings' });
      }
    } catch (e: any) {
      setDeviceConfigFeedback({ success: false, message: e.message || 'Error saving settings' });
    }
  };

  const handleToggleProjectLock = async () => {
    if (!activeProject) return;
    const nextLocked = !lockDeviceInput;
    setLockDeviceInput(nextLocked);
    try {
      const res = await api(`/api/projects/${activeProject.id}/lock-device`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ lock_device: nextLocked })
      });
      if (res.ok) {
        const data = await res.json();
        if (data.project) {
          setActiveProject(data.project);
        }
        setDeviceConfigFeedback({
          success: true,
          message: nextLocked ? '🔒 Project locked to this device. DAG runs will enforce exact hardware match.' : '🔓 Project unlocked. DAG runs will dynamically adapt to any connected device.'
        });
        await fetchData();
      }
    } catch {}
  };

  const handleSelectProfilePreset = (profId: string) => {
    setSelectedProfileId(profId);
    if (profId === 'custom') return;
    const p = deviceProfiles.find(x => x.id === profId);
    if (p) {
      setDeviceModelInput(p.model_name || p.id);
      setDeviceNameInput(p.display_name || p.name || p.id);
      if (p.target_dpi) setTargetDpiInput(p.target_dpi);
      if (p.display_width) setDisplayWidthInput(p.display_width);
      if (p.display_height) setDisplayHeightInput(p.display_height);
      if (p.display_id !== undefined && p.display_id !== null) setDisplayIdInput(p.display_id);
      if (p.lines_per_page) setLinesPerPageInput(p.lines_per_page);
      if (p.step_size) setStepSizeInput(p.step_size);
      if (p.scroll_padding_lines !== undefined) setScrollPaddingLinesInput(p.scroll_padding_lines);
      if (p.arrow_count_init !== undefined) setArrowCountInitInput(p.arrow_count_init);
      if (p.arrow_count_step !== undefined) setArrowCountStepInput(p.arrow_count_step);
      if (p.settle_delay_ms) setSettleDelayInput(p.settle_delay_ms);
      if (p.hid_config) {
        if (p.hid_config.ctrl_key) setHidCtrlKey(p.hid_config.ctrl_key);
        if (p.hid_config.home_key) setHidHomeKey(p.hid_config.home_key);
        if (p.hid_config.end_key) setHidEndKey(p.hid_config.end_key);
        if (p.hid_config.down_key) setHidDownKey(p.hid_config.down_key);
        if (p.hid_config.repeat_delay_ms) setHidRepeatDelay(p.hid_config.repeat_delay_ms);
        if (p.hid_config.action_settle_ms) setHidActionSettle(p.hid_config.action_settle_ms);
        if (p.hid_config.dispatch_method) setHidDispatchMethod(p.hid_config.dispatch_method);
      }
    }
  };

  const handleSaveNewProfile = async () => {
    const profName = prompt('Enter a name for this device profile preset:', deviceNameInput || deviceModelInput);
    if (!profName) return;
    setIsSavingDeviceProfile(true);
    try {
      const profId = profName.toLowerCase().replace(/[^a-z0-9_-]/g, '_');
      const res = await api('/api/device/profiles', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: profId,
          name: profName,
          display_name: profName,
          model_name: deviceModelInput,
          manufacturer: extractedSpecs?.manufacturer || 'Android',
          serial: deviceInfo?.active_serial || '',
          target_dpi: Number(targetDpiInput),
          display_width: Number(displayWidthInput),
          display_height: Number(displayHeightInput),
          display_id: Number(displayIdInput),
          lines_per_page: Number(linesPerPageInput),
          step_size: Number(stepSizeInput),
          scroll_padding_lines: Number(scrollPaddingLinesInput),
          arrow_count_init: Number(arrowCountInitInput),
          arrow_count_step: Number(arrowCountStepInput),
          settle_delay_ms: Number(settleDelayInput),
          hid_config: {
            ctrl_key: Number(hidCtrlKey),
            home_key: Number(hidHomeKey),
            end_key: Number(hidEndKey),
            down_key: Number(hidDownKey),
            repeat_delay_ms: Number(hidRepeatDelay),
            action_settle_ms: Number(hidActionSettle),
            scroll_padding_lines: Number(scrollPaddingLinesInput),
            arrow_count_init: Number(arrowCountInitInput),
            arrow_count_step: Number(arrowCountStepInput),
            dispatch_method: hidDispatchMethod
          }
        })
      });
      if (res.ok) {
        await fetchDeviceProfiles();
        setSelectedProfileId(profId);
        setDeviceConfigFeedback({ success: true, message: `Profile preset "${profName}" saved successfully!` });
      }
    } catch (e: any) {
      setDeviceConfigFeedback({ success: false, message: e.message || 'Failed to save profile' });
    } finally {
      setIsSavingDeviceProfile(false);
    }
  };

  const handleGotoLine = async () => {
    const lineNum = Number(gotoTargetLine);
    if (!lineNum || lineNum <= 0) return;
    setIsNavigating(true);
    setNavStatus(`Navigating to Line #${lineNum}...`);
    try {
      const res = await api('/api/device/goto-line', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ target_line: lineNum }) });
      const d = await res.json();
      if (res.ok) {
        setNavStatus(d.reached ? `Reached Line #${d.current_top_line} ✔` : `Stopped at Line #${d.current_top_line} ⚠️`);
        setStreamKey(Date.now());
      } else { setNavStatus(`Error: ${d.detail || 'Navigation failed'}`); }
    } catch (e: any) { setNavStatus(`Navigation failed: ${e.message}`); }
    finally { setIsNavigating(false); }
  };

  const handleSendControlKey = async (keyName: string) => {
    setIsNavigating(true);
    setNavStatus(`Sending Ctrl+${keyName}...`);
    try {
      const res = await api(`/api/device/key/${keyName}`, { method: 'POST' });
      const d = await res.json();
      if (res.ok) {
        setNavStatus(`Dispatched Ctrl+${keyName}. Current Top: Ln ${d.top_line || 'unknown'} ✔`);
        setStreamKey(Date.now());
      } else { setNavStatus(`Error: ${d.detail}`); }
    } catch (e: any) { setNavStatus(`Error: ${e.message}`); }
    finally { setIsNavigating(false); }
  };

  const handleDeleteProject = async (id: string, name?: string) => {
    const projName = name || projects.find(p => p.id === id)?.name || id;
    console.log('[App] handleDeleteProject initiated for:', id, projName);
    const ok = await confirm({
      title: 'Delete Project',
      message: `Permanently delete project "${projName}" and all of its captured frames and ledger data?`,
      variant: 'danger',
      confirmText: 'Delete Project'
    });
    console.log('[App] confirm modal result:', ok);
    if (!ok) return;

    const wasActiveBeforeDelete = activeProjectRef.current?.id === id;
    deletedProjectIdsRef.current.add(id);
    setDeletingProjectId(id);
    setProjects(prev => {
      const remaining = prev.filter(p => p.id !== id);
      if (wasActiveBeforeDelete) {
        const nextActive = remaining.find(p => p.is_active) || remaining[0] || null;
        setActiveProject(nextActive);
      }
      return remaining;
    });
    if (wasActiveBeforeDelete) {
      setFrames([]);
      setSelectedFrameId(null);
      setSelectedFrameIds(new Set());
      setSelectedLineNumbers(new Set());
      setDocumentData({ total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [] });
      setInspectorMode('live');
      setOcrInspectImageId('');
    }

    try {
      console.log(`[App] Sending DELETE /api/projects/${id}`);
      const res = await api(`/api/projects/${id}`, { method: 'DELETE' });
      console.log(`[App] DELETE /api/projects/${id} response status:`, res.status, res.ok);
      if (res.ok || res.status === 404) {
        const delData = await res.json().catch(() => null);
        if (Array.isArray(delData?.projects)) {
          const filtered = delData.projects.filter((p: any) => p && !deletedProjectIdsRef.current.has(p.id));
          setProjects(filtered);
          const nextAct = (delData.active_project && !deletedProjectIdsRef.current.has(delData.active_project.id))
            ? delData.active_project
            : (filtered.find((p: any) => p.is_active) || filtered[0] || null);
          setActiveProject(nextAct);
          if (delData?.multipart_state) {
            setMultipartState(delData.multipart_state);
          } else if (!nextAct) {
            setMultipartState(prev => ({
              ...prev,
              is_multipart: false,
              folder_name: '',
              base_prefix: '',
              current_part: undefined,
              total_parts: undefined,
              next_part_number: null,
              next_file_name: null,
              available_parts: [],
              predetermined_parts: [],
              exported_parts: [],
              bundle_totals: undefined,
            }));
          }
          if (delData?.telemetry) {
            setTelemetry(delData.telemetry);
          }
          if (!nextAct) {
            setFrames([]);
            setSelectedFrameId(null);
            setSelectedFrameIds(new Set());
            setSelectedLineNumbers(new Set());
            setDocumentData({ total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [] });
            setAlignmentData(prev => ({ ...prev, file_name: '', part_number: undefined, total_parts: undefined, is_multipart: false }));
            setTelemetry(prev => ({
              ...prev,
              codescan_hierarchy: undefined,
              active_codescan_file: null,
              part_header_metadata: undefined,
              ocr_steering_guide: undefined,
              process_accuracy: undefined,
            }));
            setInspectorMode('live');
            setOcrInspectImageId('');
          }
        }
        addTelemetryEvent('SYSTEM', `Deleted project "${projName}" (${id})`);
      } else {
        deletedProjectIdsRef.current.delete(id);
        await fetchData();
        const err = await res.json().catch(() => ({ detail: 'Failed to delete project' }));
        console.error('[App] DELETE failed:', err);
        await showAlert({ title: 'Delete Failed', message: err.detail || 'Failed to delete project.', variant: 'danger' });
      }
    } catch (e: any) {
      deletedProjectIdsRef.current.delete(id);
      await fetchData();
      console.error('[App] DELETE exception:', e);
      await showAlert({ title: 'Delete Error', message: e.message || 'Network error deleting project.', variant: 'danger' });
    } finally {
      setDeletingProjectId(null);
    }
  };

  const handleExportMarkdown = async (projectIdOrEvent?: string | React.MouseEvent, projectName?: string) => {
    const targetPid = typeof projectIdOrEvent === 'string' && projectIdOrEvent.trim() ? projectIdOrEvent.trim() : activeProject?.id;
    const targetName = projectName || (targetPid ? projects.find(p => p.id === targetPid)?.name : undefined) || activeProject?.name || 'document';
    setIsExportingMarkdown(true);
    try {
      const endpoint = targetPid
        ? `${API_BASE}/api/projects/${encodeURIComponent(targetPid)}/export-markdown`
        : `${API_BASE}/api/document/export-markdown`;
      const res = await fetch(endpoint);
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Failed to export markdown file');
      }
      const headerCount = Number(res.headers.get('x-markdown-download-count'));
      if (targetPid) {
        setProjects(prev => prev.map(p => {
          if (p.id !== targetPid) return p;
          const nextCount = Number.isFinite(headerCount) && headerCount > 0 ? headerCount : ((p.markdown_download_count ?? 0) + 1);
          return { ...p, markdown_download_count: nextCount };
        }));
        setActiveProject(prev => {
          if (!prev || prev.id !== targetPid) return prev;
          const nextCount = Number.isFinite(headerCount) && headerCount > 0 ? headerCount : ((prev.markdown_download_count ?? 0) + 1);
          return { ...prev, markdown_download_count: nextCount };
        });
      }
      const blob = await res.blob();
      const disposition = res.headers.get('content-disposition');
      let filename = `${targetName}.md`;
      if (disposition && disposition.includes('filename=')) {
        const match = disposition.match(/filename="?([^";]+)"?/);
        if (match && match[1]) filename = match[1];
      }
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);
      addTelemetryEvent('SYSTEM', `Verified lines saved as markdown: ${filename} ✔`, undefined, 'system');
    } catch (e: any) {
      console.error('[App] handleExportMarkdown error:', e);
      await showAlert({ title: 'Export Failed', message: e.message || 'Could not export markdown file.', variant: 'danger' });
    } finally {
      setIsExportingMarkdown(false);
    }
  };

  const handleExportProject = async (projectId: string, projectName?: string, includeBundle: boolean = true) => {
    setIsExportingProject(true);
    try {
      const res = await fetch(`${API_BASE}/api/projects/${encodeURIComponent(projectId)}/export?include_bundle=${includeBundle}`);
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Failed to export project archive');
      }
      const headerCount = Number(res.headers.get('x-project-download-count'));
      setProjects(prev => prev.map(p => {
        if (p.id !== projectId) return p;
        const nextCount = Number.isFinite(headerCount) && headerCount > 0 ? headerCount : ((p.project_download_count ?? 0) + 1);
        return { ...p, project_download_count: nextCount };
      }));
      setActiveProject(prev => {
        if (!prev || prev.id !== projectId) return prev;
        const nextCount = Number.isFinite(headerCount) && headerCount > 0 ? headerCount : ((prev.project_download_count ?? 0) + 1);
        return { ...prev, project_download_count: nextCount };
      });
      const blob = await res.blob();
      const disposition = res.headers.get('content-disposition');
      let filename = `${projectName || projectId}.zip`;
      if (disposition && disposition.includes('filename=')) {
        const match = disposition.match(/filename="?([^";]+)"?/);
        if (match && match[1]) filename = match[1];
      }
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);
      addTelemetryEvent('SYSTEM', `Project archive exported: ${filename} ✔`, undefined, 'system');
    } catch (e: any) {
      console.error('[App] handleExportProject error:', e);
      await showAlert({ title: 'Export Failed', message: e.message || 'Could not export project archive.', variant: 'danger' });
    } finally {
      setIsExportingProject(false);
    }
  };

  const handleExportBundle = async (bundleId: string, bundleName?: string) => {
    setIsExportingProject(true);
    try {
      const res = await fetch(`${API_BASE}/api/projects/bundle/${encodeURIComponent(bundleId)}/export`);
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Failed to export project bundle archive');
      }
      const headerCount = Number(res.headers.get('x-project-download-count'));
      setProjects(prev => prev.map(p => {
        if (p.bundle_id !== bundleId) return p;
        const nextCount = Number.isFinite(headerCount) && headerCount > 0 ? headerCount : ((p.project_download_count ?? 0) + 1);
        return { ...p, project_download_count: nextCount };
      }));
      const blob = await res.blob();
      const disposition = res.headers.get('content-disposition');
      let filename = `${bundleName || bundleId}_bundle.zip`;
      if (disposition && disposition.includes('filename=')) {
        const match = disposition.match(/filename="?([^";]+)"?/);
        if (match && match[1]) filename = match[1];
      }
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);
      addTelemetryEvent('SYSTEM', `Bundle archive exported: ${filename} ✔`, undefined, 'system');
    } catch (e: any) {
      console.error('[App] handleExportBundle error:', e);
      await showAlert({ title: 'Export Failed', message: e.message || 'Could not export bundle archive.', variant: 'danger' });
    } finally {
      setIsExportingProject(false);
    }
  };

  const handleExportBundleMarkdown = async (bundleId: string, bundleName?: string) => {
    setIsExportingMarkdown(true);
    try {
      const res = await fetch(`${API_BASE}/api/projects/bundle/${encodeURIComponent(bundleId)}/export-markdown`);
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Failed to export bundle markdown');
      }
      const headerCount = Number(res.headers.get('x-markdown-download-count'));
      setProjects(prev => prev.map(p => {
        if (p.bundle_id !== bundleId) return p;
        const nextCount = Number.isFinite(headerCount) && headerCount > 0 ? headerCount : ((p.markdown_download_count ?? 0) + 1);
        return { ...p, markdown_download_count: nextCount };
      }));
      const blob = await res.blob();
      const disposition = res.headers.get('content-disposition');
      let filename = `${bundleName || bundleId}_bundle.md`;
      if (disposition && disposition.includes('filename=')) {
        const match = disposition.match(/filename="?([^";]+)"?/);
        if (match && match[1]) filename = match[1];
      }
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);
      addTelemetryEvent('SYSTEM', `Bundle markdown saved: ${filename} ✔`, undefined, 'system');
    } catch (e: any) {
      console.error('[App] handleExportBundleMarkdown error:', e);
      await showAlert({ title: 'Export Failed', message: e.message || 'Could not export bundle markdown.', variant: 'danger' });
    } finally {
      setIsExportingMarkdown(false);
    }
  };

  const handleDeleteBundle = async (bundleId: string, bundleName?: string, partIds: string[] = []) => {
    const label = bundleName || bundleId;
    const ok = await confirm({
      title: 'Delete Project Bundle',
      message: `Permanently delete bundle "${label}" and all of its ${partIds.length || ''} markdown parts and captured frames?`,
      variant: 'danger',
      confirmText: 'Delete Bundle'
    });
    if (!ok) return;

    partIds.forEach(pid => deletedProjectIdsRef.current.add(pid));
    const wasActiveInBundle = Boolean(activeProjectRef.current && partIds.includes(activeProjectRef.current.id));
    setProjects(prev => {
      const remaining = prev.filter(p => p.bundle_id !== bundleId && !partIds.includes(p.id));
      if (wasActiveInBundle) {
        setActiveProject(remaining.find(p => p.is_active) || remaining[0] || null);
      }
      return remaining;
    });
    if (wasActiveInBundle) {
      setFrames([]);
      setSelectedFrameId(null);
      setSelectedFrameIds(new Set());
      setSelectedLineNumbers(new Set());
      setDocumentData({ total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [] });
      setInspectorMode('live');
      setOcrInspectImageId('');
    }

    try {
      const res = await api(`/api/projects/bundle/${encodeURIComponent(bundleId)}`, { method: 'DELETE' });
      if (res.ok || res.status === 404) {
        const delData = await res.json().catch(() => null);
        if (Array.isArray(delData?.projects)) {
          const filtered = delData.projects.filter((p: any) => p && !deletedProjectIdsRef.current.has(p.id));
          setProjects(filtered);
          const nextAct = delData.active_project || filtered.find((p: any) => p.is_active) || filtered[0] || null;
          setActiveProject(nextAct);
          if (delData?.multipart_state) {
            setMultipartState(delData.multipart_state);
          } else if (!nextAct || wasActiveInBundle) {
            setMultipartState(prev => ({
              ...prev,
              is_multipart: false,
              folder_name: '',
              base_prefix: '',
              current_part: undefined,
              total_parts: undefined,
              next_part_number: null,
              next_file_name: null,
              available_parts: [],
              predetermined_parts: [],
              exported_parts: [],
              bundle_totals: undefined,
            }));
          }
          if (delData?.telemetry) {
            setTelemetry(delData.telemetry);
          } else if (!nextAct || wasActiveInBundle) {
            setTelemetry(prev => ({
              ...prev,
              codescan_hierarchy: undefined,
              active_codescan_file: null,
              part_header_metadata: undefined,
              ocr_steering_guide: undefined,
              process_accuracy: undefined,
            }));
          }
          if (!nextAct) {
            setAlignmentData(prev => ({ ...prev, file_name: '', part_number: undefined, total_parts: undefined, is_multipart: false }));
          }
        }
        addTelemetryEvent('SYSTEM', `Deleted project bundle "${label}"`);
      } else {
        partIds.forEach(pid => deletedProjectIdsRef.current.delete(pid));
        await fetchData();
      }
    } catch {
      partIds.forEach(pid => deletedProjectIdsRef.current.delete(pid));
      await fetchData();
    }
  };

  const handleImportProject = async (file: File) => {
    if (!file.name.toLowerCase().endsWith('.zip')) {
      await showAlert({ title: 'Invalid File', message: 'Please select a .zip project or bundle archive.', variant: 'warning' });
      return;
    }
    setIsImportingProject(true);
    try {
      const formData = new FormData();
      formData.append('file', file);
      const res = await fetch(`${API_BASE}/api/projects/import`, {
        method: 'POST',
        body: formData
      });
      const data = await res.json();
      if (res.ok) {
        addTelemetryEvent(
          'SYSTEM',
          data.is_bundle
            ? `Project bundle imported: ${data.bundle_name || data.project?.name} (${data.parts_imported || 1} parts, ${data.frames_imported} frames, ${data.lines_imported} lines) ✔`
            : `Project imported successfully: ${data.project?.name} (${data.frames_imported} frames, ${data.lines_imported} lines) ✔`,
          undefined,
          'system'
        );
        if (Array.isArray(data.projects)) {
          data.projects.forEach((p: any) => {
            if (p?.id) deletedProjectIdsRef.current.delete(p.id);
          });
        }
        if (data.project?.id) {
          deletedProjectIdsRef.current.delete(data.project.id);
        }
        if (Array.isArray(data.all_projects)) {
          setProjects(data.all_projects.filter((p: any) => p && !deletedProjectIdsRef.current.has(p.id)));
        }
        if (data.project?.id) {
          await handleSwitchProject(data.project.id);
        } else {
          await fetchData();
        }
      } else {
        await showAlert({ title: 'Import Failed', message: data.detail || 'Failed to import project archive.', variant: 'danger' });
      }
    } catch (e: any) {
      console.error('[App] handleImportProject error:', e);
      await showAlert({ title: 'Import Error', message: e.message || 'Network error importing project.', variant: 'danger' });
    } finally {
      setIsImportingProject(false);
      if (projectImportInputRef.current) projectImportInputRef.current.value = '';
      if (sidebarImportInputRef.current) sidebarImportInputRef.current.value = '';
    }
  };

  const handleDeleteFrame = async (id: string, e?: React.MouseEvent | React.TouchEvent) => {
    e?.stopPropagation();
    const ok = await confirm({ title: 'Delete Frame', message: 'Delete this frame from the document? Invalid lines will be replaced and frontier will recover.', variant: 'danger', confirmText: 'Delete & Recover' });
    if (!ok) return;
    setDeletingFrameId(id);
    try {
      const idx = sortedFrames.findIndex(f => f.frame_id === id);
      const fallbackFrame = idx > 0 ? sortedFrames[idx - 1] : (sortedFrames.length > 1 ? sortedFrames[1] : null);
      const res = await api(`/api/frames/${id}`, { method: 'DELETE' });
      if (res.ok || res.status === 404) {
        const data = await res.json().catch(() => null);
        setFrames(prev => prev.filter(f => f.frame_id !== id));
        if (selectedFrameId === id) {
          setSelectedFrameId(fallbackFrame?.frame_id || null);
        }
        if (ocrInspectImageId === id) {
          setOcrInspectImageId(fallbackFrame?.frame_id || '');
        }
        if (data?.recovery?.frontier_bottom_line !== undefined) {
          setTelemetry(p => ({ ...p, current_bottom_line: data.recovery.frontier_bottom_line }));
        }
        await fetchData();
      }
    } finally { setDeletingFrameId(null); }
  };

  const handleReprocessFrame = async (id: string, e?: React.MouseEvent) => {
    e?.stopPropagation();
    setReprocessingFrameId(id);
    try {
      await api(`/api/frames/${id}/reprocess`, { method: 'POST' });
      await fetchData();
    } finally { setReprocessingFrameId(null); }
  };

  const handleReprocessAllFailed = async () => {
    const failed = frames.filter(f => f.status.startsWith('error'));
    for (const f of failed) await handleReprocessFrame(f.frame_id);
  };

  const handleUpdateFramePosition = async (id: string, delta: number) => {
    const target = frames.find(f => f.frame_id === id);
    if (!target) return;
    const newOffset = (target.custom_offset_y || 0) + delta;
    setFrames(prev => prev.map(f => f.frame_id === id ? { ...f, custom_offset_y: newOffset } : f));
    await api(`/api/frames/${id}/position`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ custom_offset_y: newOffset }) });
  };

  // WebSocket handling with bounded exponential backoff & instant wakeup when HTTP recovers
  useEffect(() => {
    let ws: WebSocket | null = null, timer: any = null;
    let isDisposed = false;
    let wsRetryAttempt = 0;

    const connect = () => {
      if (isDisposed) return;
      if (timer) {
        clearTimeout(timer);
        timer = null;
      }
      if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
        return;
      }
      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const base = activeApiBase.startsWith('http') ? activeApiBase.replace(/^http/, 'ws') : `${proto}//${window.location.host}`;
      ws = new WebSocket(`${base}/ws`);
      ws.onopen = () => {
        if (isDisposed) { ws?.close(); return; }
        wsRetryAttempt = 0;
        setWsConnected(true);
        setBackendConnected(true);
        addTelemetryEvent('WS', 'Connected to telemetry stream');
      };
      ws.onclose = () => {
        if (isDisposed) return;
        setWsConnected(false);
        const delayMs = Math.min(12000, Math.round(2000 * Math.pow(1.5, Math.min(wsRetryAttempt, 5))));
        wsRetryAttempt += 1;
        timer = setTimeout(connect, delayMs);
      };
      ws.onerror = () => {
        if (isDisposed) return;
        ws?.close();
      };
      ws.onmessage = (e) => {
        if (isDisposed) return;
        try {
          const msg = JSON.parse(e.data);
          const newF = msg.data?.frame_id ? msg.data : (msg.frame?.frame_id ? msg.frame : null);
          if (msg.type === 'new_frame' && newF) {
            const curActivePid = activeProjectRef.current?.id;
            const frameMatchesActive = !newF.project_id || !curActivePid || newF.project_id === curActivePid;
            if (!frameMatchesActive) {
              return;
            }
            setFrames(p => [...p.filter(f => f.frame_id !== newF.frame_id), newF]);
            setSelectedFrameId(curr => (curr ? curr : newF.frame_id));
            if (msg.alignment) {
              setAlignmentData(msg.alignment);
            } else if (newF.top_line > 0 || newF.bottom_line > 0) {
              setAlignmentData(prev => ({
                ...prev,
                first_line_number: newF.top_line > 0 ? newF.top_line : prev.first_line_number,
                last_line_number: newF.bottom_line > 0 ? newF.bottom_line : prev.last_line_number,
              }));
            }
            if (msg.telemetry) {
              setTelemetry(p => ({ ...p, ...msg.telemetry }));
            } else if (newF.top_line > 0 || newF.bottom_line > 0) {
              setTelemetry(p => ({
                ...p,
                current_top_line: newF.top_line > 0 ? newF.top_line : p.current_top_line,
                current_bottom_line: newF.bottom_line > 0 ? newF.bottom_line : p.current_bottom_line,
              }));
            }
            addTelemetryEvent('FRAME', `New frame: ${newF.frame_id.slice(0, 8)}`, { frame_id: newF.frame_id, top_line: newF.top_line, bottom_line: newF.bottom_line, page_index: newF.page_index }, 'capture_entire_markdown');
            apiJson<any>('/api/document').then(d => { setDocumentData(d); if (d.token_stats) setTokenStats(d.token_stats); });
          } else if (msg.type === 'frame_deleted') {
            if (Array.isArray(msg.frames)) {
              setFrames(msg.frames);
            } else if (msg.frame_id) {
              setFrames(p => p.filter(f => f.frame_id !== msg.frame_id));
            }
            if (msg.recovery?.frontier_bottom_line !== undefined) {
              setTelemetry(p => ({ ...p, current_bottom_line: msg.recovery.frontier_bottom_line }));
            }
            addTelemetryEvent('FRAME', msg.recovery?.message || `Frame ${msg.frame_id?.slice(0, 8)} deleted`);
          } else if (msg.type === 'frames_purged') {
            setFrames([]);
            setSelectedFrameId(null);
            setSelectedFrameIds(new Set());
          } else if (msg.type === 'project_deleted') {
            if (msg.project_id) {
              deletedProjectIdsRef.current.add(msg.project_id);
            }
            if (msg.projects) {
              setProjects(msg.projects.filter((item: any) => item && !deletedProjectIdsRef.current.has(item.id)));
            } else {
              setProjects(p => p.filter(item => item.id !== msg.project_id));
            }
            if (msg.multipart_state) {
              setMultipartState(msg.multipart_state);
            }
            if (msg.telemetry) {
              setTelemetry(p => ({
                ...p,
                ...msg.telemetry,
                codescan_hierarchy: msg.telemetry.codescan_hierarchy,
                active_codescan_file: msg.telemetry.active_codescan_file ?? null,
                part_header_metadata: msg.telemetry.part_header_metadata,
                ocr_steering_guide: msg.telemetry.ocr_steering_guide,
                process_accuracy: msg.telemetry.process_accuracy,
              }));
            }
            if (activeProjectRef.current?.id === msg.project_id || !msg.active_project) {
              setActiveProject(msg.active_project || null);
              setInspectorMode('live');
              setOcrInspectImageId('');
              if (!msg.active_project) {
                setFrames([]);
                setSelectedFrameId(null);
                setSelectedFrameIds(new Set());
                setSelectedLineNumbers(new Set());
                setDocumentData({ total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [] });
                setAlignmentData(prev => ({ ...prev, file_name: '', part_number: undefined, total_parts: undefined, is_multipart: false }));
                if (!msg.multipart_state) {
                  setMultipartState(prev => ({
                    ...prev,
                    is_multipart: false,
                    folder_name: '',
                    base_prefix: '',
                    current_part: undefined,
                    total_parts: undefined,
                    next_part_number: null,
                    next_file_name: null,
                    available_parts: [],
                    predetermined_parts: [],
                    exported_parts: [],
                    bundle_totals: undefined,
                  }));
                }
                if (!msg.telemetry) {
                  setTelemetry(prev => ({
                    ...prev,
                    codescan_hierarchy: undefined,
                    active_codescan_file: null,
                    part_header_metadata: undefined,
                    ocr_steering_guide: undefined,
                    process_accuracy: undefined,
                  }));
                }
              }
            }
          } else if (msg.type === 'project_switched' || msg.type === 'project_updated') {
            if (msg.type === 'project_updated' && msg.project?.id) {
              deletedProjectIdsRef.current.delete(msg.project.id);
              if (Array.isArray(msg.projects)) {
                msg.projects.forEach((p: any) => {
                  if (p?.id) deletedProjectIdsRef.current.delete(p.id);
                });
                setProjects(msg.projects.filter((item: any) => item && !deletedProjectIdsRef.current.has(item.id)));
              } else {
                setProjects(prev =>
                  prev.some(p => p.id === msg.project.id)
                    ? prev.map(p => (p.id === msg.project.id ? { ...p, ...msg.project } : p))
                    : [msg.project, ...prev]
                );
              }
              if (activeProjectRef.current?.id === msg.project.id || msg.project.is_active) {
                setActiveProject(msg.project);
              }
            } else {
              const isDifferentProject = msg.type === 'project_switched' || (msg.project?.id && msg.project.id !== activeProjectRef.current?.id);
              setActiveProject(msg.project || null);
              if (msg.telemetry) {
                setTelemetry(p => ({ ...p, ...msg.telemetry }));
              }
              if (msg.multipart_state) {
                setMultipartState(p => ({ ...p, ...msg.multipart_state }));
              }
              if (isDifferentProject) {
                setInspectorMode('live');
                setOcrInspectImageId('');
              }
              fetchData();
            }
          } else if (msg.type === 'document_updated') {
            const docObj = msg.data || msg.document;
            if (docObj) {
              setDocumentData(prev => ({
                ...prev,
                total_lines: docObj.total_lines ?? prev.total_lines,
                issue_count: docObj.issue_count ?? prev.issue_count,
                min_line: docObj.min_line ?? prev.min_line,
                max_line: docObj.max_line ?? prev.max_line,
                lines: Array.isArray(docObj.lines) ? docObj.lines : prev.lines
              }));
              if (docObj.token_stats) setTokenStats(docObj.token_stats);
              if (followCurrentProcess) {
                fetchLazyLines(undefined, undefined, true);
              }
            }
          } else if (msg.type === 'rescan_all_frames_progress') {
            setSequentialRescanStatus({
              is_running: true,
              current_index: msg.current_index || 0,
              total_frames: msg.total_frames || 0,
              current_frame_id: msg.current_frame_id,
              current_top_line: msg.current_top_line,
              current_bottom_line: msg.current_bottom_line,
              total_verified_lines: msg.total_verified_lines,
              status_message: msg.status_message
            });
            window.dispatchEvent(new CustomEvent('rescan_all_frames_update', { detail: msg }));
          } else if (msg.type === 'rescan_all_frames_complete') {
            setSequentialRescanStatus(p => ({ ...p, is_running: false }));
            window.dispatchEvent(new CustomEvent('rescan_all_frames_update', { detail: msg }));
            fetchData();
          } else if (msg.type === 'headless_telemetry_started' || msg.type === 'headless_telemetry_progress') {
            if (msg.telemetry) {
              setHeadlessTelemetry(msg.telemetry);
            }
          } else if (msg.type === 'headless_telemetry_complete') {
            if (msg.telemetry) {
              setHeadlessTelemetry(msg.telemetry);
            }
            setIsHeadlessTelemetryOpen(true);
            fetchData();
          } else if (msg.type === 'headless_mode_updated') {
            if (typeof msg.headless_mode === 'boolean') {
              setHeadlessMode(msg.headless_mode);
            }
          } else if (msg.type === 'device_selected') {
            const newInfo = msg.device_info || msg.data;
            if (newInfo) {
              setDeviceInfo(newInfo);
              if (typeof newInfo.disable_device_fallback === 'boolean') {
                setDisableDeviceFallback(newInfo.disable_device_fallback);
              }
              if (Array.isArray(newInfo.disabled_devices)) {
                setDisabledDevices(newInfo.disabled_devices);
              }
              if (newInfo.active_model) {
                const m = newInfo.active_model.toLowerCase();
                const targetMod = m.includes('pixel_8') ? 'pixel_8' : 'pixel_10';
                const disList: string[] = Array.isArray(newInfo.disabled_devices) ? newInfo.disabled_devices : [];
                if (!disList.includes(targetMod)) {
                  setDeviceModel(targetMod);
                  try { localStorage.setItem('mc_target_device_model', targetMod); } catch {}
                }
              }
            } else {
              apiJson<DeviceInfoData>('/api/device/info').then(info => { if (info) setDeviceInfo(info); });
            }
            setStreamKey(Date.now());
          } else if ((msg.type === 'telemetry_updated' || msg.type === 'telemetry') && (msg.data || msg.telemetry)) {
            const tData = msg.telemetry || msg.data;
            setTelemetry(p => ({ ...p, ...tData }));
            if (typeof tData.desktop_keyboard_prohibited === 'boolean') {
              setDesktopKeyboardProhibited(tData.desktop_keyboard_prohibited);
            }
            if (typeof tData.desktop_mode_enabled === 'boolean') {
              setDesktopModeEnabled(tData.desktop_mode_enabled);
            }
          } else if (msg.type === 'keyboard_prohibit_changed') {
            if (typeof msg.desktop_keyboard_prohibited === 'boolean') {
              setDesktopKeyboardProhibited(msg.desktop_keyboard_prohibited);
            }
          } else if (msg.type === 'desktop_mode_changed') {
            if (typeof msg.desktop_mode_enabled === 'boolean') {
              setDesktopModeEnabled(msg.desktop_mode_enabled);
              // Only fallback to phone if external desktop hardware is strictly disconnected
              if (msg.hardware_connected === false) {
                setLiveMode('phone');
              }
            }
            setDesktopVerification(msg);
          } else if (msg.type === 'orchestration_event' && msg.telemetry) {
            setTelemetry(msg.telemetry);
          } else if (msg.type === 'frame_processed' && msg.data?.frame_id) {
            setFrames(p => p.map(f => f.frame_id === msg.data.frame_id ? { ...f, ...msg.data } : f));
          } else if (msg.type === 'frame_bounding_boxes' && msg.data?.frame_id) {
            setFrameBoundingBoxes(p => ({ ...p, [msg.data.frame_id]: msg.data.boxes }));
          } else if (msg.type === 'project_init_progress') {
            setShowDag(true);
            setSelectedDag('all');
            setProjectInitProgress(prev => ({
              active: true,
              percent: msg.percent ?? prev?.percent ?? 50,
              stage: msg.stage || prev?.stage || 'Initializing project...',
              status: msg.status || (msg.percent === 100 ? 'completed' : 'running'),
              totalLines: msg.total_lines ?? prev?.totalLines,
              error: msg.error,
              projectName: prev?.projectName
            }));
            addTelemetryEvent('SYSTEM', `[DAG 1 Init] ${msg.stage || 'In progress'} (${msg.percent ?? 50}%)`, msg, 'initialize');
            if (msg.status === 'completed' || msg.percent === 100) {
              fetchData();
            }
          } else if (msg.type === 'dag_telemetry_event' && msg.event) {
            const ev = msg.event;
            setEventsLog(prev => {
              const eventId = ev.id || `${Date.now()}-${Math.random()}`;
              if (prev.some(e => e.id === eventId)) {
                return prev;
              }
              return [...prev.slice(-499), { ...ev, id: eventId, ts: Date.now() }];
            });
          } else if (msg.type === 'key_event_telemetry' && msg.event) {
            const k = msg.event;
            const codes: number[] = Array.isArray(k.keycodes) ? k.keycodes : [];
            const downs = codes.filter((c: number) => c === 20).length;
            const caller = k.caller_node || 'system';
            const isHid = String(k.key_name || '').startsWith('CTRL_');
            const keyDag = caller === 'arrow_down' ? 'position_navigation' : (isHid ? 'initialize' : 'system');
            setEventsLog(prev => [...prev.slice(-499), {
              id: `ke-${k.id || Date.now()}-${Math.random()}`,
              timestamp: new Date().toLocaleTimeString(),
              ts: Date.now(),
              category: k.navigated_away ? 'ERROR' : 'PACER',
              message: `⌨ ${k.key_name} • ${codes.length} key(s)${downs ? ` (${downs}× ↓)` : ''} • ${k.duration_ms}ms • display #${k.display_id ?? '?'}${k.navigated_away ? ' • ⚠ navigated away' : ''}`,
              dag: keyDag,
              nodeId: caller === 'arrow_down' ? 'arrow_down' : undefined,
              level: k.navigated_away ? 'error' : 'info',
              data: { key_event: k }
            }]);
          } else if (msg.type === 'dag_updated') {
            if (msg.dag) {
              syncAutoExpandFromDag(msg.dag);
            }
            if (msg.dag && typeof msg.dag.headless_mode === 'boolean') {
              setHeadlessMode(msg.dag.headless_mode);
            }
            if (msg.telemetry) {
              setTelemetry(p => ({ ...p, ...msg.telemetry }));
            }
            if (msg.alignment) {
              setAlignmentData(msg.alignment);
            }
            const dagNodeId = msg.node_id || msg.dag?.current_active_node || 'init_end';
            const devName = deviceInfoRef.current?.active_model || (deviceModelRef.current === 'pixel_10' ? 'Pixel 10 Pro XL' : 'Pixel 8 Pro');
            if (msg.status === 'error' || msg.error) {
              const errText = typeof msg.error === 'string' ? msg.error : (msg.error?.message || 'Node execution failed');
              setEventsLog(prev => [
                ...prev.slice(-499),
                {
                  id: `${Date.now()}-${Math.random()}`,
                  timestamp: new Date().toLocaleTimeString(),
                  ts: Date.now(),
                  category: 'ERROR',
                  message: `${devName}: DAG 1 details of log trace • ${errText}`,
                  dag: 'initialize',
                  device: devName,
                  nodeId: dagNodeId,
                  level: 'error',
                  data: msg.dag_context || msg.dag?.nodes?.[dagNodeId]?.dag_context,
                  traceInsights: msg.trace_insights || msg.dag?.nodes?.[dagNodeId]?.trace_insights,
                  troubleshootingSteps: msg.troubleshooting_steps || msg.dag?.nodes?.[dagNodeId]?.troubleshooting_steps,
                  statusCode: 500
                }
              ]);
            } else if (msg.status === 'completed' && msg.total_lines) {
              setEventsLog(prev => [
                ...prev.slice(-499),
                {
                  id: `${Date.now()}-${Math.random()}`,
                  timestamp: new Date().toLocaleTimeString(),
                  ts: Date.now(),
                  category: 'OCR',
                  message: `${devName}: DAG 1 • Calibrated ${Number(msg.total_lines).toLocaleString()} total lines at EOF ✔`,
                  dag: 'initialize',
                  device: devName,
                  nodeId: msg.node_id || 'init_end',
                  level: 'success',
                  data: { total_lines: msg.total_lines }
                }
              ]);
            }
          } else if (msg.type === 'alignment_status') {
            const d = msg.alignment || msg.data;
            if (d) setAlignmentData(d);
            if (msg.telemetry) setTelemetry(p => ({ ...p, ...msg.telemetry }));
            if (msg.multipart_state) setMultipartState(msg.multipart_state);
          } else if (msg.type === 'capture_loop_status') {
            if (typeof msg.running === 'boolean') {
              setIsCaptureLoopRunning(msg.running);
            }
            if (msg.telemetry) {
              setTelemetry(p => ({ ...p, ...msg.telemetry }));
            }
          } else if (msg.type === 'loop_attention_required') {
            setIsCaptureLoopRunning(false);
            if (msg.telemetry) {
              setTelemetry(p => ({ ...p, ...msg.telemetry }));
            }
          } else if (msg.type === 'multipart_transition_status' || msg.type === 'multipart_transition_completed' || msg.type === 'multipart_bundle_completed' || msg.type === 'markdown_part_exported') {
            if (msg.multipart_state) {
              setMultipartState(msg.multipart_state);
            }
            if (Array.isArray(msg.projects)) {
              msg.projects.forEach((p: any) => {
                if (p?.id) deletedProjectIdsRef.current.delete(p.id);
              });
              setProjects(msg.projects.filter((item: any) => item && !deletedProjectIdsRef.current.has(item.id)));
            }
            if (msg.project) {
              if (msg.project.id) deletedProjectIdsRef.current.delete(msg.project.id);
              setActiveProject(msg.project);
            }
            if (msg.type === 'multipart_transition_completed' || msg.type === 'multipart_bundle_completed') {
              setStreamKey(Date.now());
              fetchData();
            }
          } else if (msg.type === 'part_directory_structure_updated') {
            const targetPid = msg.project_id;
            const targetPno = Number(msg.part_number || 0);
            const targetBundleId = msg.bundle_id;
            const nextDs: DirectoryStructureData | undefined = msg.directory_structure;
            const seededIdx: CodescanIndexEntry[] | undefined = Array.isArray(msg.codescan_index) ? msg.codescan_index : undefined;
            const seededSum: CodescanIndexSummary | undefined = msg.codescan_index_summary;

            if (Array.isArray(msg.projects)) {
              msg.projects.forEach((p: any) => {
                if (p?.id) deletedProjectIdsRef.current.delete(p.id);
              });
              setProjects(msg.projects.filter((item: any) => item && !deletedProjectIdsRef.current.has(item.id)));
            } else if (targetPid && nextDs) {
              setProjects(prev =>
                prev.map(p => {
                  if (p.id !== targetPid) return p;
                  const hasPopulatedIdx = Array.isArray(p.codescan_index) && p.codescan_index.some(e => e.index_populated !== false);
                  return {
                    ...p,
                    directory_structure: nextDs,
                    codescan_index: !hasPopulatedIdx && seededIdx && seededIdx.length > 0 ? seededIdx : p.codescan_index,
                    codescan_index_summary: !hasPopulatedIdx && seededSum ? seededSum : p.codescan_index_summary,
                  };
                })
              );
            }
            if (targetPid && nextDs) {
              setActiveProject(prev => {
                if (!prev || prev.id !== targetPid) return prev;
                const hasPopulatedIdx = Array.isArray(prev.codescan_index) && prev.codescan_index.some(e => e.index_populated !== false);
                return {
                  ...prev,
                  directory_structure: nextDs,
                  codescan_index: !hasPopulatedIdx && seededIdx && seededIdx.length > 0 ? seededIdx : prev.codescan_index,
                  codescan_index_summary: !hasPopulatedIdx && seededSum ? seededSum : prev.codescan_index_summary,
                };
              });
            }
            if (targetPno > 0 && nextDs) {
              setDagP0PartsByNum(prev => ({
                ...prev,
                [targetPno]: {
                  ...(prev[targetPno] || {}),
                  directory_structure: nextDs,
                  codescan_index:
                    prev[targetPno]?.codescan_index?.some((e: any) => e.index_populated !== false)
                      ? prev[targetPno].codescan_index
                      : seededIdx || prev[targetPno]?.codescan_index,
                },
              }));
              setMultipartState(prev => {
                if (!Array.isArray(prev.predetermined_parts) || prev.predetermined_parts.length === 0) return prev;
                return {
                  ...prev,
                  predetermined_parts: prev.predetermined_parts.map(pt => {
                    if (Number(pt.part_number || 0) !== targetPno) return pt;
                    const hasPopulatedIdx = Array.isArray(pt.codescan_index) && pt.codescan_index.some(e => e.index_populated !== false);
                    return {
                      ...pt,
                      directory_structure: nextDs,
                      directory_structure_file_count: Number(nextDs.file_count ?? nextDs.file_ranges?.length ?? 0),
                      codescan_index: !hasPopulatedIdx && seededIdx && seededIdx.length > 0 ? seededIdx : pt.codescan_index,
                      codescan_index_summary: !hasPopulatedIdx && seededSum ? seededSum : pt.codescan_index_summary,
                    };
                  }),
                };
              });
            }
            // Immediately flip part chevron > -> v upon Directory Structure OCR intake completion!
            if (
              msg.auto_expand_chevron !== false &&
              ((Array.isArray(msg.file_ranges) && msg.file_ranges.length > 0) ||
                Number(nextDs?.file_count || 0) > 0 ||
                (seededIdx && seededIdx.length > 0))
            ) {
              autoExpandPartChevrons({
                bundleId: targetBundleId,
                partNumber: targetPno,
                projectId: targetPid,
              });
            }
          } else if (msg.type === 'codescan_index_updated') {
            const targetPid = msg.project_id;
            const targetPno = Number(msg.part_number || 0);
            const nextIdx: CodescanIndexEntry[] | undefined = Array.isArray(msg.codescan_index) ? msg.codescan_index : undefined;
            const nextSum: CodescanIndexSummary | undefined = msg.codescan_index_summary;
            const nextP0Ver: P0PartVerificationData | undefined = msg.p0_verification;
            const nextDs: DirectoryStructureData | undefined = msg.directory_structure;
            const nextFrameCount: number | undefined = typeof msg.frame_count === 'number' ? msg.frame_count : undefined;
            if (msg.multipart_state) {
              setMultipartState(msg.multipart_state);
            } else if (targetPno > 0 && (nextIdx || nextP0Ver || nextDs)) {
              setMultipartState(prev => {
                if (!Array.isArray(prev.predetermined_parts) || prev.predetermined_parts.length === 0) return prev;
                return {
                  ...prev,
                  predetermined_parts: prev.predetermined_parts.map(pt =>
                    Number(pt.part_number || 0) === targetPno
                      ? {
                          ...pt,
                          ...(nextIdx ? { codescan_index: nextIdx, codescan_index_summary: nextSum } : {}),
                          ...(nextDs ? { directory_structure: nextDs } : {}),
                          ...(nextP0Ver ? { p0_verification: nextP0Ver } : {}),
                          ...(nextFrameCount !== undefined ? { frame_count: nextFrameCount } : {}),
                        }
                      : pt
                  ),
                };
              });
            }
            if (targetPno > 0 && (nextIdx || nextP0Ver || nextDs)) {
              setDagP0PartsByNum(prev => ({
                ...prev,
                [targetPno]: {
                  ...(prev[targetPno] || {}),
                  ...(nextIdx ? { codescan_index: nextIdx } : {}),
                  ...(nextDs ? { directory_structure: nextDs } : {}),
                  ...(nextP0Ver ? { p0_verification: nextP0Ver } : {}),
                  ...(nextFrameCount !== undefined ? { preamble_frames_saved: nextFrameCount } : {}),
                },
              }));
            }
            if (targetPid && (nextIdx || nextP0Ver || nextDs)) {
              setProjects(prev =>
                prev.map(p =>
                  p.id === targetPid
                    ? {
                        ...p,
                        ...(nextIdx ? { codescan_index: nextIdx, codescan_index_summary: nextSum } : {}),
                        ...(nextDs ? { directory_structure: nextDs } : {}),
                        ...(nextP0Ver ? { p0_verification: nextP0Ver } : {}),
                        ...(nextFrameCount !== undefined ? { frame_count: nextFrameCount } : {}),
                      }
                    : p
                )
              );
              setActiveProject(prev =>
                prev && prev.id === targetPid
                  ? {
                      ...prev,
                      ...(nextIdx ? { codescan_index: nextIdx, codescan_index_summary: nextSum } : {}),
                      ...(nextDs ? { directory_structure: nextDs } : {}),
                      ...(nextP0Ver ? { p0_verification: nextP0Ver } : {}),
                      ...(nextFrameCount !== undefined ? { frame_count: nextFrameCount } : {}),
                    }
                  : prev
              );
              if (nextIdx) {
                setTelemetry(prev => {
                  const curActiveId = activeProjectRef.current?.id;
                  if (curActiveId && curActiveId !== targetPid) {
                    return prev;
                  }
                  return {
                    ...prev,
                    codescan_index: nextIdx,
                    codescan_index_summary: nextSum,
                    codescan_index_project_id: targetPid,
                  };
                });
              }
              if (Array.isArray(msg.saved_frames) && msg.saved_frames.length > 0 && activeProjectRef.current?.id === targetPid) {
                setFrames(prev => {
                  const byId = new Map(prev.map(f => [f.frame_id, f]));
                  for (const sf of msg.saved_frames) {
                    if (sf?.frame_id) byId.set(sf.frame_id, sf);
                  }
                  return Array.from(byId.values()).sort((a, b) => (a.page_index || 0) - (b.page_index || 0));
                });
              }
            }
          } else if (msg.type === 'config_updated') {
            if (typeof msg.auto_enter_pin === 'boolean') setAutoEnterPin(msg.auto_enter_pin);
            if (msg.device_pin) setDevicePinInput(msg.device_pin);
          } else if (msg.type === 'pin_entry_executed') {
            setManualPinFeedback({
              success: Boolean(msg.success),
              message: msg.message || (msg.success ? 'PIN submitted successfully' : 'PIN entry failed'),
              timestamp: Date.now()
            });
          } else if (msg.type === 'analyzer_workspace_ready') {
            if (msg.ocr_and_correction_scores) {
              setLiveAnalyzerScores(msg.ocr_and_correction_scores);
            }
          }
        } catch {}
      };
    };
    wsReconnectNowRef.current = () => {
      if (isDisposed) return;
      wsRetryAttempt = 0;
      if (timer) {
        clearTimeout(timer);
        timer = null;
      }
      if (!ws || ws.readyState === WebSocket.CLOSED || ws.readyState === WebSocket.CLOSING) {
        connect();
      }
    };
    connect();
    return () => {
      isDisposed = true;
      wsReconnectNowRef.current = null;
      if (timer) {
        clearTimeout(timer);
        timer = null;
      }
      if (ws) {
        ws.onopen = null;
        ws.onclose = null;
        ws.onerror = null;
        ws.onmessage = null;
        ws.close();
        ws = null;
      }
    };
  }, [addTelemetryEvent, fetchData, activeApiBase]);

  const handleTogglePipelineMode = async (mode: 'cloud' | 'local') => {
    if (mode === 'cloud' && !apiKeyConfigured) {
      await showAlert({
        title: 'Gemini Cloud Key Required',
        message: 'A Cloud API key has not been configured. Please enter your Gemini API key under Secrets to activate Cloud Pipeline, or continue with Local Pipeline.',
        variant: 'warning'
      });
      setSettingsTab('secrets');
      return;
    }
    setIsSwitchingPipeline(true);
    try {
      const res = await api('/api/pipeline/mode', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode }) });
      if (res.ok) {
        setPipelineMode((await res.json()).pipeline_mode);
      } else {
        const err = await res.json().catch(() => ({}));
        await showAlert({ title: 'Pipeline Mode Error', message: err.detail || 'Failed to switch pipeline mode', variant: 'danger' });
      }
    } finally { setIsSwitchingPipeline(false); }
  };

  const handleScanFrameOcr = async () => {
    if (!activeFrame) return;
    setIsScanningOcr(true);
    setScanStatusMsg('Scanning with local model...');
    try {
      const res = await api(`/api/frames/${activeFrame.frame_id}/scan`, { method: 'POST' });
      if (res.ok) {
        const d = await res.json();
        setScanStatusMsg(`Scan OK: ${d.extracted_line_count} lines`);
        const doc = await apiJson<any>('/api/document');
        setDocumentData(doc);
        if (doc.token_stats) setTokenStats(doc.token_stats);
      } else { setScanStatusMsg('Scan error'); }
    } catch { setScanStatusMsg('Scan failed'); }
    finally { setIsScanningOcr(false); }
  };

  const handleSaveLineEdit = async () => {
    if (!editingLine) return;
    const res = await api(`/api/lines/${editingLine.line_number}/edit`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: editText }) });
    if (res.ok) { setEditingLine(null); await fetchData(); }
  };

  const handleSaveApiKey = async () => {
    const res = await api('/api/config', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ gemini_api_key: apiKeyInput.trim() }) });
    if (res.ok) {
      setApiKeyConfigured(Boolean(apiKeyInput.trim()));
      setShowConfigModal(false);
      await fetchData();
    }
    else { await showAlert({ title: 'Invalid API Key', message: 'The provided key could not be verified.', variant: 'danger' }); }
  };

  const handleToggleAutoEnterPin = async (enabled: boolean) => {
    try {
      const res = await api('/api/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ auto_enter_pin: enabled })
      });
      if (res.ok) {
        setAutoEnterPin(enabled);
        addTelemetryEvent(
          'SYSTEM',
          enabled
            ? 'Auto Enter PIN ENABLED (Sensitive mode active)'
            : 'Auto Enter PIN DISABLED (Safe Mode: Corporate lockout prevention active)',
          undefined,
          'system'
        );
      } else {
        const err = await res.json().catch(() => ({}));
        await showAlert({ title: 'Config Error', message: err.detail || 'Failed to update PIN setting', variant: 'danger' });
      }
    } catch (e: any) {
      await showAlert({ title: 'Network Error', message: e.message, variant: 'danger' });
    }
  };

  const handleSaveDevicePin = async () => {
    setIsSavingPin(true);
    try {
      const pin = devicePinInput.trim();
      const res = await api('/api/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ device_pin: pin })
      });
      if (res.ok) {
        addTelemetryEvent('SYSTEM', 'Device PIN updated in secure configuration ✔', undefined, 'system');
        setManualPinFeedback({
          success: true,
          message: 'PIN successfully saved to server config and .env',
          timestamp: Date.now()
        });
      } else {
        const err = await res.json().catch(() => ({}));
        await showAlert({ title: 'Save Failed', message: err.detail || 'Failed to save PIN', variant: 'danger' });
      }
    } catch (e: any) {
      await showAlert({ title: 'Error', message: e.message, variant: 'danger' });
    } finally {
      setIsSavingPin(false);
    }
  };

  const handleCheckPinPromptStatus = async () => {
    setIsCheckingPinPrompt(true);
    try {
      const activeSer = deviceInfo?.active_serial || deviceInfo?.target_serial;
      const url = activeSer ? `/api/security/pin-status?serial=${encodeURIComponent(activeSer)}` : '/api/security/pin-status';
      const res = await api(url);
      if (res.ok) {
        const d = await res.json();
        setPinPromptStatus({
          active: Boolean(d.pin_prompt_active),
          details: d.details || (d.pin_prompt_active ? 'PIN authentication requested' : 'No PIN prompt active'),
          checkedAt: Date.now()
        });
      }
    } catch {
    } finally {
      setIsCheckingPinPrompt(false);
    }
  };

  const handleManualEnterPin = async () => {
    setIsEnteringPinManually(true);
    setManualPinFeedback(null);
    try {
      const activeSer = deviceInfo?.active_serial || deviceInfo?.target_serial;
      const res = await api('/api/security/enter-pin', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ serial: activeSer })
      });
      const d = await res.json();
      setManualPinFeedback({
        success: Boolean(d.success),
        message: d.message || (d.success ? 'PIN submitted successfully' : 'PIN entry failed'),
        timestamp: Date.now()
      });
      addTelemetryEvent(
        'SYSTEM',
        d.success ? `One-shot PIN entered: ${d.message}` : `PIN entry attempt: ${d.message}`,
        undefined,
        'system'
      );
      setTimeout(handleCheckPinPromptStatus, 1500);
    } catch (e: any) {
      setManualPinFeedback({
        success: false,
        message: `Failed to dispatch PIN: ${e.message}`,
        timestamp: Date.now()
      });
    } finally {
      setIsEnteringPinManually(false);
    }
  };

  const handleAutoFixViewport = async () => {
    setIsAutoFixingViewport(true);
    try {
      const res = await api('/api/device/autofix-viewport', { method: 'POST' });
      const d = await res.json();
      if (res.ok) {
        setStreamKey(Date.now());
        addTelemetryEvent('SYSTEM', 'Viewport auto-fixed & keyboard closed successfully ✔');
      } else {
        addTelemetryEvent('SYSTEM', d.detail || 'Failed to auto-fix viewport', undefined, 'system');
      }
    } catch (e: any) {
      addTelemetryEvent('SYSTEM', `Error auto-fixing viewport: ${e.message}`, undefined, 'system');
    } finally {
      setIsAutoFixingViewport(false);
    }
  };

  const handleToggleSelectFrame = (fid: string, e: React.MouseEvent | React.ChangeEvent) => {
    e.stopPropagation();
    setSelectedFrameIds(prev => {
      const next = new Set(prev);
      if (next.has(fid)) next.delete(fid);
      else next.add(fid);
      return next;
    });
  };

  const handleToggleSelectAllFrames = () => {
    if (selectedFrameIds.size === frames.length) {
      setSelectedFrameIds(new Set());
    } else {
      setSelectedFrameIds(new Set(frames.map(f => f.frame_id)));
    }
  };

  const handleDeleteSelectedFrames = async () => {
    if (selectedFrameIds.size === 0) return;
    const count = selectedFrameIds.size;
    const ok = await confirm({
      title: 'Batch Delete Captured Frames',
      message: `Are you sure you want to permanently delete ${count} selected frame(s)? This will remove their OCR lines from the document.`
    });
    if (!ok) return;

    setIsBatchDeletingFrames(true);
    try {
      const res = await api('/api/frames/batch-delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ frame_ids: Array.from(selectedFrameIds) })
      });
      if (res.ok) {
        setSelectedFrameIds(new Set());
        if (selectedFrameId && selectedFrameIds.has(selectedFrameId)) {
          setSelectedFrameId(null);
        }
        await fetchData();
        addTelemetryEvent('FRAME', `Batch deleted ${count} captured frame(s) ✔`);
      } else {
        await showAlert({ title: 'Error', message: 'Failed to delete selected frames' });
      }
    } catch (err: any) {
      await showAlert({ title: 'Error', message: `Batch delete error: ${err.message}` });
    } finally {
      setIsBatchDeletingFrames(false);
    }
  };

  const handleToggleSelectLine = (ln: number, e: React.MouseEvent | React.ChangeEvent) => {
    e.stopPropagation();
    setSelectedLineNumbers(prev => {
      const next = new Set(prev);
      if (next.has(ln)) next.delete(ln);
      else next.add(ln);
      return next;
    });
  };

  const handleToggleSelectAllLines = () => {
    const allLns = (documentData?.lines || []).map(l => l.line_number);
    if (selectedLineNumbers.size === allLns.length) {
      setSelectedLineNumbers(new Set());
    } else {
      setSelectedLineNumbers(new Set(allLns));
    }
  };

  const handleDeleteSelectedLines = async () => {
    if (selectedLineNumbers.size === 0) return;
    const count = selectedLineNumbers.size;
    const ok = await confirm({
      title: 'Batch Delete Verified Lines',
      message: `Are you sure you want to delete ${count} selected line(s) from the document?`
    });
    if (!ok) return;

    setIsBatchDeletingLines(true);
    try {
      const res = await api('/api/lines/batch-delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ line_numbers: Array.from(selectedLineNumbers) })
      });
      if (res.ok) {
        setSelectedLineNumbers(new Set());
        if (selectedLine && selectedLineNumbers.has(selectedLine.line_number)) {
          setSelectedLine(null);
        }
        await fetchData();
        addTelemetryEvent('SYSTEM', `Batch deleted ${count} line(s) ✔`);
      } else {
        await showAlert({ title: 'Error', message: 'Failed to delete selected lines' });
      }
    } catch (err: any) {
      await showAlert({ title: 'Error', message: `Batch delete error: ${err.message}` });
    } finally {
      setIsBatchDeletingLines(false);
    }
  };

  const sortedFrames = useMemo(
    () =>
      [...frames].sort(
        (a, b) =>
          (a.page_index || 0) - (b.page_index || 0) ||
          (a.created_at || '').localeCompare(b.created_at || '') ||
          (a.top_line || 0) - (b.top_line || 0)
      ),
    [frames]
  );
  const effectiveSelectedFrameId = useMemo(
    () =>
      (inspectorMode === 'ocr_inspect' &&
      ocrInspectImageId &&
      ocrInspectImageId !== 'dag_node3_capture_temp' &&
      frames.some((f) => f.frame_id === ocrInspectImageId)
        ? ocrInspectImageId
        : selectedFrameId) ||
      (ocrInspectImageId &&
      ocrInspectImageId !== 'dag_node3_capture_temp' &&
      frames.some((f) => f.frame_id === ocrInspectImageId)
        ? ocrInspectImageId
        : null),
    [inspectorMode, ocrInspectImageId, selectedFrameId, frames]
  );

  const activeFrame = useMemo(
    () => (effectiveSelectedFrameId ? frames.find(f => f.frame_id === effectiveSelectedFrameId) : null) || sortedFrames[0] || null,
    [frames, effectiveSelectedFrameId, sortedFrames]
  );

  const activeFramePageNum = useMemo(() => {
    if (!activeFrame || sortedFrames.length === 0) return 1;
    const idx = sortedFrames.findIndex(f => f.frame_id === activeFrame.frame_id);
    const hasPg1 = sortedFrames.some(f => f.page_index === 1);
    if (idx === 0 && (!activeFrame.page_index || activeFrame.page_index > 1) && !hasPg1) return 1;
    return activeFrame.page_index || (idx >= 0 ? idx + 1 : 1);
  }, [activeFrame, sortedFrames]);

  const filteredLines = (documentData?.lines || []).filter(l => {
    if (filterMode === 'issues' && l.status !== 'issue' && l.status !== 'gap' && l.status !== 'missing' && l.status !== 'unaligned' && l.status !== 'flagged') return false;
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      return (l.text || '').toLowerCase().includes(q) || String(l.line_number).includes(q) || String(l.gutter_number || '').includes(q);
    }
    return true;
  });

  const isP8Available = Boolean(
    deviceInfo?.pixel_8_available ??
    deviceInfo?.devices?.some(d => d.displayName === 'Pixel 8' || d.model.toLowerCase().includes('pixel_8') || (pixel8Ip && d.serial === pixel8Ip))
  );

  const isP10Available = Boolean(
    deviceInfo?.pixel_10_available ??
    deviceInfo?.devices?.some(d => d.displayName === 'Pixel 10' || d.model.toLowerCase().includes('pixel_10') || (pixel10Ip && d.serial === pixel10Ip))
  );

  const isCurrentDeviceConnected = Boolean(
    deviceInfo?.connected && (deviceModel === 'pixel_8' ? isP8Available : isP10Available)
  );

  const devDisplayName = deviceModel === 'pixel_8' ? 'PIXEL 8' : 'PIXEL 10';
  const lastCaptured = sortedFrames[sortedFrames.length - 1];
  const lastCapturedLine = lastCaptured?.bottom_line || telemetry?.current_bottom_line || 0;
  const devLines = (() => {
    // 1. If actual line number at last line of page last captured exists, use it
    if (lastCapturedLine > 0) {
      return lastCapturedLine;
    }
    // 2. Dynamically calculate based on DPI change or profile
    if (telemetry?.capture_telemetry?.active_dpi) {
      const dpi = telemetry.capture_telemetry.active_dpi;
      return Math.max(20, Math.round(49 * (160 / dpi)));
    }
    if (deviceInfo?.profile?.lines_per_page) {
      return deviceInfo.profile.lines_per_page;
    }
    return deviceModel === 'pixel_8' ? 40 : 49;
  })();

  const globalCurrentLine = sortedFrames.length > 0
    ? Math.max(lastCaptured?.bottom_line || 0, documentData.max_line || 0)
    : Math.max(documentData.max_line || 0, activeProject?.max_line || activeProject?.line_count || 0);
  const globalTargetLines = activeProject
    ? (activeProject.target_total_lines || (activeProject.status === 'completed' ? globalCurrentLine : 0))
    : (telemetry.target_total_lines || headlessTelemetry?.target_total_lines || 0);
  const globalPercent = globalTargetLines > 0 ? Math.min(100, Math.round((globalCurrentLine / globalTargetLines) * 100)) : 0;

  const stripTechStackSuffixUI = useCallback((raw?: string | null): { parent: string; techStack: string } => {
    const s = String(raw || '')
      .trim()
      .replace(/\.(?:md|markdown|txt)$/i, '')
      .replace(/^bundle[_\-\s]+/i, '')
      .replace(/[_\-\s]*(?:\(\s*)?(?:part|pt)[_\-\s#]*\d+(?:\s*(?:of|\.\.|\/)\s*\d+)?(?:\s*\))?$/i, '')
      .replace(/^[_\-\s]+|[_\-\s]+$/g, '');
    if (!s) return { parent: '', techStack: '' };
    const m = s.match(/^(.+?)_([a-z][a-z0-9]*(?:-[a-z][a-z0-9]*)+)$/i);
    if (m && m[1] && m[2] && !/\d{2}[-_]\d{2}[-_]\d{2}/.test(m[2])) {
      const kw = /\b(frontend|backend|config|shared|typescript|javascript|react|angular|vue|dotnet|csharp|python|java|sql|database|infra|devops|mobile|android|ios|api|web|ui|styles|docs|tests?|e2e|scripts|build|tools|core|common|services|cloud|azure|aws)\b/i;
      if (kw.test(m[2])) {
        return { parent: m[1].replace(/[_\-\s]+$/, ''), techStack: m[2].toLowerCase() };
      }
    }
    return { parent: s, techStack: '' };
  }, []);

  const normalizeBundleStemUI = useCallback((raw?: string | null): string => {
    const { parent } = stripTechStackSuffixUI(raw);
    return parent
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '_')
      .replace(/^_+|_+$/g, '');
  }, [stripTechStackSuffixUI]);

  const bundleStemsMatchUI = useCallback((stemA: string, stemB: string): boolean => {
    if (!stemA || !stemB) return true;
    if (stemA === stemB) return true;
    const tsRe = /(\d{2}_\d{2}_\d{2}(?:_\d{1,2}_\d{2}(?:am|pm)?)?)/i;
    const tsA = stemA.match(tsRe)?.[1]?.toLowerCase() || '';
    const tsB = stemB.match(tsRe)?.[1]?.toLowerCase() || '';
    if (tsA && tsB && tsA !== tsB) return false;
    const minLen = Math.min(stemA.length, stemB.length);
    return minLen >= 8 && (stemA.startsWith(stemB) || stemB.startsWith(stemA));
  }, []);

  const doesMultipartMatchBundleUI = useCallback((bundleName?: string | null, bundleId?: string | null): boolean => {
    const targetStem = normalizeBundleStemUI(bundleName || bundleId);
    if (!targetStem) return true;
    const mpStem = normalizeBundleStemUI(
      multipartState.base_prefix ||
      multipartState.folder_name ||
      multipartState.predetermined_parts?.[0]?.base_prefix ||
      multipartState.predetermined_parts?.[0]?.file_name ||
      ''
    );
    if (!mpStem) return true;
    return bundleStemsMatchUI(targetStem, mpStem);
  }, [multipartState.base_prefix, multipartState.folder_name, multipartState.predetermined_parts, normalizeBundleStemUI, bundleStemsMatchUI]);

  const projectGroups = useMemo<ProjectBundleGroup[]>(() => {
    const groups: ProjectBundleGroup[] = [];
    const bundleMap = new Map<string, ProjectData[]>();

    const resolveEffectiveBundleId = (p: ProjectData): string => {
      const explicitBid = (p.bundle_id || '').trim();
      if (explicitBid) {
        const cleanBidStem = stripTechStackSuffixUI(explicitBid);
        if (cleanBidStem.techStack && cleanBidStem.parent) {
          return `bundle_${cleanBidStem.parent.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '')}`;
        }
        return explicitBid;
      }
      const fnCandidate = (p.part_file_name || p.name || '').trim();
      const m = fnCandidate.match(/^(.+?)[_\-\s]*part[_\-\s]*(\d+)(?:[_\-\s]*(?:of|\.\.)[_\-\s]*(\d+))?(?:\.(?:md|markdown))?$/i);
      if (m && m[1]) {
        const sp = stripTechStackSuffixUI(m[1]);
        const slugSrc = sp.parent || m[1];
        return `bundle_${slugSrc.trim().toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '')}`;
      }
      const spDirect = stripTechStackSuffixUI(fnCandidate);
      if (spDirect.techStack && spDirect.parent) {
        return `bundle_${spDirect.parent.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '')}`;
      }
      const mpMatchesProj = doesMultipartMatchBundleUI(p.bundle_name || p.part_file_name || p.name, p.bundle_id);
      if ((p.total_parts && p.total_parts > 1) || (p.id === activeProject?.id && mpMatchesProj && (multipartState.is_multipart || (multipartState.predetermined_parts && multipartState.predetermined_parts.length > 0)))) {
        const rawPrefix = p.bundle_name || (mpMatchesProj ? (multipartState.base_prefix || multipartState.folder_name) : '') || p.name || 'bundle';
        const spRaw = stripTechStackSuffixUI(rawPrefix);
        const slugSrc = spRaw.parent || String(rawPrefix);
        return `bundle_${slugSrc.trim().toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '')}`;
      }
      return '';
    };

    for (const p of projects) {
      const bid = resolveEffectiveBundleId(p);
      if (bid) {
        const list = bundleMap.get(bid) || [];
        list.push(p);
        bundleMap.set(bid, list);
      }
    }

    const handledBundles = new Set<string>();
    for (const p of projects) {
      const bid = resolveEffectiveBundleId(p);
      if (bid) {
        if (handledBundles.has(bid)) continue;
        handledBundles.add(bid);
        const rawParts = bundleMap.get(bid) || [p];
        const sortedParts = [...rawParts].sort(
          (a, b) => (a.part_number || 0) - (b.part_number || 0) || a.name.localeCompare(b.name)
        );
        const rawBName =
          sortedParts.find(pt => pt.bundle_name)?.bundle_name ||
          p.name.replace(/[_\-\s]*part[_\-\s]*\d+(?:[_\-\s]*(?:of|\.\.)[_\-\s]*\d+)?(?:\.md)?$/i, '').trim() ||
          bid;
        const bName = stripTechStackSuffixUI(rawBName).parent || rawBName;
        const totalFrames = sortedParts.reduce((acc, pt) => acc + (pt.frame_count ?? 0), 0);
        const totalLines = sortedParts.reduce((acc, pt) => acc + (pt.total_lines ?? pt.line_count ?? 0), 0);
        const verifiedLines = sortedParts.reduce((acc, pt) => acc + (pt.verified_lines ?? pt.line_count ?? 0), 0);
        const isActive = sortedParts.some(pt => pt.id === activeProject?.id || Boolean(pt.is_active));
        const projDl = sortedParts.reduce((acc, pt) => Math.max(acc, pt.project_download_count ?? 0), 0);
        const mdDl = sortedParts.reduce((acc, pt) => Math.max(acc, pt.markdown_download_count ?? 0), 0);
        const maxPartTotal = sortedParts.reduce((acc, pt) => Math.max(acc, pt.total_parts ?? 0, pt.part_number ?? 0), 0);
        const mpMatchesGroup = doesMultipartMatchBundleUI(bName, p.bundle_id || bid);
        const matchingPredParts = mpMatchesGroup
          ? (multipartState.predetermined_parts || []).filter(pt => {
              const ptStem = normalizeBundleStemUI(pt.base_prefix || pt.file_name);
              const grpStem = normalizeBundleStemUI(bName || bid);
              return bundleStemsMatchUI(ptStem, grpStem);
            })
          : [];
        const uniquePredNums = new Set(matchingPredParts.map(pt => pt.part_number).filter((n): n is number => Boolean(n && n > 0)));
        const matchingPredMax = uniquePredNums.size > 0 ? Math.max(...Array.from(uniquePredNums)) : 0;
        const expectedTotal = (isActive && mpMatchesGroup)
          ? Math.max(sortedParts.length, maxPartTotal, multipartState.total_parts || 0, matchingPredMax)
          : Math.max(sortedParts.length, maxPartTotal);

        groups.push({
          type: 'bundle',
          bundle_id: bid,
          bundle_name: bName,
          parts: sortedParts,
          total_parts_count: sortedParts.length,
          expected_total_parts: expectedTotal,
          total_frames: totalFrames,
          total_lines: totalLines,
          verified_lines: verifiedLines,
          is_active: isActive,
          project_download_count: projDl,
          markdown_download_count: mdDl
        });
      } else {
        const framesCount = p.frame_count ?? 0;
        const totalLines = p.total_lines ?? p.line_count ?? 0;
        const verifiedLines = p.verified_lines ?? p.line_count ?? 0;
        groups.push({
          type: 'single',
          bundle_id: p.id,
          bundle_name: p.name,
          parts: [p],
          total_parts_count: 1,
          expected_total_parts: 1,
          total_frames: framesCount,
          total_lines: totalLines,
          verified_lines: verifiedLines,
          is_active: p.id === activeProject?.id || Boolean(p.is_active),
          project_download_count: p.project_download_count ?? 0,
          markdown_download_count: p.markdown_download_count ?? 0
        });
      }
    }
    return groups;
  }, [projects, activeProject?.id, multipartState.total_parts, multipartState.predetermined_parts, doesMultipartMatchBundleUI, normalizeBundleStemUI, bundleStemsMatchUI]);

  // Automatically expand the active bundle card when folder scan populates predetermined_parts
  useEffect(() => {
    if (Array.isArray(multipartState.predetermined_parts) && multipartState.predetermined_parts.length > 0) {
      const activeGroup = projectGroups.find(g => g.type === 'bundle' && g.is_active);
      if (activeGroup) {
        setExpandedBundleIds(prev => {
          if (prev.has(activeGroup.bundle_id)) return prev;
          const next = new Set(prev);
          next.add(activeGroup.bundle_id);
          return next;
        });
      }
    }
  }, [multipartState.predetermined_parts?.length, projectGroups]);

  return (
    <div className="studio-root" data-testid="matrix-capture-studio">
      {/* Unified Top Navigation Bar (Single 48px Row) */}
      <header className="unified-top-navbar">
        {/* Left: App Brand + Hidden Project Import Input + Device Target Pill (Project selection lives exclusively in Left Sidebar) */}
        <div className="navbar-left">
          <div className="brand-group" style={{ display: 'flex', alignItems: 'center', gap: '7px', marginRight: '4px' }}>
            <span className="brand-dot" />
            <h1 className="brand-title" style={{ fontSize: '13.5px', fontWeight: 800, margin: 0, whiteSpace: 'nowrap' }}>Small-Fling</h1>
          </div>

          <input
            type="file"
            ref={projectImportInputRef}
            accept=".zip"
            style={{ display: 'none' }}
            onChange={e => {
              const file = e.target.files?.[0];
              if (file) handleImportProject(file);
            }}
          />

          {/* Device Target Pill (Pixel 8 / Pixel 10 with lock & fallback status) */}
          <div ref={deviceDropdownRef} style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
            <button
              type="button"
              className="device-target-pill"
              onClick={() => handleToggleStudio('device')}
              title={`Toggle Device & ADB Hardware Drawer • ${disableDeviceFallback ? 'Dedicated Mode (Auto-Fallback Disabled)' : 'Auto-Fallback Enabled'}`}
            >
              <span
                style={{
                  width: '7px',
                  height: '7px',
                  borderRadius: '50%',
                  background: isCurrentDeviceConnected ? 'var(--color-primary)' : 'var(--color-danger)',
                }}
              />
              <Smartphone size={12} color={isCurrentDeviceConnected ? 'var(--color-primary)' : 'var(--color-danger)'} />
              <span>{deviceModel === 'pixel_8' ? 'Pixel 8' : 'Pixel 10'}</span>
              <span style={{ color: 'var(--text-muted)', fontSize: '10px' }}>({devLines}L)</span>
              {disableDeviceFallback && (
                <span
                  className="ui-pill ui-pill-primary"
                  style={{ fontSize: '8.5px', padding: '0 4px' }}
                  title="Dedicated Device Mode: Auto-fallback to other devices is disabled"
                >
                  DEDICATED
                </span>
              )}
              <Lock size={11} color={lockDeviceInput || disableDeviceFallback ? 'var(--color-warning)' : 'var(--text-muted)'} />
            </button>
          </div>
        </div>

        {/* Center: 3 Primary Workspace Mode Pills linked with unified SurfaceFlowConnectors */}
        <div className="navbar-center" role="tablist" aria-label="Workspace Modes">
          <button
            type="button"
            role="tab"
            aria-selected={workspaceMode === 'capture_dag'}
            className={`workspace-mode-pill ${workspaceMode === 'capture_dag' ? 'active' : ''}`}
            onClick={() => setWorkspaceMode('capture_dag')}
          >
            <span>1. Capture &amp; DAG Flow</span>
          </button>
          <SurfaceFlowConnector
            variant="navbar-surface"
            fromLabel="Capture"
            toLabel="OCR Inspector"
            isConnected={true}
            isActive={isCaptureLoopRunning || workspaceMode === 'ocr_inspector'}
            accentColor="#34d399"
            badgeText={frames.length > 0 ? `${frames.length}f` : undefined}
            title="Correlated flow: Captured Source Frames -> OCR Line Inspector"
            onClick={() => {
              setWorkspaceMode('ocr_inspector');
              setShowStudioDrawer(false);
            }}
            testId="surface-connector-capture-to-ocr"
          />
          <button
            type="button"
            role="tab"
            aria-selected={workspaceMode === 'ocr_inspector'}
            className={`workspace-mode-pill ${workspaceMode === 'ocr_inspector' ? 'active' : ''}`}
            onClick={() => {
              setWorkspaceMode('ocr_inspector');
              setShowStudioDrawer(false);
            }}
          >
            <span>2. OCR Line Inspector</span>
          </button>
          <SurfaceFlowConnector
            variant="navbar-surface"
            fromLabel="OCR Gutter"
            toLabel="VFS & Diff"
            isConnected={true}
            isActive={workspaceMode === 'analyzer_sandbox' || Boolean(liveAnalyzerScores)}
            accentColor="#60a5fa"
            badgeText={
              liveAnalyzerScores
                ? `${Math.round(liveAnalyzerScores.correction_score_pct)}%`
                : undefined
            }
            title="Correlated flow: OCR Line Inspector Gutter -> Pre-Compile VFS, Diff View & Dual Scores"
            onClick={() => {
              setPendingAnalyzerTarget({ viewMode: liveAnalyzerScores ? 'diff' : 'editor' });
              setWorkspaceMode('analyzer_sandbox');
              setShowStudioDrawer(false);
            }}
            testId="surface-connector-ocr-to-analyzer"
          />
          <button
            type="button"
            role="tab"
            aria-selected={workspaceMode === 'analyzer_sandbox'}
            className={`workspace-mode-pill ${workspaceMode === 'analyzer_sandbox' ? 'active' : ''}`}
            onClick={() => {
              setWorkspaceMode('analyzer_sandbox');
              setShowStudioDrawer(false);
            }}
          >
            <span>3. Analyzer &amp; Sandbox IDE</span>
          </button>
        </div>

        {/* Right: Execution Mode Toggle + Global Progress Pill + Primary CTA */}
        <div className="navbar-right">
          <div className="exec-mode-toggle" title="Switch between Headless Speed and Live Monitor">
            <button
              type="button"
              className={`exec-mode-btn headless ${headlessMode ? 'active' : ''}`}
              onClick={() => { if (!headlessMode) handleToggleHeadlessMode(); }}
            >
              <span>Headless</span>
            </button>
            <button
              type="button"
              className={`exec-mode-btn live ${!headlessMode ? 'active' : ''}`}
              onClick={() => { if (headlessMode) handleToggleHeadlessMode(); }}
            >
              <span>Live</span>
            </button>
          </div>

          <div
            className="global-progress-pill"
            onClick={() => setIsTelemetryExpanded(p => !p)}
            style={{ cursor: 'pointer' }}
            title="Click to toggle telemetry & event drawer"
          >
            <span style={{ color: 'var(--color-primary)' }}>Ln {globalCurrentLine}</span>
            <span style={{ color: 'var(--text-muted)' }}>/</span>
            <span>{globalTargetLines || '—'}</span>
            <span style={{ color: 'var(--text-muted)' }}>&middot;</span>
            <span style={{ color: 'var(--color-cyan)' }}>{globalPercent}%</span>
          </div>

          <button
            type="button"
            className={`primary-cta-pipeline-btn ${isCaptureLoopRunning ? 'stop' : 'run'}`}
            title={
              isCaptureLoopRunning
                ? 'Stop continuous capture loop'
                : globalCurrentLine > 0
                  ? `Auto-Resume capture loop at Line ${(globalCurrentLine + 1).toLocaleString()} (last line ${globalCurrentLine.toLocaleString()} + 1 on top)`
                  : 'Start capture pipeline from Line 1'
            }
            onClick={() => {
              if (!activeProject && !isCaptureLoopRunning) {
                handleCreateProject(startupProjectName || alignmentData.file_name || 'Markdown_Capture_Part1.md', true);
              } else {
                handleStartStopCaptureLoop(!isCaptureLoopRunning);
              }
            }}
          >
            <span>
              {isCaptureLoopRunning
                ? 'Stop'
                : globalCurrentLine > 0 && (globalTargetLines <= 0 || globalCurrentLine < globalTargetLines)
                  ? `Resume (Ln ${globalCurrentLine + 1})`
                  : 'Run Pipeline'}
            </span>
          </button>

          <button
            type="button"
            className="gear-btn"
            onClick={() => setShowConfigModal(true)}
            title="Settings"
            aria-label="Settings"
            style={{ width: '30px', height: '30px', display: 'inline-flex', alignItems: 'center', justifyContent: 'center' }}
          >
            <Settings size={15} />
          </button>
        </div>
      </header>

      {/* Interactive DAG Pipeline Ribbon (Unified Nodes 1–12) */}
      <FlowDag
        apiBase={API_BASE}
        activeProjectId={activeProject?.id}
        activeProject={activeProject}
        onOpenSettings={(tab) => { if (tab) setSettingsTab(tab as any); setShowConfigModal(true); }}
        activeDeviceSerial={deviceInfo?.active_serial}
        currentTopLine={telemetry.current_top_line !== undefined ? telemetry.current_top_line : (documentData.min_line ?? 0)}
        currentBottomLine={telemetry.current_bottom_line !== undefined ? telemetry.current_bottom_line : (documentData.max_line ?? 0)}
        targetTotalLines={activeProject?.target_total_lines || telemetry.target_total_lines || 0}
        currentPage={telemetry.current_page || frames.length || 1}
        isOrchestrating={Boolean(telemetry.phase?.startsWith('DAG_') || projectInitProgress?.status === 'running' || isCaptureLoopRunning)}
        onRefresh={fetchData}
        onDagStatusChange={handleDagStatusChange}
        selectedDag={selectedDag}
        onSelectDag={setSelectedDag}
        selectedNodeId={selectedNodeId}
        onSelectNodeId={(nid) => {
          setSelectedNodeId(nid);
          if (nid === 'sandbox_ide') {
            setWorkspaceMode('analyzer_sandbox');
          }
        }}
        projectInitProgress={projectInitProgress}
        onDismissInitProgress={() => setProjectInitProgress(null)}
        onRetryInit={async () => {
          setProjectInitProgress(curr => curr ? ({ ...curr, percent: 15, stage: 'Retrying DAG Group: Initialize...', status: 'running', error: undefined }) : null);
          try {
            const activeSer = deviceInfo?.active_serial || deviceInfo?.target_serial;
            await api('/api/dag/groups/initialize/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ project_id: activeProject?.id, serial: activeSer }) });
          } catch {}
        }}
        eventsLog={eventsLog}
        onClose={() => setShowDag(false)}
        isMinimized={dagMinimized}
        onToggleMinimize={() => setDagMinimized(p => !p)}
        desktopKeyboardProhibited={desktopKeyboardProhibited}
        onToggleProhibitKeyboard={handleToggleProhibitKeyboard}
        desktopModeEnabled={desktopModeEnabled}
        onToggleDesktopMode={handleToggleDesktopMode}
        desktopVerification={desktopVerification}
        onOpenHeadlessTelemetry={() => setIsHeadlessTelemetryOpen(true)}
        onOpenAnalyzerSurface={(viewMode = 'diff') => {
          setPendingAnalyzerTarget({ viewMode });
          setWorkspaceMode('analyzer_sandbox');
          setShowStudioDrawer(false);
        }}
        onOpenOcrInspector={() => {
          setWorkspaceMode('ocr_inspector');
          setShowStudioDrawer(false);
        }}
      />

      {!backendConnected && (
        <div
          data-testid="backend-unreachable-banner"
          style={{ backgroundColor: '#ff7b7218', borderBottom: '1px solid #ff7b7233', color: '#ff7b72', padding: '6px 16px', fontSize: '12px', display: 'flex', alignItems: 'center', gap: '8px', justifyContent: 'center', fontWeight: 500, flexWrap: 'wrap' }}
        >
          <AlertCircle size={14} />
          <span>
            {connectionBannerKind === 'both_down'
              ? 'Vite web server (port 5173) and FastAPI backend (port 8000) unreachable. Retrying...'
              : (backendSupervisorStatus === 'restarting' || backendSupervisorStatus === 'starting')
                ? 'FastAPI backend restarting on port 8000. Reconnecting automatically...'
                : 'FastAPI backend unreachable. Retrying connection to port 8000...'}
          </span>
          {backendUnreachableReason && (
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '10.5px', color: '#ffa198', opacity: 0.9 }}>
              ({backendUnreachableReason})
            </span>
          )}
          <button
            type="button"
            data-testid="backend-retry-now-btn"
            onClick={() => {
              void fetchData();
              wsReconnectNowRef.current?.();
            }}
            style={{
              background: 'rgba(255, 123, 114, 0.16)',
              border: '1px solid rgba(255, 123, 114, 0.45)',
              borderRadius: '4px',
              color: '#ffdcd7',
              padding: '2px 8px',
              fontSize: '11px',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            Retry Now
          </button>
        </div>
      )}

      {backendConnected && connectionBannerKind === 'vite_failover' && (
        <div
          data-testid="vite-failover-banner"
          style={{ backgroundColor: '#d2992218', borderBottom: '1px solid #d2992244', color: '#e3b341', padding: '6px 16px', fontSize: '12px', display: 'flex', alignItems: 'center', gap: '8px', justifyContent: 'center', fontWeight: 500, flexWrap: 'wrap' }}
        >
          <AlertTriangle size={14} />
          <span>Vite dev server (port 5173) unreachable — Live failover active directly on FastAPI port 8000.</span>
          {backendUnreachableReason && (
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '10.5px', color: '#f2cc60', opacity: 0.9 }}>
              ({backendUnreachableReason})
            </span>
          )}
        </div>
      )}

      <div className="studio-body">
        {/* Slide-Out Left Sidebar for Fast Project & Multi-Part Bundle Selection */}
        {showProjectDropdown ? (
          <aside className="projects-slideout-sidebar" data-testid="projects-slideout-sidebar">
            <div className="projects-sidebar-header">
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px', width: '100%' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <FolderKanban size={14} color="#00ff9d" />
                  <span style={{ fontSize: '11.5px', fontWeight: 800, color: '#f0f6fc', letterSpacing: '0.5px' }}>
                    PROJECTS ({projects.length})
                  </span>
                </div>
                <button
                  type="button"
                  data-testid="toggle-projects-sidebar-btn"
                  onClick={() => setShowProjectDropdown(false)}
                  title="Collapse Projects Left Sidebar to Full-Height Rail"
                  style={{
                    background: 'rgba(48, 54, 61, 0.45)',
                    border: '1px solid #30363d',
                    borderRadius: '5px',
                    color: '#c9d1d9',
                    padding: '4px 6px',
                    cursor: 'pointer',
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    marginLeft: 'auto'
                  }}
                >
                  <PanelLeftClose size={13} />
                </button>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: '5px', width: '100%' }}>
                <button
                  type="button"
                  className="btn btn-xs btn-primary"
                  onClick={() => setShowNewProjectModal(true)}
                  style={{ padding: '3px 8px', fontSize: '10px', display: 'inline-flex', alignItems: 'center', gap: '3px' }}
                >
                  <Plus size={11} />
                  <span>New</span>
                </button>
                <button
                  type="button"
                  className="btn btn-xs btn-outline"
                  data-testid="sidebar-import-project-btn"
                  onClick={() => projectImportInputRef.current?.click()}
                  disabled={isImportingProject}
                  title="Import Project or Multi-Part Markdown Bundle (.zip)"
                  style={{ padding: '3px 8px', fontSize: '10px', display: 'inline-flex', alignItems: 'center', gap: '3px', color: '#38bdf8', borderColor: '#38bdf855' }}
                >
                  <Upload size={11} />
                  <span>{isImportingProject ? '...' : 'Import'}</span>
                </button>
                {activeProject && (
                  <>
                    <button
                      type="button"
                      className="btn-download-action variant-markdown"
                      onClick={() =>
                        activeProject.bundle_id
                          ? handleExportBundleMarkdown(activeProject.bundle_id, activeProject.bundle_name || activeProject.name)
                          : handleExportMarkdown(activeProject.id, activeProject.name)
                      }
                      disabled={isExportingMarkdown}
                      title={`Download Active Markdown (.md) • Downloaded ${activeProject.markdown_download_count ?? 0} time(s)`}
                    >
                      <Download size={11} />
                      <span>MD</span>
                      <span className="download-counter-badge">{activeProject.markdown_download_count ?? 0}</span>
                    </button>
                    <button
                      type="button"
                      className="btn-download-action variant-project"
                      onClick={() => handleExportProject(activeProject.id, activeProject.name)}
                      disabled={isExportingProject}
                      title={`Export Active Project / Bundle Archive (.zip) • Downloaded ${activeProject.project_download_count ?? 0} time(s)`}
                    >
                      <Download size={11} />
                      <span>Export</span>
                      <span className="download-counter-badge">{activeProject.project_download_count ?? 0}</span>
                    </button>
                  </>
                )}
              </div>
            </div>

            {/* Multi-Part Auto-Chain & Predetermined Folder Manifest Row */}
            <div className="projects-sidebar-toolbar" style={{ flexDirection: 'column', alignItems: 'stretch', gap: '6px' }}>
              <div style={{
                display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '4px',
                padding: '5px 8px', background: '#161b22', borderRadius: '6px', border: '1px solid #21262d', fontSize: '10.5px', width: '100%'
              }}>
                <span style={{ color: '#c9d1d9', fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  📂 Multi-Part Bundle ({alignmentData.part_number || multipartState.current_part || activeProject?.part_number || 1}..{multipartState.total_parts || alignmentData.total_parts || activeProject?.total_parts || (multipartState.predetermined_parts?.length || 'N')})
                </span>
                <div style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', flexShrink: 0 }}>
                  <button
                    type="button"
                    data-testid="scan-folder-bundle-btn"
                    onClick={() => handlePredetermineFolderBundle(true)}
                    disabled={isScanningFolderBundle}
                    title="Bundle & Map Detect: Scan Teams / OneDrive folder and read the consolidated _map.md file once to hydrate all part headers, directory structures, and code_scan_index entries"
                    style={{
                      padding: '2px 6px', borderRadius: '4px', fontSize: '9.5px', fontWeight: 700, cursor: 'pointer',
                      border: '1px solid rgba(56, 189, 248, 0.45)',
                      background: 'rgba(56, 189, 248, 0.12)',
                      color: '#38bdf8'
                    }}
                  >
                    {isScanningFolderBundle ? 'Detecting...' : '📸 Bundle Detect'}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleToggleAutoChainMultipart(!multipartState.auto_chain_enabled)}
                    style={{
                      padding: '2px 7px', borderRadius: '4px', fontSize: '9.5px', fontWeight: 800, cursor: 'pointer',
                      border: `1px solid ${multipartState.auto_chain_enabled ? '#00ff9d66' : '#30363d'}`,
                      background: multipartState.auto_chain_enabled ? 'rgba(0, 255, 157, 0.14)' : '#0d1117',
                      color: multipartState.auto_chain_enabled ? '#00ff9d' : '#8b949e'
                    }}
                  >
                    Auto-Chain: {multipartState.auto_chain_enabled ? 'ON' : 'OFF'}
                  </button>
                </div>
              </div>

              {multipartState.bundle_totals &&
                (!activeProject || doesMultipartMatchBundleUI(activeProject.bundle_name || activeProject.part_file_name || activeProject.name, activeProject.bundle_id)) &&
                Boolean(
                multipartState.bundle_totals.total_project_files ||
                multipartState.bundle_totals.total_bundle_size_kb ||
                multipartState.bundle_totals.total_bundle_chars
              ) && (
                <div
                  data-testid="bundle-detect-totals-strip"
                  style={{
                    display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '4px',
                    padding: '3px 8px', background: 'rgba(13, 17, 23, 0.92)', borderRadius: '6px',
                    border: '1px solid rgba(56, 189, 248, 0.28)', fontSize: '9px', fontFamily: 'var(--font-mono, monospace)', color: '#c9d1d9'
                  }}
                >
                  <span title="Total Project Files across entire multi-part bundle">
                    Proj Files: <strong style={{ color: '#38bdf8' }}>{(multipartState.bundle_totals.total_project_files || multipartState.bundle_totals.sum_files_across_parts || 0).toLocaleString()}</strong>
                  </span>
                  <span title="Combined Bundle Size (KB)">
                    Size: <strong style={{ color: '#d2a8ff' }}>{(multipartState.bundle_totals.total_bundle_size_kb || 0).toLocaleString()} KB</strong>
                  </span>
                  <span title="Combined Bundle Lines">
                    Ln: <strong style={{ color: '#00ff9d' }}>{(multipartState.bundle_totals.total_bundle_lines || 0).toLocaleString()}</strong>
                  </span>
                  <span title="Combined Bundle Characters">
                    Ch: <strong style={{ color: '#f0f6fc' }}>{(multipartState.bundle_totals.total_bundle_chars || 0).toLocaleString()}</strong>
                  </span>
                </div>
              )}

              {Array.isArray(multipartState.predetermined_parts) &&
                multipartState.predetermined_parts.length > 0 &&
                (!activeProject || doesMultipartMatchBundleUI(activeProject.bundle_name || activeProject.part_file_name || activeProject.name, activeProject.bundle_id)) && (() => {
                const uniqueStripParts = Array.from(
                  multipartState.predetermined_parts.reduce((acc, pt) => {
                    const pno = Number(pt.part_number || 0);
                    if (pno <= 0) return acc;
                    const prev = acc.get(pno);
                    if (!prev || (pt.header_verified && !prev.header_verified) || ((pt.files_in_part || 0) > (prev.files_in_part || 0))) {
                      acc.set(pno, pt);
                    }
                    return acc;
                  }, new Map<number, typeof multipartState.predetermined_parts[number]>()).values()
                ).sort((a, b) => (a.part_number || 0) - (b.part_number || 0));
                if (uniqueStripParts.length === 0) return null;
                const activeStripExpandedPart = expandedStripPartNum !== null
                  ? uniqueStripParts.find(p => p.part_number === expandedStripPartNum) || null
                  : null;
                const activeStripProject = activeStripExpandedPart
                  ? projects.find(
                      pr =>
                        pr.part_number === activeStripExpandedPart.part_number &&
                        doesMultipartMatchBundleUI(pr.bundle_name || pr.part_file_name || pr.name, pr.bundle_id)
                    )
                  : undefined;
                const activeStripEntries: CodescanIndexEntry[] = activeStripExpandedPart
                  ? (
                      (activeStripProject?.id && activeStripProject.id === activeProject?.id && (!(telemetry as any)?.codescan_index_project_id || (telemetry as any).codescan_index_project_id === activeStripProject.id) && Array.isArray((telemetry as any)?.codescan_index) && (telemetry as any).codescan_index.length > 0
                        ? (telemetry as any).codescan_index
                        : null) ||
                      (activeStripProject?.codescan_index && activeStripProject.codescan_index.length > 0
                        ? activeStripProject.codescan_index
                        : null) ||
                      activeStripExpandedPart.codescan_index ||
                      []
                    )
                  : [];
                return (
                <div
                  data-testid="predetermined-parts-strip"
                  style={{
                    display: 'flex', flexDirection: 'column', gap: '4px',
                    padding: '4px 8px', background: 'rgba(13, 17, 23, 0.9)', borderRadius: '6px', border: '1px solid rgba(163, 113, 247, 0.28)'
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: '4px' }}>
                    <span style={{ fontSize: '9.5px', color: '#a371f7', fontWeight: 700, marginRight: '2px' }}>
                      Parts ({uniqueStripParts.length}):
                    </span>
                    {uniqueStripParts.map(pt => {
                      const selectedPartNum = activeProject?.part_number || multipartState.current_part || alignmentData.part_number || 1;
                      const st = pt.status || 'pending';
                      const isScan = pt.part_number === selectedPartNum || st === 'scanning';
                      const isPaused = !isScan && st === 'paused';
                      const isDone = !isScan && !isPaused && st === 'completed';
                      const isStripOpen = expandedStripPartNum === pt.part_number;
                      const ptDetailTooltip = pt.files_in_part || pt.declared_lines
                        ? ` • ${pt.files_in_part ?? 0} files, ${pt.part_size_kb ?? 0} KB, ${(pt.declared_lines ?? 0).toLocaleString()} ln, ${(pt.declared_chars ?? 0).toLocaleString()} ch`
                        : '';
                      return (
                        <span
                          key={pt.part_number}
                          className="part-strip-chip-wrap"
                          data-testid={`strip-part-chip-${pt.part_number}`}
                          style={{
                            background: isDone ? 'rgba(0, 255, 157, 0.16)' : isScan ? 'rgba(56, 189, 248, 0.2)' : isPaused ? 'rgba(227, 179, 65, 0.18)' : 'rgba(48, 54, 61, 0.45)',
                            color: isDone ? '#00ff9d' : isScan ? '#38bdf8' : isPaused ? '#e3b341' : '#8b949e',
                            border: `1px solid ${isDone ? 'rgba(0, 255, 157, 0.4)' : isScan ? 'rgba(56, 189, 248, 0.5)' : isPaused ? 'rgba(227, 179, 65, 0.45)' : '#30363d'}`
                          }}
                        >
                          <button
                            type="button"
                            className="part-strip-chevron-btn"
                            data-testid={`strip-part-chevron-${pt.part_number}`}
                            data-expanded={isStripOpen ? 'true' : 'false'}
                            onClick={e => {
                              e.stopPropagation();
                              setExpandedStripPartNum(prev => (prev === pt.part_number ? null : pt.part_number));
                            }}
                            title={isStripOpen ? `Collapse Part ${pt.part_number} files` : `Expand Part ${pt.part_number} indexed files`}
                            aria-label={`Toggle files for Part ${pt.part_number}`}
                          >
                            {isStripOpen ? <ChevronDown size={10} /> : <ChevronRight size={10} />}
                          </button>
                          <span
                            onClick={() => handleActivateBundlePart(pt.part_number, pt.file_name, activeProject?.bundle_id, activeProject?.bundle_name, multipartState.total_parts || uniqueStripParts.length)}
                            title={`${pt.file_name} • Status: ${isScan ? 'ACTIVE' : isDone ? 'DONE' : isPaused ? 'PAUSED' : st.toUpperCase()}${ptDetailTooltip}${pt.visual_row_index ? ` (Folder Row ${pt.visual_row_index})` : ''} (Click to activate)`}
                            style={{ cursor: 'pointer' }}
                          >
                            P{pt.part_number}{pt.files_in_part ? `(${pt.files_in_part}f)` : ''}{isDone ? '✓' : isScan ? '●' : isPaused ? '◐' : ''}
                          </span>
                        </span>
                      );
                    })}
                  </div>
                  {activeStripExpandedPart && (
                    <PartCodescanFilesList
                      entries={activeStripEntries}
                      summary={activeStripProject?.codescan_index_summary || activeStripExpandedPart.codescan_index_summary}
                      partNumber={activeStripExpandedPart.part_number}
                      totalParts={multipartState.total_parts || uniqueStripParts.length}
                      projectId={activeStripProject?.id}
                      isVerifying={Boolean(activeStripProject?.id && verifyingCodescanProjectId === activeStripProject.id)}
                      onVerifyNow={handleVerifyPartCodescanIndex}
                      partHeader={activeStripProject?.part_header || dagP0PartsByNum[activeStripExpandedPart.part_number]}
                      directoryStructure={
                        activeStripProject?.directory_structure ||
                        activeStripExpandedPart.directory_structure ||
                        dagP0PartsByNum[activeStripExpandedPart.part_number]?.directory_structure
                      }
                      p0Verification={
                        activeStripProject?.p0_verification ||
                        activeStripExpandedPart.p0_verification ||
                        dagP0PartsByNum[activeStripExpandedPart.part_number]?.p0_verification
                      }
                      frameCount={
                        activeStripProject?.frame_count ??
                        activeStripExpandedPart.frame_count ??
                        dagP0PartsByNum[activeStripExpandedPart.part_number]?.preamble_frames_saved
                      }
                      partStats={{
                        files_in_part: activeStripProject?.files_in_part ?? activeStripExpandedPart.files_in_part,
                        total_project_files: activeStripProject?.total_project_files ?? activeStripExpandedPart.total_project_files,
                        part_size_kb: activeStripProject?.part_size_kb ?? activeStripExpandedPart.part_size_kb,
                        declared_lines: activeStripProject?.declared_lines ?? activeStripExpandedPart.declared_lines,
                        declared_chars: activeStripProject?.declared_chars ?? activeStripExpandedPart.declared_chars,
                        file_name: activeStripProject?.part_file_name ?? activeStripExpandedPart.file_name,
                        header_verified: activeStripExpandedPart.header_verified,
                      }}
                    />
                  )}
                </div>
                );
              })()}
            </div>

            {/* Scrollable Project & Bundle Cards */}
            <div className="projects-sidebar-scroll" data-testid="projects-sidebar-list">
              {projectGroups.map(group => {
                if (group.type === 'bundle') {
                  const isExpanded = expandedBundleIds.has(group.bundle_id);
                  const expectedTotal = Math.max(group.total_parts_count, group.expected_total_parts || group.total_parts_count);
                  const predeterminedList = (group.is_active && Array.isArray(multipartState.predetermined_parts) && doesMultipartMatchBundleUI(group.bundle_name, group.bundle_id))
                    ? Array.from(
                        multipartState.predetermined_parts
                          .filter(pt => {
                            const ptStem = normalizeBundleStemUI(pt.base_prefix || pt.file_name);
                            const grpStem = normalizeBundleStemUI(group.bundle_name || group.bundle_id);
                            return bundleStemsMatchUI(ptStem, grpStem);
                          })
                          .reduce((acc, pt) => {
                            const pno = Number(pt.part_number || 0);
                            if (pno <= 0) return acc;
                            const prev = acc.get(pno);
                            if (!prev || (pt.header_verified && !prev.header_verified) || ((pt.files_in_part || 0) > (prev.files_in_part || 0))) {
                              acc.set(pno, pt);
                            }
                            return acc;
                          }, new Map<number, typeof multipartState.predetermined_parts[number]>())
                          .values()
                      ).sort((a, b) => (a.part_number || 0) - (b.part_number || 0))
                    : [];

                  // Resolve the markdown part currently selected or open on the Live Desktop
                  const selectedPartInBundle = group.parts.find(pt => pt.id === activeProject?.id)?.part_number;
                  const liveAlignFileName = group.is_active ? (alignmentData.file_name || multipartState.active_file_name || '') : '';
                  const liveAlignMatch = liveAlignFileName.match(/(?:part|pt)[_\-\s#]*(\d+)/i);
                  const liveAlignPartNum = group.is_active
                    ? (alignmentData.part_number || (liveAlignMatch ? parseInt(liveAlignMatch[1], 10) : 0) || multipartState.current_part || 0)
                    : 0;
                  const curActivePartNum = selectedPartInBundle
                    || (group.is_active ? (multipartState.current_part || liveAlignPartNum || 1) : 1);

                  // Build unified process scope queue (MD 1 / N .. MD N / N) combining scanned part projects + predetermined folder files
                  // Collision-safe when legacy sibling tech-stack folders (e.g. typescript-frontend & shared-config) share part_number=1
                  const partByNumber = new Map<number, ProjectData>();
                  let nextOverflowSlot = Math.max(
                    ...group.parts.map(pt => pt.part_number || 0),
                    expectedTotal,
                    0
                  );
                  group.parts.forEach((pt, idx) => {
                    let slot = pt.part_number || idx + 1;
                    if (partByNumber.has(slot)) {
                      nextOverflowSlot += 1;
                      slot = nextOverflowSlot;
                    }
                    partByNumber.set(slot, pt);
                  });
                  const predByNumber = new Map<number, typeof predeterminedList[number]>();
                  predeterminedList.forEach(pt => {
                    if (pt.part_number) predByNumber.set(pt.part_number, pt);
                  });
                  const effectiveDrawerTotal = Math.max(expectedTotal, nextOverflowSlot, partByNumber.size);
                  const allPartNums = Array.from(
                    new Set<number>([
                      ...Array.from(partByNumber.keys()),
                      ...Array.from(predByNumber.keys()),
                      ...Array.from({ length: effectiveDrawerTotal }, (_, i) => i + 1)
                    ])
                  ).sort((a, b) => a - b);

                  const activeScanningFileName =
                    partByNumber.get(curActivePartNum)?.part_file_name ||
                    predByNumber.get(curActivePartNum)?.file_name ||
                    liveAlignFileName ||
                    `${group.bundle_name}_part${curActivePartNum}.md`;

                  return (
                    <div
                      key={group.bundle_id}
                      className={`sidebar-bundle-card ${group.is_active ? 'active' : ''}`}
                      data-testid="project-bundle-card"
                      data-bundle-id={group.bundle_id}
                    >
                      <div
                        className="bundle-card-header"
                        data-testid="bundle-card-header"
                        onClick={e => toggleBundleExpanded(group.bundle_id, e)}
                      >
                        <div className="bundle-card-top-row">
                          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', minWidth: 0, flex: 1 }}>
                            <ChevronRight
                              size={14}
                              className={`bundle-chevron ${isExpanded ? 'expanded' : ''}`}
                              style={{
                                color: '#a371f7',
                                flexShrink: 0,
                                transform: isExpanded ? 'rotate(90deg)' : 'rotate(0deg)',
                                transition: 'transform 0.18s ease'
                              }}
                            />
                            <FolderOpen size={14} color="#a371f7" style={{ flexShrink: 0 }} />
                            <span className="bundle-card-title" title={group.bundle_name}>
                              {group.bundle_name}
                            </span>
                          </div>
                          <span className="bundle-parts-count-pill" data-testid="bundle-parts-count">
                            {expectedTotal > 1
                              ? `MD ${curActivePartNum} / ${expectedTotal}`
                              : `${group.total_parts_count} ${group.total_parts_count === 1 ? 'Part / MD' : 'Parts / MDs'}`}
                          </span>
                        </div>

                        {/* Active Scanning Markdown Indicator Banner */}
                        <div
                          data-testid="bundle-active-markdown-banner"
                          style={{
                            marginTop: '5px',
                            marginBottom: '4px',
                            padding: '3px 6px',
                            borderRadius: '5px',
                            background: 'var(--color-primary-soft)',
                            border: '1px solid var(--color-primary-border)',
                            display: 'flex',
                            alignItems: 'center',
                            gap: '5px',
                            fontSize: '9.5px'
                          }}
                          title={`Active markdown file being scanned: ${activeScanningFileName}`}
                        >
                          <span style={{ width: '6px', height: '6px', borderRadius: '50%', background: 'var(--color-primary)', flexShrink: 0 }} />
                          <span
                            style={{
                              color: 'var(--text-main)',
                              fontWeight: 600,
                              fontFamily: 'var(--font-mono, monospace)',
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              whiteSpace: 'nowrap',
                              flex: 1
                            }}
                          >
                            {activeScanningFileName}
                          </span>
                        </div>

                        {/* Collapsed/Summary Bundle Metrics Grid: Parts/Markdowns, Image Captures, Total Lines, Verified Lines */}
                        <div className="bundle-metrics-grid">
                          <div className="bundle-metric-chip" data-testid="bundle-metric-parts">
                            <span className="metric-label">Parts / MDs</span>
                            <span className="metric-val" style={{ color: 'var(--color-purple)' }}>
                              {expectedTotal > 1 ? `MD ${curActivePartNum} / ${expectedTotal}` : group.total_parts_count}
                            </span>
                          </div>
                          <div className="bundle-metric-chip" data-testid="bundle-metric-captures">
                            <span className="metric-label">Image Captures</span>
                            <span className="metric-val" style={{ color: 'var(--color-cyan)' }}>{group.total_frames.toLocaleString()}</span>
                          </div>
                          <div className="bundle-metric-chip" data-testid="bundle-metric-total-lines">
                            <span className="metric-label">Total Lines</span>
                            <span className="metric-val" style={{ color: 'var(--text-main)' }}>{group.total_lines.toLocaleString()}</span>
                          </div>
                          <div className="bundle-metric-chip" data-testid="bundle-metric-verified-lines">
                            <span className="metric-label">Verified Lines</span>
                            <span className="metric-val" style={{ color: 'var(--color-primary)' }}>{group.verified_lines.toLocaleString()}</span>
                          </div>
                        </div>

                        {/* Detected Teams / OneDrive Folder Files Summary (shown when bundle is expanded to reduce sidebar clutter) */}
                        {isExpanded && predeterminedList.length > 0 && (
                          <div
                            data-testid="bundle-card-detected-files"
                            style={{
                              marginTop: '6px',
                              padding: '4px 6px',
                              borderRadius: '5px',
                              background: 'var(--bg-main)',
                              border: '1px solid var(--border-color)',
                              fontSize: '9.5px',
                              color: 'var(--text-secondary)'
                            }}
                          >
                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '2px' }}>
                              <span style={{ color: 'var(--color-purple)', fontWeight: 700 }}>
                                Folder Queue ({predeterminedList.length} files)
                              </span>
                            </div>
                            <div
                              style={{
                                display: 'flex',
                                flexDirection: 'column',
                                gap: '1px',
                                maxHeight: '72px',
                                overflowY: 'auto',
                                fontFamily: 'var(--font-mono, monospace)',
                                fontSize: '9px',
                                color: 'var(--text-muted)'
                              }}
                            >
                              {predeterminedList.map(pt => (
                                <div
                                  key={`folder_file_${pt.part_number}`}
                                  onClick={e => {
                                    e.stopPropagation();
                                    handleActivateBundlePart(
                                      pt.part_number,
                                      pt.file_name,
                                      group.bundle_id,
                                      group.bundle_name,
                                      expectedTotal
                                    );
                                  }}
                                  style={{
                                    display: 'flex',
                                    alignItems: 'center',
                                    justifyContent: 'space-between',
                                    gap: '4px',
                                    cursor: 'pointer',
                                    color: pt.part_number === curActivePartNum ? 'var(--color-primary)' : 'var(--text-secondary)'
                                  }}
                                  title={
                                    pt.files_in_part || pt.declared_lines
                                      ? `Click to switch & resume ${pt.file_name} • Files: ${pt.files_in_part ?? 0} | Size: ${pt.part_size_kb ?? 0} KB | Lines: ${(pt.declared_lines ?? 0).toLocaleString()} | Chars: ${(pt.declared_chars ?? 0).toLocaleString()}`
                                      : `Click to switch & resume ${pt.file_name}`
                                  }
                                >
                                  <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                    {pt.file_name}
                                    {Boolean(pt.files_in_part || pt.part_size_kb) && (
                                      <span style={{ color: 'var(--text-muted)', marginLeft: '4px' }}>
                                        ({pt.files_in_part ?? 0}f · {pt.part_size_kb ?? 0}KB)
                                      </span>
                                    )}
                                  </span>
                                  <span style={{ flexShrink: 0, color: 'var(--color-purple)', fontWeight: 700 }}>
                                    P{pt.part_number}/{expectedTotal}
                                  </span>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}

                        {/* Bundle Action Bar */}
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '4px', marginTop: '6px' }}>
                          <button
                            type="button"
                            data-testid="bundle-toggle-parts-btn"
                            onClick={e => toggleBundleExpanded(group.bundle_id, e)}
                            style={{
                              background: 'rgba(163, 113, 247, 0.12)',
                              border: '1px solid rgba(163, 113, 247, 0.35)',
                              color: '#d2a8ff',
                              borderRadius: '5px',
                              padding: '2px 7px',
                              fontSize: '9.5px',
                              fontWeight: 700,
                              cursor: 'pointer'
                            }}
                          >
                            {isExpanded ? 'Hide Queue' : `Queue (${allPartNums.length} MDs)`}
                          </button>

                          <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                            <button
                              type="button"
                              className="btn-download-action variant-markdown"
                              data-testid="bundle-md-export-btn"
                              onClick={e => {
                                e.stopPropagation();
                                handleExportBundleMarkdown(group.bundle_id, group.bundle_name);
                              }}
                              disabled={isExportingMarkdown}
                              title={`Download Combined Bundle Markdown (.md) • Downloaded ${group.markdown_download_count} time(s)`}
                            >
                              <Download size={11} />
                              <span>MD</span>
                              <span className="download-counter-badge" data-testid="bundle-md-download-count">
                                {group.markdown_download_count}
                              </span>
                            </button>
                            <button
                              type="button"
                              className="btn-download-action variant-project"
                              data-testid="bundle-zip-export-btn"
                              onClick={e => {
                                e.stopPropagation();
                                handleExportBundle(group.bundle_id, group.bundle_name);
                              }}
                              disabled={isExportingProject}
                              title={`Export Full Bundle Archive with All ${group.total_parts_count} Markdown Parts (.zip) • Downloaded ${group.project_download_count} time(s)`}
                            >
                              <Download size={11} />
                              <span>ZIP</span>
                              <span className="download-counter-badge" data-testid="bundle-zip-download-count">
                                {group.project_download_count}
                              </span>
                            </button>
                            <button
                              type="button"
                              className="btn-text-danger"
                              data-testid="bundle-delete-btn"
                              onClick={e => {
                                e.stopPropagation();
                                handleDeleteBundle(group.bundle_id, group.bundle_name, group.parts.map(pt => pt.id));
                              }}
                              title={`Delete entire bundle "${group.bundle_name}" (${group.total_parts_count} parts)`}
                              style={{ padding: '4px 5px' }}
                            >
                              <Trash2 size={12} />
                            </button>
                          </div>
                        </div>
                      </div>

                      {/* Expanded Process Scope Queue (Parts MD 1 / N .. MD N / N) */}
                      {isExpanded && (
                        <div className="bundle-parts-drawer" data-testid="bundle-parts-drawer">
                          <div
                            style={{
                              display: 'flex',
                              alignItems: 'center',
                              justifyContent: 'space-between',
                              padding: '2px 4px 4px 4px',
                              fontSize: '9px',
                              fontWeight: 800,
                              color: '#d2a8ff',
                              letterSpacing: '0.4px',
                              textTransform: 'uppercase',
                              borderBottom: '1px solid rgba(163, 113, 247, 0.2)',
                              marginBottom: '4px'
                            }}
                          >
                            <span>Process Scope Queue ({allPartNums.length} Files)</span>
                            <span>Parts MD 1 / {expectedTotal} → {expectedTotal} / {expectedTotal}</span>
                          </div>
                          {allPartNums.map(partNum => {
                            const part = partByNumber.get(partNum);
                            const predPt = predByNumber.get(partNum);
                            const scopeLabel = `MD ${partNum} / ${expectedTotal}`;

                            if (part) {
                              const isPartSelected = part.id === activeProject?.id;
                              const isPartScanning = isPartSelected || (group.is_active && partNum === curActivePartNum);
                              const partFileLabel =
                                part.part_file_name ||
                                predPt?.file_name ||
                                (part.name.toLowerCase().endsWith('.md') ? part.name : `${part.name}.md`);
                              const partCaptures = part.frame_count ?? 0;
                              const partCapturedLines = part.total_lines ?? part.line_count ?? 0;
                              const partTargetLines = part.target_total_lines ?? 0;
                              const partVerifiedLines = (part.verified_lines && part.verified_lines > 0)
                                ? part.verified_lines
                                : (part.line_count ?? 0);
                              const isCompletedPart =
                                !isPartScanning && (
                                  (partTargetLines > 0 && partCapturedLines >= partTargetLines - 4) ||
                                  (part.status === 'completed' && partTargetLines <= 0 && partCapturedLines > 0)
                                );
                              const isPausedPart =
                                !isPartScanning && !isCompletedPart && (partCapturedLines > 0 || partCaptures > 0);
                              const partPct = partTargetLines > 0
                                ? Math.min(100, Math.round((partCapturedLines / partTargetLines) * 100))
                                : 0;
                              const partExpandKey = `bundle_${group.bundle_id}_part_${partNum}`;
                              const isPartFilesExpanded = expandedPartKeys.has(partExpandKey);
                              const telemetryMatchesPart =
                                isPartSelected &&
                                (!(telemetry as any)?.codescan_index_project_id || (telemetry as any).codescan_index_project_id === part.id);
                              const dagP0Row =
                                dagP0PartsByNum[partNum] &&
                                (group.is_active ||
                                  dagP0PartsByNum[partNum].project_id === part.id ||
                                  dagP0PartsByNum[partNum].bundle_id === group.bundle_id)
                                  ? dagP0PartsByNum[partNum]
                                  : undefined;
                              const livePartIndex: CodescanIndexEntry[] = (
                                (telemetryMatchesPart && Array.isArray((telemetry as any)?.codescan_index) && (telemetry as any).codescan_index.length > 0
                                  ? (telemetry as any).codescan_index
                                  : null) ||
                                (Array.isArray(part.codescan_index) && part.codescan_index.length > 0
                                  ? part.codescan_index
                                  : null) ||
                                (Array.isArray(predPt?.codescan_index) && predPt.codescan_index.length > 0
                                  ? predPt.codescan_index
                                  : null) ||
                                (Array.isArray(dagP0Row?.codescan_index) && dagP0Row.codescan_index.length > 0
                                  ? dagP0Row.codescan_index
                                  : null) ||
                                []
                              );
                              const livePartIndexSummary =
                                (telemetryMatchesPart ? (telemetry as any)?.codescan_index_summary : undefined) ||
                                part.codescan_index_summary ||
                                predPt?.codescan_index_summary;

                              return (
                                <div
                                  key={part.id}
                                  className={`bundle-part-card ${(isPartScanning || isPartSelected) ? 'active' : ''}`}
                                  data-testid="bundle-part-card"
                                  data-part-id={part.id}
                                  data-part-number={partNum}
                                  onClick={() =>
                                    handleActivateBundlePart(
                                      partNum,
                                      partFileLabel,
                                      group.bundle_id,
                                      group.bundle_name,
                                      expectedTotal
                                    )
                                  }
                                  title={`Click to switch to ${scopeLabel} (${partFileLabel}) and resume where it last left off`}
                                >
                                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px' }}>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '5px', minWidth: 0, flex: 1 }}>
                                      <button
                                        type="button"
                                        className={`part-chevron-btn ${isPartFilesExpanded ? 'expanded' : ''}`}
                                        data-testid="part-files-chevron"
                                        data-part-number={partNum}
                                        data-expanded={isPartFilesExpanded ? 'true' : 'false'}
                                        onClick={e => togglePartExpanded(partExpandKey, e)}
                                        title={
                                          isPartFilesExpanded
                                            ? `Collapse ${scopeLabel} file list`
                                            : `Expand ${scopeLabel} indexed files (${livePartIndex.length || part.files_in_part || predPt?.files_in_part || 0})`
                                        }
                                        aria-label={`Toggle files for ${scopeLabel}`}
                                      >
                                        {isPartFilesExpanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
                                      </button>
                                      <span className="part-index-badge" data-testid={`part-scope-badge-${partNum}`}>
                                        {scopeLabel}
                                      </span>
                                      {Boolean(part.tech_stack_folder || predPt?.tech_stack_folder || stripTechStackSuffixUI(partFileLabel).techStack) && (
                                        <span
                                          data-testid={`part-tech-stack-badge-${partNum}`}
                                          title={`Tech-stack folder: ${part.tech_stack_folder || predPt?.tech_stack_folder || stripTechStackSuffixUI(partFileLabel).techStack}`}
                                          style={{
                                            fontSize: '8.5px',
                                            fontWeight: 700,
                                            padding: '1px 5px',
                                            borderRadius: '3px',
                                            background: 'rgba(56, 189, 248, 0.14)',
                                            border: '1px solid rgba(56, 189, 248, 0.35)',
                                            color: '#7dd3fc',
                                            whiteSpace: 'nowrap',
                                            flexShrink: 0,
                                          }}
                                        >
                                          {part.tech_stack_folder || predPt?.tech_stack_folder || stripTechStackSuffixUI(partFileLabel).techStack}
                                        </span>
                                      )}
                                      <FileText size={11} color={isPartScanning ? '#00ff9d' : '#8b949e'} style={{ flexShrink: 0 }} />
                                      <span
                                        className="part-file-name"
                                        title={partFileLabel}
                                        style={{
                                          fontSize: '11px',
                                          fontWeight: 700,
                                          color: isPartScanning ? '#00ff9d' : '#f0f6fc',
                                          overflow: 'hidden',
                                          textOverflow: 'ellipsis',
                                          whiteSpace: 'nowrap'
                                        }}
                                      >
                                        {partFileLabel}
                                      </span>
                                    </div>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '3px', flexShrink: 0 }}>
                                      <span
                                        style={{
                                          fontSize: '8.5px',
                                          fontWeight: 800,
                                          padding: '1px 4px',
                                          borderRadius: '3px',
                                          color: isPartScanning ? '#38bdf8' : isCompletedPart ? '#00ff9d' : isPausedPart ? '#e3b341' : '#8b949e',
                                          background: isPartScanning
                                            ? 'rgba(56, 189, 248, 0.16)'
                                            : isCompletedPart
                                            ? 'rgba(0, 255, 157, 0.14)'
                                            : isPausedPart
                                            ? 'rgba(227, 179, 65, 0.16)'
                                            : 'rgba(139, 148, 158, 0.15)'
                                        }}
                                      >
                                        {isPartScanning ? 'ACTIVE ●' : isCompletedPart ? 'DONE ✓' : isPausedPart ? (partTargetLines > 0 ? `PAUSED ${partPct}%` : 'PAUSED ●') : 'READY'}
                                      </span>
                                      <button
                                        type="button"
                                        className="btn-download-action variant-markdown"
                                        onClick={e => {
                                          e.stopPropagation();
                                          handleExportMarkdown(part.id, partFileLabel);
                                        }}
                                        disabled={isExportingMarkdown}
                                        title={`Download ${scopeLabel} Markdown (${partFileLabel})`}
                                        style={{ padding: '2px 5px', fontSize: '9px' }}
                                      >
                                        <Download size={10} />
                                        <span>MD</span>
                                        <span className="download-counter-badge" data-testid="project-md-download-count">
                                          {part.markdown_download_count ?? 0}
                                        </span>
                                      </button>
                                      <button
                                        type="button"
                                        className="btn-text-danger"
                                        onClick={e => {
                                          e.stopPropagation();
                                          handleDeleteProject(part.id, part.name);
                                        }}
                                        disabled={deletingProjectId === part.id}
                                        title={`Delete ${scopeLabel}`}
                                        style={{ padding: '2px 4px' }}
                                      >
                                        <Trash2 size={11} />
                                      </button>
                                    </div>
                                  </div>
                                  <div className="part-metrics-row" style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '9.5px', color: '#8b949e', marginTop: '3px', flexWrap: 'wrap' }}>
                                    <span style={{ color: '#58a6ff', fontWeight: 600 }}>{partCaptures} captures</span>
                                    <span>•</span>
                                    <span>
                                      {partTargetLines > 0 && partTargetLines !== partCapturedLines
                                        ? `${partCapturedLines.toLocaleString()} / ${partTargetLines.toLocaleString()} lines (${partPct}%)`
                                        : `${partCapturedLines.toLocaleString()} total lines`}
                                    </span>
                                    <span>•</span>
                                    <span style={{ color: '#00ff9d', fontWeight: 600 }}>{partVerifiedLines.toLocaleString()} verified</span>
                                      {Boolean(part.files_in_part || predPt?.files_in_part || part.part_size_kb || predPt?.part_size_kb) && (
                                        <>
                                          <span>•</span>
                                          <span style={{ color: '#d2a8ff', fontWeight: 600 }}>
                                            {part.files_in_part || predPt?.files_in_part || 0} files
                                            {Boolean(part.part_size_kb || predPt?.part_size_kb) ? ` • ${part.part_size_kb || predPt?.part_size_kb} KB` : ''}
                                            {Boolean(part.declared_chars || predPt?.declared_chars) ? ` • ${(part.declared_chars || predPt?.declared_chars || 0).toLocaleString()} ch` : ''}
                                          </span>
                                        </>
                                      )}
                                    </div>
                                    {isPartFilesExpanded && (
                                      <PartCodescanFilesList
                                        entries={livePartIndex}
                                        summary={livePartIndexSummary}
                                        partNumber={partNum}
                                        totalParts={expectedTotal}
                                        projectId={part.id}
                                        isVerifying={verifyingCodescanProjectId === part.id}
                                        onVerifyNow={handleVerifyPartCodescanIndex}
                                        partHeader={part.part_header || dagP0Row}
                                        directoryStructure={
                                          part.directory_structure ||
                                          predPt?.directory_structure ||
                                          dagP0Row?.directory_structure
                                        }
                                        p0Verification={
                                          part.p0_verification ||
                                          predPt?.p0_verification ||
                                          dagP0Row?.p0_verification
                                        }
                                        frameCount={
                                          part.frame_count ??
                                          predPt?.frame_count ??
                                          dagP0Row?.preamble_frames_saved
                                        }
                                        partStats={{
                                          files_in_part: part.files_in_part ?? predPt?.files_in_part,
                                          total_project_files: part.total_project_files ?? predPt?.total_project_files,
                                          part_size_kb: part.part_size_kb ?? predPt?.part_size_kb,
                                          declared_lines: part.declared_lines ?? predPt?.declared_lines,
                                          declared_chars: part.declared_chars ?? predPt?.declared_chars,
                                          file_name: partFileLabel,
                                          header_verified: Boolean(part.part_header || predPt?.header_verified),
                                        }}
                                      />
                                    )}
                                  </div>
                                );
                              }

                              const queuedFileName = predPt?.file_name || `${group.bundle_name}_part${partNum}.md`;
                              const isQueuedPartActive = (group.is_active && partNum === curActivePartNum) || predPt?.status === 'scanning';
                              const queuedRawStatus = predPt?.status || 'pending';
                              const queuedStatus = isQueuedPartActive
                                ? 'scanning'
                                : (queuedRawStatus === 'completed' && !predPt?.header_verified && !(predPt?.files_in_part && predPt.files_in_part > 0))
                                ? 'pending'
                                : queuedRawStatus;
                              const queuedExpandKey = `bundle_${group.bundle_id}_part_${partNum}`;
                              const isQueuedExpanded = expandedPartKeys.has(queuedExpandKey);
                              const queuedDagP0Row =
                                dagP0PartsByNum[partNum] &&
                                (group.is_active || dagP0PartsByNum[partNum].bundle_id === group.bundle_id)
                                  ? dagP0PartsByNum[partNum]
                                  : undefined;
                              const queuedIndexEntries: CodescanIndexEntry[] =
                                (Array.isArray(predPt?.codescan_index) && predPt.codescan_index.length > 0
                                  ? predPt.codescan_index
                                  : Array.isArray(queuedDagP0Row?.codescan_index)
                                  ? queuedDagP0Row.codescan_index
                                  : []);
                              return (
                                <div
                                  key={`queued_part_${partNum}`}
                                  className={`bundle-part-card ${isQueuedPartActive ? 'active' : ''}`}
                                  data-testid="bundle-queued-part-card"
                                  data-part-number={partNum}
                                  onClick={() => handleActivateBundlePart(partNum, queuedFileName, group.bundle_id, group.bundle_name, expectedTotal)}
                                  style={{
                                    opacity: isQueuedPartActive ? 1 : 0.78,
                                    borderStyle: isQueuedPartActive ? 'solid' : 'dashed',
                                    cursor: 'pointer'
                                  }}
                                  title={`Click to activate ${scopeLabel} (${queuedFileName})`}
                                >
                                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px' }}>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '5px', minWidth: 0, flex: 1 }}>
                                      <button
                                        type="button"
                                        className={`part-chevron-btn ${isQueuedExpanded ? 'expanded' : ''}`}
                                        data-testid="part-files-chevron"
                                        data-part-number={partNum}
                                        data-expanded={isQueuedExpanded ? 'true' : 'false'}
                                        onClick={e => togglePartExpanded(queuedExpandKey, e)}
                                        title={isQueuedExpanded ? `Collapse ${scopeLabel} file list` : `Expand ${scopeLabel} indexed files (${queuedIndexEntries.length})`}
                                        aria-label={`Toggle files for ${scopeLabel}`}
                                      >
                                        {isQueuedExpanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
                                      </button>
                                      <span
                                        className="part-index-badge"
                                        data-testid={`part-scope-badge-${partNum}`}
                                        style={{
                                          background: isQueuedPartActive ? 'rgba(0, 255, 157, 0.2)' : 'rgba(163, 113, 247, 0.18)',
                                          color: isQueuedPartActive ? '#00ff9d' : '#d2a8ff'
                                        }}
                                      >
                                        {scopeLabel}
                                      </span>
                                      {Boolean(predPt?.tech_stack_folder || stripTechStackSuffixUI(queuedFileName).techStack) && (
                                        <span
                                          data-testid={`part-tech-stack-badge-${partNum}`}
                                          title={`Tech-stack folder: ${predPt?.tech_stack_folder || stripTechStackSuffixUI(queuedFileName).techStack}`}
                                          style={{
                                            fontSize: '8.5px',
                                            fontWeight: 700,
                                            padding: '1px 5px',
                                            borderRadius: '3px',
                                            background: 'rgba(56, 189, 248, 0.14)',
                                            border: '1px solid rgba(56, 189, 248, 0.35)',
                                            color: '#7dd3fc',
                                            whiteSpace: 'nowrap',
                                            flexShrink: 0,
                                          }}
                                        >
                                          {predPt?.tech_stack_folder || stripTechStackSuffixUI(queuedFileName).techStack}
                                        </span>
                                      )}
                                    <FileText size={11} color={isQueuedPartActive ? '#00ff9d' : '#8b949e'} style={{ flexShrink: 0 }} />
                                    <span
                                      className="part-file-name"
                                      title={queuedFileName}
                                      style={{
                                        fontSize: '10.5px',
                                        fontWeight: isQueuedPartActive ? 700 : 600,
                                        color: isQueuedPartActive ? '#00ff9d' : '#c9d1d9',
                                        overflow: 'hidden',
                                        textOverflow: 'ellipsis',
                                        whiteSpace: 'nowrap'
                                      }}
                                    >
                                      {queuedFileName}
                                    </span>
                                  </div>
                                  <span
                                    style={{
                                      fontSize: '8.5px',
                                      color: isQueuedPartActive ? '#38bdf8' : queuedStatus === 'completed' ? '#00ff9d' : '#a371f7',
                                      background: isQueuedPartActive ? 'rgba(56, 189, 248, 0.16)' : 'transparent',
                                      padding: isQueuedPartActive ? '1px 4px' : undefined,
                                      borderRadius: isQueuedPartActive ? '3px' : undefined,
                                      fontWeight: 800,
                                      flexShrink: 0
                                    }}
                                  >
                                    {queuedStatus === 'completed' ? 'DONE ✓' : isQueuedPartActive ? 'ACTIVE ●' : 'QUEUED ⏳'}
                                  </span>
                                </div>
                                {Boolean(predPt?.files_in_part || predPt?.declared_lines || predPt?.part_size_kb) && (
                                  <div className="part-metrics-row" style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '9px', color: '#8b949e', marginTop: '2px', flexWrap: 'wrap' }}>
                                    <span style={{ color: '#d2a8ff', fontWeight: 600 }}>{predPt?.files_in_part ?? 0} files</span>
                                    {Boolean(predPt?.part_size_kb) && (
                                      <>
                                        <span>•</span>
                                        <span>{predPt?.part_size_kb} KB</span>
                                      </>
                                    )}
                                    {Boolean(predPt?.declared_lines) && (
                                      <>
                                        <span>•</span>
                                        <span>{(predPt?.declared_lines ?? 0).toLocaleString()} lines</span>
                                      </>
                                    )}
                                    {Boolean(predPt?.declared_chars) && (
                                      <>
                                        <span>•</span>
                                        <span>{(predPt?.declared_chars ?? 0).toLocaleString()} chars</span>
                                      </>
                                    )}
                                  </div>
                                )}
                                {isQueuedExpanded && (
                                  <PartCodescanFilesList
                                    entries={queuedIndexEntries}
                                    summary={predPt?.codescan_index_summary}
                                    partNumber={partNum}
                                    totalParts={expectedTotal}
                                    partHeader={queuedDagP0Row}
                                    directoryStructure={
                                      predPt?.directory_structure ||
                                      queuedDagP0Row?.directory_structure
                                    }
                                    p0Verification={
                                      predPt?.p0_verification ||
                                      queuedDagP0Row?.p0_verification
                                    }
                                    frameCount={
                                      predPt?.frame_count ??
                                      queuedDagP0Row?.preamble_frames_saved
                                    }
                                    partStats={{
                                      files_in_part: predPt?.files_in_part,
                                      total_project_files: predPt?.total_project_files,
                                      part_size_kb: predPt?.part_size_kb,
                                      declared_lines: predPt?.declared_lines,
                                      declared_chars: predPt?.declared_chars,
                                      file_name: queuedFileName,
                                      header_verified: predPt?.header_verified,
                                    }}
                                  />
                                )}
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  );
                }

                const p = group.parts[0];
                const isSingleActive = p.id === activeProject?.id;
                const pFrames = p.frame_count ?? 0;
                const pTotalLines = p.total_lines ?? p.line_count ?? 0;
                const pVerifiedLines = p.verified_lines ?? p.line_count ?? 0;
                const singleExpandKey = `single_${p.id}`;
                const isSingleFilesExpanded = expandedPartKeys.has(singleExpandKey);
                const telemetryMatchesSingle =
                  isSingleActive &&
                  (!(telemetry as any)?.codescan_index_project_id || (telemetry as any).codescan_index_project_id === p.id);
                const singleCodescanIndex: CodescanIndexEntry[] = (
                  (telemetryMatchesSingle && Array.isArray((telemetry as any)?.codescan_index) && (telemetry as any).codescan_index.length > 0
                    ? (telemetry as any).codescan_index
                    : null) ||
                  (Array.isArray(p.codescan_index) ? p.codescan_index : [])
                );
                const singleCodescanSummary =
                  (telemetryMatchesSingle ? (telemetry as any)?.codescan_index_summary : undefined) ||
                  p.codescan_index_summary;
                return (
                  <div
                    key={p.id}
                    className={`sidebar-project-card ${isSingleActive ? 'active' : ''}`}
                    data-testid="project-card"
                    onClick={() => handleSwitchProject(p.id)}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px' }}>
                      <div style={{ minWidth: 0, flex: 1 }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
                          <button
                            type="button"
                            className={`part-chevron-btn ${isSingleFilesExpanded ? 'expanded' : ''}`}
                            data-testid="part-files-chevron"
                            data-part-number={p.part_number || 1}
                            data-expanded={isSingleFilesExpanded ? 'true' : 'false'}
                            onClick={e => togglePartExpanded(singleExpandKey, e)}
                            title={isSingleFilesExpanded ? 'Collapse indexed files' : `Expand indexed files (${singleCodescanIndex.length})`}
                            aria-label={`Toggle files for ${p.name}`}
                          >
                            {isSingleFilesExpanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
                          </button>
                          <span
                            style={{
                              width: '6px',
                              height: '6px',
                              borderRadius: '50%',
                              background: isSingleActive ? '#00ff9d' : '#484f58',
                              boxShadow: isSingleActive ? '0 0 6px #00ff9d' : 'none',
                              flexShrink: 0
                            }}
                          />
                          <div style={{ fontSize: '11.5px', fontWeight: 700, color: '#f0f6fc', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                            {p.name}
                          </div>
                        </div>
                        <div style={{ fontSize: '9.5px', color: '#8b949e', marginTop: '3px' }}>
                          {pFrames} frames • {pTotalLines} lines • <span style={{ color: '#00ff9d' }}>{pVerifiedLines} verified</span>
                          {singleCodescanIndex.length > 0 && (
                            <> • <span style={{ color: '#d2a8ff', fontWeight: 600 }}>{singleCodescanIndex.length} files</span></>
                          )}
                        </div>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '5px', flexShrink: 0 }}>
                        <button
                          type="button"
                          className="btn-download-action variant-markdown"
                          onClick={e => {
                            e.stopPropagation();
                            handleExportMarkdown(p.id, p.name);
                          }}
                          disabled={isExportingMarkdown}
                          title={`Download Markdown (.md) • Downloaded ${p.markdown_download_count ?? 0} time(s)`}
                        >
                          <Download size={11} />
                          <span>MD</span>
                          <span className="download-counter-badge" data-testid="project-md-download-count">
                            {p.markdown_download_count ?? 0}
                          </span>
                        </button>
                        <button
                          type="button"
                          className="btn-download-action variant-project"
                          onClick={e => {
                            e.stopPropagation();
                            handleExportProject(p.id, p.name);
                          }}
                          disabled={isExportingProject}
                          title={`Export Project Archive (.zip) • Downloaded ${p.project_download_count ?? 0} time(s)`}
                        >
                          <Download size={11} />
                          <span>ZIP</span>
                          <span className="download-counter-badge" data-testid="project-zip-download-count">
                            {p.project_download_count ?? 0}
                          </span>
                        </button>
                        <button
                          type="button"
                          className="btn-text-danger"
                          onClick={e => {
                            e.stopPropagation();
                            handleDeleteProject(p.id, p.name);
                          }}
                          disabled={deletingProjectId === p.id}
                          title="Delete project"
                          style={{ padding: '4px 5px' }}
                        >
                          <Trash2 size={12} />
                        </button>
                      </div>
                    </div>
                    {isSingleFilesExpanded && (
                      <PartCodescanFilesList
                        entries={singleCodescanIndex}
                        summary={singleCodescanSummary}
                        partNumber={p.part_number || 1}
                        totalParts={p.total_parts || 1}
                        projectId={p.id}
                        isVerifying={verifyingCodescanProjectId === p.id}
                        onVerifyNow={handleVerifyPartCodescanIndex}
                        partHeader={p.part_header || (isSingleActive ? dagP0PartsByNum[p.part_number || 1] : undefined)}
                        directoryStructure={
                          p.directory_structure ||
                          (isSingleActive ? dagP0PartsByNum[p.part_number || 1]?.directory_structure : undefined)
                        }
                        p0Verification={
                          p.p0_verification ||
                          (isSingleActive ? dagP0PartsByNum[p.part_number || 1]?.p0_verification : undefined)
                        }
                        frameCount={p.frame_count ?? (isSingleActive ? dagP0PartsByNum[p.part_number || 1]?.preamble_frames_saved : undefined)}
                        partStats={{
                          files_in_part: p.files_in_part ?? p.declared_files_in_part,
                          total_project_files: p.total_project_files,
                          part_size_kb: p.part_size_kb ?? p.declared_part_size_kb,
                          declared_lines: p.declared_lines ?? p.declared_part_lines,
                          declared_chars: p.declared_chars ?? p.declared_part_chars,
                          file_name: p.part_file_name || p.name,
                          header_verified: Boolean(p.part_header),
                        }}
                      />
                    )}
                  </div>
                );
              })}
            </div>
          </aside>
        ) : (
          <aside
            className="projects-collapsed-rail"
            data-testid="projects-collapsed-rail"
            onClick={() => setShowProjectDropdown(true)}
            title="Click to expand Projects & Multi-Part Bundles Left Sidebar"
          >
            <button
              type="button"
              className="rail-expand-btn"
              data-testid="toggle-projects-sidebar-btn"
              onClick={e => {
                e.stopPropagation();
                setShowProjectDropdown(true);
              }}
              title="Expand Projects Left Sidebar"
            >
              <PanelLeft size={14} color="#00ff9d" />
            </button>

            {/* Mini Icons for Each Project / Bundle */}
            <div className="rail-mini-projects-list" onClick={e => e.stopPropagation()}>
              {projectGroups.map(group => {
                const firstPart = group.parts[0];
                const isGroupActive = group.is_active;
                const expectedTot = Math.max(group.total_parts_count, group.expected_total_parts || group.total_parts_count);
                const badgeText = group.type === 'bundle'
                  ? (expectedTot > 1 ? `${group.total_parts_count}/${expectedTot}` : `${group.total_parts_count}P`)
                  : `P1`;
                return (
                  <button
                    key={group.bundle_id}
                    type="button"
                    className={`rail-mini-project-icon ${isGroupActive ? 'active' : ''}`}
                    data-testid="rail-mini-project-btn"
                    onClick={e => {
                      e.stopPropagation();
                      if (firstPart && firstPart.id !== activeProject?.id) {
                        handleSwitchProject(firstPart.id);
                      } else {
                        setShowProjectDropdown(true);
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

            {/* Vertical Splayed Essential Statistics Mirroring Verified Lines Right Sidebar */}
            <div className="rail-splayed-stats">
              <span className="rail-vertical-label">
                PROJECTS ({projects.length})
              </span>
              {(() => {
                const activeGrp = projectGroups.find(g => g.is_active) || projectGroups[0];
                if (!activeGrp) return null;
                const expParts = Math.max(activeGrp.total_parts_count, activeGrp.expected_total_parts || activeGrp.total_parts_count);
                const totFrames = activeGrp.total_frames || frames.length || 0;
                const totLns = activeGrp.total_lines || globalTargetLines || documentData.total_lines || 0;
                const verLns = activeGrp.verified_lines || documentData.total_lines || 0;
                return (
                  <span className="rail-vertical-stats">
                    {expParts > 1 ? `${activeGrp.total_parts_count}/${expParts} PARTS` : `${activeGrp.total_parts_count} MD`}
                    {' • '}
                    {totFrames.toLocaleString()} IMGS
                    {' • '}
                    {verLns.toLocaleString()}/{totLns.toLocaleString()} LNS
                  </span>
                );
              })()}
            </div>

            <Maximize2 size={12} style={{ marginTop: 'auto', opacity: 0.75, flexShrink: 0 }} />
          </aside>
        )}

        {(visitedWorkspaces.ocr_inspector || workspaceMode === 'ocr_inspector') && (
          <div
            style={{
              display: workspaceMode === 'ocr_inspector' ? 'flex' : 'none',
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
              isActive={workspaceMode === 'ocr_inspector'}
              frames={sortedFrames}
              totalLines={documentData.total_lines || documentData.max_line || 0}
              selectedFrameId={selectedFrameId}
              selectedFrameIds={selectedFrameIds}
              reprocessingFrameId={reprocessingFrameId}
              deletingFrameId={deletingFrameId}
              onSelectFrame={handleSelectFrameStable}
              onToggleSelectFrame={(fid, e) => handleToggleSelectFrame(fid, e)}
              onReprocessFrame={(fid, e) => handleReprocessFrame(fid, e)}
              onUpdateFramePosition={(fid, delta) => handleUpdateFramePosition(fid, delta)}
              onOpenTrace={(fid, e) => {
                e.stopPropagation();
                setSelectedFrameId(fid);
                setTraceFrameId(fid);
              }}
              onDeleteFrame={(fid, e) => handleDeleteFrame(fid, e)}
              onDocumentUpdated={fetchData}
              initialTarget={pendingInspectorTarget}
              onClearInitialTarget={handleClearInspectorTarget}
              onJumpToAnalyzer={handleJumpToAnalyzerStable}
              syncedLineSelection={syncedLineSelection}
              onLineSelectionChange={handleCrossSurfaceLineSyncStable}
            />
          </div>
        )}

        {(visitedWorkspaces.analyzer_sandbox || workspaceMode === 'analyzer_sandbox') && (
          <div
            style={{
              display: workspaceMode === 'analyzer_sandbox' ? 'flex' : 'none',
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
              isActive={workspaceMode === 'analyzer_sandbox'}
              onDocumentUpdated={fetchData}
              initialTarget={pendingAnalyzerTarget}
              onClearInitialTarget={handleClearAnalyzerTarget}
              onScoresUpdated={handleScoresUpdatedStable}
              onInspectSourceGutter={handleInspectSourceGutterStable}
              syncedLineSelection={syncedLineSelection}
              onLineSelectionChange={handleCrossSurfaceLineSyncStable}
            />
          </div>
        )}

        <div
          style={{
            display: workspaceMode === 'capture_dag' ? 'flex' : 'none',
            flexDirection: 'row',
            flex: 1,
            minWidth: 0,
            minHeight: 0,
            height: '100%',
            overflow: 'hidden',
          }}
          data-testid="workspace-keepalive-capture-dag"
        >
        {headlessMode && !forceWebUiInHeadless ? (
          <main
            className="frame-inspector-panel headless-console-workspace"
            style={{
              flex: 1,
              display: 'flex',
              flexDirection: 'column',
              overflowY: 'auto',
              background: 'radial-gradient(ellipse at 50% 0%, rgba(88, 28, 135, 0.22) 0%, #090d16 70%)',
              padding: '24px 32px',
              gap: '20px'
            }}
          >
            {/* Top Headless Command & Quality Switcher Banner */}
            <div style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: '14px',
              background: 'rgba(15, 23, 42, 0.9)',
              border: '1px solid rgba(168, 85, 247, 0.45)',
              borderRadius: '10px',
              padding: '16px 20px',
              boxShadow: '0 8px 28px rgba(0,0,0,0.45)'
            }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
                  <span style={{
                    display: 'inline-flex', alignItems: 'center', gap: '6px',
                    background: 'rgba(168, 85, 247, 0.2)', border: '1px solid rgba(168, 85, 247, 0.5)',
                    color: '#e9d5ff', padding: '3px 10px', borderRadius: '14px', fontSize: '11px', fontWeight: 800
                  }}>
                    <Cpu size={13} color="#c084fc" />
                    <span>⚡ HEADLESS MULTI-BUNDLE ACCELERATION ACTIVE</span>
                  </span>
                  <span style={{ fontSize: '13px', fontWeight: 700, color: '#f0f6fc' }}>
                    {activeProject ? `Active Project: ${activeProject.name}` : (alignmentData.file_name ? `Detected File: ${alignmentData.file_name}` : 'Ready to Initialize Project')}
                  </span>
                </div>
                <span style={{ fontSize: '12px', color: '#94a3b8' }}>
                  Browser live video stream, SVG canvas, and DOM line tables are suspended so 100% of local CPU/GPU accelerates image capture, OCR, and multi-part markdown assembly.
                </span>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                {!activeProject ? (
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() => handleCreateProject(startupProjectName || alignmentData.file_name || 'Markdown_Capture_Part1.md', true)}
                    style={{ background: '#059669', borderColor: '#10b981', padding: '8px 14px', fontSize: '12px', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '6px' }}
                  >
                    <Zap size={14} />
                    <span>Create Project &amp; Start Headless Loop</span>
                  </button>
                ) : (
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() => handleStartStopCaptureLoop(!isCaptureLoopRunning)}
                    style={{
                      background: isCaptureLoopRunning ? '#dc2626' : '#059669',
                      borderColor: isCaptureLoopRunning ? '#ef4444' : '#10b981',
                      padding: '8px 14px',
                      fontSize: '12px',
                      fontWeight: 700,
                      display: 'flex',
                      alignItems: 'center',
                      gap: '6px'
                    }}
                  >
                    <Zap size={14} />
                    <span>{isCaptureLoopRunning ? '⏹ Stop Capture Loop' : '▶ Start Continuous Loop'}</span>
                  </button>
                )}

                <button
                  type="button"
                  className="btn btn-outline"
                  onClick={() => setForceWebUiInHeadless(true)}
                  style={{
                    background: 'rgba(56, 189, 248, 0.16)',
                    borderColor: '#38bdf8',
                    color: '#38bdf8',
                    padding: '8px 14px',
                    fontSize: '12px',
                    fontWeight: 700,
                    display: 'flex',
                    alignItems: 'center',
                    gap: '6px'
                  }}
                >
                  <Eye size={14} />
                  <span>🖥️ Switch to Full Web UI View (Inspect Quality)</span>
                </button>

                <button
                  type="button"
                  className="btn btn-outline"
                  onClick={handleToggleHeadlessMode}
                  style={{ padding: '8px 12px', fontSize: '12px', color: '#cbd5e1' }}
                >
                  Turn Off Headless
                </button>
              </div>
            </div>

            {/* Live Progress & Multi-Part Bundle Status Grid */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '14px' }}>
              <div style={{ background: '#111827', border: '1px solid #1f2937', borderRadius: '10px', padding: '16px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                <span style={{ fontSize: '11px', fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase' }}>Document Line Progress</span>
                <div style={{ fontSize: '22px', fontWeight: 800, color: '#00ff9d', fontFamily: 'monospace' }}>
                  Ln {telemetry.current_bottom_line || documentData.max_line || 0} / {activeProject?.target_total_lines || telemetry.target_total_lines || headlessTelemetry?.target_total_lines || 'Calibrating'}
                </div>
                <div style={{ width: '100%', height: '8px', background: '#1e293b', borderRadius: '4px', overflow: 'hidden' }}>
                  <div style={{
                    width: `${Math.min(100, Math.round(((telemetry.current_bottom_line || documentData.max_line || 0) / Math.max(1, activeProject?.target_total_lines || telemetry.target_total_lines || 1)) * 100))}%`,
                    height: '100%',
                    background: 'linear-gradient(90deg, #10b981, #38bdf8)',
                    transition: 'width 0.3s ease'
                  }} />
                </div>
                <span style={{ fontSize: '11.5px', color: '#cbd5e1' }}>
                  Page #{telemetry.current_page || frames.length || 1} • {documentData.total_lines} Verified Lines • {frames.length} Frames
                </span>
              </div>

              <div style={{ background: '#111827', border: '1px solid #1f2937', borderRadius: '10px', padding: '16px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                <span style={{ fontSize: '11px', fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase' }}>Multi-Part Markdown Bundle (`*part*.md`)</span>
                <div style={{ fontSize: '16px', fontWeight: 800, color: '#38bdf8' }}>
                  {multipartState.is_multipart || alignmentData.is_multipart
                    ? `Part ${multipartState.current_part || alignmentData.part_number || 1}${multipartState.total_parts || alignmentData.total_parts ? ` of ${multipartState.total_parts || alignmentData.total_parts}` : ''} (${alignmentData.file_name || activeProject?.name || ''})`
                    : (alignmentData.file_name || activeProject?.name || 'Single Markdown Document')}
                </div>
                {telemetry.codescan_hierarchy && (
                  <div style={{ fontSize: '11px', fontFamily: 'monospace', color: '#cbd5e1', background: '#0f172a', border: '1px solid #1e293b', borderRadius: '6px', padding: '6px 8px', display: 'flex', flexDirection: 'column', gap: '3px' }}>
                    <div>
                      Files: <strong>{telemetry.codescan_hierarchy.part?.files_captured ?? 0}/{telemetry.codescan_hierarchy.part?.files_declared ?? 0}</strong>
                      {telemetry.codescan_hierarchy.bundle?.total_project_files ? ` (Proj: ${telemetry.codescan_hierarchy.bundle.total_project_files})` : ''} • Size: <strong>{telemetry.codescan_hierarchy.part?.size_kb_captured ?? 0}/{telemetry.codescan_hierarchy.part?.size_kb_declared ?? 0}KB</strong> • Chars: <strong>{(telemetry.codescan_hierarchy.part?.chars_captured ?? 0).toLocaleString()}/{(telemetry.codescan_hierarchy.part?.chars_declared ?? 0).toLocaleString()}</strong>
                    </div>
                    {telemetry.codescan_hierarchy.active_file?.path && (
                      <div style={{ color: '#93c5fd', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={telemetry.codescan_hierarchy.active_file.path}>
                        ↳ [{telemetry.codescan_hierarchy.active_file.type || 'file'}] <strong>{telemetry.codescan_hierarchy.active_file.short_name || telemetry.codescan_hierarchy.active_file.path}</strong> • {telemetry.codescan_hierarchy.active_file.actual_size ?? 0}/{telemetry.codescan_hierarchy.active_file.expected_size ?? 0}B • {telemetry.codescan_hierarchy.active_file.actual_lines ?? 0}/{telemetry.codescan_hierarchy.active_file.expected_lines ?? 0}Ln • {telemetry.codescan_hierarchy.active_file.actual_chars ?? 0}/{telemetry.codescan_hierarchy.active_file.expected_chars ?? 0}Ch
                      </div>
                    )}
                  </div>
                )}
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', marginTop: '4px' }}>
                  <button
                    type="button"
                    className="btn btn-xs btn-outline"
                    onClick={() => handleToggleAutoChainMultipart(!multipartState.auto_chain_enabled)}
                    style={{
                      borderColor: multipartState.auto_chain_enabled ? '#00ff9d' : '#475569',
                      color: multipartState.auto_chain_enabled ? '#00ff9d' : '#94a3b8',
                      fontSize: '11px',
                      padding: '4px 8px'
                    }}
                  >
                    Auto-Chain Next Part: {multipartState.auto_chain_enabled ? 'ON ✔' : 'OFF'}
                  </button>
                  <button
                    type="button"
                    className="btn btn-xs btn-outline"
                    onClick={() => handleTransitionNextPart(true)}
                    disabled={isTransitioningNextPart}
                    style={{ borderColor: '#38bdf8', color: '#38bdf8', fontSize: '11px', padding: '4px 8px' }}
                    title="Click Back Arrow (<-), select next part in Teams folder, maximize window (□), enable Edit + Dark mode, create project & continue"
                  >
                    {isTransitioningNextPart ? 'Opening Next Part...' : '⏭ Exit (←) & Open Next Part Now'}
                  </button>
                  <button
                    type="button"
                    className="btn btn-xs btn-outline"
                    onClick={handlePrepareMarkdownEditor}
                    disabled={isPreparingScreen}
                    style={{ borderColor: '#c084fc', color: '#c084fc', fontSize: '11px', padding: '4px 8px' }}
                  >
                    {isPreparingScreen ? 'Preparing...' : '□ Maximize + Edit + Dark'}
                  </button>
                </div>
                {multipartState.last_transition_message && (
                  <span style={{ fontSize: '11px', color: '#a7f3d0' }}>{multipartState.last_transition_message}</span>
                )}
              </div>

              <div style={{ background: '#111827', border: '1px solid #1f2937', borderRadius: '10px', padding: '16px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                <span style={{ fontSize: '11px', fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase' }}>Live Engine Status</span>
                <div style={{ fontSize: '13px', fontWeight: 700, color: '#f8fafc', lineHeight: 1.4 }}>
                  {telemetry.status_message || headlessTelemetry?.finish_status_message || 'Ready'}
                </div>
                <div style={{ fontSize: '11.5px', color: '#94a3b8', display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
                  <span>Speed: <strong style={{ color: '#e2e8f0' }}>{headlessTelemetry?.lines_per_second || 0} lines/s</strong></span>
                  <span>Avg OCR: <strong style={{ color: '#e2e8f0' }}>{headlessTelemetry?.avg_ocr_latency_ms || telemetry.capture_telemetry?.last_latency_ms || 0}ms</strong></span>
                </div>
              </div>
            </div>

            {/* Exported Markdown Parts List */}
            <div style={{ background: '#111827', border: '1px solid #1f2937', borderRadius: '10px', padding: '16px', display: 'flex', flexDirection: 'column', gap: '10px' }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <span style={{ fontSize: '12px', fontWeight: 700, color: '#f0f6fc' }}>
                  Exported Markdown Files ({multipartState.exported_parts?.length || 0})
                </span>
                {activeProject && (
                  <button
                    type="button"
                    className="btn-download-action variant-markdown"
                    onClick={() => handleExportMarkdown(activeProject.id, activeProject.name)}
                    disabled={isExportingMarkdown}
                    style={{ fontSize: '11px', padding: '4px 10px', gap: '6px' }}
                    title={`Export verified lines as Markdown (.md) • Downloaded ${activeProject.markdown_download_count ?? 0} time(s)`}
                  >
                    <Download size={12} />
                    <span>Export Current Markdown (.md)</span>
                    <span className="download-counter-badge">{activeProject.markdown_download_count ?? 0}</span>
                  </button>
                )}
              </div>
              {multipartState.exported_parts && multipartState.exported_parts.length > 0 ? (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
                  {multipartState.exported_parts.map((exp, idx) => (
                    <a
                      key={idx}
                      href={`${API_BASE}/api/dag/multipart/exports/${encodeURIComponent(exp.file_name)}`}
                      download={exp.file_name}
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '8px',
                        background: 'rgba(16, 185, 129, 0.12)',
                        border: '1px solid rgba(16, 185, 129, 0.4)',
                        borderRadius: '6px',
                        padding: '6px 12px',
                        color: '#10b981',
                        fontSize: '12px',
                        fontWeight: 600,
                        textDecoration: 'none'
                      }}
                    >
                      <Download size={13} />
                      <span>{exp.file_name}</span>
                      <span style={{ fontSize: '11px', color: '#94a3b8' }}>({exp.line_count} lines)</span>
                      <span className="download-counter-badge" title="Times downloaded">{exp.download_count ?? 0}</span>
                    </a>
                  ))}
                </div>
              ) : (
                <span style={{ fontSize: '12px', color: '#64748b' }}>
                  Completed markdown parts are automatically exported to `storage/exports/` as each part reaches its last line.
                </span>
              )}
            </div>
          </main>
        ) : activeProject ? (
          <>
            {framesMinimized || inspectorMaximized || linesMaximized ? (
              <aside
                className="window-minimized-rail"
                onClick={() => { setFramesMinimized(false); setInspectorMaximized(false); setLinesMaximized(false); setFramesMaximized(false); }}
                title={`Click to restore Captured Frames panel${activeFrame ? ` (Selected: Pg ${activeFramePageNum} • Ln ${activeFrame.top_line}→${activeFrame.bottom_line})` : ` (${frames.length} frames)`}`}
              >
                <Camera size={15} color="#00ff9d" />
                {frames.length > 0 && (
                  <span style={{
                    fontSize: '9px', fontWeight: 800, color: '#00ff9d',
                    background: 'rgba(0, 255, 157, 0.15)', border: '1px solid rgba(0, 255, 157, 0.3)',
                    borderRadius: '10px', padding: '2px 4px', lineHeight: 1
                  }}>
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
                <aside className="frames-feed-panel" style={{ width: framesMaximized ? '100%' : `${framesPanelWidth}px`, flex: framesMaximized ? '1 1 100%' : 'none', flexShrink: framesMaximized ? 1 : 0 }}>
                  <div className="panel-header">
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <input
                        type="checkbox"
                        checked={sortedFrames.length > 0 && selectedFrameIds.size === sortedFrames.length}
                        onChange={handleToggleSelectAllFrames}
                        title="Select or deselect all frames"
                        style={{ cursor: 'pointer' }}
                      />
                      <span>Captured Frames ({frames.length})</span>
                      {selectedFrameIds.size > 0 && (
                        <button
                          type="button"
                          className="btn btn-danger-group"
                          onClick={handleDeleteSelectedFrames}
                          disabled={isBatchDeletingFrames}
                          title="Delete selected frames"
                        >
                          <Trash2 size={10} />
                          <span>Delete ({selectedFrameIds.size})</span>
                        </button>
                      )}
                    </div>
                    <WindowControls
                      windowName="Captured Frames Feed"
                      onMinimize={() => { setFramesMinimized(true); setFramesMaximized(false); }}
                      onMaximize={() => {
                        setFramesMaximized(m => {
                          const next = !m;
                          if (next) { setInspectorMaximized(false); setLinesMaximized(false); setInspectorMinimized(false); }
                          return next;
                        });
                      }}
                      isMaximized={framesMaximized}
                      onClose={() => { setFramesMinimized(true); setFramesMaximized(false); }}
                    />
                  </div>

                  <div className="panel-sub-bar">
                    <button
                      type="button"
                      className="btn btn-sm btn-outline"
                      onClick={handleStartSequentialRescanAllFrames}
                      disabled={sequentialRescanStatus.is_running}
                      title="Sequentially rescan every captured frame from top to bottom with RapidOCR to align line numbers and reconstruct the master document"
                      style={{
                        display: 'flex', alignItems: 'center', gap: '4px',
                        padding: '3px 8px', fontSize: '10.5px',
                        color: '#00ff9d', borderColor: '#00ff9d55',
                        background: sequentialRescanStatus.is_running ? 'rgba(0, 255, 157, 0.15)' : undefined
                      }}
                    >
                      <Layers size={11} color="#00ff9d" className={sequentialRescanStatus.is_running ? 'spin' : ''} />
                      <span>
                        {sequentialRescanStatus.is_running
                          ? `Rescanning ${sequentialRescanStatus.current_index}/${sequentialRescanStatus.total_frames}...`
                          : (selectedFrameIds.size > 0 ? `Rescan (${selectedFrameIds.size})` : 'Rescan All Frames')}
                      </span>
                    </button>
                    {/* Headless Loop Mode Toggle Button */}
                    <button
                      type="button"
                      className="btn btn-sm btn-outline"
                      onClick={handleToggleHeadlessMode}
                      title={headlessMode
                        ? "Headless Mode ACTIVE: Live image loading is bypassed & Node 4 uses RapidOCR Inspector Rescan engine. Click to switch to visual mode."
                        : "Visual Mode ACTIVE: Click to enable ultra-fast Headless Loop Mode (RapidOCR Inspector engine without image loading)."}
                      style={{
                        display: 'flex', alignItems: 'center', gap: '4px',
                        padding: '3px 8px', fontSize: '10.5px',
                        color: headlessMode ? '#c084fc' : '#94a3b8',
                        borderColor: headlessMode ? 'rgba(167, 139, 250, 0.6)' : 'rgba(255, 255, 255, 0.15)',
                        background: headlessMode ? 'rgba(167, 139, 250, 0.15)' : undefined
                      }}
                    >
                      <Cpu size={11} color={headlessMode ? '#c084fc' : '#94a3b8'} />
                      <span>{headlessMode ? 'Headless: ON' : 'Headless: OFF'}</span>
                    </button>
                    {/* Headless Telemetry Progress & Summary Modal Button */}
                    {(headlessMode || headlessTelemetry?.status === 'RUNNING' || headlessTelemetry?.total_lines_reached) && (
                      <button
                        type="button"
                        className="btn btn-sm btn-outline"
                        onClick={() => setIsHeadlessTelemetryOpen(true)}
                        title="Open Headless Telemetry & Document Coverage Summary Modal"
                        style={{
                          display: 'flex', alignItems: 'center', gap: '4px',
                          padding: '3px 8px', fontSize: '10.5px',
                          color: headlessTelemetry?.total_lines_reached ? '#00ff9d' : '#c084fc',
                          borderColor: headlessTelemetry?.total_lines_reached ? 'rgba(0, 255, 157, 0.4)' : 'rgba(192, 132, 252, 0.4)',
                          background: headlessTelemetry?.total_lines_reached ? 'rgba(0, 255, 157, 0.12)' : 'rgba(192, 132, 252, 0.12)'
                        }}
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
                      <button
                        type="button"
                        className="btn btn-sm btn-outline"
                        onClick={handleCancelSequentialRescan}
                        title="Cancel sequential rescan"
                        style={{ padding: '3px 6px', fontSize: '10px', color: '#f85149', borderColor: '#f8514955' }}
                      >
                        <X size={10} />
                      </button>
                    )}
                    <button
                      type="button"
                      className="btn btn-sm btn-outline"
                      onClick={() => setIsFramesReportOpen(true)}
                      title="Open Captured Frames & Viewport Coverage Report Modal"
                      style={{ display: 'flex', alignItems: 'center', gap: '4px', padding: '3px 8px', fontSize: '10.5px', color: '#00ff9d', borderColor: '#00ff9d55' }}
                    >
                      <Camera size={11} color="#00ff9d" />
                      <span>Report</span>
                    </button>
                    {frames.some(f => f.status.startsWith('error')) && (
                      <button className="btn btn-sm btn-outline btn-warning-outline" onClick={handleReprocessAllFailed}>
                        <RotateCw size={11} /> Retry Failed
                      </button>
                    )}
                  </div>

                  {sequentialRescanStatus.is_running && (
                    <div style={{
                      padding: '6px 10px',
                      background: 'rgba(0, 255, 157, 0.08)',
                      borderBottom: '1px solid rgba(0, 255, 157, 0.2)',
                      fontSize: '10.5px'
                    }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', color: '#00ff9d', fontWeight: 600, marginBottom: '4px' }}>
                        <span>Frame {sequentialRescanStatus.current_index} of {sequentialRescanStatus.total_frames}</span>
                        <span>{Math.round((sequentialRescanStatus.current_index / Math.max(1, sequentialRescanStatus.total_frames)) * 100)}%</span>
                      </div>
                      <div style={{ width: '100%', height: '4px', background: '#21262d', borderRadius: '2px', overflow: 'hidden' }}>
                        <div style={{
                          width: `${Math.round((sequentialRescanStatus.current_index / Math.max(1, sequentialRescanStatus.total_frames)) * 100)}%`,
                          height: '100%',
                          background: '#00ff9d',
                          transition: 'width 0.3s ease'
                        }} />
                      </div>
                      <div style={{ color: '#8b949e', fontSize: '9.5px', marginTop: '3px', textOverflow: 'ellipsis', overflow: 'hidden', whiteSpace: 'nowrap' }}>
                        {sequentialRescanStatus.status_message}
                      </div>
                    </div>
                  )}

                  <VirtualizedFrameStrip
                    frames={sortedFrames}
                    totalLines={documentData.total_lines || documentData.max_line || 0}
                    selectedFrameId={effectiveSelectedFrameId || activeFrame?.frame_id || null}
                    selectedFrameIds={selectedFrameIds}
                    apiBase={API_BASE}
                    devDisplayName={devDisplayName}
                    persistenceKey={`capture_dag_${activeProject?.id || 'default'}`}
                    isActive={workspaceMode === 'capture_dag'}
                    reprocessingFrameId={reprocessingFrameId}
                    deletingFrameId={deletingFrameId}
                    onSelectFrame={(f) => {
                      setSelectedFrameId(f.frame_id);
                      setOcrInspectImageId(f.frame_id);
                      if (inspectorMode === 'live') {
                        setInspectorMode('single');
                      }
                      setInspectorMaximized(false);
                      setFramesMinimized(false);
                    }}
                    onDoubleClickFrame={(f, e) => {
                      e.stopPropagation();
                      handleOpenInlineOcrInspector(f.frame_id);
                    }}
                    onToggleSelectFrame={(fid, e) => handleToggleSelectFrame(fid, e)}
                    onReprocessFrame={(fid, e) => handleReprocessFrame(fid, e)}
                    onUpdateFramePosition={(fid, delta) => handleUpdateFramePosition(fid, delta)}
                    onOpenTrace={(fid, e) => {
                      e.stopPropagation();
                      setSelectedFrameId(fid);
                      setTraceFrameId(fid);
                    }}
                    onDeleteFrame={(fid, e) => {
                      e.stopPropagation();
                      handleDeleteFrame(fid, e);
                    }}
                  />
                </aside>

                {!framesMaximized && !linesMaximized && !inspectorMinimized && (
                  <div
                    className={`panel-resizer ${isDraggingFrames ? 'dragging' : ''} ${armedSplitter === 'frames' ? 'hover-armed' : ''}`}
                    onMouseEnter={() => handleSplitterMouseEnter('frames')}
                    onMouseLeave={handleSplitterMouseLeave}
                    onMouseDown={handleFramesResizer}
                    onDoubleClick={() => setFramesPanelWidth(280)}
                    role="separator"
                  >
                    <div className="panel-resizer-line" />
                    <div className="panel-resizer-pill" onMouseDown={handleFramesResizer} />
                  </div>
                )}
              </>
            )}

            {inspectorMinimized || framesMaximized || linesMaximized ? (
              <aside
                className="window-minimized-rail"
                onClick={() => { setInspectorMinimized(false); setFramesMaximized(false); setLinesMaximized(false); }}
                title="Click to restore Live Viewport / Inspector"
              >
                <Monitor size={15} color="#00ff9d" />
                <span className="window-minimized-label">LIVE VIEWPORT</span>
                <Maximize2 size={12} style={{ marginTop: 'auto' }} />
              </aside>
            ) : (
              <main className="frame-inspector-panel" style={{ flex: inspectorMaximized ? '1 1 100%' : `${inspectorPercent} 1 0`, minWidth: '220px' }}>
              <div className="panel-header">
                <div className="ui-segmented">
                  <button type="button" className={`ui-segmented-btn ${inspectorMode === 'live' ? 'active' : ''}`} onClick={() => { setInspectorMode('live'); setLiveMode('desktop'); setStreamKey(Date.now()); }} style={{ fontSize: '11px', padding: '3px 8px' }}><Monitor size={11} /><span>Live Desktop</span></button>
                  <button
                    type="button"
                    className={`ui-segmented-btn ${inspectorMode === 'single' ? 'active' : ''}`}
                    onClick={() => {
                      if (ocrInspectImageId && ocrInspectImageId !== 'dag_node3_capture_temp') {
                        setSelectedFrameId(ocrInspectImageId);
                      }
                      setInspectorMode('single');
                    }}
                    style={{ fontSize: '11px', padding: '3px 8px' }}
                  >
                    Single Frame{activeFrame ? ` (Pg ${activeFramePageNum})` : ''}
                  </button>
                  <button
                    type="button"
                    className={`ui-segmented-btn ${inspectorMode === 'ocr_inspect' ? 'active' : ''}`}
                    onClick={() => handleOpenInlineOcrInspector(effectiveSelectedFrameId || (sortedFrames.length > 0 ? sortedFrames[sortedFrames.length - 1].frame_id : 'dag_node3_capture_temp'))}
                    style={{ fontSize: '11px', padding: '3px 8px' }}
                    title="Open OCR Full Inspector inline (Double-click any captured frame to inspect directly)"
                  >
                    <FileText size={11} />
                    <span>OCR Inspector{activeFrame ? ` (Pg ${activeFramePageNum})` : ''}</span>
                  </button>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  {inspectorMode === 'live' && (
                    <>
                      <div className="live-refreshed-badge"><span className="dot" /><span>{inspectorAgoSec <= 1 ? 'LIVE' : `${inspectorAgoSec}s ago`}</span></div>
                      <div
                        style={{ position: 'relative', display: 'inline-flex' }}
                        onMouseEnter={() => setIsInfoHovered(true)}
                        onMouseLeave={() => setIsInfoHovered(false)}
                      >
                        <button
                          type="button"
                          className={`live-info-btn ${showInspectorMetaPopover || isInfoHovered ? 'active' : ''}`}
                          onClick={() => setShowInspectorMetaPopover(p => !p)}
                          title="View live metadata details (Hover for quick attributes, Click for full details)"
                        >
                          <Info size={11} />
                          <span>INFO</span>
                        </button>

                        {/* Anchored dynamic hover box for INFO button */}
                        {isInfoHovered && !showInspectorMetaPopover && (
                          <div
                            className="live-info-dynamic-hover-box"
                            style={{
                              position: 'absolute',
                              top: 'calc(100% + 6px)',
                              right: 0,
                              width: '320px',
                              background: 'linear-gradient(180deg, #131923 0%, #0d1117 100%)',
                              border: '1.5px solid #58a6ff',
                              borderRadius: '8px',
                              boxShadow: '0 12px 32px rgba(0,0,0,0.85), 0 0 20px rgba(88, 166, 255, 0.3)',
                              padding: '10px 12px',
                              zIndex: 1200,
                              display: 'flex',
                              flexDirection: 'column',
                              gap: '6px',
                              fontFamily: 'var(--font-mono, monospace)',
                              pointerEvents: 'auto'
                            }}
                          >
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                                <Info size={13} color="#58a6ff" />
                                <span style={{ fontSize: '11px', fontWeight: 800, color: '#f0f6fc' }}>LIVE DESKTOP METADATA</span>
                              </div>
                              <span style={{ fontSize: '9px', color: '#00ff9d', fontWeight: 700 }}>
                                {inspectorAgoSec <= 1 ? 'LIVE' : `${inspectorAgoSec}s ago`}
                              </span>
                            </div>

                            <div style={{ fontSize: '10px', color: '#8b949e', display: 'flex', flexDirection: 'column', gap: '4px', background: 'rgba(0,0,0,0.3)', padding: '6px 8px', borderRadius: '5px' }}>
                              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                                <span>Display Mode:</span>
                                <strong style={{ color: '#fff' }}>Desktop 1080p @ 60Hz</strong>
                              </div>
                              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                                <span>Top Gutter:</span>
                                <strong style={{ color: '#22c55e' }}>▲ Line #{alignmentData?.first_line_number || telemetry.current_top_line || 1}</strong>
                              </div>
                              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                                <span>Bottom Gutter:</span>
                                <strong style={{ color: '#ef4444' }}>▼ Line #{alignmentData?.last_line_number || telemetry.current_bottom_line || 50}</strong>
                              </div>
                              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                                <span>Alignment:</span>
                                <strong style={{ color: alignmentData?.is_aligned ? '#00ff9d' : '#ffa657' }}>
                                  {alignmentData?.is_aligned ? 'TEAMS ALIGNED ✔' : 'AUTO-ALIGNING...'}
                                </strong>
                              </div>
                            </div>

                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: '2px' }}>
                              <button
                                type="button"
                                onClick={(e) => { e.stopPropagation(); setShowInspectorMetaPopover(true); setIsInfoHovered(false); }}
                                style={{
                                  background: 'rgba(88, 166, 255, 0.15)', border: '1px solid #58a6ff', color: '#58a6ff',
                                  padding: '3px 8px', borderRadius: '4px', fontSize: '9.5px', fontWeight: 700, cursor: 'pointer'
                                }}
                              >
                                Open Full Details
                              </button>
                              <button
                                type="button"
                                onClick={(e) => { e.stopPropagation(); handleAutoFixViewport(); }}
                                style={{
                                  background: 'rgba(0, 255, 157, 0.12)', border: '1px solid #00ff9d', color: '#00ff9d',
                                  padding: '3px 8px', borderRadius: '4px', fontSize: '9.5px', fontWeight: 700, cursor: 'pointer'
                                }}
                              >
                                Auto-Fix Viewport
                              </button>
                            </div>
                          </div>
                        )}
                      </div>
                      <button className="btn btn-sm btn-outline" onClick={() => setStreamKey(Date.now())} style={{ padding: '2px 8px', fontSize: '10px' }}><RefreshCw size={11} /></button>
                    </>
                  )}
                  {inspectorMode === 'single' && activeFrame && (
                    <button className="btn-scan-ocr" onClick={handleScanFrameOcr} disabled={isScanningOcr}><Scan size={13} className={isScanningOcr ? 'spinning' : ''} /><span>{isScanningOcr ? 'Scanning...' : 'OCR Scan'}</span></button>
                  )}
                  {scanStatusMsg && <span className="scan-status-pill">{scanStatusMsg}</span>}
                  <WindowControls
                    windowName="Live Viewport & Inspector"
                    onMinimize={() => { setInspectorMinimized(true); setInspectorMaximized(false); }}
                    isMinimized={inspectorMinimized}
                    onMaximize={() => {
                      setInspectorMaximized(m => {
                        const next = !m;
                        if (next) { setFramesMaximized(false); setLinesMaximized(false); setInspectorMinimized(false); }
                        return next;
                      });
                    }}
                    isMaximized={inspectorMaximized}
                    onClose={handleTogglePhone}
                  />
                </div>
              </div>

              {/* Compact Hierarchical Progress Display (Bundle/Part Header Driver -> Active CODESCAN_FILE_START Task) */}
              {(() => {
                const h = telemetry.codescan_hierarchy;
                const bundle = h?.bundle;
                const part = h?.part;
                const bt = multipartState.bundle_totals;
                const partNum = part?.number || multipartState.current_part || alignmentData.part_number || activeProject?.part_number || 1;
                const totalParts = part?.total_parts || multipartState.total_parts || alignmentData.total_parts || activeProject?.total_parts || 1;
                const predCur = (multipartState.predetermined_parts || []).find(pt => pt.part_number === partNum);
                const rawAf = h?.active_file || telemetry.active_codescan_file || telemetry.capture_telemetry?.active_codescan_file;
                const af = rawAf && rawAf.path ? {
                  ...rawAf,
                  expected_size: rawAf.expected_size ?? rawAf.size ?? 0,
                  expected_lines: rawAf.expected_lines ?? rawAf.lines ?? 0,
                  expected_chars: rawAf.expected_chars ?? rawAf.chars ?? 0,
                } : null;
                const procAcc = telemetry.process_accuracy || part?.process_accuracy || af?.process_accuracy;
                const steering = telemetry.ocr_steering_guide;
                const isMultipart = Boolean(bundle?.is_multipart || multipartState.is_multipart || alignmentData.is_multipart || totalParts > 1);
                const bundleName = bundle?.name || (multipartState as any).bundle_name || (multipartState as any).bundle_prefix || alignmentData.file_name || activeProject?.name || 'Markdown Scan';
                const filesCaptured = part?.files_captured ?? 0;
                const filesDeclared = part?.files_declared || activeProject?.files_in_part || predCur?.files_in_part || 0;
                const bundleFilesCaptured = bundle?.bundle_files_captured ?? filesCaptured;
                const totalProjectFiles = bundle?.total_project_files || bt?.total_project_files || bt?.sum_files_across_parts || activeProject?.total_project_files || predCur?.total_project_files || 0;
                const sizeKbCaptured = part?.size_kb_captured ?? 0;
                const sizeKbDeclared = part?.size_kb_declared || activeProject?.part_size_kb || predCur?.part_size_kb || 0;
                const totalBundleSizeKb = bundle?.total_bundle_size_kb || bt?.total_bundle_size_kb || 0;
                const linesCaptured = part?.lines_captured || documentData.total_lines || telemetry.current_bottom_line || 0;
                const linesDeclared = part?.lines_declared || activeProject?.declared_lines || predCur?.declared_lines || activeProject?.target_total_lines || telemetry.target_total_lines || 0;
                const charsCaptured = part?.chars_captured ?? 0;
                const charsDeclared = part?.chars_declared || activeProject?.declared_chars || predCur?.declared_chars || 0;
                const totalBundleChars = bundle?.total_bundle_chars || bt?.total_bundle_chars || 0;
                const partAcc = procAcc?.overall_accuracy_pct ?? part?.overall_accuracy_pct ?? 100;
                const fileAcc = af?.distinct_accuracy_pct ?? af?.process_accuracy?.overall_accuracy_pct ?? partAcc;
                const rescanTargets: any[] = steering?.rescan_targets || [];

                return (
                  <div style={{
                    background: 'var(--bg-surface)',
                    borderBottom: '1px solid var(--border-color)',
                    padding: '4px 10px',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '4px',
                    fontSize: '10px',
                    fontFamily: 'var(--font-mono, monospace)',
                    lineHeight: 1.35,
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px', flexWrap: 'wrap' }}>
                      {/* Concise single-line summary */}
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px', minWidth: 0, flexWrap: 'wrap' }}>
                        <span className={`ui-pill ${isMultipart ? 'ui-pill-info' : 'ui-pill-primary'}`} style={{ fontSize: '9.5px', padding: '0 5px' }}>
                          {isMultipart ? `Pt ${partNum}/${totalParts}` : 'Single MD'}
                        </span>
                        <span style={{ color: 'var(--text-main)', fontWeight: 600, maxWidth: '180px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={bundleName}>
                          {bundleName}
                        </span>
                        <span style={{ color: 'var(--text-muted)' }}>
                          Ln <strong style={{ color: 'var(--color-primary)' }}>{linesCaptured.toLocaleString()}/{linesDeclared ? linesDeclared.toLocaleString() : '—'}</strong>
                        </span>
                        {af && af.path && (
                          <span
                            style={{ color: 'var(--color-cyan)', maxWidth: '180px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', cursor: 'pointer' }}
                            title={`Active file: ${af.path}`}
                            onClick={() => setShowHierarchyDetails(p => !p)}
                          >
                            &middot; {af.short_name || af.path}
                          </span>
                        )}
                      </div>

                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexShrink: 0 }}>
                        <span className={`ui-pill ${(af ? fileAcc : partAcc) >= 99 ? 'ui-pill-primary' : 'ui-pill-warning'}`} style={{ fontSize: '9.5px', padding: '0 5px' }}>
                          {Number(af ? fileAcc : partAcc).toFixed(1)}% acc
                        </span>
                        <button
                          type="button"
                          onClick={() => setShowHierarchyDetails(p => !p)}
                          className="ui-icon-btn"
                          style={{ height: '20px', fontSize: '9.5px' }}
                          title="Toggle bundle metrics, per-process accuracy, correlated captures, and OCR steering details"
                        >
                          {showHierarchyDetails ? 'Hide details' : `Details${rescanTargets.length > 0 ? ` (${rescanTargets.length})` : ''}`}
                        </button>
                      </div>
                    </div>

                    {showHierarchyDetails && (
                      <div style={{
                        padding: '6px 8px',
                        background: 'var(--bg-card)',
                        border: '1px solid var(--border-color)',
                        borderRadius: '6px',
                        display: 'flex',
                        flexDirection: 'column',
                        gap: '4px',
                        fontSize: '9.5px',
                        color: 'var(--text-secondary)'
                      }}>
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
                                  <button
                                    key={fid}
                                    type="button"
                                    onClick={() => { setSelectedFrameId(fid); setInspectorMode('single'); }}
                                    className="ui-icon-btn"
                                    style={{ height: '18px', fontSize: '9px', padding: '0 4px' }}
                                    title={`Open correlated screen capture ${fid}`}
                                  >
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
                );
              })()}

              <div
                className={`inspector-view-container ${inspectorMode === 'live' ? 'live-mode' : ''} ${inspectorMode === 'ocr_inspect' ? 'ocr-inspect-mode' : ''}`}
                style={inspectorMode === 'ocr_inspect' ? { padding: 0, alignItems: 'stretch', justifyContent: 'stretch' } : undefined}
              >
                {inspectorMode === 'live' ? (
                  <div style={{ display: 'flex', flexDirection: 'column', width: '100%', height: '100%', position: 'relative' }}>
                    <div className="ui-compact-bar" style={{ padding: '4px 10px', flexWrap: 'wrap' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                        {/* Stream Display Mode Switcher Pill */}
                        <div className="ui-segmented">
                          <button
                            type="button"
                            className={`ui-segmented-btn ${liveMode === 'desktop' ? 'active' : ''}`}
                            onClick={() => handleSwitchLiveMode('desktop')}
                            title="Switch to External Desktop Mode Display (16:9 1080p landscape)"
                            style={{ padding: '2px 7px', fontSize: '10px' }}
                          >
                            <Monitor size={10} />
                            <span>Desktop</span>
                          </button>
                          <button
                            type="button"
                            className={`ui-segmented-btn ${liveMode === 'phone' ? 'active' : ''}`}
                            onClick={() => handleSwitchLiveMode('phone')}
                            title="Switch to Phone Display (9:20 portrait mirror)"
                            style={{ padding: '2px 7px', fontSize: '10px' }}
                          >
                            <Smartphone size={10} />
                            <span>Phone</span>
                          </button>
                        </div>
                        <button
                          type="button"
                          className="ui-icon-btn"
                          onClick={async () => {
                            try {
                              await fetch(`${API_BASE}/api/device/unlock-phone`, {
                                method: 'POST',
                                headers: { 'Content-Type': 'application/json' },
                                body: JSON.stringify({
                                  serial: deviceInfo?.active_serial,
                                  phone_pin: '1213',
                                  handle_teams_auth_after: false,
                                }),
                              });
                              setStreamKey(Date.now());
                            } catch {}
                          }}
                          title="Wake Phone Screen (Display #0) & Unlock Android OS Lockscreen using Phone PIN 1213 (Never 2992)"
                          style={{ height: '22px', fontSize: '10px', color: 'var(--color-cyan)' }}
                        >
                          Unlock Phone (1213)
                        </button>
                        <button
                          type="button"
                          className="ui-icon-btn"
                          onClick={async () => {
                            try {
                              const res = await fetch(`${API_BASE}/api/device/auto-pin`, {
                                method: 'POST',
                                headers: { 'Content-Type': 'application/json' },
                                body: JSON.stringify({
                                  serial: deviceInfo?.active_serial,
                                  pin: '2992',
                                  force: true,
                                  target_display: liveMode,
                                }),
                              });
                              const data = await res.json().catch(() => null);
                              if (liveMode === 'phone' && (!data || !data.authenticated)) {
                                const kpRes = await fetch(`${API_BASE}/api/device/phone-keypad`, {
                                  method: 'POST',
                                  headers: { 'Content-Type': 'application/json' },
                                  body: JSON.stringify({
                                    action: 'teams_pin_2992',
                                    serial: deviceInfo?.active_serial,
                                  }),
                                });
                                if (kpRes.status === 404) {
                                  const taps: Array<[number, number]> = [
                                    [0.500, 0.396],
                                    [0.500, 0.665],
                                    [0.735, 0.810],
                                    [0.735, 0.810],
                                    [0.500, 0.665],
                                    [0.735, 0.885],
                                    [0.500, 0.458],
                                  ];
                                  for (const [nx, ny] of taps) {
                                    await fetch(`${API_BASE}/api/device/phone-tap`, {
                                      method: 'POST',
                                      headers: { 'Content-Type': 'application/json' },
                                      body: JSON.stringify({ norm_x: nx, norm_y: ny, serial: deviceInfo?.active_serial }),
                                    });
                                  }
                                }
                              }
                              setStreamKey(Date.now());
                            } catch {}
                          }}
                          title="Authenticate Microsoft Teams Passcode using Teams PIN 2992 (Dismisses biometric prompt -> enters 2992 on Teams PIN screen)"
                          style={{ height: '22px', fontSize: '10px', color: '#fbbf24' }}
                        >
                          Teams PIN (2992)
                        </button>
                      </div>

                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <div className="actuator-progress-bar" style={{ fontSize: '10px' }}>
                          <Activity size={11} color="var(--color-primary)" />
                          <span style={{ color: 'var(--text-muted)' }}>Pg {telemetry.current_page || frames.length || 1} &middot; Target Ln {telemetry.current_bottom_line ? telemetry.current_bottom_line + 1 : (documentData.max_line ? documentData.max_line + 1 : 50)}/{activeProject?.target_total_lines || telemetry.target_total_lines || 9953}</span>
                        </div>

                        <button
                          type="button"
                          className={`live-ai-boxes-btn ${showBoundingBoxes ? 'active' : ''}`}
                          onClick={() => setShowBoundingBoxes(p => !p)}
                          style={{ padding: '2px 7px', height: '22px', fontSize: '10px' }}
                          title="Toggle Content Framing Overlays"
                        >
                          {showBoundingBoxes ? <Eye size={10} /> : <EyeOff size={10} />}
                          <span>Framing</span>
                        </button>
                      </div>
                    </div>
                    <div style={{ flex: 1, position: 'relative', overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
                      <LiveResponsiveViewport
                        streamUrl={`${API_BASE}/api/device/stream?mode=${liveMode}&serial=${encodeURIComponent(deviceInfo?.active_serial || '')}&t=${streamKey}`}
                        fallbackUrl={`${API_BASE}/api/device/screen?mode=${liveMode}&serial=${encodeURIComponent(deviceInfo?.active_serial || '')}&t=${streamKey}`}
                        paused={!backendConnected}
                        liveMode={liveMode}
                        onSwitchLiveMode={handleSwitchLiveMode}
                        alignmentData={alignmentData}
                        showBoundingBoxes={showBoundingBoxes}
                        deviceInfo={deviceInfo}
                        metaResolution={liveMode === 'phone' ? undefined : alignmentData?.resolution}
                        headlessMode={headlessMode}
                        onToggleHeadlessMode={handleToggleHeadlessMode}
                        onRefreshStream={() => setStreamKey(Date.now())}
                        topCallout={
                          <div className="gutter-line-callout top">
                            <span className="gutter-callout-icon">▲</span>
                            <span className="gutter-callout-label">{liveMode === 'phone' ? 'PHONE DISPLAY:' : 'TOP GUTTER:'}</span>
                            <span className="gutter-callout-value">
                              {liveMode === 'phone' ? 'Display #0 (Built-in Screen • Click to Tap)' : (() => {
                                const topLn = alignmentData.first_line_number || telemetry.current_top_line || (sortedFrames.length > 0 ? sortedFrames[sortedFrames.length - 1]?.top_line : 0);
                                return topLn ? `Line #${topLn}` : 'Detecting...';
                              })()}
                            </span>
                          </div>
                        }
                        bottomCallout={
                          <div className="gutter-line-callout bottom">
                            <span className="gutter-callout-icon">▼</span>
                            <span className="gutter-callout-label">{liveMode === 'phone' ? 'HID ROUTING:' : 'BOTTOM GUTTER:'}</span>
                            <span className="gutter-callout-value">
                              {liveMode === 'phone' ? 'Active on Phone Display #0 (Portrait Mirror)' : (() => {
                                const botLn = alignmentData.last_line_number || telemetry.current_bottom_line || (sortedFrames.length > 0 ? sortedFrames[sortedFrames.length - 1]?.bottom_line : 0);
                                return botLn ? `Line #${botLn}` : 'Detecting...';
                              })()}
                            </span>
                          </div>
                        }
                      />
                    </div>
                  </div>
                ) : inspectorMode === 'ocr_inspect' ? (
                  <div style={{ display: 'flex', flexDirection: 'column', width: '100%', height: '100%', position: 'relative', overflow: 'hidden' }}>
                    <Dag4OcrFullInspectorModal
                      key={`ocr_inspect_${activeProject?.id || 'none'}_${ocrInspectImageId}`}
                      isOpen={true}
                      inline={true}
                      onClose={handleCloseInlineOcrInspector}
                      apiBase={API_BASE}
                      initialImageId={ocrInspectImageId}
                      nodeExtractedText=""
                      nodeModelUsed="MiniCPM-V (Ollama)"
                      nodeLinesCount={0}
                      onRefresh={handleOcrInspectorRefresh}
                      hasFramesPanel={!!activeProject}
                      isFramesMinimized={framesMinimized || inspectorMaximized || linesMaximized}
                      onToggleFramesPanel={handleToggleFrames}
                      hasLinesPanel={!!activeProject}
                      isLinesPanelMinimized={linesMinimized || inspectorMaximized || framesMaximized}
                      onToggleLinesPanel={handleToggleLines}
                      hasStudioPanel={true}
                      isStudioPanelOpen={showStudioDrawer && !studioMinimized}
                      onToggleStudioPanel={() => handleToggleStudio()}
                      selectedPageNum={activeFramePageNum}
                      totalPagesCount={sortedFrames.length}
                      onFocusInspector={() => {
                        setFramesMinimized(true);
                        setLinesMinimized(true);
                        setFramesMaximized(false);
                        setLinesMaximized(false);
                        setInspectorMinimized(false);
                        setInspectorMaximized(true);
                      }}
                    />
                  </div>
                ) : activeFrame ? (
                  <div style={{ display: 'flex', flexDirection: 'column', width: '100%', height: '100%' }}>
                    <div className="gutter-line-callout top" style={{ justifyContent: 'space-between' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                        <span className="gutter-callout-icon">▲</span>
                        <span className="gutter-callout-label">TOP GUTTER:</span>
                        <span className="gutter-callout-value">{activeFrame.top_line > 0 ? `Line #${activeFrame.top_line}` : 'Detecting...'}</span>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '11px', fontFamily: 'monospace' }}>
                        <span style={{ background: 'rgba(0, 255, 157, 0.16)', border: '1px solid #00ff9d', color: '#00ff9d', borderRadius: '4px', padding: '1px 7px', fontWeight: 800 }}>
                          ✓ SELECTED: Pg {activeFramePageNum} / {sortedFrames.length} (Ln {activeFrame.top_line} → {activeFrame.bottom_line})
                        </span>
                        <span style={{ color: '#8b949e' }}>{activeFrame.filename || `${activeFrame.frame_id}.png`}</span>
                      </div>
                    </div>
                    <div
                      className="source-image-wrapper fit"
                      onDoubleClick={() => handleOpenInlineOcrInspector(activeFrame.frame_id)}
                      style={{ cursor: 'pointer' }}
                      title="Double-click frame to open OCR Full Inspector inline"
                    >
                      <img
                        key={`frame_img_${activeFrame.frame_id}`}
                        src={`${API_BASE}/api/frames/${activeFrame.frame_id}/image?t=${encodeURIComponent(activeFrame.created_at || '')}`}
                        alt={activeFrame.frame_id}
                      />
                      {frameBoundingBoxes[activeFrame.frame_id] && (
                        <svg className="bbox-svg-overlay" viewBox="0 0 1920 1080" preserveAspectRatio="none">
                          {frameBoundingBoxes[activeFrame.frame_id].first_line && <rect x={frameBoundingBoxes[activeFrame.frame_id].first_line!.x} y={frameBoundingBoxes[activeFrame.frame_id].first_line!.y} width={frameBoundingBoxes[activeFrame.frame_id].first_line!.width} height={frameBoundingBoxes[activeFrame.frame_id].first_line!.height} className="bbox-rect-green" />}
                          {frameBoundingBoxes[activeFrame.frame_id].last_line && <rect x={frameBoundingBoxes[activeFrame.frame_id].last_line!.x} y={frameBoundingBoxes[activeFrame.frame_id].last_line!.y} width={frameBoundingBoxes[activeFrame.frame_id].last_line!.width} height={frameBoundingBoxes[activeFrame.frame_id].last_line!.height} className="bbox-rect-red" />}
                          {frameBoundingBoxes[activeFrame.frame_id].wrapped_lines?.map((wb, i) => <rect key={i} x={wb.x} y={wb.y} width={wb.width} height={wb.height} className="bbox-rect-yellow" />)}
                        </svg>
                      )}
                    </div>
                    <div className="gutter-line-callout bottom"><span className="gutter-callout-icon">▼</span><span className="gutter-callout-label">BOTTOM GUTTER:</span><span className="gutter-callout-value">{activeFrame.bottom_line > 0 ? `Line #${activeFrame.bottom_line}` : 'Detecting...'}</span></div>
                  </div>
                ) : (
                  <div className="empty-inspector-state"><Scan size={36} color="#30363d" /><p>No frame selected.</p><button className="btn btn-sm btn-primary" onClick={() => { setInspectorMode('live'); setLiveMode('desktop'); setStreamKey(Date.now()); }}><Monitor size={12} /><span>Switch to Live Desktop</span></button></div>
                )}
              </div>
            </main>
          )}

          {!inspectorMaximized && !framesMaximized && !linesMaximized && !inspectorMinimized && !linesMinimized && (
            <div
              className={`panel-resizer ${isDraggingSplit ? 'dragging' : ''} ${armedSplitter === 'split' ? 'hover-armed' : ''}`}
              onMouseEnter={() => handleSplitterMouseEnter('split')}
              onMouseLeave={handleSplitterMouseLeave}
              onMouseDown={handleSplitResizer}
              onDoubleClick={() => setInspectorPercent(48)}
              role="separator"
            >
              <div className="panel-resizer-line" />
              <div className="panel-resizer-pill" onMouseDown={handleSplitResizer} />
            </div>
          )}

          {linesMinimized || inspectorMaximized || framesMaximized ? (
            <aside
              className="window-minimized-rail"
              onClick={() => { setLinesMinimized(false); setInspectorMaximized(false); setFramesMaximized(false); setLinesMaximized(false); }}
              title="Click to restore Verified Lines panel"
            >
              <Search size={14} color="#00ff9d" />
              <span className="minimized-rail-label">VERIFIED LINES ({filteredLines.length})</span>
              <Maximize2 size={12} style={{ marginTop: 'auto' }} />
            </aside>
          ) : (
            <section className="line-inspector-panel" style={{ flex: linesMaximized ? '1 1 100%' : `${100 - inspectorPercent} 1 0`, minWidth: '240px' }}>
              <div className="panel-header">
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <input
                    type="checkbox"
                    checked={filteredLines.length > 0 && selectedLineNumbers.size === filteredLines.length}
                    onChange={handleToggleSelectAllLines}
                    title="Select or deselect all lines in current window"
                    style={{ cursor: 'pointer' }}
                  />
                  <span>Verified Lines ({filteredLines.length} / {documentData.total_lines})</span>
                  {selectedLineNumbers.size > 0 && (
                    <button
                      type="button"
                      className="btn btn-danger-group"
                      onClick={handleDeleteSelectedLines}
                      disabled={isBatchDeletingLines}
                      title="Delete selected lines"
                    >
                      <Trash2 size={10} />
                      <span>Delete ({selectedLineNumbers.size})</span>
                    </button>
                  )}
                </div>
                <WindowControls
                  windowName="Verified Lines Panel"
                  onMinimize={() => { setLinesMinimized(true); setLinesMaximized(false); }}
                  onMaximize={() => {
                    setLinesMaximized(m => {
                      const next = !m;
                      if (next) { setInspectorMaximized(false); setFramesMaximized(false); setInspectorMinimized(false); }
                      return next;
                    });
                  }}
                  isMaximized={linesMaximized}
                  onClose={() => { setLinesMinimized(true); setLinesMaximized(false); }}
                />
              </div>

              {/* Consolidated Filter, Search & Actions Toolbar */}
              <div className="panel-sub-bar" style={{ justifyContent: 'space-between', gap: '6px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flex: 1, minWidth: '180px' }}>
                  <div className="ui-segmented">
                    <button type="button" className={`ui-segmented-btn ${filterMode === 'all' ? 'active' : ''}`} onClick={() => setFilterMode('all')} style={{ padding: '2px 7px', fontSize: '10.5px' }}>All ({documentData.total_lines})</button>
                    <button type="button" className={`ui-segmented-btn ${filterMode === 'issues' ? 'active' : ''}`} onClick={() => setFilterMode('issues')} style={{ padding: '2px 7px', fontSize: '10.5px' }}>Issues ({documentData.issue_count})</button>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '5px', flex: 1, minWidth: '100px' }}>
                    <Search size={12} color="var(--text-muted)" />
                    <input type="text" className="search-input" placeholder="Search lines..." value={searchQuery} onChange={e => setSearchQuery(e.target.value)} style={{ padding: '3px 7px', fontSize: '10.5px' }} />
                  </div>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '5px', flexShrink: 0 }}>
                  <button
                    type="button"
                    className={`ui-icon-btn ${showLinesWindowBar ? 'active' : ''}`}
                    onClick={() => setShowLinesWindowBar(p => !p)}
                    title="Toggle line window pagination and follow controls"
                    style={{ height: '22px', fontSize: '10px', fontFamily: 'var(--font-mono)' }}
                  >
                    <span>Ln {lazyFromLine}–{lazyToLine}</span>
                  </button>
                  <button
                    type="button"
                    className="btn-download-action variant-markdown"
                    onClick={() => handleExportMarkdown()}
                    disabled={isExportingMarkdown || documentData.total_lines === 0}
                    title={`Save entire contents of verified lines as Markdown (.md) file • Downloaded ${activeProject?.markdown_download_count ?? 0} time(s)`}
                    style={{ padding: '2px 7px', fontSize: '10px' }}
                  >
                    <Download size={10} />
                    <span>{isExportingMarkdown ? 'Saving...' : 'Save MD'}</span>
                    <span className="download-counter-badge">{activeProject?.markdown_download_count ?? 0}</span>
                  </button>
                  <button
                    type="button"
                    className="ui-icon-btn"
                    onClick={() => setIsOcrReportOpen(true)}
                    title="Open OCR Verified Lines & Precision Diagnostics Report Modal"
                    style={{ height: '22px', fontSize: '10px', color: 'var(--color-cyan)' }}
                  >
                    <FileText size={10} />
                    <span>Report</span>
                  </button>
                </div>
              </div>

              {/* Collapsible Lazy Loaded Lines Window Bar */}
              {showLinesWindowBar && (
              <div style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                background: 'var(--bg-surface)',
                borderBottom: '1px solid var(--border-color)',
                padding: '4px 10px',
                fontSize: '10.5px',
                gap: '8px',
                flexWrap: 'wrap'
              }}>
                {/* Left: Window Range Jump & Inputs */}
                <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
                  <span style={{ color: 'var(--text-muted)', fontWeight: 600, fontSize: '10px' }}>WINDOW:</span>
                  <label style={{ display: 'flex', alignItems: 'center', gap: '3px', color: 'var(--text-secondary)' }}>
                    <span style={{ fontSize: '10px', color: 'var(--text-muted)' }}>From</span>
                    <input
                      type="number"
                      value={lazyFromInput}
                      onChange={e => setLazyFromInput(e.target.value)}
                      onKeyDown={e => {
                        if (e.key === 'Enter') {
                          const f = parseInt(lazyFromInput);
                          const t = parseInt(lazyToInput);
                          if (!isNaN(f)) {
                            setFollowCurrentProcess(false);
                            fetchLazyLines(f, !isNaN(t) ? t : f + lazyWindowSize - 1, false);
                          }
                        }
                      }}
                      style={{
                        width: '56px', height: '20px', padding: '1px 4px',
                        background: 'var(--bg-main)', border: '1px solid var(--border-color)',
                        borderRadius: '3px', color: 'var(--color-cyan)', fontSize: '10.5px',
                        fontFamily: 'var(--font-mono)', fontWeight: 600
                      }}
                      title="Start line number to lazy load from local DB"
                    />
                  </label>
                  <label style={{ display: 'flex', alignItems: 'center', gap: '3px', color: 'var(--text-secondary)' }}>
                    <span style={{ fontSize: '10px', color: 'var(--text-muted)' }}>To</span>
                    <input
                      type="number"
                      value={lazyToInput}
                      onChange={e => setLazyToInput(e.target.value)}
                      onKeyDown={e => {
                        if (e.key === 'Enter') {
                          const f = parseInt(lazyFromInput);
                          const t = parseInt(lazyToInput);
                          if (!isNaN(t)) {
                            setFollowCurrentProcess(false);
                            fetchLazyLines(!isNaN(f) ? f : Math.max(1, t - lazyWindowSize + 1), t, false);
                          }
                        }
                      }}
                      style={{
                        width: '56px', height: '20px', padding: '1px 4px',
                        background: 'var(--bg-main)', border: '1px solid var(--border-color)',
                        borderRadius: '3px', color: 'var(--color-primary)', fontSize: '10.5px',
                        fontFamily: 'var(--font-mono)', fontWeight: 600
                      }}
                      title="End line number to lazy load from local DB"
                    />
                  </label>
                  <button
                    type="button"
                    className="ui-icon-btn"
                    onClick={() => {
                      const f = parseInt(lazyFromInput);
                      const t = parseInt(lazyToInput);
                      setFollowCurrentProcess(false);
                      fetchLazyLines(!isNaN(f) ? f : 1, !isNaN(t) ? t : 50, false);
                    }}
                    style={{ height: '20px', fontSize: '10px' }}
                    title="Load lines from local database"
                  >
                    Go
                  </button>
                  <select
                    value={lazyWindowSize}
                    onChange={e => {
                      const newSz = parseInt(e.target.value) || 50;
                      setLazyWindowSize(newSz);
                      fetchLazyLines(lazyFromLine, lazyFromLine + newSz - 1, false);
                    }}
                    style={{
                      height: '20px', padding: '0 4px', fontSize: '10px',
                      background: 'var(--bg-main)', border: '1px solid var(--border-color)',
                      borderRadius: '3px', color: 'var(--text-muted)', cursor: 'pointer'
                    }}
                    title="Number of lines per lazy window"
                  >
                    <option value="25">25 lines</option>
                    <option value="50">50 lines</option>
                    <option value="100">100 lines</option>
                  </select>
                </div>

                {/* Center: Navigation Pagers */}
                <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                  <button
                    type="button"
                    className="ui-icon-btn"
                    onClick={() => {
                      setFollowCurrentProcess(false);
                      const nextFrom = Math.max(1, lazyFromLine - lazyWindowSize);
                      const nextTo = Math.max(lazyWindowSize, lazyToLine - lazyWindowSize);
                      fetchLazyLines(nextFrom, nextTo, false);
                    }}
                    disabled={lazyFromLine <= (documentData.min_line || 1)}
                    style={{ height: '20px', fontSize: '10px' }}
                    title="Previous page slice from local DB"
                  >
                    Prev {lazyWindowSize}
                  </button>
                  <button
                    type="button"
                    className="ui-icon-btn"
                    onClick={() => {
                      setFollowCurrentProcess(false);
                      const nextFrom = lazyFromLine + lazyWindowSize;
                      const nextTo = lazyToLine + lazyWindowSize;
                      fetchLazyLines(nextFrom, nextTo, false);
                    }}
                    disabled={lazyToLine >= (documentData.max_line || 1)}
                    style={{ height: '20px', fontSize: '10px' }}
                    title="Next page slice from local DB"
                  >
                    Next {lazyWindowSize}
                  </button>
                  <button
                    type="button"
                    className="ui-icon-btn"
                    onClick={() => {
                      setFollowCurrentProcess(false);
                      const minL = documentData.min_line || 1;
                      fetchLazyLines(minL, minL + lazyWindowSize - 1, false);
                    }}
                    style={{ height: '20px', fontSize: '10px' }}
                    title="Jump to first line in project"
                  >
                    Top
                  </button>
                  <button
                    type="button"
                    className="ui-icon-btn"
                    onClick={() => {
                      setFollowCurrentProcess(false);
                      const maxL = documentData.max_line || 1;
                      fetchLazyLines(Math.max(1, maxL - lazyWindowSize + 1), maxL, false);
                    }}
                    style={{ height: '20px', fontSize: '10px' }}
                    title="Jump to latest line in project"
                  >
                    End
                  </button>
                </div>

                {/* Right: Follow Current Capture & Loading Status */}
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <button
                    type="button"
                    className={`ui-pill ${followCurrentProcess ? 'ui-pill-primary' : ''}`}
                    onClick={() => {
                      const nextFollow = !followCurrentProcess;
                      setFollowCurrentProcess(nextFollow);
                      if (nextFollow) fetchLazyLines(undefined, undefined, true);
                    }}
                    style={{ cursor: 'pointer', fontSize: '9.5px' }}
                    title={followCurrentProcess
                      ? "Auto-following active capture position (showing current frame's lines from local DB). Click to detach."
                      : "Manual window viewing. Click to auto-follow active capture / rescan position."}
                  >
                    <span style={{
                      width: '5px', height: '5px', borderRadius: '50%',
                      background: followCurrentProcess ? 'var(--color-primary)' : 'var(--text-muted)'
                    }} />
                    <span>{followCurrentProcess ? 'Following' : 'Follow'}</span>
                  </button>
                  {isLoadingLazyLines && (
                    <RefreshCw size={10} color="var(--color-cyan)" className="spin" />
                  )}
                </div>
              </div>
              )}
                    <VirtualizedLineViewer
                      apiBase={API_BASE}
                      projectId={activeProject?.id}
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
                      onSelectLine={(line) => {
                        setSelectedLine(line);
                        if (line.frame_id && line.frame_id !== 'manual') {
                          setSelectedFrameId(line.frame_id);
                        }
                      }}
                      onToggleSelectLine={(ln, e) => handleToggleSelectLine(ln, e)}
                      onToggleSelectAllLines={handleToggleSelectAllLines}
                      onVisibleRangeChange={(fromLn, toLn, loading) => {
                        setLazyFromLine(fromLn);
                        setLazyToLine(toLn);
                        setIsLoadingLazyLines(loading);
                      }}
                    />
                  </section>
                )}
          </>
        ) : (
          <main
            className="frame-inspector-panel startup-live-mobile-workspace"
            style={{
              flex: 1,
              display: 'flex',
              flexDirection: 'column',
              overflow: 'hidden',
              background: '#090d16'
            }}
          >
            {/* Startup Control & Initialization Bar (Before Project Creation) */}
            <div style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: '10px',
              padding: '10px 16px',
              background: 'linear-gradient(180deg, #161b22 0%, #0d1117 100%)',
              borderBottom: '1px solid #30363d',
              flexShrink: 0
            }}>
              {/* Left: Live Mobile Screen Status & Detected File Name */}
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <span style={{
                    width: '8px', height: '8px', borderRadius: '50%',
                    background: isCurrentDeviceConnected ? '#00ff9d' : '#ef4444',
                    boxShadow: isCurrentDeviceConnected ? '0 0 8px #00ff9d' : 'none'
                  }} />
                  <strong style={{ fontSize: '12.5px', color: '#f0f6fc' }}>
                    LIVE {devDisplayName} PREVIEW
                  </strong>
                </div>

                {/* Desktop / Phone Mode Switcher */}
                <div style={{
                  display: 'inline-flex', alignItems: 'center', background: '#0d1117',
                  border: '1px solid #30363d', borderRadius: '4px', padding: '1px'
                }}>
                  <button
                    type="button"
                    onClick={() => handleSwitchLiveMode('desktop')}
                    style={{
                      padding: '2px 8px', height: '22px', fontSize: '10px',
                      fontWeight: liveMode === 'desktop' ? 700 : 500,
                      background: liveMode === 'desktop' ? '#2563eb' : 'transparent',
                      color: liveMode === 'desktop' ? '#fff' : '#8b949e',
                      display: 'flex', alignItems: 'center', gap: '4px', border: 'none', cursor: 'pointer'
                    }}
                  >
                    <Monitor size={11} />
                    <span>DESKTOP (1080p)</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleSwitchLiveMode('phone')}
                    style={{
                      padding: '2px 8px', height: '22px', fontSize: '10px',
                      fontWeight: liveMode === 'phone' ? 700 : 500,
                      background: liveMode === 'phone' ? '#2563eb' : 'transparent',
                      color: liveMode === 'phone' ? '#fff' : '#8b949e',
                      display: 'flex', alignItems: 'center', gap: '4px', border: 'none', cursor: 'pointer'
                    }}
                  >
                    <Smartphone size={11} />
                    <span>PHONE MIRROR</span>
                  </button>
                </div>

                {/* Detected Markdown File & Multi-Part Status */}
                {alignmentData.file_name ? (
                  <div style={{
                    display: 'inline-flex', alignItems: 'center', gap: '6px',
                    background: 'rgba(56, 189, 248, 0.12)', border: '1px solid rgba(56, 189, 248, 0.35)',
                    borderRadius: '6px', padding: '3px 9px', fontSize: '11.5px', color: '#38bdf8', fontFamily: 'monospace'
                  }}>
                    <FileText size={12} />
                    <strong>{alignmentData.file_name}</strong>
                    {(alignmentData.is_multipart || multipartState.is_multipart || alignmentData.file_name.toLowerCase().includes('part')) && (
                      <span style={{
                        background: 'rgba(16, 185, 129, 0.2)', color: '#00ff9d',
                        padding: '1px 6px', borderRadius: '4px', fontSize: '10px', fontWeight: 800
                      }}>
                        PART {alignmentData.part_number || multipartState.current_part || 1}
                        {(alignmentData.total_parts || multipartState.total_parts) ? ` OF ${alignmentData.total_parts || multipartState.total_parts}` : ''}
                      </span>
                    )}
                  </div>
                ) : (
                  <span style={{ fontSize: '11.5px', color: '#8b949e' }}>
                    Verify mobile screen state below before initializing project
                  </span>
                )}
              </div>

              {/* Right: Screen Preparation (Maximize + Edit + Dark) & 1-Click Project Creation */}
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                <button
                  type="button"
                  className="btn btn-sm btn-outline"
                  onClick={handlePrepareMarkdownEditor}
                  disabled={isPreparingScreen}
                  title="Maximizes floating markdown editor window, switches to Edit Mode and Dark Mode"
                  style={{ padding: '4px 9px', fontSize: '11px' }}
                >
                  <Maximize2 size={11} color="var(--color-purple)" />
                  <span>{isPreparingScreen ? 'Preparing...' : 'Maximize + Edit + Dark'}</span>
                </button>

                <button
                  type="button"
                  className="btn btn-sm btn-outline"
                  onClick={() => handleTransitionNextPart(false)}
                  disabled={isTransitioningNextPart}
                  title="Clicks top-left Back Arrow to return to Teams folder list, opens the next part in sequence, and maximizes editor in Edit + Dark Mode"
                  style={{ padding: '4px 9px', fontSize: '11px' }}
                >
                  <span>{isTransitioningNextPart ? 'Opening Next...' : 'Exit & Next Part'}</span>
                </button>

                {/* Inline Project Name & 1-Click Create / Create & Start Loop */}
                <div style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', background: 'var(--bg-main)', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: '2px 5px' }}>
                  <input
                    type="text"
                    value={startupProjectName}
                    onChange={e => { setStartupProjectName(e.target.value); setStartupNameTouched(true); }}
                    placeholder={alignmentData.file_name || 'Project Name (e.g. part1.md)...'}
                    style={{
                      width: '190px', background: 'transparent', border: 'none', color: 'var(--text-main)',
                      fontSize: '11px', fontFamily: 'var(--font-mono)', outline: 'none'
                    }}
                  />
                  <button
                    type="button"
                    className="btn btn-sm btn-outline"
                    onClick={() => handleCreateProject(startupProjectName || alignmentData.file_name || 'Markdown_Capture_Part1.md', false)}
                    style={{ padding: '3px 8px', fontSize: '10.5px' }}
                  >
                    <Plus size={11} />
                    <span>Create</span>
                  </button>
                  <button
                    type="button"
                    className="btn btn-sm btn-primary"
                    onClick={() => handleCreateProject(startupProjectName || alignmentData.file_name || 'Markdown_Capture_Part1.md', true)}
                    style={{ padding: '3px 9px', fontSize: '10.5px' }}
                    title="Creates project for current markdown file and immediately starts continuous capture loop (with automatic multi-part progression)"
                  >
                    <Zap size={11} />
                    <span>Create &amp; Run</span>
                  </button>
                </div>

                <button
                  type="button"
                  className={`live-ai-boxes-btn ${showBoundingBoxes ? 'active' : ''}`}
                  onClick={() => setShowBoundingBoxes(p => !p)}
                  style={{ padding: '4px 8px', height: '26px', fontSize: '10.5px' }}
                  title="Toggle Content Framing Overlays on Live Mobile View"
                >
                  {showBoundingBoxes ? <Eye size={11} /> : <EyeOff size={11} />}
                  <span>Framing</span>
                </button>
              </div>
            </div>

            {/* Existing Projects Quick Bar (if any projects exist in DB) */}
            {projects.length > 0 && (
              <div style={{
                display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap',
                padding: '6px 16px', background: '#0d1117', borderBottom: '1px solid #21262d', fontSize: '11px'
              }}>
                <span style={{ color: '#8b949e', fontWeight: 600 }}>Existing Projects:</span>
                {projects.map(p => (
                  <div key={p.id} style={{ display: 'inline-flex', alignItems: 'center', background: '#161b22', border: '1px solid #30363d', borderRadius: '6px', overflow: 'hidden', gap: '2px', paddingRight: '2px' }}>
                    <button
                      type="button"
                      onClick={() => handleSwitchProject(p.id)}
                      style={{
                        display: 'flex', alignItems: 'center', gap: '5px', fontSize: '11px',
                        padding: '3px 9px', border: 'none', background: 'transparent', color: '#e6edf3', cursor: 'pointer'
                      }}
                    >
                      <FolderKanban size={11} color="#00ff9d" />
                      <span>{p.name}</span>
                      <span style={{ color: '#8b949e' }}>({p.frame_count ?? 0}f)</span>
                    </button>
                    <button
                      type="button"
                      className="btn-download-action variant-markdown"
                      onClick={e => { e.stopPropagation(); handleExportMarkdown(p.id, p.name); }}
                      title={`Download Markdown (.md) • Downloaded ${p.markdown_download_count ?? 0} time(s)`}
                      style={{ padding: '2px 5px', fontSize: '9.5px' }}
                    >
                      <Download size={10} />
                      <span>MD</span>
                      <span className="download-counter-badge">{p.markdown_download_count ?? 0}</span>
                    </button>
                    <button
                      type="button"
                      className="btn-download-action variant-project"
                      onClick={e => { e.stopPropagation(); handleExportProject(p.id, p.name); }}
                      title={`Download Project Archive (.zip) • Downloaded ${p.project_download_count ?? 0} time(s)`}
                      style={{ padding: '2px 5px', fontSize: '9.5px' }}
                    >
                      <Download size={10} />
                      <span>ZIP</span>
                      <span className="download-counter-badge">{p.project_download_count ?? 0}</span>
                    </button>
                    <button
                      type="button"
                      className="btn-text-danger"
                      onClick={e => { e.stopPropagation(); handleDeleteProject(p.id, p.name); }}
                      disabled={deletingProjectId === p.id}
                      style={{ padding: '3px 6px', borderLeft: '1px solid #30363d', background: 'transparent' }}
                    >
                      <Trash2 size={11} />
                    </button>
                  </div>
                ))}
              </div>
            )}

            {/* Main Live View of Connected Mobile Device */}
            <div style={{ flex: 1, position: 'relative', overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
              <LiveResponsiveViewport
                streamUrl={`${API_BASE}/api/device/stream?mode=${liveMode}&serial=${encodeURIComponent(deviceInfo?.active_serial || '')}&t=${streamKey}`}
                fallbackUrl={`${API_BASE}/api/device/screen?mode=${liveMode}&serial=${encodeURIComponent(deviceInfo?.active_serial || '')}&t=${streamKey}`}
                paused={!backendConnected}
                liveMode={liveMode}
                onSwitchLiveMode={handleSwitchLiveMode}
                alignmentData={alignmentData}
                showBoundingBoxes={showBoundingBoxes}
                deviceInfo={deviceInfo}
                metaResolution={alignmentData?.resolution}
                headlessMode={false}
                onToggleHeadlessMode={handleToggleHeadlessMode}
                onRefreshStream={() => setStreamKey(Date.now())}
                topCallout={
                  <div className="gutter-line-callout top">
                    <span className="gutter-callout-icon">▲</span>
                    <span className="gutter-callout-label">TOP GUTTER:</span>
                    <span className="gutter-callout-value">
                      {alignmentData.first_line_number ? `Line #${alignmentData.first_line_number}` : 'Detecting...'}
                    </span>
                    {alignmentData.file_name && (
                      <span style={{ marginLeft: '12px', color: '#38bdf8', fontWeight: 700 }}>
                        📄 {alignmentData.file_name}
                      </span>
                    )}
                  </div>
                }
                bottomCallout={
                  <div className="gutter-line-callout bottom">
                    <span className="gutter-callout-icon">▼</span>
                    <span className="gutter-callout-label">BOTTOM GUTTER:</span>
                    <span className="gutter-callout-value">
                      {alignmentData.last_line_number ? `Line #${alignmentData.last_line_number}` : 'Detecting...'}
                    </span>
                  </div>
                }
              />
            </div>
          </main>
        )}
        </div>

        {/* Device & Kiosk Studio Integrated Window */}
        {showStudioDrawer && (
          studioMinimized ? (
            <aside
              className="window-minimized-rail"
              onClick={() => setStudioMinimized(false)}
              title="Click to restore Device Studio panel"
              style={{ borderLeft: '1px solid var(--border-color)', borderRight: 'none' }}
            >
              <Smartphone size={14} color="#58a6ff" />
              <span className="minimized-rail-label">DEVICE STUDIO ({deviceModel === 'pixel_8' ? 'PIXEL 8' : 'PIXEL 10'})</span>
              <Maximize2 size={12} style={{ marginTop: 'auto' }} />
            </aside>
          ) : (
            <>
              {!studioMaximized && (
                <div
                  className={`panel-resizer ${isDraggingStudio ? 'dragging' : ''} ${armedSplitter === 'studio' ? 'hover-armed' : ''}`}
                  onMouseEnter={() => handleSplitterMouseEnter('studio')}
                  onMouseLeave={handleSplitterMouseLeave}
                  onMouseDown={handleStudioResizer}
                  title="Drag to resize Device Studio window"
                >
                  <div className="panel-resizer-line" />
                  <div className="panel-resizer-pill" onMouseDown={handleStudioResizer} />
                </div>
              )}
              <section
                className={`device-studio-panel ${studioMaximized ? 'maximized' : ''}`}
                style={!studioMaximized ? { width: `${studioPanelWidth}px`, flexShrink: 0 } : undefined}
              >
                <DeviceStudioDrawer
                  isOpen={showStudioDrawer}
                  onClose={handleCloseStudio}
                  isIntegrated={true}
                  isMinimized={studioMinimized}
                  onToggleMinimize={() => setStudioMinimized(p => !p)}
                  isMaximized={studioMaximized}
                  onToggleMaximize={() => setStudioMaximized(p => !p)}
                  apiBase={API_BASE}
                  initialTab={studioInitialTab}
                  deviceInfo={deviceInfo}
                  deviceModel={deviceModel}
                  onSelectDevice={handleSelectDevice}
                  onSelectSerial={handleSelectSerial}
                  onConnectAdbIp={handleConnectAdbIp}
                  isConnectingIp={isConnectingIp}
                  connectStatusMsg={connectStatusMsg}
                  onPairAdb={handlePairAdb}
                  isPairing={isPairing}
                  pairStatusMsg={pairStatusMsg}
                  pixel8Ip={pixel8Ip}
                  setPixel8Ip={setPixel8Ip}
                  pixel10Ip={pixel10Ip}
                  setPixel10Ip={setPixel10Ip}
                  alignmentData={alignmentData}
                  onTriggerAlignmentCheck={handleTriggerAlignmentCheck}
                  onOpenAlignmentModal={() => setShowAlignmentModal(true)}
                  liveMode={liveMode}
                  onSwitchLiveMode={m => { setLiveMode(m); setStreamKey(Date.now()); }}
                  streamKey={streamKey}
                  onRefreshStream={() => setStreamKey(Date.now())}
                  showBoundingBoxes={showBoundingBoxes}
                  onToggleBoundingBoxes={() => setShowBoundingBoxes(p => !p)}
                  onCloseKeyboard={handleCloseKeyboard}
                  isClosingKeyboard={isClosingKeyboard}
                  telemetry={telemetry}
                  tokenStats={tokenStats}
                  documentSummary={{
                    total_lines: documentData?.total_lines || 0,
                    min_line: documentData?.min_line || 0,
                    max_line: documentData?.max_line || 0,
                    total_frames: frames?.length || 0,
                    issue_count: documentData?.issue_count || 0,
                    verified_overlap_lines: (documentData?.lines || []).filter(l => l.status === 'verified_overlap').length
                  }}
                  wsConnected={wsConnected}
                  latencyMs={latencyMs}
                  eventsLog={eventsLog}
                  onClearEvents={() => setEventsLog([])}
                  onShowToast={(type, msg) => addTelemetryEvent(type.toUpperCase() as any, msg)}
                  projectInitProgress={projectInitProgress}
                  onDismissInitProgress={() => setProjectInitProgress(null)}
                  desktopModeEnabled={desktopModeEnabled}
                  onToggleDesktopMode={handleToggleDesktopMode}
                  desktopKeyboardProhibited={desktopKeyboardProhibited}
                  onToggleProhibitKeyboard={handleToggleProhibitKeyboard}
                  desktopVerification={desktopVerification}
                  onVerifyDesktopMode={handleVerifyDesktopMode}
                  disableDeviceFallback={disableDeviceFallback}
                  disabledDevices={disabledDevices}
                  onToggleDisableFallback={handleToggleDisableFallback}
                  onToggleDisableDeviceModel={handleToggleDisableDeviceModel}
                />
              </section>
            </>
          )
        )}
      </div>

      {editingLine && (
        <Modal title={`Edit Line #${editingLine.line_number}`} onClose={() => setEditingLine(null)} onConfirm={handleSaveLineEdit} confirmText="Save Line">
          <label style={{ fontSize: '11px', color: '#8b949e', fontFamily: 'monospace' }}>LINE TEXT (VERBATIM):</label>
          <textarea rows={4} style={{ width: '100%', background: '#0a0d12', border: '1px solid #30363d', borderRadius: '6px', padding: '10px', color: '#fff', fontFamily: 'monospace', fontSize: '12px' }} value={editText} onChange={e => setEditText(e.target.value)} />
        </Modal>
      )}

      {showConfigModal && (
        <Modal
          title="Studio Settings"
          width={settingsTab === 'device' ? "720px" : "560px"}
          onClose={() => setShowConfigModal(false)}
          onConfirm={settingsTab === 'secrets' ? handleSaveApiKey : undefined}
          confirmText={settingsTab === 'secrets' ? "Save Key" : undefined}
        >
          <div className="modal-tabs">
            <button className={`modal-tab ${settingsTab === 'pipeline' ? 'active' : ''}`} onClick={() => setSettingsTab('pipeline')} type="button"><Cpu size={14} /><span>Pipeline Engine</span></button>
            <button className={`modal-tab ${settingsTab === 'secrets' ? 'active' : ''}`} onClick={() => setSettingsTab('secrets')} type="button"><Key size={14} /><span>Secrets</span></button>
            <button className={`modal-tab ${settingsTab === 'security' ? 'active' : ''}`} onClick={() => { setSettingsTab('security'); handleCheckPinPromptStatus(); }} type="button"><Lock size={14} /><span>PIN &amp; Security</span></button>
            <button className={`modal-tab ${settingsTab === 'device' ? 'active' : ''}`} onClick={() => { setSettingsTab('device'); handleExtractDeviceHardwareSpecs(); }} type="button"><Smartphone size={14} /><span>Device &amp; HID</span></button>
          </div>
          {settingsTab === 'device' ? (
            <div className="settings-tab-content" style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
              {/* Header Status Bar & Extract Button */}
              <div style={{
                background: 'var(--bg-main)',
                border: '1px solid var(--border-color)',
                borderRadius: '8px',
                padding: '12px 14px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '10px'
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0 }}>
                  <div style={{
                    width: '8px', height: '8px', borderRadius: '50%',
                    background: deviceInfo?.connected ? '#00ff9d' : '#ff7b72',
                    boxShadow: deviceInfo?.connected ? '0 0 8px rgba(0,255,157,0.5)' : 'none',
                    flexShrink: 0
                  }} />
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontSize: '12px', fontWeight: 700, color: '#f0f6fc', display: 'flex', alignItems: 'center', gap: '6px' }}>
                      <span>{deviceInfo?.connected ? (deviceInfo.active_model || 'Android Device').toUpperCase() : 'NO DEVICE CONNECTED'}</span>
                      {deviceInfo?.active_serial && (
                        <span style={{ fontSize: '10px', color: '#8b949e', fontFamily: 'var(--font-mono)' }}>({deviceInfo.active_serial})</span>
                      )}
                    </div>
                    <div style={{ fontSize: '10px', color: '#8b949e', marginTop: '1px' }}>
                      {extractedSpecs ? `Physical: ${extractedSpecs.physical_resolution} @ ${extractedSpecs.physical_dpi} DPI • Display ID: ${extractedSpecs.display_id}` : 'Extract live hardware specs directly over ADB with zero hardcoded values'}
                    </div>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={handleExtractDeviceHardwareSpecs}
                  disabled={isLoadingSpecs}
                  style={{
                    display: 'flex', alignItems: 'center', gap: '6px', padding: '6px 12px',
                    borderRadius: '6px', background: '#21262d', border: '1px solid #30363d',
                    color: '#58a6ff', fontSize: '11px', fontFamily: 'var(--font-mono)', fontWeight: 700,
                    cursor: isLoadingSpecs ? 'wait' : 'pointer', whiteSpace: 'nowrap'
                  }}
                >
                  <RefreshCw size={12} className={isLoadingSpecs ? 'spin' : ''} />
                  <span>{isLoadingSpecs ? 'Extracting Specs...' : 'Extract Live Specs'}</span>
                </button>
              </div>

              {/* Preset Selector */}
              <div style={{
                background: 'var(--bg-main)',
                border: '1px solid var(--border-color)',
                borderRadius: '8px',
                padding: '10px 12px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '10px'
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flex: 1 }}>
                  <label style={{ fontSize: '10px', fontFamily: 'var(--font-mono)', color: 'var(--text-muted)', fontWeight: 700, whiteSpace: 'nowrap' }}>
                    PROFILE PRESET:
                  </label>
                  <select
                    className="modal-input"
                    style={{ flex: 1, fontFamily: 'var(--font-mono)', fontSize: '11px', padding: '4px 8px' }}
                    value={selectedProfileId}
                    onChange={e => handleSelectProfilePreset(e.target.value)}
                  >
                    <option value="custom">⚙ Custom / Current Extraction</option>
                    {deviceProfiles.map(p => (
                      <option key={p.id} value={p.id}>
                        {p.display_name || p.name} ({p.target_dpi} DPI • {p.display_width}x{p.display_height})
                      </option>
                    ))}
                  </select>
                </div>
                <button
                  type="button"
                  onClick={handleSaveNewProfile}
                  disabled={isSavingDeviceProfile}
                  style={{
                    display: 'flex', alignItems: 'center', gap: '4px', padding: '4px 10px',
                    borderRadius: '5px', background: '#21262d', border: '1px solid #30363d',
                    color: '#00ff9d', fontSize: '10px', fontFamily: 'var(--font-mono)', fontWeight: 700,
                    cursor: 'pointer', whiteSpace: 'nowrap'
                  }}
                >
                  <Plus size={11} /> <span>Save as New Profile</span>
                </button>
              </div>

              {/* Display & Resolution Characteristics Card */}
              <div style={{
                background: 'var(--bg-main)',
                border: '1px solid var(--border-color)',
                borderRadius: '8px',
                padding: '12px 14px',
                display: 'flex',
                flexDirection: 'column',
                gap: '10px'
              }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <Monitor size={14} color="#58a6ff" />
                    <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#f0f6fc' }}>
                      DISPLAY &amp; RESOLUTION CHARACTERISTICS
                    </span>
                  </div>
                  <span style={{ fontSize: '10px', fontFamily: 'var(--font-mono)', color: '#8b949e' }}>
                    DPI Scale Factor: <strong style={{ color: '#58a6ff' }}>{(targetDpiInput / 160).toFixed(3)}x</strong>
                  </span>
                </div>

                {/* Dynamic Calibration Formula Banner */}
                <div style={{
                  background: 'rgba(88, 166, 255, 0.08)',
                  border: '1px solid rgba(88, 166, 255, 0.25)',
                  borderRadius: '6px',
                  padding: '8px 12px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '4px',
                  fontSize: '11px',
                  fontFamily: 'var(--font-mono)'
                }}>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', color: '#58a6ff', fontWeight: 700 }}>
                    <span>📐 VIEWPORT SCROLL &amp; ARROW DOWN CALIBRATION</span>
                    <span style={{ color: '#00ff9d' }}>Page 1 → 2: {arrowCountInitInput} keys | Page N: {arrowCountStepInput} keys</span>
                  </div>
                  <div style={{ color: '#8b949e', fontSize: '10px', lineHeight: 1.45 }}>
                    <strong>Formula:</strong> Frame 1 (Ln 1..{linesPerPageInput}): ({linesPerPageInput} visible + {scrollPaddingLinesInput} pad) + ({linesPerPageInput} scroll + {scrollPaddingLinesInput} pad) = <span style={{ color: '#00ff9d', fontWeight: 700 }}>{arrowCountInitInput} down arrows</span> → Frame 2 displays Ln {linesPerPageInput + 1}..{linesPerPageInput * 2 + 1}. Subsequent frames: {linesPerPageInput} + {scrollPaddingLinesInput} = <span style={{ color: '#58a6ff', fontWeight: 700 }}>{arrowCountStepInput} down arrows</span>.
                  </div>
                </div>

                <div className="device-settings-grid">
                  <div className="device-spec-card">
                    <span className="device-spec-label">Target DPI</span>
                    <input
                      type="number"
                      className="device-spec-input"
                      value={targetDpiInput}
                      onChange={e => {
                        const val = Number(e.target.value);
                        setTargetDpiInput(val);
                        if (val > 0 && displayHeightInput > 0) {
                          const vh = displayHeightInput / (val / 160.0);
                          const lpp = Math.max(10, Math.floor(vh / 16.0));
                          updateLinesAndPadding(lpp, scrollPaddingLinesInput);
                        }
                      }}
                    />
                  </div>

                  <div className="device-spec-card">
                    <span className="device-spec-label">Display Width</span>
                    <input
                      type="number"
                      className="device-spec-input"
                      value={displayWidthInput}
                      onChange={e => setDisplayWidthInput(Number(e.target.value))}
                    />
                  </div>

                  <div className="device-spec-card">
                    <span className="device-spec-label">Display Height</span>
                    <input
                      type="number"
                      className="device-spec-input"
                      value={displayHeightInput}
                      onChange={e => {
                        const h = Number(e.target.value);
                        setDisplayHeightInput(h);
                        if (h > 0 && targetDpiInput > 0) {
                          const vh = h / (targetDpiInput / 160.0);
                          const lpp = Math.max(10, Math.floor(vh / 16.0));
                          updateLinesAndPadding(lpp, scrollPaddingLinesInput);
                        }
                      }}
                    />
                  </div>

                  <div className="device-spec-card">
                    <span className="device-spec-label">Display ID</span>
                    <input
                      type="number"
                      className="device-spec-input"
                      value={displayIdInput}
                      onChange={e => setDisplayIdInput(Number(e.target.value))}
                    />
                  </div>

                  <div className="device-spec-card">
                    <span className="device-spec-label">Lines / Page</span>
                    <input
                      type="number"
                      className="device-spec-input"
                      value={linesPerPageInput}
                      onChange={e => updateLinesAndPadding(Number(e.target.value), scrollPaddingLinesInput)}
                    />
                  </div>

                  <div className="device-spec-card">
                    <span className="device-spec-label">Scroll Padding</span>
                    <input
                      type="number"
                      className="device-spec-input"
                      value={scrollPaddingLinesInput}
                      onChange={e => updateLinesAndPadding(linesPerPageInput, Number(e.target.value))}
                    />
                  </div>

                  <div className="device-spec-card">
                    <span className="device-spec-label">Init Arrows (Ln 1)</span>
                    <input
                      type="number"
                      className="device-spec-input"
                      value={arrowCountInitInput}
                      onChange={e => setArrowCountInitInput(Number(e.target.value))}
                    />
                  </div>

                  <div className="device-spec-card">
                    <span className="device-spec-label">Step Arrows</span>
                    <input
                      type="number"
                      className="device-spec-input"
                      value={arrowCountStepInput}
                      onChange={e => setArrowCountStepInput(Number(e.target.value))}
                    />
                  </div>

                  <div className="device-spec-card">
                    <span className="device-spec-label">Step Size</span>
                    <input
                      type="number"
                      className="device-spec-input"
                      value={stepSizeInput}
                      onChange={e => setStepSizeInput(Number(e.target.value))}
                    />
                  </div>

                  <div className="device-spec-card">
                    <span className="device-spec-label">Settle Delay (ms)</span>
                    <input
                      type="number"
                      className="device-spec-input"
                      value={settleDelayInput}
                      onChange={e => setSettleDelayInput(Number(e.target.value))}
                    />
                  </div>

                  <div className="device-spec-card">
                    <span className="device-spec-label">Device Model</span>
                    <input
                      type="text"
                      className="device-spec-input"
                      value={deviceModelInput}
                      onChange={e => setDeviceModelInput(e.target.value)}
                    />
                  </div>
                </div>
              </div>

              {/* HID Controller Card */}
              <div style={{
                background: 'var(--bg-main)',
                border: '1px solid var(--border-color)',
                borderRadius: '8px',
                padding: '12px 14px',
                display: 'flex',
                flexDirection: 'column',
                gap: '10px'
              }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <Sliders size={14} color="#00ff9d" />
                    <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#f0f6fc' }}>
                      HID CONTROLLER &amp; KEYCODES
                    </span>
                  </div>
                  <span style={{ fontSize: '10px', fontFamily: 'var(--font-mono)', color: '#8b949e' }}>
                    Android Linux Input Keycodes
                  </span>
                </div>

                <div className="device-settings-grid">
                  <div className="device-spec-card">
                    <span className="device-spec-label">Ctrl Keycode</span>
                    <input
                      type="number"
                      className="device-spec-input"
                      value={hidCtrlKey}
                      onChange={e => setHidCtrlKey(Number(e.target.value))}
                    />
                  </div>

                  <div className="device-spec-card">
                    <span className="device-spec-label">Home Keycode</span>
                    <input
                      type="number"
                      className="device-spec-input"
                      value={hidHomeKey}
                      onChange={e => setHidHomeKey(Number(e.target.value))}
                    />
                  </div>

                  <div className="device-spec-card">
                    <span className="device-spec-label">End Keycode</span>
                    <input
                      type="number"
                      className="device-spec-input"
                      value={hidEndKey}
                      onChange={e => setHidEndKey(Number(e.target.value))}
                    />
                  </div>

                  <div className="device-spec-card">
                    <span className="device-spec-label">Down Keycode</span>
                    <input
                      type="number"
                      className="device-spec-input"
                      value={hidDownKey}
                      onChange={e => setHidDownKey(Number(e.target.value))}
                    />
                  </div>

                  <div className="device-spec-card">
                    <span className="device-spec-label">Repeat Delay (ms)</span>
                    <input
                      type="number"
                      className="device-spec-input"
                      value={hidRepeatDelay}
                      onChange={e => setHidRepeatDelay(Number(e.target.value))}
                    />
                  </div>

                  <div className="device-spec-card">
                    <span className="device-spec-label">Action Settle (ms)</span>
                    <input
                      type="number"
                      className="device-spec-input"
                      value={hidActionSettle}
                      onChange={e => setHidActionSettle(Number(e.target.value))}
                    />
                  </div>

                  <div className="device-spec-card">
                    <span className="device-spec-label">Dispatch Method</span>
                    <select
                      className="device-spec-input"
                      style={{ height: '28px', padding: '0 4px', fontSize: '11px', fontFamily: 'var(--font-mono)' }}
                      value={hidDispatchMethod}
                      onChange={e => setHidDispatchMethod(e.target.value)}
                    >
                      <option value="accelerated_batch">⚡ Accelerated Batch</option>
                      <option value="single">Sequential Single</option>
                      <option value="piped">Piped Shell</option>
                    </select>
                  </div>
                </div>
              </div>

              {/* Device Lock Card */}
              <div style={{
                background: lockDeviceInput ? 'rgba(210, 153, 34, 0.08)' : 'var(--bg-main)',
                border: `1px solid ${lockDeviceInput ? 'rgba(210, 153, 34, 0.35)' : 'var(--border-color)'}`,
                borderRadius: '8px',
                padding: '12px 14px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '12px'
              }}>
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: '12px', fontWeight: 700, color: lockDeviceInput ? '#e3b341' : '#f0f6fc', display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <Lock size={14} color={lockDeviceInput ? '#e3b341' : '#8b949e'} />
                    <span>Lock Active Project ({activeProject?.name || 'Selected'}) to this Device</span>
                  </div>
                  <div style={{ fontSize: '10px', color: '#8b949e', marginTop: '3px', lineHeight: 1.45 }}>
                    {lockDeviceInput
                      ? `Project strictly locked to ${deviceNameInput || deviceModelInput} (${targetDpiInput} DPI). DAG runs will block execution if a different device model is connected to avoid mismatched page scaling.`
                      : 'Project is unlocked. DAG runs will dynamically extract characteristics and adapt settings to whichever device is plugged in.'}
                  </div>
                </div>

                <button
                  type="button"
                  onClick={handleToggleProjectLock}
                  style={{
                    display: 'flex', alignItems: 'center', gap: '6px', padding: '6px 12px',
                    borderRadius: '6px', border: `1px solid ${lockDeviceInput ? '#d29922' : '#30363d'}`,
                    background: lockDeviceInput ? 'rgba(210, 153, 34, 0.25)' : '#21262d',
                    color: lockDeviceInput ? '#e3b341' : '#8b949e', fontSize: '11px',
                    fontFamily: 'var(--font-mono)', fontWeight: 700, cursor: 'pointer', whiteSpace: 'nowrap'
                  }}
                >
                  {lockDeviceInput ? <ToggleRight size={16} /> : <ToggleLeft size={16} />}
                  <span>{lockDeviceInput ? 'LOCKED' : 'UNLOCKED'}</span>
                </button>
              </div>

              {/* Feedback toast */}
              {deviceConfigFeedback && (
                <div style={{
                  padding: '8px 12px', borderRadius: '6px',
                  background: deviceConfigFeedback.success ? 'rgba(0, 255, 157, 0.12)' : 'rgba(248, 81, 73, 0.15)',
                  border: `1px solid ${deviceConfigFeedback.success ? 'rgba(0, 255, 157, 0.3)' : 'rgba(248, 81, 73, 0.35)'}`,
                  fontSize: '11px', color: deviceConfigFeedback.success ? '#00ff9d' : '#ff7b72',
                  display: 'flex', alignItems: 'center', gap: '6px'
                }}>
                  {deviceConfigFeedback.success ? <Check size={14} /> : <AlertTriangle size={14} />}
                  <span>{deviceConfigFeedback.message}</span>
                </div>
              )}

              {/* Bottom Actions Row */}
              <div className="device-action-btn-row">
                <button
                  type="button"
                  onClick={handleApplyCharacteristicsToDevice}
                  disabled={isApplyingCharacteristics}
                  style={{
                    display: 'flex', alignItems: 'center', gap: '6px', padding: '8px 14px',
                    borderRadius: '6px', background: 'rgba(56, 139, 253, 0.2)', border: '1px solid #388bfd',
                    color: '#58a6ff', fontSize: '11px', fontFamily: 'var(--font-mono)', fontWeight: 700,
                    cursor: isApplyingCharacteristics ? 'wait' : 'pointer'
                  }}
                >
                  <Monitor size={13} />
                  <span>{isApplyingCharacteristics ? 'Applying to Device...' : 'Apply to Device Hardware'}</span>
                </button>

                <button
                  type="button"
                  onClick={handleSaveProjectDeviceSettings}
                  disabled={!activeProject}
                  style={{
                    display: 'flex', alignItems: 'center', gap: '6px', padding: '8px 16px',
                    borderRadius: '6px', background: 'var(--color-primary)', border: 'none',
                    color: '#000', fontSize: '11px', fontFamily: 'var(--font-mono)', fontWeight: 800,
                    cursor: activeProject ? 'pointer' : 'not-allowed', opacity: activeProject ? 1 : 0.5,
                    boxShadow: '0 0 12px var(--color-primary-glow)'
                  }}
                >
                  <Check size={13} />
                  <span>Save to Active Project</span>
                </button>
              </div>
            </div>
          ) : settingsTab === 'pipeline' ? (
            <div className="settings-tab-content">
              <div className="pipeline-choices">
                <div
                  className={`pipeline-choice-card ${pipelineMode === 'cloud' ? 'active cloud-active' : ''}`}
                  onClick={() => !isSwitchingPipeline && handleTogglePipelineMode('cloud')}
                  role="button"
                  tabIndex={0}
                  style={!apiKeyConfigured ? { opacity: 0.75 } : undefined}
                >
                  <div className="pipeline-choice-icon" style={{ color: '#58a6ff' }}><Cloud size={18} /></div>
                  <div className="pipeline-choice-info">
                    <div className="pipeline-choice-title">
                      <span>Cloud Pipeline (Gemini 2.5 Flash)</span>
                      {pipelineMode === 'cloud' && (
                        <span className="badge-active-pill" style={{ background: 'rgba(88, 166, 255, 0.15)', color: '#58a6ff', borderColor: 'rgba(88, 166, 255, 0.3)' }}>ACTIVE</span>
                      )}
                      {!apiKeyConfigured && (
                        <span className="badge-active-pill" style={{ background: 'rgba(255, 123, 114, 0.15)', color: '#ff7b72', borderColor: 'rgba(255, 123, 114, 0.3)', marginLeft: '6px' }}>NO KEY</span>
                      )}
                    </div>
                    <p className="pipeline-choice-desc">
                      Fast, high-fidelity cloud vision model. Processes settled frames with zero local GPU load.{!apiKeyConfigured && ' (Requires API key in Secrets)'}
                    </p>
                  </div>
                </div>
                <div
                  className={`pipeline-choice-card ${pipelineMode === 'local' ? 'active' : ''}`}
                  onClick={() => !isSwitchingPipeline && handleTogglePipelineMode('local')}
                  role="button"
                  tabIndex={0}
                >
                  <div className="pipeline-choice-icon" style={{ color: 'var(--color-primary)' }}><Zap size={18} /></div>
                  <div className="pipeline-choice-info">
                    <div className="pipeline-choice-title">
                      <span>Local Pipeline (MiniCPM-V 2.6)</span>
                      {pipelineMode === 'local' && <span className="badge-active-pill">ACTIVE</span>}
                      {!apiKeyConfigured && (
                        <span className="badge-active-pill" style={{ background: 'rgba(56, 139, 253, 0.15)', color: '#58a6ff', borderColor: 'rgba(56, 139, 253, 0.3)', marginLeft: '6px' }}>DEFAULT</span>
                      )}
                    </div>
                    <p className="pipeline-choice-desc">100% offline vision-language model execution via local engine. Zero network calls.</p>
                  </div>
                </div>
              </div>
              <div className="token-metrics-box">
                <div className="token-metrics-header"><div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}><Coins size={13} color="var(--color-primary)" /><span>TOKEN USAGE</span></div><span style={{ color: 'var(--color-primary)', fontWeight: 700 }}>${tokenStats.estimated_cost_usd.toFixed(4)} USD</span></div>
                <div className="token-metrics-grid">
                  <div className="token-metric-item"><span className="lbl">Total Tokens</span><span className="val">{(tokenStats.total_tokens + (tokenStats.mobile_tokens?.total_tokens || 0)).toLocaleString()}</span></div>
                  <div className="token-metric-item"><span className="lbl">API Calls</span><span className="val">{tokenStats.total_api_calls}</span></div>
                  <div className="token-metric-item"><span className="lbl">Prompt Tokens</span><span className="val">{tokenStats.total_prompt_tokens.toLocaleString()}</span></div>
                </div>
              </div>
            </div>
          ) : settingsTab === 'secrets' ? (
            <div className="settings-tab-content">
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
                <label style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: 'var(--text-muted)', fontWeight: 600 }}>GEMINI API KEY</label>
                <span style={{ fontSize: '10px', fontFamily: 'var(--font-mono)', fontWeight: 700, padding: '2px 8px', borderRadius: '12px', background: apiKeyConfigured ? 'rgba(0, 255, 157, 0.12)' : 'rgba(255, 123, 114, 0.12)', color: apiKeyConfigured ? 'var(--color-primary)' : '#ff7b72' }}>{apiKeyConfigured ? '● ACTIVE' : '○ NOT CONFIGURED'}</span>
              </div>
              <input type="password" placeholder={apiKeyConfigured ? '••••••••••••••••' : 'AIzaSy...'} className="modal-input" style={{ width: '100%', fontFamily: 'var(--font-mono)', fontSize: '12px' }} value={apiKeyInput} onChange={e => setApiKeyInput(e.target.value)} autoFocus />
            </div>
          ) : (
            <div className="settings-tab-content" style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
              <div style={{
                background: autoEnterPin ? 'rgba(210, 153, 34, 0.1)' : 'rgba(35, 134, 54, 0.1)',
                border: `1px solid ${autoEnterPin ? 'rgba(210, 153, 34, 0.35)' : 'rgba(35, 134, 54, 0.35)'}`,
                borderRadius: '8px',
                padding: '12px 14px'
              }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '6px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    {autoEnterPin ? (
                      <ShieldAlert size={16} color="#d29922" />
                    ) : (
                      <ShieldCheck size={16} color="#00ff9d" />
                    )}
                    <span style={{ fontSize: '12px', fontWeight: 700, color: autoEnterPin ? '#e3b341' : '#00ff9d' }}>
                      {autoEnterPin ? 'AUTONOMOUS PIN ENTRY ACTIVE' : 'CORPORATE LOCKOUT PREVENTION ACTIVE (SAFE)'}
                    </span>
                  </div>
                  <span style={{
                    fontSize: '9px',
                    fontFamily: 'var(--font-mono)',
                    fontWeight: 800,
                    padding: '2px 8px',
                    borderRadius: '10px',
                    background: autoEnterPin ? 'rgba(210, 153, 34, 0.2)' : 'rgba(0, 255, 157, 0.15)',
                    color: autoEnterPin ? '#e3b341' : '#00ff9d'
                  }}>
                    {autoEnterPin ? 'AUTO SUBMIT' : 'SAFE MODE'}
                  </span>
                </div>
                <p style={{ fontSize: '11px', color: '#c9d1d9', margin: 0, lineHeight: 1.45 }}>
                  {autoEnterPin
                    ? 'Autonomous PIN entry is enabled. The pipeline will automatically type and submit your configured PIN (1213) whenever Intune/MAM or device prompts appear.'
                    : 'To prevent Okta Authenticator 2FA resets and corporate account lockouts from failed attempts, Small-Fling will NOT enter the PIN automatically without your permission. You can observe the screen and trigger PIN entry manually below.'}
                </p>
              </div>

              <div style={{
                background: 'var(--bg-main)',
                border: '1px solid var(--border-color)',
                borderRadius: '8px',
                padding: '12px 14px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '12px'
              }}>
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-main)', marginBottom: '3px' }}>
                    Auto Enter PIN
                  </div>
                  <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                    Automatically enter device PIN ({devicePinInput || '1213'}) when Intune / MAM authentication is detected
                  </div>
                </div>
                <button
                  type="button"
                  id="toggle-auto-enter-pin-btn"
                  onClick={() => handleToggleAutoEnterPin(!autoEnterPin)}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '6px',
                    padding: '6px 12px',
                    borderRadius: '6px',
                    border: `1px solid ${autoEnterPin ? '#2ea043' : '#30363d'}`,
                    background: autoEnterPin ? '#238636' : '#21262d',
                    color: '#fff',
                    fontSize: '11px',
                    fontWeight: 700,
                    cursor: 'pointer',
                    transition: 'all 0.15s ease'
                  }}
                >
                  {autoEnterPin ? (
                    <>
                      <ToggleRight size={16} />
                      <span>ENABLED</span>
                    </>
                  ) : (
                    <>
                      <ToggleLeft size={16} />
                      <span>DISABLED (SAFE)</span>
                    </>
                  )}
                </button>
              </div>

              <div style={{
                background: 'var(--bg-main)',
                border: '1px solid var(--border-color)',
                borderRadius: '8px',
                padding: '12px 14px'
              }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
                  <label style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: 'var(--text-muted)', fontWeight: 600 }}>
                    DEVICE PIN CODE (.ENV: DEVICE_PIN)
                  </label>
                  <span style={{ fontSize: '10px', color: '#8b949e', fontFamily: 'var(--font-mono)' }}>
                    Stored in .env &amp; config.json
                  </span>
                </div>
                <div style={{ display: 'flex', gap: '8px' }}>
                  <div style={{ position: 'relative', flex: 1 }}>
                    <input
                      id="device-pin-input"
                      type={showPinPassword ? 'text' : 'password'}
                      placeholder="1213"
                      className="modal-input"
                      style={{ width: '100%', fontFamily: 'var(--font-mono)', fontSize: '13px', letterSpacing: '2px', paddingRight: '36px' }}
                      value={devicePinInput}
                      onChange={e => setDevicePinInput(e.target.value)}
                    />
                    <button
                      type="button"
                      onClick={() => setShowPinPassword(!showPinPassword)}
                      style={{
                        position: 'absolute',
                        right: '8px',
                        top: '50%',
                        transform: 'translateY(-50%)',
                        background: 'none',
                        border: 'none',
                        color: '#8b949e',
                        cursor: 'pointer',
                        display: 'flex',
                        padding: '2px'
                      }}
                      title={showPinPassword ? "Hide PIN" : "Show PIN"}
                    >
                      {showPinPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                    </button>
                  </div>
                  <button
                    type="button"
                    id="save-device-pin-btn"
                    disabled={isSavingPin || !devicePinInput.trim()}
                    onClick={handleSaveDevicePin}
                    style={{
                      padding: '0 14px',
                      background: '#21262d',
                      border: '1px solid #30363d',
                      borderRadius: '6px',
                      color: '#58a6ff',
                      fontSize: '11px',
                      fontFamily: 'var(--font-mono)',
                      fontWeight: 700,
                      cursor: isSavingPin ? 'wait' : 'pointer'
                    }}
                  >
                    {isSavingPin ? 'Saving...' : 'Save PIN'}
                  </button>
                </div>
              </div>

              <div style={{
                background: 'var(--bg-main)',
                border: '1px solid var(--border-color)',
                borderRadius: '8px',
                padding: '12px 14px'
              }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <Activity size={14} color="#58a6ff" />
                    <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#f0f6fc' }}>
                      DEVICE OBSERVER &amp; MANUAL CONTROL
                    </span>
                  </div>
                  <button
                    type="button"
                    id="check-pin-screen-btn"
                    onClick={handleCheckPinPromptStatus}
                    disabled={isCheckingPinPrompt}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '4px',
                      background: 'none',
                      border: 'none',
                      color: '#58a6ff',
                      fontSize: '10px',
                      fontFamily: 'var(--font-mono)',
                      cursor: isCheckingPinPrompt ? 'wait' : 'pointer',
                      padding: '2px 4px'
                    }}
                  >
                    <RefreshCw size={11} className={isCheckingPinPrompt ? 'spin' : ''} />
                    <span>{isCheckingPinPrompt ? 'Checking...' : 'Check Screen'}</span>
                  </button>
                </div>

                <div style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  padding: '8px 10px',
                  background: '#0a0d12',
                  borderRadius: '6px',
                  marginBottom: '10px',
                  border: '1px solid #21262d'
                }}>
                  <div style={{ fontSize: '11px', color: '#8b949e' }}>
                    PIN Prompt Detector:
                  </div>
                  <div>
                    {pinPromptStatus ? (
                      <span style={{
                        fontSize: '10px',
                        fontFamily: 'var(--font-mono)',
                        fontWeight: 700,
                        padding: '2px 8px',
                        borderRadius: '4px',
                        background: pinPromptStatus.active ? 'rgba(248, 81, 73, 0.2)' : 'rgba(35, 134, 54, 0.2)',
                        color: pinPromptStatus.active ? '#ff7b72' : '#00ff9d',
                        border: `1px solid ${pinPromptStatus.active ? '#f85149' : '#238636'}`
                      }}>
                        {pinPromptStatus.active ? '● PIN PROMPT DETECTED' : '○ NO PROMPT (READY)'}
                      </span>
                    ) : (
                      <span style={{ fontSize: '10px', color: '#8b949e', fontFamily: 'var(--font-mono)' }}>
                        Ready to verify
                      </span>
                    )}
                  </div>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '10px' }}>
                  <p style={{ fontSize: '11px', color: '#8b949e', margin: 0, lineHeight: 1.4 }}>
                    Observe Display 4. When the PIN input box is visible, click to enter PIN {devicePinInput || '1213'} under your direct observation.
                  </p>
                  <button
                    type="button"
                    id="enter-pin-now-btn"
                    onClick={handleManualEnterPin}
                    disabled={isEnteringPinManually}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '6px',
                      padding: '8px 14px',
                      borderRadius: '6px',
                      background: isEnteringPinManually ? '#21262d' : '#1f6feb',
                      color: '#fff',
                      fontSize: '11px',
                      fontFamily: 'var(--font-mono)',
                      fontWeight: 800,
                      border: 'none',
                      cursor: isEnteringPinManually ? 'wait' : 'pointer',
                      whiteSpace: 'nowrap',
                      boxShadow: '0 0 10px rgba(31, 111, 235, 0.3)'
                    }}
                  >
                    {isEnteringPinManually ? (
                      <>
                        <RefreshCw size={13} className="spin" />
                        <span>Entering...</span>
                      </>
                    ) : (
                      <>
                        <Lock size={13} />
                        <span>Enter PIN Now</span>
                      </>
                    )}
                  </button>
                </div>

                {manualPinFeedback && (
                  <div style={{
                    marginTop: '10px',
                    padding: '8px 10px',
                    borderRadius: '6px',
                    background: manualPinFeedback.success ? 'rgba(35, 134, 54, 0.15)' : 'rgba(248, 81, 73, 0.15)',
                    border: `1px solid ${manualPinFeedback.success ? '#238636' : '#f85149'}`,
                    fontSize: '11px',
                    color: manualPinFeedback.success ? '#7ee787' : '#ff7b72',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '6px'
                  }}>
                    {manualPinFeedback.success ? <Check size={14} /> : <AlertTriangle size={14} />}
                    <span>{manualPinFeedback.message}</span>
                  </div>
                )}
              </div>
            </div>
          )}
        </Modal>
      )}

      {showNewProjectModal && (
        <Modal
          title="Create New Project"
          onClose={() => setShowNewProjectModal(false)}
          onConfirm={() => handleCreateProject()}
          confirmText="Create & Activate"
          confirmIcon={Plus}
          disabled={!newProject.name.trim()}
        >
          <form
            onSubmit={e => {
              e.preventDefault();
              const val = (newProject.name || '').trim();
              if (val) {
                const confirmBtn = (document.getElementById('modal-confirm-btn') || document.querySelector('.modal-btn-confirm')) as HTMLButtonElement | null;
                if (confirmBtn) {
                  confirmBtn.classList.add('is-pressed');
                  setTimeout(() => {
                    confirmBtn.classList.remove('is-pressed');
                    handleCreateProject(val);
                  }, 120);
                } else {
                  handleCreateProject(val);
                }
              }
            }}
          >
            <div className="modal-form-group" style={{ marginBottom: '12px' }}>
              <label style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: 'var(--text-muted)', fontWeight: 700 }}>PROJECT NAME *</label>
              <input
                type="text"
                placeholder="e.g. Small-Fling Core"
                className="modal-input"
                value={newProject.name}
                onChange={e => setNewProject(p => ({ ...p, name: e.target.value }))}
                onKeyDown={e => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    const val = (e.currentTarget.value || newProject.name || '').trim();
                    if (val) {
                      if (newProject.name !== val) {
                        setNewProject(p => ({ ...p, name: val }));
                      }
                      const confirmBtn = (document.getElementById('modal-confirm-btn') || document.querySelector('.modal-btn-confirm')) as HTMLButtonElement | null;
                      if (confirmBtn) {
                        confirmBtn.classList.add('is-pressed');
                        setTimeout(() => {
                          confirmBtn.classList.remove('is-pressed');
                          handleCreateProject(val);
                        }, 120);
                      } else {
                        handleCreateProject(val);
                      }
                    }
                  }
                }}
                autoFocus
              />
            </div>

            <div className="modal-form-group" style={{ marginBottom: '12px' }}>
              <label style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: 'var(--text-muted)', fontWeight: 700 }}>TARGET DEVICE &amp; CHARACTERISTICS</label>
              <select
                className="modal-input"
                style={{ width: '100%', fontFamily: 'var(--font-mono)', fontSize: '12px' }}
                value={newProject.deviceProfileId}
                onChange={e => setNewProject(p => ({ ...p, deviceProfileId: e.target.value }))}
              >
                <option value="auto">⚡ Auto-Detect Connected Hardware (Zero Hardcoding)</option>
                {deviceProfiles.map(prof => (
                  <option key={prof.id} value={prof.id}>
                    📱 {prof.display_name || prof.name} ({prof.target_dpi} DPI • {prof.display_width}x{prof.display_height})
                  </option>
                ))}
              </select>
            </div>

            <div style={{
              background: 'var(--bg-main)',
              border: `1px solid ${newProject.lockDevice ? 'rgba(210, 153, 34, 0.35)' : 'var(--border-color)'}`,
              borderRadius: '8px',
              padding: '10px 12px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '10px'
            }}>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: '12px', fontWeight: 600, color: newProject.lockDevice ? '#e3b341' : 'var(--text-main)', display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <Lock size={13} color={newProject.lockDevice ? '#e3b341' : '#8b949e'} />
                  <span>Lock Project to Device Characteristics</span>
                </div>
                <div style={{ fontSize: '10px', color: 'var(--text-muted)', marginTop: '2px', lineHeight: 1.4 }}>
                  {newProject.lockDevice
                    ? 'DAG execution strictly verifies hardware matches this device profile. Switching devices safely halts runs.'
                    : 'Unlocked: DAG dynamically extracts DPI & resolution from whichever device is attached.'}
                </div>
              </div>
              <button
                type="button"
                onClick={() => setNewProject(p => ({ ...p, lockDevice: !p.lockDevice }))}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '5px',
                  padding: '4px 10px',
                  borderRadius: '5px',
                  border: `1px solid ${newProject.lockDevice ? '#d29922' : '#30363d'}`,
                  background: newProject.lockDevice ? 'rgba(210, 153, 34, 0.25)' : '#21262d',
                  color: newProject.lockDevice ? '#e3b341' : '#8b949e',
                  fontSize: '10px',
                  fontFamily: 'var(--font-mono)',
                  fontWeight: 700,
                  cursor: 'pointer',
                  whiteSpace: 'nowrap'
                }}
              >
                {newProject.lockDevice ? <Lock size={11} /> : <Sliders size={11} />}
                <span>{newProject.lockDevice ? 'LOCKED' : 'UNLOCKED'}</span>
              </button>
            </div>
          </form>
        </Modal>
      )}

      <GotoLineModal
        isOpen={showGotoModal} onClose={() => { setShowGotoModal(false); setNavStatus(''); }}
        deviceInfo={deviceInfo} deviceModel={deviceModel} alignmentData={alignmentData} showBoundingBoxes={showBoundingBoxes}
        onToggleBoundingBoxes={() => setShowBoundingBoxes(p => !p)} onSelectSerial={handleSelectSerial} onSelectDevice={handleSelectDevice}
        onConnectAdbIp={handleConnectAdbIp} isConnectingIp={isConnectingIp} connectStatusMsg={connectStatusMsg}
        onCloseKeyboard={handleCloseKeyboard} isClosingKeyboard={isClosingKeyboard} gotoTargetLine={gotoTargetLine}
        setGotoTargetLine={setGotoTargetLine} onGotoLine={handleGotoLine} isNavigating={isNavigating} navStatus={navStatus}
        onSendControlHome={() => handleSendControlKey('home')} onSendControlEnd={() => handleSendControlKey('end')}
        apiBase={API_BASE} streamKey={streamKey}
      />

      <AlignmentDiagnosticsModal
        isOpen={showAlignmentModal} alignmentData={alignmentData} isCheckingAlignment={isCheckingAlignment}
        onClose={() => setShowAlignmentModal(false)} onTriggerCheck={handleTriggerAlignmentCheck}
        onInspectLiveScreen={() => { setShowAlignmentModal(false); setStudioInitialTab('kiosk'); setShowStudioDrawer(true); setLiveMode('desktop'); setStreamKey(Date.now()); }}
        onFixClassifier={handleFixClassifier} onFixAllClassifiers={handleFixAllClassifiers} fixingClassifierId={fixingClassifierId}
        isFixingAll={isFixingAll} dismissedItems={dismissedItems} onDismissItem={handleDismissItem}
      />

      <LiveMetaInfoPopover
        isOpen={showInspectorMetaPopover}
        onClose={() => setShowInspectorMetaPopover(false)}
        apiBase={API_BASE}
        streamKey={streamKey}
        onRefresh={() => setStreamKey(Date.now())}
        alignmentData={alignmentData}
        liveMode={liveMode}
      />

      {traceFrameId && (() => {
        const tf = frames.find(fr => fr.frame_id === traceFrameId);
        return tf ? <FrameTracePanel frame={tf} eventsLog={eventsLog} onClose={() => setTraceFrameId(null)} /> : null;
      })()}

      <TelemetryToaster
        telemetry={telemetry} tokenStats={tokenStats}
        documentSummary={{ total_lines: documentData?.total_lines || 0, min_line: documentData?.min_line || 0, max_line: documentData?.max_line || 0, total_frames: frames.length, issue_count: documentData?.issue_count || 0, verified_overlap_lines: (documentData?.lines || []).filter(l => l.status === 'verified_overlap').length }}
        wsConnected={wsConnected} backendConnected={backendConnected} latencyMs={latencyMs} pipelineMode={pipelineMode}
        deviceModel={deviceModel} eventsLog={eventsLog} onClearEvents={() => setEventsLog([])}
        isExpanded={isTelemetryExpanded} onExpandedChange={setIsTelemetryExpanded}
        activeTab={telemetryActiveTab} onActiveTabChange={setTelemetryActiveTab}
        isAlignmentDismissed={isBannerDismissed} isAligned={alignmentData.is_aligned}
        onReturnAlignmentOverlay={() => { setIsBannerDismissed(false); setIsBannerMinimized(false); localStorage.setItem('mc_banner_dismissed', 'false'); localStorage.setItem('mc_banner_minimized', 'false'); addTelemetryEvent('SYSTEM', 'Alignment Alert Overlay returned'); }}
        onOpenStudio={() => handleToggleStudio('telemetry')}
        selectedDag={selectedDag as any}
        onSelectDag={setSelectedDag}
        selectedNodeId={selectedNodeId}
        onSelectNodeId={setSelectedNodeId}
        apiBase={API_BASE}
        onRefresh={fetchData}
        onOpenPromptModal={handleOpenPromptModal}
        hideMinimizedBar={inspectorMode === 'live' && !showBoundingBoxes}
      />

      {isPromptModalOpen && (
        <AiPerformancePromptModal
          isOpen={isPromptModalOpen}
          onClose={() => setIsPromptModalOpen(false)}
          nodeMeta={NODES_METADATA.find(n => n.id === promptModalNodeId) || NODES_METADATA[0]}
          diagnosis={serverDiagnosisCache[promptModalNodeId] || discernNodePerformance(
            NODES_METADATA.find(n => n.id === promptModalNodeId) || NODES_METADATA[0],
            {
              isError: true,
              isDone: false,
              isRunning: false,
              isActive: false,
              statusLabel: 'ERROR',
              metricLabel: '',
              evaluator: '',
              healingStep: null,
              telemetryInsight: '',
              color: '#f85149',
              startedAt: null,
              finishedAt: null,
              durationMs: null,
              nodeError: 'Node encountered error'
            },
            {
              active_node: promptModalNodeId,
              target_total_lines: 0,
              current_top_line: 1,
              current_bottom_line: 59,
              current_page: 1,
              is_keyboard_guarded: true,
              arrow_step_count: 48,
              verification_trigger_fired: false,
              ocr_worker_active: true,
              ocr_latency_ms: 45
            },
            deviceInfo?.active_serial
          )}
        />
      )}

      <CapturedFramesReportModal
        isOpen={isFramesReportOpen}
        onClose={() => setIsFramesReportOpen(false)}
        frames={frames}
        totalVerifiedLines={documentData.total_lines}
      />

      <OcrDiagnosticsReportModal
        isOpen={isOcrReportOpen}
        onClose={() => setIsOcrReportOpen(false)}
        documentData={documentData}
        frames={frames}
      />

      <HeadlessTelemetryModal
        isOpen={isHeadlessTelemetryOpen}
        onClose={() => setIsHeadlessTelemetryOpen(false)}
        telemetry={headlessTelemetry}
        apiBase={API_BASE}
        onInspectLines={() => {
          setInspectorMode('ocr_inspect');
        }}
        onOpenOcrReport={() => {
          setIsOcrReportOpen(true);
        }}
      />
    </div>
  );
}

export default function App() {
  return <AppContent />;
}
