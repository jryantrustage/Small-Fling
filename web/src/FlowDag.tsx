import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  Play, Square, Check, AlertTriangle, RotateCw, Sliders, Zap, Lock, Unlock,
  ChevronRight, ChevronDown, ChevronUp, Sparkles, X, Activity, GitCompare, Network,
  ShieldAlert, ShieldCheck, Wrench, Smartphone, Monitor, Clock, CheckCircle2, XCircle, Circle,
  FileText, Layers, Camera, FileJson
} from 'lucide-react';
import { SESSION_CHANGED_EVENT } from './utils/sessionClient';
import type { ProjectData, CodescanIndexEntry } from './types';
import { normalizeChipStatus, resolveEntryChipStatus, formatBytesUltraCompact } from './components/sidebar/PartCodescanFilesList';
import type {
  DagStatusData, NodeMeta, DagEdge, DagGroup, OcrAndCorrectionScores, TroubleshootingStepState
} from './types/dag';
import { NODES_METADATA } from './types/dag';
import { calculateNodeLiveStatus } from './utils/dagDiagnostics';
import { UniversalNodeConfigModal } from './components/dag/UniversalNodeConfigModal';
import { SurfaceFlowConnector } from './components/dag/SurfaceFlowConnector';
import { ComprehensiveDagCanvas } from './components/dag/ComprehensiveDagCanvas';

export interface FlowDagProps {
  apiBase: string;
  activeProjectId?: string | null;
  activeProject?: ProjectData | null;
  onOpenSettings?: (tab?: string) => void;
  activeDeviceSerial?: string | null;
  currentTopLine?: number;
  currentBottomLine?: number;
  targetTotalLines?: number;
  currentPage?: number;
  isOrchestrating?: boolean;
  onRefresh?: () => void;
  onDagStatusChange?: (status: DagStatusData) => void;
  selectedDag?: 'all' | 'bundle_map_acquisition' | 'part_initialization' | 'part_capture_alignment' | 'part_ocr_reproduction' | 'markdown_file_change' | 'initialize' | 'capture_entire_markdown' | 'position_navigation' | 'verify_assemble' | 'post_capture_analyzer';
  onSelectDag?: (dag: any) => void;
  selectedNodeId?: string | null;
  onSelectNodeId?: (nodeId: string | null) => void;
  projectInitProgress?: {
    active: boolean;
    percent: number;
    stage: string;
    status: 'running' | 'completed' | 'error';
    totalLines?: number;
    error?: string;
    projectName?: string;
  } | null;
  onDismissInitProgress?: () => void;
  onRetryInit?: () => void;
  eventsLog?: Array<{
    id: string;
    timestamp: string;
    category: string;
    message: string;
    data?: any;
    dag?: string;
  }>;
  onClose?: () => void;
  isMinimized?: boolean;
  onToggleMinimize?: () => void;
  desktopKeyboardProhibited?: boolean;
  onToggleProhibitKeyboard?: (prohibit?: boolean) => void;
  desktopModeEnabled?: boolean;
  onToggleDesktopMode?: (enable: boolean) => void;
  desktopVerification?: any;
  onOpenHeadlessTelemetry?: () => void;
  onOpenAnalyzerSurface?: (viewMode?: 'bridge' | 'editor' | 'diff' | 'lineage') => void;
  onOpenOcrInspector?: () => void;
  onOpenBundleMap?: (bundleId: string, bundleName: string, mapFileName?: string) => void;
  variant?: 'center_canvas' | 'ribbon';
  onOpenLiveViewport?: () => void;
  onOpenVerifiedLines?: () => void;
}

type PipelineGroupCode = 'G1' | 'G2' | 'G3' | 'G4' | 'G5' | 'R';

interface RibbonStepConfig {
  id: string;
  stepNum: number;
  stepBadge: string;
  label: string;
  compactLabel: string;
  groupCode: PipelineGroupCode;
}

const GROUP_CODE_TO_ID: Record<PipelineGroupCode, DagGroup> = {
  G1: 'bundle_map_acquisition',
  G2: 'part_initialization',
  G3: 'part_capture_alignment',
  G4: 'part_ocr_reproduction',
  G5: 'post_capture_analyzer',
  R: 'troubleshooting',
};

const RIBBON_STEPS: RibbonStepConfig[] = [
  // G1 · Bundle & Map Acquisition (steps 1..5 scoped to G1)
  { id: 'markdown_file_change', stepNum: 1, stepBadge: '1', label: '1. Detect Bundle', compactLabel: 'Detect Bundle', groupCode: 'G1' },
  { id: 'part_metadata_scan', stepNum: 2, stepBadge: '2', label: '2. Image Capture', compactLabel: 'Image Capture', groupCode: 'G1' },
  { id: 'map_position_verify', stepNum: 3, stepBadge: '3', label: '3. Gutter Alignment', compactLabel: 'Gutter Align', groupCode: 'G1' },
  { id: 'part_directory_structure', stepNum: 4, stepBadge: '4', label: '4. Map Structure', compactLabel: 'Map Structure', groupCode: 'G1' },
  { id: 'part_codescan_index', stepNum: 5, stepBadge: '5', label: '5. Verify File Type', compactLabel: 'Verify File Type', groupCode: 'G1' },
  // G2 · Initialize Part (steps 1..2 scoped to G2)
  { id: 'init_end', stepNum: 1, stepBadge: '1', label: '1. Calibrate EOF', compactLabel: 'Calibrate EOF', groupCode: 'G2' },
  { id: 'reset_home', stepNum: 2, stepBadge: '2', label: '2. Flip to Home', compactLabel: 'Flip Home', groupCode: 'G2' },
  // G3 · Capture & Align — Decoupled High-Speed Image Capture & Zero-Skip Alignment (steps 1..6 scoped to G3)
  { id: 'frame_acquire', stepNum: 1, stepBadge: '1', label: '1. Image Capture', compactLabel: 'Image Capture', groupCode: 'G3' },
  { id: 'part_gutter_align', stepNum: 2, stepBadge: '2', label: '2. Gutter Alignment', compactLabel: 'Gutter Align', groupCode: 'G3' },
  { id: 'part_wrap_align', stepNum: 3, stepBadge: '3', label: '3. Word-Wrap Alignment', compactLabel: 'Wrap Align', groupCode: 'G3' },
  { id: 'part_gap_backtrack', stepNum: 4, stepBadge: '4', label: '4. Gap Backtrack', compactLabel: 'Gap Backtrack', groupCode: 'G3' },
  { id: 'arrow_down', stepNum: 5, stepBadge: '5', label: '5. Flip Page', compactLabel: 'Flip Page', groupCode: 'G3' },
  { id: 'verification_trigger', stepNum: 6, stepBadge: '6', label: '6. Verify Gate', compactLabel: '0-Gap Gate', groupCode: 'G3' },
  // G4 · OCR & Reproduce — Decoupled Parallel OCR, Verify & Stitch (steps 1..5 scoped to G4)
  { id: 'batch_frames_ocr', stepNum: 1, stepBadge: '1', label: '1. OCR Scan', compactLabel: 'OCR Scan', groupCode: 'G4' },
  { id: 'local_ai_ocr', stepNum: 2, stepBadge: '2', label: '2. AI OCR', compactLabel: 'AI OCR', groupCode: 'G4' },
  { id: 'frame_ocr', stepNum: 3, stepBadge: '3', label: '3. Verify Position', compactLabel: 'Verify Pos', groupCode: 'G4' },
  { id: 'file_marker_detect', stepNum: 4, stepBadge: '4', label: '4. Verify File Type', compactLabel: 'Verify File Type', groupCode: 'G4' },
  { id: 'document_assemble', stepNum: 5, stepBadge: '5', label: '5. Stitch / Reproduce', compactLabel: 'Stitch / Repro', groupCode: 'G4' },
  // G5 · Analyzer & Sandbox IDE (steps 1..3 scoped to G5)
  { id: 'markdown_tag_parser', stepNum: 1, stepBadge: '1', label: '1. Parse VFS', compactLabel: 'Parse VFS', groupCode: 'G5' },
  { id: 'ast_compiler_validator', stepNum: 2, stepBadge: '2', label: '2. Verify AST', compactLabel: 'Verify AST', groupCode: 'G5' },
  { id: 'sandbox_ide', stepNum: 3, stepBadge: '3', label: '3. Sandbox IDE', compactLabel: 'Sandbox IDE', groupCode: 'G5' },
  // R · Conditional Auth & Surface Recovery
  { id: 'troubleshoot_recovery', stepNum: 1, stepBadge: 'R', label: 'R. Auth & Recovery', compactLabel: 'Recovery', groupCode: 'R' },
];

type GroupScopeFilter = 'all' | PipelineGroupCode;
type DetailModalTab = 'details' | 'config' | 'connectors';

export const FlowDag: React.FC<FlowDagProps> = ({
  apiBase,
  activeProjectId,
  activeProject,
  activeDeviceSerial,
  targetTotalLines = 0,
  onRefresh,
  onDagStatusChange,
  selectedNodeId,
  onSelectNodeId,
  eventsLog = [],
  isMinimized = false,
  onToggleMinimize,
  desktopKeyboardProhibited = true,
  onToggleProhibitKeyboard,
  onOpenAnalyzerSurface,
  onOpenOcrInspector,
  onOpenBundleMap,
  variant = 'center_canvas',
  onOpenLiveViewport,
  onOpenVerifiedLines,
}) => {
  const [dagStatus, setDagStatus] = useState<DagStatusData | null>(null);
  const [popoverNodeId, setPopoverNodeId] = useState<string | null>(null);
  const [detailTab, setDetailTab] = useState<DetailModalTab>('details');
  const [hoverPreview, setHoverPreview] = useState<{ nodeId: string; x: number; y: number } | null>(null);
  const [groupFilter, setGroupFilter] = useState<GroupScopeFilter>('all');
  const [runningNodeId, setRunningNodeId] = useState<string | null>(null);
  const [runningPhase, setRunningPhase] = useState<number | string | null>(null);
  const [stoppingPhase, setStoppingPhase] = useState<PipelineGroupCode | null>(null);
  const [togglingEdgeKey, setTogglingEdgeKey] = useState<string | null>(null);
  const [nodeActionFeedback, setNodeActionFeedback] = useState<string>('');
  const [universalConfigNode, setUniversalConfigNode] = useState<NodeMeta | null>(null);
  const [groupConfigModal, setGroupConfigModal] = useState<{ groupId: DagGroup; code: PipelineGroupCode; title: string } | null>(null);
  const [showInitProgressGuardModal, setShowInitProgressGuardModal] = useState<boolean>(false);
  const [isResettingPinGuard, setIsResettingPinGuard] = useState<boolean>(false);
  const [isSavingTroubleshootCfg, setIsSavingTroubleshootCfg] = useState<boolean>(false);
  const [troubleshootCfg, setTroubleshootCfg] = useState({
    auto_trigger_on_tracking_loss: true,
    check_phone_corporate_portal: true,
    auto_submit_teams_pin: true,
    max_pin_attempts_per_incident: 1,
    halt_on_pin_failure_lockout_guard: true,
    maximize_and_reposition_window: true,
    restore_editor_surface: true,
    align_to_frontier_line: true,
  });

  // Tunable parameters inside the node configuration modal
  const [linesPerPage, setLinesPerPage] = useState<number>(activeProject?.lines_per_page || 49);
  const [scrollPaddingLines, setScrollPaddingLines] = useState<number>(activeProject?.scroll_padding_lines ?? 4);
  const [settleDelayMs, setSettleDelayMs] = useState<number>(activeProject?.settle_delay_ms || 50);
  const [headlessMode, setHeadlessMode] = useState<boolean>(false);
  const [isSavingParams, setIsSavingParams] = useState<boolean>(false);
  const [p0ChipsPanelOpen, setP0ChipsPanelOpen] = useState<boolean>(true);
  const [expandedP0TreeParts, setExpandedP0TreeParts] = useState<Set<number>>(new Set());

  const popoverRef = useRef<HTMLDivElement>(null);
  const hoverCloseTimerRef = useRef<number | null>(null);
  const onDagStatusChangeRef = useRef(onDagStatusChange);
  useEffect(() => {
    onDagStatusChangeRef.current = onDagStatusChange;
  }, [onDagStatusChange]);

  useEffect(() => {
    if (activeProject) {
      if (activeProject.lines_per_page) setLinesPerPage(activeProject.lines_per_page);
      if (activeProject.scroll_padding_lines !== undefined && activeProject.scroll_padding_lines !== null) {
        setScrollPaddingLines(activeProject.scroll_padding_lines);
      }
      if (activeProject.settle_delay_ms) setSettleDelayMs(activeProject.settle_delay_ms);
    }
  }, [activeProject?.id, activeProject?.lines_per_page, activeProject?.scroll_padding_lines, activeProject?.settle_delay_ms]);

  const dagFailSkipRef = useRef<number>(0);
  const isFetchingDagStatusRef = useRef<boolean>(false);
  const lastDagFetchMsRef = useRef<number>(0);
  const dagRunningRef = useRef<boolean>(false);

  const fetchDagStatus = useCallback(async (force = false) => {
    if (isFetchingDagStatusRef.current) return;
    if (!force && document.hidden) return;
    const nowMs = Date.now();
    if (!force && nowMs - lastDagFetchMsRef.current < 900) return;
    if (dagFailSkipRef.current > 0) {
      dagFailSkipRef.current -= 1;
      return;
    }
    isFetchingDagStatusRef.current = true;
    lastDagFetchMsRef.current = nowMs;
    try {
      const res = await fetch(`${apiBase}/api/dag/status`);
      if (res.ok) {
        dagFailSkipRef.current = 0;
        const d: DagStatusData = await res.json();
        dagRunningRef.current = Boolean(d?.is_any_dag_running || d?.capture_loop_running || d?.p0_running || d?.auto_pipeline_running);
        setDagStatus(d);
        onDagStatusChangeRef.current?.(d);
        const hm = Boolean(d?.dag?.headless_mode ?? d?.headless_mode);
        setHeadlessMode(hm);
      } else if (res.status >= 500) {
        dagFailSkipRef.current = 3;
      }
    } catch {
      dagFailSkipRef.current = 3;
    } finally {
      isFetchingDagStatusRef.current = false;
    }
  }, [apiBase]);

  useEffect(() => {
    fetchDagStatus(true);
    let tickCount = 0;
    const timer = window.setInterval(() => {
      tickCount += 1;
      // Poll every 1.8s when active, every 3.6s when idle, and skip when tab is hidden
      if (!dagRunningRef.current && tickCount % 2 !== 0) return;
      fetchDagStatus(false);
    }, 1800);
    return () => window.clearInterval(timer);
  }, [fetchDagStatus, activeProjectId]);

  useEffect(() => {
    const onDagStateReset = (ev: Event) => {
      const detail = (ev as CustomEvent<{ dag?: any; running_groups?: string[]; is_any_dag_running?: boolean }>)?.detail;
      setRunningNodeId(null);
      setRunningPhase(null);
      setStoppingPhase(null);
      setShowInitProgressGuardModal(false);
      if (detail?.dag) {
        setDagStatus((prev) => {
          const next: DagStatusData = {
            ...(prev || ({} as DagStatusData)),
            dag: detail.dag,
            active_node: '',
            capture_loop_running: false,
            p0_running: false,
            auto_pipeline_running: false,
            running_groups: Array.isArray(detail.running_groups) ? detail.running_groups : [],
            running_group_codes: [],
            is_any_dag_running: Boolean(detail.is_any_dag_running),
          };
          onDagStatusChangeRef.current?.(next);
          return next;
        });
      }
      fetchDagStatus();
    };
    const onSessionChanged = () => {
      setRunningNodeId(null);
      setRunningPhase(null);
      setStoppingPhase(null);
      setPopoverNodeId(null);
      fetchDagStatus();
    };
    window.addEventListener('small-fling:dag-state-reset', onDagStateReset);
    window.addEventListener(SESSION_CHANGED_EVENT, onSessionChanged);
    return () => {
      window.removeEventListener('small-fling:dag-state-reset', onDagStateReset);
      window.removeEventListener(SESSION_CHANGED_EVENT, onSessionChanged);
    };
  }, [fetchDagStatus]);

  // Close init-progress-guard-modal on Escape
  useEffect(() => {
    if (!showInitProgressGuardModal) return;
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setShowInitProgressGuardModal(false);
    };
    window.addEventListener('keydown', handleEsc);
    return () => window.removeEventListener('keydown', handleEsc);
  }, [showInitProgressGuardModal]);

  // Close compact popover on outside click or Escape
  useEffect(() => {
    if (!popoverNodeId) return;
    const handleOutside = (e: MouseEvent) => {
      if (popoverRef.current && !popoverRef.current.contains(e.target as Node)) {
        setPopoverNodeId(null);
      }
    };
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setPopoverNodeId(null);
    };
    document.addEventListener('mousedown', handleOutside);
    window.addEventListener('keydown', handleEsc);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      window.removeEventListener('keydown', handleEsc);
    };
  }, [popoverNodeId]);

  const handleHoverNodeEnter = (nodeId: string, e: React.MouseEvent<HTMLElement>) => {
    if (hoverCloseTimerRef.current) {
      window.clearTimeout(hoverCloseTimerRef.current);
      hoverCloseTimerRef.current = null;
    }
    if (popoverNodeId === nodeId) {
      setHoverPreview(null);
      return;
    }
    const rect = e.currentTarget.getBoundingClientRect();
    const modalWidth = 284;
    const rawX = rect.left + rect.width / 2 - modalWidth / 2;
    const clampedX = Math.max(10, Math.min(window.innerWidth - modalWidth - 10, rawX));
    const y = Math.min(window.innerHeight - 200, rect.bottom + 6);
    setHoverPreview({ nodeId, x: clampedX, y });
  };

  const handleHoverNodeLeave = () => {
    if (hoverCloseTimerRef.current) window.clearTimeout(hoverCloseTimerRef.current);
    hoverCloseTimerRef.current = window.setTimeout(() => {
      setHoverPreview(null);
    }, 85);
  };

  useEffect(() => {
    const trCfg = dagStatus?.dag?.nodes?.troubleshoot_recovery?.config;
    if (trCfg && !isSavingTroubleshootCfg) {
      setTroubleshootCfg((prev) => ({
        ...prev,
        ...trCfg,
      }));
    }
  }, [dagStatus?.dag?.nodes?.troubleshoot_recovery?.config, isSavingTroubleshootCfg]);

  const handleClickStep = (nodeId: string, initialTab: DetailModalTab = 'details') => {
    setHoverPreview(null);
    onSelectNodeId?.(nodeId);
    setNodeActionFeedback('');
    setDetailTab(initialTab);
    setPopoverNodeId((prev) => (prev === nodeId ? null : nodeId));
  };

  const handleResetTeamsPinGuard = async () => {
    setIsResettingPinGuard(true);
    setNodeActionFeedback('Resetting Teams PIN (2992) lockout guard...');
    try {
      const res = await fetch(`${apiBase}/api/device/teams-pin-guard/reset`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reason: 'User verified Corporate Portal & reset PIN guard' }),
      });
      if (res.ok) {
        setNodeActionFeedback('✔ Teams PIN (2992) lockout guard reset (armed for 1 attempt)');
        await fetchDagStatus();
        onRefresh?.();
      } else {
        setNodeActionFeedback('⚠ Failed to reset PIN lockout guard');
      }
    } catch (e: any) {
      setNodeActionFeedback(`⚠ ${e.message}`);
    } finally {
      setIsResettingPinGuard(false);
    }
  };

  const handleSaveTroubleshootConfig = async (nextCfg: typeof troubleshootCfg) => {
    setTroubleshootCfg(nextCfg);
    setIsSavingTroubleshootCfg(true);
    try {
      const res = await fetch(`${apiBase}/api/dag/nodes/troubleshoot_recovery/config`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ config: nextCfg }),
      });
      if (res.ok) {
        setNodeActionFeedback('✔ Troubleshooting configuration saved');
        await fetchDagStatus();
      }
    } catch (e: any) {
      setNodeActionFeedback(`⚠ ${e.message}`);
    } finally {
      setIsSavingTroubleshootCfg(false);
    }
  };

  // Run single node in isolation
  const handleRunNodeIsolated = async (nodeId: string) => {
    setRunningNodeId(nodeId);
    setNodeActionFeedback(`Running ${nodeId}...`);
    try {
      const res = await fetch(`${apiBase}/api/dag/nodes/${encodeURIComponent(nodeId)}/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          project_id: activeProjectId,
          serial: activeDeviceSerial,
          isolated: true,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        setNodeActionFeedback(`✔ Completed ${nodeId}`);
        await fetchDagStatus();
        onRefresh?.();
      } else {
        setNodeActionFeedback(`⚠ ${data.detail || data.error || 'Execution error'}`);
      }
    } catch (e: any) {
      setNodeActionFeedback(`⚠ ${e.message}`);
    } finally {
      setRunningNodeId(null);
    }
  };

  const projCapturedMax = activeProject
    ? Math.max(activeProject.max_line || 0, activeProject.line_count || 0, activeProject.total_lines || 0)
    : undefined;
  const frontierBottomLine =
    projCapturedMax === 0 && (activeProject?.frame_count ?? 0) === 0
      ? 0
      : dagStatus?.loop_diagnosis?.frontier_line !== undefined
        ? dagStatus.loop_diagnosis.frontier_line
        : Math.max(
            dagStatus?.current_bottom_line || 0,
            dagStatus?.dag?.nodes?.frame_ocr?.bottom_line || 0
          );
  const autoResumeTopLine =
    frontierBottomLine <= 0
      ? 1
      : dagStatus?.loop_diagnosis?.next_expected_top_line !== undefined && dagStatus.loop_diagnosis.next_expected_top_line > 0
        ? dagStatus.loop_diagnosis.next_expected_top_line
        : frontierBottomLine + 1;

  const executePhaseRequest = async (groupCode: PipelineGroupCode, forceReset: boolean = false) => {
    setRunningPhase(groupCode);
    const groupName = GROUP_CODE_TO_ID[groupCode];
    try {
      await fetch(`${apiBase}/api/dag/groups/${groupName}/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          project_id: groupCode === 'G1' ? undefined : activeProjectId,
          serial: activeDeviceSerial,
          mode: groupCode === 'G1' ? 'scan_folder' : undefined,
          async_run: groupCode === 'G1' ? true : undefined,
          reopen_editor: groupCode === 'G1' ? false : undefined,
          reopen_target_part: groupCode === 'G1' ? false : undefined,
          handoff_to_init: groupCode === 'G1' ? true : undefined,
          handoff_to_capture: groupCode === 'G1' ? true : undefined,
          force_rescan: groupCode === 'G1' ? true : undefined,
          inspect_part_contents: groupCode === 'G1' ? true : undefined,
          force_reset: forceReset ? true : false,
          resume_from_line: groupCode === 'G3' && frontierBottomLine > 0 ? autoResumeTopLine : undefined,
        }),
      });
      await fetchDagStatus();
      onRefresh?.();
    } finally {
      setRunningPhase(null);
    }
  };

  // Run an entire pipeline group (G1..G5 or R Recovery)
  const handleRunPhase = async (groupCode: PipelineGroupCode) => {
    if (groupCode === 'G2' && frontierBottomLine > 0) {
      setShowInitProgressGuardModal(true);
      return;
    }
    await executePhaseRequest(groupCode, false);
  };

  // Stop a specific running pipeline group (G1..G5 or R Recovery)
  const handleStopPhase = async (groupCode: PipelineGroupCode) => {
    setStoppingPhase(groupCode);
    const groupName = GROUP_CODE_TO_ID[groupCode];
    try {
      await fetch(`${apiBase}/api/dag/groups/${encodeURIComponent(groupName)}/stop`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reason: `Stopped ${groupCode} from DAG ribbon` }),
      });
      if (runningPhase === groupCode) setRunningPhase(null);
      await fetchDagStatus();
      onRefresh?.();
    } catch (e) {
      console.error(`[FlowDag] Failed to stop group ${groupCode}:`, e);
    } finally {
      setStoppingPhase(null);
    }
  };

  // Toggle connector gate between any two DAG nodes
  const handleToggleConnectorByPair = async (fromNodeId: string, toNodeId: string, nextEnabled: boolean) => {
    const key = `${fromNodeId}->${toNodeId}`;
    setTogglingEdgeKey(key);
    try {
      await fetch(`${apiBase}/api/dag/connectors/toggle`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          from_node: fromNodeId,
          to_node: toNodeId,
          enabled: nextEnabled,
        }),
      });
      await fetchDagStatus();
    } catch {} finally {
      setTogglingEdgeKey(null);
    }
  };

  // Toggle outgoing edge / connector for a node
  const handleToggleOutgoingEdge = async (nodeId: string, edge: DagEdge) => {
    const nextEnabled = !(edge.enabled !== false);
    await handleToggleConnectorByPair(nodeId, edge.to, nextEnabled);
  };

  // Toggle semaphore gate
  const handleToggleSemaphore = async (semKey: 'semaphore_group2_to_3' | 'semaphore_group3_to_4') => {
    const currentVal = Boolean(dagStatus?.dag?.[semKey] ?? true);
    try {
      await fetch(`${apiBase}/api/dag/semaphore`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ [semKey]: !currentVal }),
      });
      await fetchDagStatus();
    } catch {}
  };

  // Save tuned parameters (lines_per_page, scroll_padding_lines, settle_delay_ms, headless_mode)
  const handleSaveNodeParams = async () => {
    setIsSavingParams(true);
    try {
      await fetch(`${apiBase}/api/dag/headless-mode`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ headless_mode: headlessMode }),
      });

      if (activeProjectId) {
        const stepSize = Math.max(1, linesPerPage + scrollPaddingLines);
        await fetch(`${apiBase}/api/projects/${encodeURIComponent(activeProjectId)}/device-settings`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            lines_per_page: Number(linesPerPage),
            step_size: stepSize,
            scroll_padding_lines: Number(scrollPaddingLines),
            arrow_count_init: stepSize * 2,
            arrow_count_step: stepSize,
            settle_delay_ms: Number(settleDelayMs),
          }),
        });
      }
      setNodeActionFeedback('✔ Parameters saved');
      await fetchDagStatus();
      onRefresh?.();
    } catch (e: any) {
      setNodeActionFeedback(`⚠ ${e.message}`);
    } finally {
      setIsSavingParams(false);
    }
  };

  // Attached self-healing quick actions inside node popover
  const handleSelfHealAction = async (action: 'autofix_viewport' | 'prepare_editor' | 'auto_heal_gt') => {
    setNodeActionFeedback('Running self-heal...');
    try {
      if (action === 'autofix_viewport') {
        await fetch(`${apiBase}/api/device/autofix-viewport`, { method: 'POST' });
        setNodeActionFeedback('✔ Viewport & IME healed');
      } else if (action === 'prepare_editor') {
        await fetch(`${apiBase}/api/device/kiosk/prepare-markdown-editor`, { method: 'POST' });
        setNodeActionFeedback('✔ Editor maximized + dark mode');
      } else if (action === 'auto_heal_gt' && activeProjectId) {
        await fetch(`${apiBase}/api/projects/${encodeURIComponent(activeProjectId)}/auto-heal-mismatches`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({}),
        });
        setNodeActionFeedback('✔ Mismatched lines re-OCRed');
      }
      onRefresh?.();
    } catch (e: any) {
      setNodeActionFeedback(`⚠ ${e.message}`);
    }
  };

  const [isResumingLoop, setIsResumingLoop] = useState<boolean>(false);
  const [isAbortingScan, setIsAbortingScan] = useState<boolean>(false);

  const handleResumeLoopFromBanner = async (healFirst = false) => {
    setIsResumingLoop(true);
    try {
      if (dagStatus?.loop_diagnosis?.loop_running) {
        await fetch(`${apiBase}/api/dag/loop/stop`, { method: 'POST' }).catch(() => {});
      }
      if (healFirst) {
        await fetch(`${apiBase}/api/device/autofix-viewport`, { method: 'POST' }).catch(() => {});
        await fetch(`${apiBase}/api/dag/auto-heal`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ serial: activeDeviceSerial, node_id: 'frame_acquire' }),
        }).catch(() => {});
      }
      await fetch(`${apiBase}/api/dag/loop/resume`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          project_id: activeProjectId,
          serial: activeDeviceSerial,
        }),
      });
      await fetchDagStatus();
      onRefresh?.();
    } catch {} finally {
      setIsResumingLoop(false);
    }
  };

  const handleAbortScanFromBanner = async (detachProject: boolean = true) => {
    setIsAbortingScan(true);
    try {
      await fetch(`${apiBase}/api/dag/abort-scan`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          detach_project: detachProject,
          reason: 'Scan aborted by user from Loop Halted banner',
        }),
      });
      setRunningNodeId(null);
      setRunningPhase(null);
      await fetchDagStatus();
      onRefresh?.();
    } catch (e) {
      console.error('[FlowDag] Failed to abort scan:', e);
    } finally {
      setIsAbortingScan(false);
    }
  };

  const getStepStatus = (stepId: string) => {
    const meta = NODES_METADATA.find((n) => n.id === stepId);
    if (!meta || !dagStatus) {
      return {
        isRunning: false,
        isActive: false,
        isDone: false,
        isError: false,
        statusLabel: 'READY',
        metricLabel: '',
        telemetryInsight: null as string | null,
      };
    }
    const live = calculateNodeLiveStatus(
      stepId,
      dagStatus,
      runningNodeId,
      targetTotalLines
    );
    return live;
  };

  const edges: DagEdge[] = dagStatus?.dag?.edges || [];
  const activePopoverMeta = popoverNodeId
    ? NODES_METADATA.find((n) => n.id === popoverNodeId) || null
    : null;
  const activePopoverEdges = popoverNodeId
    ? edges.filter((e) => e.from === popoverNodeId)
    : [];

  const isEdgeConnected = (fromId: string, toId: string): boolean => {
    const found = edges.find((e) => e.from === fromId && e.to === toId);
    return found ? found.enabled !== false : true;
  };

  const loopDiag = dagStatus?.loop_diagnosis;
  const g3GateBlocked = dagStatus?.dag?.nodes?.verification_trigger?.status === 'error';
  const isProjectCompleted = Boolean(
    !g3GateBlocked &&
      loopDiag &&
      (loopDiag.is_complete ||
        loopDiag.status === 'COMPLETED' ||
        (loopDiag.target_total_lines > 0 && loopDiag.frontier_line >= loopDiag.target_total_lines))
  );
  const isLoopStalled = Boolean(
    loopDiag &&
      (loopDiag.is_stalled || loopDiag.status === 'STALLED')
  );
  const showAttentionBanner = Boolean(
    loopDiag &&
      loopDiag.status !== 'ABORTED' &&
      (isLoopStalled ||
        (!isProjectCompleted &&
          !loopDiag.loop_running &&
          (loopDiag.manual_attention_required ||
            loopDiag.headless_status === 'STOPPED' ||
            loopDiag.orchestration_status === 'PAUSED')))
  );

  // Extract live Phase III dual scores & remediation counts published by Nodes 10-12
  const phase3GroupState = dagStatus?.dag?.groups?.post_capture_analyzer;
  const phase3Scores: OcrAndCorrectionScores | null =
    phase3GroupState?.ocr_and_correction_scores ||
    dagStatus?.dag?.nodes?.sandbox_ide?.ocr_and_correction_scores ||
    dagStatus?.dag?.nodes?.ast_compiler_validator?.ocr_and_correction_scores ||
    dagStatus?.dag?.nodes?.markdown_tag_parser?.ocr_and_correction_scores ||
    null;

  const isG5Active =
    runningPhase === 'G5' ||
    ['markdown_tag_parser', 'ast_compiler_validator', 'sandbox_ide'].some(
      (id) => getStepStatus(id).isRunning || getStepStatus(id).isActive
    );
  const isG4Active =
    runningPhase === 'G4' ||
    ['batch_frames_ocr', 'local_ai_ocr', 'frame_ocr', 'file_marker_detect', 'document_assemble'].some(
      (id) => getStepStatus(id).isRunning || getStepStatus(id).isActive
    );
  const isG3Active =
    runningPhase === 'G3' ||
    Boolean(loopDiag?.loop_running) ||
    ['frame_acquire', 'part_gutter_align', 'part_wrap_align', 'part_gap_backtrack', 'arrow_down', 'verification_trigger'].some(
      (id) => getStepStatus(id).isRunning || getStepStatus(id).isActive
    );
  const isG2Active =
    runningPhase === 'G2' ||
    ['init_end', 'reset_home'].some((id) => getStepStatus(id).isRunning || getStepStatus(id).isActive);
  const isG1Active =
    runningPhase === 'G1' ||
    ['markdown_file_change', 'part_metadata_scan', 'map_position_verify', 'part_directory_structure', 'part_codescan_index'].some(
      (id) => getStepStatus(id).isRunning || getStepStatus(id).isActive
    );

  // Live Phase II active bundle page & CODESCAN_FILE_START details (always queryable during DAG 2 loop)
  const fileMarkerNodeState = dagStatus?.dag?.nodes?.file_marker_detect || {};
  const liveScanPage = fileMarkerNodeState.current_scan_page || dagStatus?.current_scan_page || null;
  const liveActiveFileMarker = fileMarkerNodeState.active_file_marker || dagStatus?.active_file_marker || null;
  const mfcNodeState = dagStatus?.dag?.nodes?.markdown_file_change || {};
  const partMetadataNodeState = dagStatus?.dag?.nodes?.part_metadata_scan || {};
  const mapPosVerifyNodeState = dagStatus?.dag?.nodes?.map_position_verify || {};
  const partDirStructNodeState = dagStatus?.dag?.nodes?.part_directory_structure || {};
  const partCodescanIdxNodeState = dagStatus?.dag?.nodes?.part_codescan_index || {};
  const mfcGroupState = dagStatus?.dag?.groups?.bundle_map_acquisition || dagStatus?.dag?.groups?.markdown_file_change || {};
  const g3GroupState = dagStatus?.dag?.groups?.part_capture_alignment || dagStatus?.dag?.groups?.capture_entire_markdown || {};
  const g3ExecutionMode = String(g3GroupState?.config?.execution_mode || 'decoupled_burst');
  const p0BundleMapSummary =
    mfcGroupState.bundle_map_summary ||
    partMetadataNodeState.bundle_map_summary ||
    mfcNodeState.bundle_map_summary ||
    partMetadataNodeState.bundle_totals ||
    mfcNodeState.bundle_totals ||
    null;

  // Build unified per-part P0 completion chip summary across Nodes 0b, 0c, and 0d
  const p0CompletedParts = React.useMemo(() => {
    const byPart = new Map<number, any>();
    const seedRows: any[] =
      Array.isArray(mfcGroupState.p0_parts_summary) && mfcGroupState.p0_parts_summary.length > 0
        ? mfcGroupState.p0_parts_summary
        : Array.isArray(partMetadataNodeState.p0_parts_summary) && partMetadataNodeState.p0_parts_summary.length > 0
        ? partMetadataNodeState.p0_parts_summary
        : Array.isArray(partMetadataNodeState.parts_metadata)
        ? partMetadataNodeState.parts_metadata
        : [];
    for (const r of seedRows) {
      const pno = Number(r?.part_number || 0);
      if (pno > 0) byPart.set(pno, { ...r });
    }
    const dsRows: any[] = Array.isArray(partDirStructNodeState.parts_directory_structure)
      ? partDirStructNodeState.parts_directory_structure
      : [];
    for (const ds of dsRows) {
      const pno = Number(ds?.part_number || 0);
      if (pno <= 0) continue;
      const cur = byPart.get(pno) || { part_number: pno, total_parts: ds.total_parts || partDirStructNodeState.total_parts || 1 };
      const existingDs = cur.directory_structure || {};
      const ranges =
        (Array.isArray(ds.file_ranges) && ds.file_ranges.length > 0 ? ds.file_ranges : null) ||
        (Array.isArray(cur.directory_structure_file_ranges) && cur.directory_structure_file_ranges.length > 0
          ? cur.directory_structure_file_ranges
          : null) ||
        (Array.isArray(existingDs.file_ranges) ? existingDs.file_ranges : []);
      byPart.set(pno, {
        ...cur,
        file_name: cur.file_name || ds.file_name || `Part ${pno}`,
        directory_structure: {
          ...existingDs,
          has_directory_structure: Boolean(ds.has_directory_structure || ds.dir_file_count > 0 || ranges.length > 0),
          file_count: Number(ds.dir_file_count ?? ranges.length ?? existingDs.file_count ?? 0),
          ranged_file_count: Number(ds.ranged_file_count ?? existingDs.ranged_file_count ?? 0),
          raw_tree: ds.raw_tree || existingDs.raw_tree || '',
          file_ranges: ranges,
          verification_status: ds.verification_status || existingDs.verification_status || (ds.count_matched ? 'matched' : ds.status),
          match_pct: ds.match_pct ?? existingDs.match_pct,
        },
        dir_tree_status: cur.dir_tree_status || ds.verification_status || (ds.count_matched ? 'matched' : ds.status),
        dir_tree_match_pct: cur.dir_tree_match_pct ?? ds.match_pct,
      });
    }
    const idxRows: any[] = Array.isArray(partCodescanIdxNodeState.parts_index_summary)
      ? partCodescanIdxNodeState.parts_index_summary
      : [];
    for (const ix of idxRows) {
      const pno = Number(ix?.part_number || 0);
      if (pno <= 0) continue;
      const cur = byPart.get(pno) || { part_number: pno, total_parts: ix.total_parts || partCodescanIdxNodeState.total_parts || 1 };
      const p0v = ix.p0_verification || cur.p0_verification || {};
      const entries: CodescanIndexEntry[] =
        (Array.isArray(ix.entries) && ix.entries.length > 0 ? ix.entries : null) ||
        (Array.isArray(cur.codescan_index) && cur.codescan_index.length > 0 ? cur.codescan_index : null) ||
        [];
      byPart.set(pno, {
        ...cur,
        file_name: cur.file_name || ix.file_name || `Part ${pno}`,
        codescan_index: entries,
        codescan_index_count: Number(ix.codescan_index_count ?? entries.length ?? cur.codescan_index_count ?? 0),
        codescan_index_end_line: Number(ix.codescan_index_end_line ?? cur.codescan_index_end_line ?? 0),
        map_frames_captured: Number(ix.map_frames_captured ?? cur.map_frames_captured ?? p0v.map_frames_captured ?? 0),
        p0_verification: p0v,
        overall_p0_status: ix.overall_p0_status || p0v.overall_status || cur.overall_p0_status || ix.correlation_status,
        header_status: ix.header_status || p0v.header_status || cur.header_status,
        header_match_pct: ix.header_match_pct ?? p0v.header_match_pct ?? cur.header_match_pct,
        dir_tree_status: ix.dir_tree_status || p0v.dir_tree_status || cur.dir_tree_status,
        dir_tree_match_pct: ix.dir_tree_match_pct ?? p0v.dir_tree_match_pct ?? cur.dir_tree_match_pct,
        codescan_index_status: ix.codescan_index_status || p0v.codescan_index_status || cur.codescan_index_status || ix.correlation_status,
        codescan_index_match_pct: ix.codescan_index_match_pct ?? p0v.codescan_index_match_pct ?? cur.codescan_index_match_pct,
        stop_gate_triggered: Boolean(ix.stop_gate_triggered ?? cur.stop_gate_triggered),
      });
    }
    return Array.from(byPart.values()).sort((a, b) => Number(a.part_number || 0) - Number(b.part_number || 0));
  }, [mfcGroupState, partMetadataNodeState, partDirStructNodeState, partCodescanIdxNodeState]);

  const isPhase0Completed =
    !isG1Active &&
    p0CompletedParts.length > 0 &&
    (mfcGroupState.status === 'completed' ||
      mfcGroupState.status === 'warning' ||
      partMetadataNodeState.status === 'completed' ||
      partCodescanIdxNodeState.status === 'completed');
  const troubleshootNodeState = dagStatus?.dag?.nodes?.troubleshoot_recovery || dagStatus?.troubleshooting || {};
  const teamsPinGuard = troubleshootNodeState.teams_pin_guard || dagStatus?.teams_pin_guard || null;
  const troubleshootSteps: TroubleshootingStepState[] = Array.isArray(troubleshootNodeState.steps)
    ? troubleshootNodeState.steps
    : [
        { id: 'check_tracking_signal', step: 1, label: 'Line & Content Tracking Check', status: 'pending', detail: '' },
        { id: 'inspect_phone_and_desktop_auth', step: 2, label: 'Phone & Desktop Corporate Portal Audit', status: 'pending', detail: '' },
        { id: 'teams_pin_single_attempt_guarded', step: 3, label: 'Guarded Teams PIN (2992) & Lockout Breaker', status: 'pending', detail: '' },
        { id: 'restore_editor_surface', step: 4, label: 'Restore Editor Window & Visual Modes', status: 'pending', detail: '' },
        { id: 'reacquire_line_or_content_tracking', step: 5, label: 'Re-Verify Tracking & Align Frontier', status: 'pending', detail: '' },
      ];
  const isTroubleshootLockout = Boolean(troubleshootNodeState.lockout_protected || teamsPinGuard?.locked);
  const isTroubleshootActive =
    runningPhase === 'R' ||
    runningNodeId === 'troubleshoot_recovery' ||
    getStepStatus('troubleshoot_recovery').isRunning ||
    getStepStatus('troubleshoot_recovery').isActive;

  const g1ToG2Linked = isEdgeConnected('markdown_file_change', 'init_end');
  const g2ToG3Linked = isEdgeConnected('reset_home', 'frame_acquire');
  const g3ToG4Linked = isEdgeConnected('verification_trigger', 'batch_frames_ocr');
  const g4ToG5Linked = isEdgeConnected('document_assemble', 'markdown_tag_parser');
  const g3ToRecoveryLinked = isEdgeConnected('frame_acquire', 'troubleshoot_recovery');

  const handleRunPhase3AndOpenDiff = async () => {
    await executePhaseRequest('G5', false);
    onOpenAnalyzerSurface?.('diff');
  };

  const isGroupRunning = (groupCode: PipelineGroupCode): boolean => {
    const groupId = GROUP_CODE_TO_ID[groupCode];
    if (runningPhase === groupCode) return true;
    if (Array.isArray(dagStatus?.running_group_codes) && dagStatus.running_group_codes.includes(groupCode)) return true;
    if (Array.isArray(dagStatus?.running_groups) && dagStatus.running_groups.includes(groupId)) return true;
    if (groupCode === 'G1' && (isG1Active || Boolean(dagStatus?.p0_running))) return true;
    if (groupCode === 'G3' && Boolean(dagStatus?.capture_loop_running)) return true;
    if (groupCode === 'R' && isTroubleshootActive) return true;
    const grpObj = dagStatus?.dag?.groups?.[groupId];
    if (grpObj && (grpObj.status === 'active' || grpObj.status === 'running')) return true;
    const stepsForGroup = RIBBON_STEPS.filter((s) => s.groupCode === groupCode);
    return stepsForGroup.some((s) => {
      const st = getStepStatus(s.id);
      return runningNodeId === s.id || st.isRunning || st.isActive;
    });
  };

  const renderPhaseGroup = (
    groupCode: Exclude<PipelineGroupCode, 'R'>,
    phaseTitle: string,
    phaseAccent: string
  ) => {
    const steps = RIBBON_STEPS.filter((s) => s.groupCode === groupCode);
    const groupId = GROUP_CODE_TO_ID[groupCode];
    const groupRunning = isGroupRunning(groupCode);
    const isAnalyzerReady = groupCode === 'G5' && (isProjectCompleted || Boolean(phase3Scores));
    const legacyPhaseClass =
      groupCode === 'G1' ? 'dag-phase-0' : groupCode === 'G2' ? 'dag-phase-1' : groupCode === 'G3' || groupCode === 'G4' ? 'dag-phase-2' : 'dag-phase-3';
    return (
      <div
        className={`dag-ribbon-phase-group compact ${legacyPhaseClass} dag-group-${groupCode.toLowerCase()} ${isAnalyzerReady ? 'phase3-handoff-ready' : ''}`}
        key={groupCode}
        data-testid={`dag-group-${groupCode}`}
        data-group-id={groupId}
        style={{ '--phase-accent': phaseAccent } as React.CSSProperties}
      >
        <div className="dag-ribbon-phase-header compact">
          <span className="dag-phase-dot" style={{ background: phaseAccent, color: phaseAccent }} />
          <span className="dag-phase-title">{phaseTitle}</span>
          {groupCode === 'G1' && (Number(partMetadataNodeState.map_frames_captured || partCodescanIdxNodeState.map_frames_captured || 0) > 0 || partCodescanIdxNodeState.stop_gate_active || partMetadataNodeState.map_file_name) && (
            <span
              className="dag-phase-telemetry-chip cyan"
              data-testid="dag-phase0-map-chip"
              title={
                partCodescanIdxNodeState.last_stop_gate_reason ||
                `Hydrated ${partCodescanIdxNodeState.indexed_parts_count || 0}/${partCodescanIdxNodeState.total_parts || 1} part(s) from ${partMetadataNodeState.map_file_name || partCodescanIdxNodeState.map_file_name || '_map.md'} (${partMetadataNodeState.map_frames_captured || partCodescanIdxNodeState.map_frames_captured || 0} map frame(s), stopped at CODESCAN_MAP_END)`
              }
            >
              {Number(partMetadataNodeState.map_frames_captured || partCodescanIdxNodeState.map_frames_captured || 0)}F
              {partCodescanIdxNodeState.stop_gate_active ? ' · MAP_END✔' : ''}
            </span>
          )}
          {groupCode === 'G1' && isPhase0Completed && (
            <button
              type="button"
              className="dag-phase-mini-link-btn"
              data-testid="toggle-p0-chips-panel-btn"
              onClick={() => setP0ChipsPanelOpen(prev => !prev)}
              title={p0ChipsPanelOpen ? 'Hide G1 Bundle Map Summary' : 'Show G1 Bundle Map Summary'}
            >
              {p0ChipsPanelOpen ? <ChevronDown size={9} /> : <ChevronRight size={9} />}
              <span>Map Summary ({p0CompletedParts.length})</span>
            </button>
          )}
          {groupCode === 'G3' && (
            <span
              className={`dag-phase-telemetry-chip ${g3ExecutionMode === 'decoupled_burst' ? 'emerald' : 'amber'}`}
              data-testid="g3-execution-mode-chip"
              title={
                g3ExecutionMode === 'decoupled_burst'
                  ? 'Decoupled Burst Capture active: captures all 0-gap PNGs fast (~1.5s/pg) before G4 parallel OCR'
                  : 'Legacy Coupled Per-Page OCR mode active (configurable in G3 SQL settings)'
              }
            >
              {g3ExecutionMode === 'decoupled_burst' ? 'FAST BURST' : 'COUPLED'}
            </span>
          )}
          {groupCode === 'G3' && frontierBottomLine > 0 && (
            <span
              className="dag-phase-telemetry-chip emerald"
              title={`Last captured frame ended at Line ${frontierBottomLine.toLocaleString()} • Next capture starts at Line ${autoResumeTopLine.toLocaleString()} on top`}
            >
              Ln {autoResumeTopLine.toLocaleString()}
            </span>
          )}
          {groupCode === 'G4' && (liveActiveFileMarker || liveScanPage) && (
            <button
              type="button"
              className="dag-phase-mini-link-btn"
              data-testid="live-file-marker-chip"
              onClick={() => handleClickStep('file_marker_detect')}
              title={
                liveActiveFileMarker
                  ? `Part ${liveScanPage?.part_number ?? liveActiveFileMarker.part_number ?? 1}/${liveScanPage?.total_parts ?? liveActiveFileMarker.total_parts ?? 1} · Pg ${liveScanPage?.page_index ?? liveActiveFileMarker.page_index ?? 1}\npath: ${liveActiveFileMarker.path}\n(Click to inspect Verify File Type node)`
                  : `Part ${liveScanPage?.part_number ?? 1}/${liveScanPage?.total_parts ?? 1} · Pg ${liveScanPage?.page_index ?? 1}`
              }
              style={{ maxWidth: '150px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}
            >
              <span>
                {liveScanPage ? `P${liveScanPage.part_number}/${liveScanPage.total_parts}·Pg${liveScanPage.page_index}` : ''}
                {liveActiveFileMarker ? ` · ${liveActiveFileMarker.short_name || liveActiveFileMarker.path}` : ''}
              </span>
            </button>
          )}
          {groupCode === 'G5' && phase3Scores && (
            <div className="dag-phase3-score-strip" data-testid="dag-phase3-score-strip">
              <span className="dag-phase-telemetry-chip cyan">
                {phase3Scores.raw_ocr_score_pct.toFixed(0)}%
              </span>
              <span className="dag-phase-telemetry-chip emerald">
                →{phase3Scores.correction_score_pct.toFixed(0)}%
              </span>
              {onOpenAnalyzerSurface && (
                <button
                  type="button"
                  className="dag-phase-mini-link-btn"
                  onClick={() => onOpenAnalyzerSurface('diff')}
                  title="Open OCR Diff View & Dual Scoring Breakdown"
                >
                  <GitCompare size={9} />
                  <span>Δ{phase3Scores.counts?.total_fixes_applied ?? 0}</span>
                </button>
              )}
            </div>
          )}
          <button
            type="button"
            className="dag-phase-run-btn"
            data-testid={`dag-group-config-btn-${groupCode}`}
            onClick={() => setGroupConfigModal({ groupId, code: groupCode, title: phaseTitle })}
            title={`Configure dynamic SQL parameters for ${phaseTitle}`}
          >
            <Sliders size={8} />
          </button>
          {groupRunning ? (
            <button
              type="button"
              className="dag-phase-stop-btn"
              data-testid={`dag-group-stop-btn-${groupCode}`}
              onClick={() => void handleStopPhase(groupCode)}
              disabled={stoppingPhase === groupCode}
              title={`Stop ${phaseTitle}`}
              aria-label={`Stop ${phaseTitle}`}
            >
              {stoppingPhase === groupCode ? <RotateCw size={8} className="spin" /> : <Square size={8} fill="currentColor" />}
            </button>
          ) : (
            <button
              type="button"
              className="dag-phase-run-btn"
              data-testid={`dag-group-run-btn-${groupCode}`}
              onClick={() => handleRunPhase(groupCode)}
              title={
                groupCode === 'G3' && frontierBottomLine > 0
                  ? `Auto-Resume G3 Fast Capture at Line ${autoResumeTopLine.toLocaleString()}`
                  : `Run all nodes in ${phaseTitle}`
              }
            >
              <Play size={8} />
            </button>
          )}
        </div>
        <div className="dag-ribbon-steps-row compact">
          {steps.map((step, idx) => {
            const st = getStepStatus(step.id);
            const meta = NODES_METADATA.find((n) => n.id === step.id);
            const isSelected = popoverNodeId === step.id || selectedNodeId === step.id;
            const isRunning = runningNodeId === step.id || st.isRunning || st.isActive;
            const nextStep = steps[idx + 1];
            const intraConnected = nextStep ? isEdgeConnected(step.id, nextStep.id) : true;

            return (
              <React.Fragment key={step.id}>
                <button
                  type="button"
                  className={`dag-ribbon-node-pill compact ${isSelected ? 'selected' : ''} ${
                    isRunning ? 'running heat-lamp-active' : ''
                  } ${st.isError ? 'error' : st.isDone ? 'done' : ''}`}
                  onClick={() => handleClickStep(step.id)}
                  onMouseEnter={(e) => handleHoverNodeEnter(step.id, e)}
                  onMouseLeave={handleHoverNodeLeave}
                  data-testid={`dag-ribbon-node-${step.id}`}
                  aria-label={`${step.label} (${isRunning ? 'Active' : st.statusLabel || 'Idle'})`}
                >
                  <span
                    className="dag-node-step-badge compact"
                    style={
                      !isRunning && !st.isDone && !st.isError && meta?.accentColor
                        ? {
                            borderColor: `${meta.accentColor}55`,
                            color: meta.accentColor,
                            background: `${meta.accentColor}1a`,
                          }
                        : undefined
                    }
                  >
                    {step.stepBadge || step.stepNum}
                  </span>
                  <span className="dag-node-step-name compact">{step.compactLabel}</span>
                  {isRunning ? (
                    <RotateCw size={9} className="spin" color="var(--color-warning)" style={{ flexShrink: 0 }} />
                  ) : st.isError ? (
                    <AlertTriangle size={9} color="var(--color-danger)" style={{ flexShrink: 0 }} />
                  ) : st.isDone ? (
                    <span className="dag-node-status-dot done" />
                  ) : (
                    <span className="dag-node-status-dot idle" />
                  )}
                </button>
                {idx < steps.length - 1 && nextStep && (
                  <button
                    type="button"
                    className={`dag-ribbon-connector compact ${!intraConnected ? 'disabled' : ''} ${
                      isRunning ? 'active-flow' : ''
                    }`}
                    onClick={() => handleToggleConnectorByPair(step.id, nextStep.id, !intraConnected)}
                    title={
                      intraConnected
                        ? `Connector [${step.id} ➔ ${nextStep.id}] LINKED. Click to sever.`
                        : `Connector [${step.id} ➔ ${nextStep.id}] SEVERED. Click to reconnect.`
                    }
                  >
                    <svg width="10" height="8" viewBox="0 0 10 8" style={{ overflow: 'visible' }}>
                      <path
                        d="M 0.5 4 L 6.5 4"
                        fill="none"
                        stroke={!intraConnected ? '#f87171' : isRunning ? '#eab308' : phaseAccent}
                        strokeWidth={isRunning ? 1.6 : 1.2}
                        strokeOpacity={!intraConnected ? 0.85 : isRunning ? 1 : 0.5}
                        strokeDasharray={!intraConnected ? '2 1.5' : 'none'}
                      />
                      <polygon
                        points="6.5,1.8 9.8,4 6.5,6.2"
                        fill={!intraConnected ? '#f87171' : isRunning ? '#eab308' : phaseAccent}
                        fillOpacity={!intraConnected ? 0.85 : isRunning ? 1 : 0.65}
                      />
                    </svg>
                  </button>
                )}
              </React.Fragment>
            );
          })}
        </div>
      </div>
    );
  };

  const renderTroubleshootingBranch = () => {
    const st = getStepStatus('troubleshoot_recovery');
    const isSelected = popoverNodeId === 'troubleshoot_recovery' || selectedNodeId === 'troubleshoot_recovery';
    const accent = isTroubleshootLockout || st.isError ? '#f87171' : st.isDone ? '#34d399' : '#f59e0b';
    return (
      <div
        className={`dag-ribbon-phase-group compact dag-phase-troubleshoot ${
          isTroubleshootLockout ? 'lockout-alert' : isTroubleshootActive ? 'active-healing' : ''
        }`}
        data-testid="dag-phase-troubleshoot"
        style={{ '--phase-accent': accent } as React.CSSProperties}
      >
        <div className="dag-ribbon-phase-header compact">
          <span className="dag-phase-dot" style={{ background: accent, color: accent }} />
          <span className="dag-phase-title" style={{ color: isTroubleshootLockout ? '#fca5a5' : '#fbbf24' }}>
            Recovery Detour
          </span>
          {isTroubleshootLockout ? (
            <span className="dag-phase-telemetry-chip danger" title="Teams PIN 2992 lockout protection engaged — click node T to inspect or reset">
              PIN GUARD
            </span>
          ) : (
            <span className="dag-phase-telemetry-chip amber" title="Auto-triggers when line-number or content tracking is lost">
              2992 SAFE
            </span>
          )}
          <button
            type="button"
            className="dag-phase-run-btn"
            data-testid="dag-group-config-btn-R"
            onClick={() => setGroupConfigModal({ groupId: 'troubleshooting', code: 'R', title: 'R · Recovery Detour' })}
            title="Configure dynamic SQL parameters for R · Recovery Detour"
          >
            <Sliders size={8} />
          </button>
          {isGroupRunning('R') ? (
            <button
              type="button"
              className="dag-phase-stop-btn"
              data-testid="dag-group-stop-btn-R"
              onClick={() => void handleStopPhase('R')}
              disabled={stoppingPhase === 'R'}
              title="Stop Auth & Surface Recovery Detour (R)"
              aria-label="Stop Recovery Detour"
            >
              {stoppingPhase === 'R' ? <RotateCw size={8} className="spin" /> : <Square size={8} fill="currentColor" />}
            </button>
          ) : (
            <button
              type="button"
              className="dag-phase-run-btn"
              data-testid="dag-group-run-btn-R"
              onClick={() => handleRunPhase('R')}
              title="Run Auth & Surface Recovery Detour (R)"
            >
              <Wrench size={8} />
            </button>
          )}
        </div>
        <div className="dag-ribbon-steps-row compact">
          <button
            type="button"
            className={`dag-ribbon-node-pill compact troubleshoot-chip ${isSelected ? 'selected' : ''} ${
              isTroubleshootActive ? 'running heat-lamp-active' : ''
            } ${isTroubleshootLockout || st.isError ? 'error' : st.isDone ? 'done' : ''}`}
            onClick={() => handleClickStep('troubleshoot_recovery')}
            onMouseEnter={(e) => handleHoverNodeEnter('troubleshoot_recovery', e)}
            onMouseLeave={handleHoverNodeLeave}
            data-testid="dag-ribbon-node-troubleshoot_recovery"
            aria-label={`Auth & Surface Recovery (${st.statusLabel})`}
          >
            <span
              className="dag-node-step-badge compact"
              style={{
                borderColor: `${accent}66`,
                color: accent,
                background: `${accent}1f`,
              }}
            >
              R
            </span>
            <span className="dag-node-step-name compact">Recovery</span>
            {/* 5-step micro-progress indicator */}
            <span className="dag-troubleshoot-micro-dots" aria-hidden="true">
              {troubleshootSteps.slice(0, 5).map((ts) => (
                <span
                  key={ts.id}
                  className={`dag-ts-dot ${ts.status}`}
                />
              ))}
            </span>
            {isTroubleshootActive ? (
              <RotateCw size={9} className="spin" color="#f59e0b" />
            ) : isTroubleshootLockout ? (
              <ShieldAlert size={10} color="#f87171" />
            ) : st.isDone ? (
              <ShieldCheck size={10} color="#34d399" />
            ) : (
              <Wrench size={9} color="#f59e0b" />
            )}
          </button>
        </div>
      </div>
    );
  };

  const activeRunningStep = RIBBON_STEPS.find((s) => {
    const st = getStepStatus(s.id);
    return runningNodeId === s.id || st.isRunning || st.isActive;
  });

  return (
    <div
      className={
        variant === 'center_canvas'
          ? 'dag-center-canvas-shell'
          : `dag-pipeline-ribbon-wrapper ${isMinimized ? 'minimized' : ''}`
      }
      data-testid="interactive-dag-ribbon"
    >
      {variant === 'center_canvas' ? (
        <ComprehensiveDagCanvas
          dagStatus={dagStatus}
          activeProject={activeProject}
          targetTotalLines={targetTotalLines}
          frontierBottomLine={frontierBottomLine}
          selectedNodeId={popoverNodeId || selectedNodeId}
          runningNodeId={runningNodeId}
          runningPhase={runningPhase}
          stoppingPhase={stoppingPhase}
          togglingEdgeKey={togglingEdgeKey}
          groupFilter={groupFilter}
          onChangeGroupFilter={setGroupFilter}
          getStepStatus={getStepStatus}
          isGroupRunning={isGroupRunning}
          isEdgeConnected={isEdgeConnected}
          onClickNode={(nid) => handleClickStep(nid)}
          onRunGroup={(code) => { void handleRunPhase(code); }}
          onStopGroup={(code) => { void handleStopPhase(code); }}
          onOpenGroupConfig={(groupId, code, title) => setGroupConfigModal({ groupId, code, title })}
          onToggleConnector={(from, to, nextEnabled) => { void handleToggleConnectorByPair(from, to, nextEnabled); }}
          troubleshootSteps={troubleshootSteps}
          teamsPinGuard={teamsPinGuard}
          isTroubleshootLockout={isTroubleshootLockout}
          phase3Scores={phase3Scores}
          eventsLog={eventsLog}
          onOpenLiveViewport={onOpenLiveViewport}
          onOpenVerifiedLines={onOpenVerifiedLines}
          onOpenOcrInspector={onOpenOcrInspector}
          onOpenAnalyzerSurface={onOpenAnalyzerSurface}
          onOpenBundleMap={
            activeProject?.bundle_id && onOpenBundleMap
              ? () =>
                  onOpenBundleMap(
                    activeProject.bundle_id!,
                    activeProject.bundle_name || activeProject.name || activeProject.bundle_id!
                  )
              : undefined
          }
        />
      ) : isMinimized ? (
        <div className="dag-ribbon-collapsed-bar">
          <div className="dag-ribbon-collapsed-left">
            <span
              className="dag-phase-dot"
              style={{
                background: activeRunningStep
                  ? 'var(--color-warning)'
                  : isProjectCompleted
                  ? 'var(--color-primary)'
                  : 'var(--color-cyan)',
              }}
            />
            <span style={{ fontWeight: 700, color: 'var(--text-main)' }}>Pipeline DAG</span>
            <span style={{ color: 'var(--text-muted)' }}>
              {activeRunningStep
                ? `Active: ${activeRunningStep.label}`
                : isProjectCompleted
                ? 'Phase II Complete — 100% EOF'
                : frontierBottomLine > 0
                ? `Frontier Ln ${frontierBottomLine.toLocaleString()}${targetTotalLines > 0 ? ` / ${targetTotalLines.toLocaleString()}` : ''}`
                : 'Ready (5 Groups + Recovery · 21 Nodes)'}
            </span>
            {phase3Scores && (
              <span className="dag-phase-telemetry-chip emerald">
                OCR {phase3Scores.raw_ocr_score_pct.toFixed(1)}% → FIX {phase3Scores.correction_score_pct.toFixed(1)}%
              </span>
            )}
          </div>
          <div className="dag-ribbon-collapsed-right">
            {onToggleMinimize && (
              <button
                type="button"
                className="btn btn-sm btn-outline"
                onClick={onToggleMinimize}
                style={{ padding: '2px 8px', fontSize: '10.5px' }}
                title="Expand full 4-phase DAG pipeline ribbon"
              >
                <ChevronDown size={12} />
                <span>Expand DAG</span>
              </button>
            )}
          </div>
        </div>
      ) : (
        <div className="dag-ribbon-layout-shell">
          {/* Compact Group Scope Filter Rail (Clean Sequential G1..G5 + R) */}
          <div className="dag-group-scope-rail" data-testid="dag-group-scope-rail" title="Filter visible DAG groups or view full pipeline">
            {(
              [
                { id: 'all', label: 'All' },
                { id: 'G1', label: 'G1' },
                { id: 'G2', label: 'G2' },
                { id: 'G3', label: 'G3' },
                { id: 'G4', label: 'G4' },
                { id: 'R', label: 'R' },
                { id: 'G5', label: 'G5' },
              ] as Array<{ id: GroupScopeFilter; label: string }>
            ).map((g) => (
              <button
                key={g.id}
                type="button"
                className={`dag-group-scope-pill ${groupFilter === g.id ? 'active' : ''} ${
                  g.id === 'R' && isTroubleshootLockout ? 'alert' : ''
                }`}
                onClick={() => setGroupFilter(g.id)}
              >
                {g.label}
              </button>
            ))}
          </div>

          <div className="dag-pipeline-ribbon compact" style={{ flex: 1, minWidth: 0 }}>
            {(groupFilter === 'all' || groupFilter === 'G1') && renderPhaseGroup('G1', 'G1 · Bundle & Map', '#a78bfa')}
            {groupFilter === 'all' && (
              <SurfaceFlowConnector
                variant="phase-bridge"
                compact
                fromLabel="G1"
                toLabel="G2"
                isConnected={g1ToG2Linked}
                isActive={isG1Active || isG2Active}
                isToggling={togglingEdgeKey === 'markdown_file_change->init_end'}
                accentColor="#a78bfa"
                onClick={() => handleToggleConnectorByPair('markdown_file_change', 'init_end', !g1ToG2Linked)}
                testId="dag-bridge-g1-g2"
              />
            )}
            {(groupFilter === 'all' || groupFilter === 'G2') && renderPhaseGroup('G2', 'G2 · Init', '#60a5fa')}
            {groupFilter === 'all' && (
              <SurfaceFlowConnector
                variant="phase-bridge"
                compact
                fromLabel="G2"
                toLabel="G3"
                isConnected={g2ToG3Linked}
                isActive={isG2Active || isG3Active}
                isToggling={togglingEdgeKey === 'reset_home->frame_acquire'}
                accentColor="#34d399"
                onClick={() => handleToggleConnectorByPair('reset_home', 'frame_acquire', !g2ToG3Linked)}
                testId="dag-bridge-g2-g3"
              />
            )}
            {(groupFilter === 'all' || groupFilter === 'G3') && renderPhaseGroup('G3', 'G3 · Capture & Align', '#34d399')}
            {groupFilter === 'all' && (
              <SurfaceFlowConnector
                variant="phase-bridge"
                compact
                fromLabel="G3"
                toLabel="G4"
                isConnected={g3ToG4Linked}
                isActive={isG3Active || isG4Active}
                isToggling={togglingEdgeKey === 'verification_trigger->batch_frames_ocr'}
                accentColor="#22d3ee"
                title={
                  g3ToG4Linked
                    ? '0-Gap Capture ➔ Parallel OCR Handoff [G3 ➔ G4] LINKED. Click to sever.'
                    : '0-Gap Capture ➔ Parallel OCR Handoff [G3 ➔ G4] SEVERED. Click to reconnect.'
                }
                onClick={() => handleToggleConnectorByPair('verification_trigger', 'batch_frames_ocr', !g3ToG4Linked)}
                testId="dag-bridge-g3-g4"
              />
            )}
            {(groupFilter === 'all' || groupFilter === 'G4') && renderPhaseGroup('G4', 'G4 · OCR & Reproduce', '#22d3ee')}
            {groupFilter === 'all' && (
              <SurfaceFlowConnector
                variant="phase-bridge"
                compact
                fromLabel="G3"
                toLabel="R"
                isConnected={g3ToRecoveryLinked}
                isActive={isTroubleshootActive || isTroubleshootLockout}
                isToggling={togglingEdgeKey === 'frame_acquire->troubleshoot_recovery'}
                accentColor={isTroubleshootLockout ? '#f87171' : '#f59e0b'}
                title={
                  g3ToRecoveryLinked
                    ? 'Tracking-Loss Detour [G3 ➔ R] ARMED: Auto-triggers Auth & Surface Recovery (PIN 2992 guard) if tracking is lost. Click to disable.'
                    : 'Tracking-Loss Detour [G3 ➔ R] DISABLED. Click to arm automatic recovery.'
                }
                onClick={() => handleToggleConnectorByPair('frame_acquire', 'troubleshoot_recovery', !g3ToRecoveryLinked)}
                testId="dag-bridge-g3-r"
              />
            )}
            {(groupFilter === 'all' || groupFilter === 'R') && renderTroubleshootingBranch()}
            {groupFilter === 'all' && (
              <SurfaceFlowConnector
                variant="phase-bridge"
                compact
                fromLabel="G4"
                toLabel="G5"
                isConnected={g4ToG5Linked}
                isActive={isG5Active || (isProjectCompleted && g4ToG5Linked)}
                isToggling={togglingEdgeKey === 'document_assemble->markdown_tag_parser'}
                accentColor="#38bdf8"
                title={
                  g4ToG5Linked
                    ? 'G4 OCR & Reproduce ➔ G5 Analyzer Handoff LINKED. Click to sever.'
                    : 'G4 OCR & Reproduce ➔ G5 Analyzer Handoff SEVERED. Click to link.'
                }
                onClick={() =>
                  handleToggleConnectorByPair('document_assemble', 'markdown_tag_parser', !g4ToG5Linked)
                }
                secondaryActionLabel={
                  phase3Scores
                    ? `Δ${phase3Scores.counts?.total_fixes_applied ?? 0}`
                    : isProjectCompleted
                    ? 'Pre-Fix'
                    : undefined
                }
                secondaryActionTitle={
                  phase3Scores
                    ? `Open OCR Diff View (Raw OCR ${phase3Scores.raw_ocr_score_pct}% ➔ Corrected ${phase3Scores.correction_score_pct}%)`
                    : 'Run G5 Pre-Compile OCR Substitutions & Open Diff View'
                }
                onSecondaryAction={() => {
                  if (phase3Scores) {
                    onOpenAnalyzerSurface?.('diff');
                  } else {
                    handleRunPhase3AndOpenDiff();
                  }
                }}
                testId="dag-bridge-g4-g5"
              />
            )}
            {(groupFilter === 'all' || groupFilter === 'G5') && renderPhaseGroup('G5', 'G5 · Analyzer', '#38bdf8')}
          </div>
          {onToggleMinimize && (
            <button
              type="button"
              className="ui-icon-btn"
              onClick={onToggleMinimize}
              style={{ flexShrink: 0 }}
              title="Collapse DAG ribbon to a compact 1-line summary bar"
              aria-label="Collapse DAG ribbon"
            >
              <ChevronUp size={12} />
            </button>
          )}
        </div>
      )}

      {/* Phase 0 Completion Summary: Consolidated _map.md Capture, Stitched OCR & Hydrated Parts */}
      {variant !== 'center_canvas' && !isMinimized && isPhase0Completed && p0ChipsPanelOpen && (() => {
        const sumMapFileName = String(
          p0BundleMapSummary?.map_file_name ||
            partMetadataNodeState.map_file_name ||
            mfcNodeState.map_file_name ||
            partCodescanIdxNodeState.map_file_name ||
            (p0CompletedParts[0]?.map_file_name) ||
            `${activeProject?.bundle_name || 'Bundle'}_map.md`
        );
        const sumBundleId = String(
          p0BundleMapSummary?.bundle_id ||
            activeProject?.bundle_id ||
            p0CompletedParts[0]?.bundle_id ||
            ''
        );
        const sumBundleName = String(
          p0BundleMapSummary?.bundle_name ||
            activeProject?.bundle_name ||
            sumMapFileName.replace(/_map\.md$/i, '') ||
            'Bundle'
        );
        const sumMapFrames = Number(
          p0BundleMapSummary?.map_frames_captured ??
            partMetadataNodeState.map_frames_captured ??
            partCodescanIdxNodeState.map_frames_captured ??
            0
        );
        const sumStitchedLines = Number(
          p0BundleMapSummary?.stitched_lines_count ??
            partMetadataNodeState.stitched_lines_count ??
            0
        );
        const sumMapSizeKb = Number(
          p0BundleMapSummary?.map_size_kb ??
            partMetadataNodeState.map_size_kb ??
            0
        );
        const sumParseMode = String(
          p0BundleMapSummary?.parse_mode ||
            partMetadataNodeState.parse_mode ||
            'strict_json'
        );
        const sumStopGate = Boolean(
          p0BundleMapSummary?.stop_gate_triggered ??
            partMetadataNodeState.stop_gate_triggered ??
            partCodescanIdxNodeState.stop_gate_active
        );
        const sumMapEndLine = Number(
          p0BundleMapSummary?.map_end_line ??
            partMetadataNodeState.map_end_line ??
            partCodescanIdxNodeState.last_index_end_line ??
            0
        );
        const sumTotalFiles = Number(
          p0BundleMapSummary?.total_project_files ??
            mfcNodeState.total_project_files ??
            p0CompletedParts.reduce((a: number, p: any) => a + Number(p.files_in_part || p.codescan_index_count || 0), 0)
        );
        const sumTotalLines = Number(
          p0BundleMapSummary?.total_bundle_lines ??
            p0BundleMapSummary?.total_lines ??
            mfcNodeState.total_bundle_lines ??
            p0CompletedParts.reduce((a: number, p: any) => a + Number(p.declared_lines || 0), 0)
        );
        const sumTotalChars = Number(
          p0BundleMapSummary?.total_bundle_chars ??
            p0BundleMapSummary?.total_chars ??
            mfcNodeState.total_bundle_chars ??
            p0CompletedParts.reduce((a: number, p: any) => a + Number(p.declared_chars || 0), 0)
        );
        const sumTotalSizeKb = Number(
          p0BundleMapSummary?.total_bundle_size_kb ??
            mfcNodeState.total_bundle_size_kb ??
            p0CompletedParts.reduce((a: number, p: any) => a + Number(p.part_size_kb || 0), 0)
        );
        const sumAudit = p0BundleMapSummary?.audit || partMetadataNodeState.audit || null;
        const sumGapCount = Number(
          p0BundleMapSummary?.gap_count ??
            mapPosVerifyNodeState.gap_count ??
            sumAudit?.gap_count ??
            (Array.isArray(sumAudit?.missing_line_ranges) ? sumAudit.missing_line_ranges.length : 0)
        );
        const sumMissingLines = Number(
          p0BundleMapSummary?.missing_lines_count ??
            mapPosVerifyNodeState.missing_lines_count ??
            sumAudit?.missing_lines_count ??
            0
        );
        const sumRepositions = Number(
          p0BundleMapSummary?.reposition_count ??
            mapPosVerifyNodeState.reposition_count ??
            0
        );
        const sumTotalSizeLabel =
          sumTotalSizeKb >= 1024
            ? `${(sumTotalSizeKb / 1024).toFixed(2)} MB`
            : `${sumTotalSizeKb.toFixed(1)} KB`;

        const isMapIncompleteOrError =
          partMetadataNodeState.status === 'error' ||
          mfcGroupState?.status === 'error' ||
          sumGapCount > 0 ||
          sumMissingLines > 0 ||
          sumParseMode === 'partial_capture_error' ||
          sumParseMode === 'blocked_by_gaps' ||
          sumParseMode === 'partial_parts_recovery' ||
          sumParseMode === 'none' ||
          (sumAudit !== null && !sumAudit.passed) ||
          (!sumStopGate && sumMapFrames > 0) ||
          (sumTotalFiles === 0 && sumTotalLines === 0);

        return (
        <div className="p0-completion-chips-panel p0-map-summary-panel" data-testid="p0-completion-chips-panel">
          {/* Top Consolidated _map.md Hero Summary Strip */}
          <div className="p0-completion-chips-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
              <span className="p0-map-complete-title" data-testid="p0-map-summary-heading" style={isMapIncompleteOrError ? { color: '#fca5a5' } : undefined}>
                {isMapIncompleteOrError ? <ShieldAlert size={13} color="#f87171" /> : <Layers size={13} color="#f59e0b" />}
                <span className="sidebar-map-badge">MAP</span>
                <span>{isMapIncompleteOrError ? `G1 FAILED (D2/D3 BLOCKED) — ${sumMapFileName}` : `G1 COMPLETE — ${sumMapFileName}`}</span>
              </span>
              <span className="p0-map-stat-pill pill-amber">
                <Camera size={10} />
                <span>{sumMapFrames} Capture{sumMapFrames === 1 ? '' : 's'}</span>
              </span>
              <span
                className={`p0-map-stat-pill ${sumGapCount === 0 ? 'pill-emerald' : 'pill-crimson'}`}
                data-testid="p0-map-gap-count-pill"
                title={
                  sumGapCount === 0
                    ? `0 capture gaps verified before OCR${sumRepositions > 0 ? ` (${sumRepositions} auto-reposition${sumRepositions === 1 ? '' : 's'})` : ''}`
                    : `${sumGapCount} gap(s) totaling ${sumMissingLines.toLocaleString()} missing line(s) — gap count must be 0 before OCR!`
                }
              >
                <span>
                  {sumGapCount === 0
                    ? `Gaps: 0 ✔${sumRepositions > 0 ? ` (${sumRepositions} fix)` : ''}`
                    : `Gaps: ${sumGapCount} (${sumMissingLines.toLocaleString()}L) ⛔`}
                </span>
              </span>
              {sumStitchedLines > 0 && (
                <span className="p0-map-stat-pill pill-cyan">
                  <span>{sumStitchedLines.toLocaleString()} OCR Lines</span>
                </span>
              )}
              {sumMapSizeKb > 0 && (
                <span className="p0-map-stat-pill">
                  <span>Map: {sumMapSizeKb.toFixed(1)} KB</span>
                </span>
              )}
              <span className="p0-map-stat-pill pill-purple">
                <FileJson size={10} />
                <span>map.json ({sumParseMode})</span>
              </span>
              {sumStopGate && (
                <span className="p0-map-stat-pill pill-emerald">
                  <span>CODESCAN_MAP_END{sumMapEndLine > 0 ? ` L${sumMapEndLine}` : ' ✔'}</span>
                </span>
              )}
              {sumAudit && (
                <span
                  className={`p0-map-stat-pill ${sumAudit.passed ? 'pill-emerald' : 'pill-crimson'}`}
                  data-testid="p0-map-audit-pill"
                  title={
                    sumAudit.passed
                      ? `All ${sumAudit.checks_total} mathematical integrity checks passed — cleared for G2/G3`
                      : `G2/G3 BLOCKED: ${sumAudit.checks_passed}/${sumAudit.checks_total} checks passed (${sumAudit.missing_lines_count || 0} missing lines) — 100% _map.md capture & OCR accuracy required`
                  }
                >
                  {sumAudit.passed ? <ShieldCheck size={10} /> : <ShieldAlert size={10} />}
                  <span>
                    {sumAudit.passed
                      ? `100% VALID (${sumAudit.checks_passed}/${sumAudit.checks_total})`
                      : `AUDIT ${sumAudit.integrity_pct}% (${sumAudit.checks_passed}/${sumAudit.checks_total}) ⛔`}
                  </span>
                </span>
              )}
            </div>

            <div style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
              {onOpenBundleMap && sumBundleId && (
                <button
                  type="button"
                  className="p0-inspect-map-btn"
                  data-testid="p0-summary-inspect-map-btn"
                  onClick={() => onOpenBundleMap(sumBundleId, sumBundleName, sumMapFileName)}
                  title={`Open ${sumMapFileName} image captures, stitched OCR map, and recreated map.json`}
                >
                  <Layers size={11} />
                  <span>Inspect _map Captures &amp; map.json</span>
                </button>
              )}
              <button
                type="button"
                className="p0-dirtree-toggle-btn"
                onClick={() => setP0ChipsPanelOpen(false)}
                title="Collapse Phase 0 bundle map summary"
              >
                <ChevronUp size={10} />
                <span>Hide</span>
              </button>
            </div>
          </div>

          {/* Centralized Bundle Totals Bar (replaces legacy separate Header / DirTree / Index summaries) */}
          <div className="p0-map-totals-bar" data-testid="p0-map-totals-bar">
            <span>
              Parts: <strong>{p0CompletedParts.length}</strong>
            </span>
            <span>•</span>
            <span>
              Files: <strong style={{ color: '#38bdf8' }}>{sumTotalFiles.toLocaleString()}</strong>
            </span>
            <span>•</span>
            <span>
              Lines: <strong style={{ color: '#34d399' }}>{sumTotalLines.toLocaleString()} TLC</strong>
            </span>
            {sumTotalChars > 0 && (
              <>
                <span>•</span>
                <span>
                  Chars: <strong>{sumTotalChars.toLocaleString()}</strong>
                </span>
              </>
            )}
            {sumTotalSizeKb > 0 && (
              <>
                <span>•</span>
                <span>
                  Total Size: <strong style={{ color: '#c4b5fd' }}>{sumTotalSizeLabel}</strong>
                </span>
              </>
            )}
            <div className="p0-completion-legend" data-testid="p0-chips-color-legend" style={{ marginLeft: 'auto' }}>
              <span className="p0-legend-pill legend-green">100% Match</span>
              <span className="p0-legend-pill legend-orange">&lt;100% Partial</span>
              <span className="p0-legend-pill legend-red">Error</span>
              <span className="p0-legend-pill legend-grey">Pending</span>
            </div>
          </div>

          {/* Hydrated Parts Grid (from consolidated _map.md) */}
          <div className="p0-parts-chips-grid">
            {p0CompletedParts.map((pt: any) => {
              const pno = Number(pt.part_number || 1);
              const totalPts = Number(pt.total_parts || p0CompletedParts.length || 1);
              const dsObj = pt.directory_structure || {};
              const dsDirs: any[] = Array.isArray(dsObj.directories) ? dsObj.directories : [];
              const idxEntries: CodescanIndexEntry[] = Array.isArray(pt.codescan_index) ? pt.codescan_index : [];
              const overallStatus = normalizeChipStatus(
                pt.overall_p0_status ||
                  pt.p0_verification?.overall_status ||
                  pt.codescan_index_status ||
                  pt.header_status ||
                  'undetermined'
              );
              const isFilesOpen = expandedP0TreeParts.has(pno);
              const filesCount = Number(pt.files_in_part || idxEntries.length || pt.codescan_index_count || 0);
              const declLines = Number(pt.declared_lines || 0);
              const declChars = Number(pt.declared_chars || 0);
              const expMdLines = Number(pt.expected_markdown_lines || 0);
              const sizeLabel =
                pt.part_size_label ||
                (Number(pt.part_size_kb || 0) >= 1024
                  ? `${(Number(pt.part_size_kb) / 1024).toFixed(2)} MB`
                  : `${Number(pt.part_size_kb || 0).toFixed(1)} KB`);
              const statusBadgeText =
                overallStatus === 'matched'
                  ? '100% MATCH'
                  : overallStatus === 'partial'
                  ? 'PARTIAL'
                  : overallStatus === 'error' || overallStatus === 'mismatch'
                  ? 'ERROR'
                  : 'MAPPED';

              return (
                <div
                  key={`p0_part_summary_${pno}`}
                  className={`p0-part-summary-card status-${overallStatus}`}
                  data-testid={`p0-part-chip-card-${pno}`}
                  data-verification-status={overallStatus}
                >
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px' }}>
                    <span
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '5px',
                        fontSize: '10.5px',
                        fontWeight: 800,
                        fontFamily: 'var(--font-mono)',
                        color: '#f0f6fc',
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap',
                      }}
                      title={pt.file_name}
                    >
                      <FileText size={11} color="#a78bfa" style={{ flexShrink: 0 }} />
                      <span>{pt.file_name || `Part ${pno} of ${totalPts}`}</span>
                    </span>
                    <span className={`p0-part-status-pill status-${overallStatus}`}>
                      {statusBadgeText}
                    </span>
                  </div>

                  {/* Unified centralized attributes pill from _map.md */}
                  <div className="p0-section-attrs">
                    <span className="codescan-attr-pill">Part {pno}/{totalPts}</span>
                    <span className="codescan-attr-pill">Files: {filesCount}</span>
                    <span className="codescan-attr-pill">{declLines.toLocaleString()} L</span>
                    {declChars > 0 && <span className="codescan-attr-pill">{declChars.toLocaleString()} ch</span>}
                    <span className="codescan-attr-pill">{sizeLabel}</span>
                    {expMdLines > 0 && <span className="codescan-attr-pill">EOF L{expMdLines.toLocaleString()}</span>}
                    {dsDirs.length > 0 && <span className="codescan-attr-pill">{dsDirs.length} dir{dsDirs.length === 1 ? '' : 's'}</span>}
                    {pt.tech_stack_folder && <span className="codescan-attr-pill">{pt.tech_stack_folder}</span>}
                  </div>

                  {/* Expandable mapped files list (hydrated directly from _map.md) */}
                  {idxEntries.length > 0 && (
                    <div className="p0-map-part-files-block">
                      <button
                        type="button"
                        className="p0-dirtree-toggle-btn"
                        data-testid={`p0-part-files-toggle-${pno}`}
                        onClick={() =>
                          setExpandedP0TreeParts(prev => {
                            const next = new Set(prev);
                            if (next.has(pno)) next.delete(pno);
                            else next.add(pno);
                            return next;
                          })
                        }
                      >
                        {isFilesOpen ? <ChevronDown size={10} /> : <ChevronRight size={10} />}
                        <span>
                          {isFilesOpen ? 'Hide' : 'Show'} Mapped Files ({idxEntries.length})
                        </span>
                      </button>

                      {isFilesOpen && (
                        <div className="p0-index-chips-list" style={{ marginTop: '4px' }}>
                          {idxEntries.map((entry: CodescanIndexEntry, eIdx: number) => {
                            const eStatus = resolveEntryChipStatus(entry);
                            return (
                              <div
                                key={`p0_idx_${pno}_${entry.file_number}_${entry.normalized_path || eIdx}`}
                                className={`sidebar-map-file-row compact status-${eStatus}`}
                                data-testid={`p0-index-file-chip-${pno}-${entry.file_number}`}
                                data-verification-status={eStatus}
                                data-full-path={entry.path}
                                title={`${entry.path} | #${entry.file_number} | L${entry.start_line}-L${entry.end_line} | ${entry.lines}L | ${entry.size}B`}
                              >
                                <div className="sidebar-map-file-row-main">
                                  <span className="sidebar-map-file-name">
                                    {entry.short_name || entry.normalized_path || entry.path}
                                  </span>
                                  {entry.dir_path && (
                                    <span className="sidebar-map-file-dir">{entry.dir_path}</span>
                                  )}
                                  <span className="sidebar-map-file-metrics">
                                    <span>L{entry.start_line}–{entry.end_line}</span>
                                    <span>{Number(entry.lines || 0).toLocaleString()}L</span>
                                    <span>{formatBytesUltraCompact(Number(entry.size || 0))}</span>
                                  </span>
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
        );
      })()}

      {/* Phase II Completed Post-Scan Handoff Panel -> Phase III (Generate Tree -> Pattern Fix-Up -> Compile & Image Root-Cause) */}
      {isProjectCompleted && loopDiag && !loopDiag.loop_running && (
        <div
          className="loop-completed-banner phase-handoff-card"
          data-testid="loop-completed-banner"
        >
          <div className="phase-handoff-left">
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
              <span className="phase-handoff-complete-badge">
                <Check size={12} />
                <span>PHASE II COMPLETE — 100% EOF</span>
              </span>
              <span className="phase-handoff-stats">
                {loopDiag.target_total_lines.toLocaleString()} lines • {loopDiag.captured_frames_count?.toLocaleString() || 0} frames
              </span>
            </div>

            {/* Compact Phase III workflow stepper */}
            <div className="phase-handoff-next-flow" data-testid="phase3-next-steps-strip">
              <span className="phase-handoff-next-lbl">PHASE III:</span>
              <span className={`phase-handoff-stage-pill ${phase3Scores ? 'done' : 'ready'}`}>
                1. VFS &amp; Attrs
              </span>
              <span className="phase-handoff-arrow">→</span>
              <span className={`phase-handoff-stage-pill ${phase3Scores && (phase3Scores.counts?.pre_compile_fixes ?? 0) > 0 ? 'done' : 'ready'}`}>
                2. Pattern Fix
                {phase3Scores ? ` (${(phase3Scores.counts?.pre_compile_fixes ?? 0).toLocaleString()})` : ''}
              </span>
              <span className="phase-handoff-arrow">→</span>
              <span className={`phase-handoff-stage-pill ${phase3Scores && (phase3Scores.counts?.remaining_compiler_errors ?? 1) === 0 ? 'done' : 'ready'}`}>
                3. Compile Heal
              </span>
            </div>
          </div>

          <div className="phase-handoff-actions">
            <button
              type="button"
              className="btn btn-sm btn-primary"
              onClick={handleRunPhase3AndOpenDiff}
              disabled={runningPhase === 3}
              data-testid="run-phase3-preflight-btn"
              style={{ padding: '4px 10px', fontSize: '11px' }}
              title="Run Phase III: Generate VFS files from stitched bundle markdown, compare CODESCAN size/lines/chars, apply OCR pattern fixes & image-backed compile heal"
            >
              {runningPhase === 3 ? <RotateCw size={11} className="spin" /> : <Sparkles size={11} />}
              <span>{runningPhase === 3 ? 'Running Phase III...' : phase3Scores ? 'Re-Run Phase III' : 'Execute Phase III'}</span>
            </button>
            {onOpenAnalyzerSurface && (
              <>
                <button
                  type="button"
                  className="btn btn-sm btn-outline"
                  onClick={() => onOpenAnalyzerSurface('bridge')}
                  data-testid="open-md-vfs-bridge-banner-btn"
                  style={{ padding: '4px 9px', fontSize: '11px' }}
                >
                  <Network size={11} />
                  <span>MD ↔ VFS Bridge</span>
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-outline"
                  onClick={() => onOpenAnalyzerSurface('diff')}
                  data-testid="open-ocr-diff-banner-btn"
                  style={{ padding: '4px 9px', fontSize: '11px' }}
                >
                  <GitCompare size={11} />
                  <span>OCR Diff &amp; Scores</span>
                </button>
              </>
            )}
          </div>
        </div>
      )}

      {/* Loop Stopped / Manual Attention Required Alert & One-Click Resume Banner */}
      {showAttentionBanner && loopDiag && (
        <div className="loop-attention-banner" data-testid="loop-attention-banner">
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flex: 1, minWidth: 0 }}>
            <AlertTriangle size={15} color="var(--color-danger)" style={{ flexShrink: 0 }} />
            <div style={{ display: 'flex', flexDirection: 'column', gap: '2px', minWidth: 0 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                <span className="ui-pill ui-pill-danger" style={{ fontSize: '10px' }}>
                  {isTroubleshootLockout
                    ? 'LOCKOUT PROTECTED — MANUAL AUTH CHECK'
                    : isLoopStalled
                    ? 'LOOP STALLED — NO PROGRESS'
                    : 'LOOP HALTED — AUTO-RESUME READY'}
                </span>
                <span style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-main)', fontFamily: 'var(--font-mono)' }}>
                  Frontier: Ln {loopDiag.frontier_line.toLocaleString()} / {loopDiag.target_total_lines.toLocaleString()} ({loopDiag.completion_percent}%) · Next: Ln {loopDiag.next_expected_top_line.toLocaleString()}
                </span>
              </div>
              <div
                style={{
                  fontSize: '11px',
                  color: 'var(--text-secondary)',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis',
                  whiteSpace: 'nowrap',
                }}
                title={loopDiag.halt_reason || loopDiag.recommended_action}
              >
                <strong style={{ color: 'var(--text-main)' }}>Diagnosis:</strong> {loopDiag.halt_reason || 'Capture loop paused before reaching target total lines.'}
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexShrink: 0 }}>
            <button
              type="button"
              className="btn btn-sm btn-outline"
              onClick={() => void handleAbortScanFromBanner(true)}
              disabled={isAbortingScan}
              data-testid="abort-scan-banner-btn"
              style={{
                padding: '4px 9px',
                fontSize: '11px',
                borderColor: 'rgba(239, 68, 68, 0.65)',
                background: 'rgba(239, 68, 68, 0.16)',
                color: '#fca5a5',
              }}
              title="Abort this halted scan and detach cleanly without modifying or deleting saved frames (safe to click + New afterward)"
            >
              <Square size={10} fill="currentColor" />
              <span>{isAbortingScan ? 'Aborting...' : 'Abort Scan'}</span>
            </button>
            <button
              type="button"
              className="btn btn-sm btn-outline"
              onClick={() => handleClickStep('troubleshoot_recovery', 'details')}
              style={{ padding: '4px 9px', fontSize: '11px', borderColor: 'rgba(245, 158, 11, 0.45)', color: '#fbbf24' }}
              title="Open Advanced Troubleshooting & Corporate Portal PIN 2992 Lockout Guard (Node T)"
            >
              <Wrench size={11} />
              <span>Troubleshoot (T)</span>
            </button>
            <button
              type="button"
              className="btn btn-sm btn-outline"
              onClick={() => handleResumeLoopFromBanner(true)}
              disabled={isResumingLoop}
              style={{ padding: '4px 9px', fontSize: '11px' }}
              title="Dismiss any top notification banners, heal soft keyboard/viewport, and resume capture loop"
            >
              <Sparkles size={11} />
              <span>Heal &amp; Resume</span>
            </button>
            <button
              type="button"
              className="btn btn-sm btn-primary"
              onClick={() => handleResumeLoopFromBanner(false)}
              disabled={isResumingLoop}
              data-testid="resume-capture-loop-btn"
              style={{ padding: '4px 10px', fontSize: '11px' }}
            >
              <Play size={11} />
              <span>{isResumingLoop ? 'Resuming...' : `Resume Capture Loop (Ln ${loopDiag.next_expected_top_line})`}</span>
            </button>
          </div>
        </div>
      )}

      {/* TIER 1: Small Floating Preview Modal on Mouse Over */}
      {hoverPreview && !popoverNodeId && (() => {
        const hMeta = NODES_METADATA.find((n) => n.id === hoverPreview.nodeId);
        if (!hMeta) return null;
        const hStatus = getStepStatus(hoverPreview.nodeId);
        const hNodeData = dagStatus?.dag?.nodes?.[hoverPreview.nodeId] || {};
        const hDuration = typeof hNodeData.duration_ms === 'number' ? hNodeData.duration_ms : null;
        const isHoverTr = hoverPreview.nodeId === 'troubleshoot_recovery';
        return (
          <div
            className="dag-node-hover-modal"
            data-testid={`dag-hover-modal-${hoverPreview.nodeId}`}
            style={{
              left: `${hoverPreview.x}px`,
              top: `${hoverPreview.y}px`,
              borderTopColor: hStatus.isError ? '#f87171' : hMeta.accentColor,
            }}
          >
            <div className="dag-hover-modal-head">
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px', minWidth: 0 }}>
                <span
                  className="dag-hover-step-pill"
                  style={{
                    background: `${hMeta.accentColor}22`,
                    color: hMeta.accentColor,
                    borderColor: `${hMeta.accentColor}55`,
                  }}
                >
                  {hMeta.step}
                </span>
                <span className="dag-hover-title">{hMeta.shortName}</span>
              </div>
              <span
                className={`dag-hover-status-pill ${
                  hStatus.isRunning ? 'active' : hStatus.isError ? 'error' : hStatus.isDone ? 'done' : 'idle'
                }`}
              >
                {hStatus.isRunning ? 'ACTIVE' : hStatus.statusLabel || 'READY'}
              </span>
            </div>

            <div className="dag-hover-metric-row">
              <span className="dag-hover-metric-val">
                {hStatus.metricLabel || hMeta.subhead}
              </span>
              {hDuration !== null && (
                <span className="dag-hover-duration">
                  <Clock size={9} />
                  {hDuration >= 1000 ? `${(hDuration / 1000).toFixed(1)}s` : `${hDuration}ms`}
                </span>
              )}
            </div>

            {isHoverTr && (
              <div className="dag-hover-troubleshoot-strip">
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px' }}>
                  <span style={{ fontSize: '9px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                    5-Step Pathway
                  </span>
                  <span
                    className={`dag-pin-guard-mini-badge ${isTroubleshootLockout ? 'locked' : 'armed'}`}
                  >
                    {isTroubleshootLockout
                      ? `LOCKED (${teamsPinGuard?.attempts_this_incident ?? 1}/1)`
                      : `PIN 2992 GUARD: ARMED (${teamsPinGuard?.attempts_this_incident ?? 0}/${teamsPinGuard?.max_auto_attempts ?? 1})`}
                  </span>
                </div>
                <div className="dag-hover-ts-steps">
                  {troubleshootSteps.map((ts) => (
                    <span key={ts.id} className={`dag-hover-ts-step ${ts.status}`}>
                      {ts.step}
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div className={`dag-hover-insight ${hStatus.isError ? 'error' : ''}`}>
              {(hNodeData.error || hStatus.telemetryInsight || hMeta.desc)}
            </div>

            <div className="dag-hover-footer">
              <span>Click for full details &amp; configuration</span>
              <ChevronRight size={10} />
            </div>
          </div>
        );
      })()}

      {/* TIER 2: Detailed Inspector & Configuration Modal on Click */}
      {popoverNodeId && activePopoverMeta && (() => {
        const activeLiveStatus = getStepStatus(popoverNodeId);
        const activeNodeData = dagStatus?.dag?.nodes?.[popoverNodeId] || {};
        const timings = activeNodeData.timings || null;
        const traceInsights: string[] = Array.isArray(activeNodeData.trace_insights) ? activeNodeData.trace_insights : [];
        return (
          <div
            className="dag-detail-modal-backdrop"
            onClick={() => setPopoverNodeId(null)}
          >
            <div
              ref={popoverRef}
              role="dialog"
              aria-modal="true"
              aria-label={activePopoverMeta.fullName}
              className="dag-node-detail-modal"
              data-testid={`dag-node-popover-${popoverNodeId}`}
              onClick={(e) => e.stopPropagation()}
              style={{ borderTopColor: activeLiveStatus.isError ? '#f87171' : activePopoverMeta.accentColor }}
            >
              {/* Modal Header */}
              <div className="dag-detail-modal-header">
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px', minWidth: 0 }}>
                  <span
                    className="dag-popover-step-badge"
                    style={{ background: activePopoverMeta.accentColor }}
                  >
                    Step {activePopoverMeta.step}
                  </span>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                      <span style={{ fontWeight: 700, fontSize: '13px', color: '#f0f6fc' }}>
                        {activePopoverMeta.fullName}
                      </span>
                      <span
                        className={`dag-hover-status-pill ${
                          activeLiveStatus.isRunning ? 'active' : activeLiveStatus.isError ? 'error' : activeLiveStatus.isDone ? 'done' : 'idle'
                        }`}
                      >
                        {activeLiveStatus.isRunning ? 'ACTIVE' : activeLiveStatus.statusLabel || 'READY'}
                      </span>
                    </div>
                    <div style={{ fontSize: '10.5px', color: '#8b949e', marginTop: '1px' }}>
                      {activePopoverMeta.subhead}
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  className="modal-close-btn"
                  onClick={() => setPopoverNodeId(null)}
                  aria-label="Close node modal"
                >
                  <X size={14} />
                </button>
              </div>

              {/* Tab Navigation */}
              <div className="dag-detail-modal-tabs">
                <button
                  type="button"
                  className={`dag-detail-tab-btn ${detailTab === 'details' ? 'active' : ''}`}
                  onClick={() => setDetailTab('details')}
                >
                  <Activity size={11} />
                  <span>Details &amp; Steps</span>
                </button>
                <button
                  type="button"
                  className={`dag-detail-tab-btn ${detailTab === 'config' ? 'active' : ''}`}
                  onClick={() => setDetailTab('config')}
                >
                  <Sliders size={11} />
                  <span>Configuration</span>
                </button>
                <button
                  type="button"
                  className={`dag-detail-tab-btn ${detailTab === 'connectors' ? 'active' : ''}`}
                  onClick={() => setDetailTab('connectors')}
                >
                  <Network size={11} />
                  <span>Connectors ({activePopoverEdges.length})</span>
                </button>
              </div>

              {/* Modal Body */}
              <div className="dag-detail-modal-body">
                {detailTab === 'details' && (
                  <>
                    <p style={{ fontSize: '11.5px', color: '#c9d1d9', margin: '0 0 10px', lineHeight: 1.45 }}>
                      {activePopoverMeta.desc}
                    </p>

                    {/* Live Status & Timing Metrics Strip */}
                    <div className="dag-detail-metrics-strip">
                      <div className="dag-detail-metric-cell">
                        <span className="dag-detail-metric-k">Live Metric</span>
                        <span className="dag-detail-metric-v" style={{ color: activeLiveStatus.isError ? '#fca5a5' : '#f0f6fc' }}>
                          {activeLiveStatus.metricLabel || activePopoverMeta.subhead}
                        </span>
                      </div>
                      <div className="dag-detail-metric-cell">
                        <span className="dag-detail-metric-k">Duration</span>
                        <span className="dag-detail-metric-v">
                          {typeof activeNodeData.duration_ms === 'number'
                            ? `${activeNodeData.duration_ms}ms`
                            : activeNodeData.started_at || 'Idle'}
                        </span>
                      </div>
                      <div className="dag-detail-metric-cell">
                        <span className="dag-detail-metric-k">Group</span>
                        <span className="dag-detail-metric-v" style={{ color: activePopoverMeta.accentColor }}>
                          {activePopoverMeta.group.replace(/_/g, ' ')}
                        </span>
                      </div>
                    </div>

                    {timings && (
                      <div className="dag-detail-timings-grid">
                        <div><span>TOTAL</span><strong>{timings.duration_ms ?? 0}ms</strong></div>
                        <div><span>PRECHECK</span><strong>{timings.precheck_ms ?? 0}ms</strong></div>
                        <div><span>ACTION</span><strong>{timings.action_ms ?? 0}ms</strong></div>
                        <div><span>HEALING</span><strong style={{ color: (timings.healing_ms || 0) > 0 ? '#fbbf24' : undefined }}>{timings.healing_ms ?? 0}ms</strong></div>
                      </div>
                    )}

                    {(activeNodeData.error || traceInsights.length > 0) && (
                      <div className="dag-detail-error-box">
                        <div style={{ display: 'flex', alignItems: 'center', gap: '5px', fontWeight: 700, color: '#fca5a5', marginBottom: '4px' }}>
                          <AlertTriangle size={12} />
                          <span>Diagnostic Alert</span>
                        </div>
                        {activeNodeData.error && (
                          <div style={{ fontSize: '11px', color: '#fecaca', lineHeight: 1.4 }}>{activeNodeData.error}</div>
                        )}
                        {traceInsights.slice(0, 3).map((ins, i) => (
                          <div key={i} style={{ fontSize: '10px', color: '#e2e8f0', fontFamily: 'var(--font-mono)', marginTop: '3px' }}>
                            • {ins}
                          </div>
                        ))}
                      </div>
                    )}

                    {/* Dedicated Inspector for Node T: 5-Step Troubleshooting Pathway & Teams PIN 2992 Lockout Guard */}
                    {popoverNodeId === 'troubleshoot_recovery' && (
                      <div className="dag-popover-section" data-testid="troubleshoot-inspector" style={{ marginBottom: '10px' }}>
                        {/* Teams PIN 2992 Lockout Circuit Breaker Card */}
                        <div className={`dag-pin-guard-card ${isTroubleshootLockout ? 'locked' : 'armed'}`}>
                          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px', flexWrap: 'wrap' }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '7px' }}>
                              {isTroubleshootLockout ? (
                                <ShieldAlert size={15} color="#f87171" />
                              ) : (
                                <ShieldCheck size={15} color="#34d399" />
                              )}
                              <div>
                                <div style={{ fontSize: '11.5px', fontWeight: 700, color: isTroubleshootLockout ? '#fca5a5' : '#6ee7b7' }}>
                                  Teams PIN (2992) Lockout Guard: {isTroubleshootLockout ? 'TRIPPED (NO AUTO-RETRY)' : 'ARMED (MAX 1 ATTEMPT)'}
                                </div>
                                <div style={{ fontSize: '10px', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)' }}>
                                  Attempts: {teamsPinGuard?.attempts_this_incident ?? 0}/{teamsPinGuard?.max_auto_attempts ?? 1}
                                  {' · '}Outcome: {teamsPinGuard?.last_outcome || 'idle'}
                                  {teamsPinGuard?.last_display_target ? ` · Display: ${teamsPinGuard.last_display_target}` : ''}
                                </div>
                              </div>
                            </div>
                            <button
                              type="button"
                              className={`btn btn-sm ${isTroubleshootLockout ? 'btn-primary' : 'btn-outline'}`}
                              onClick={handleResetTeamsPinGuard}
                              disabled={isResettingPinGuard}
                              data-testid="reset-teams-pin-guard-btn"
                              style={{ padding: '3px 9px', fontSize: '10.5px' }}
                              title="Reset lockout circuit breaker after manually verifying Corporate Portal on Phone Display #0"
                            >
                              <RotateCw size={10} className={isResettingPinGuard ? 'spin' : ''} />
                              <span>{isResettingPinGuard ? 'Resetting...' : 'Reset PIN Guard'}</span>
                            </button>
                          </div>
                          {teamsPinGuard?.failure_reason && (
                            <div style={{ marginTop: '6px', fontSize: '10.5px', color: '#fecaca', lineHeight: 1.35 }}>
                              {teamsPinGuard.failure_reason}
                            </div>
                          )}
                          <div style={{ marginTop: '6px', display: 'flex', gap: '10px', fontSize: '10px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', flexWrap: 'wrap' }}>
                            <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                              <Smartphone size={10} /> Display #0: OS Keyguard (1213) vs Corporate Portal PIN (2992)
                            </span>
                            <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                              <Monitor size={10} /> Desktop: Blank-White Auth vs Editor Gutter
                            </span>
                          </div>
                        </div>

                        {/* 5-Step Troubleshooting Pathway Stepper */}
                        <div className="dag-popover-section-title" style={{ marginTop: '10px', display: 'flex', justifyContent: 'space-between' }}>
                          <span>5-Step Troubleshooting &amp; Auth Recovery Pathway</span>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '9.5px', color: '#fbbf24' }}>
                            {troubleshootNodeState.trigger_source ? `Triggered by: ${troubleshootNodeState.trigger_source}` : 'Standby / Armed'}
                          </span>
                        </div>
                        <div className="dag-troubleshoot-steps-list" data-testid="troubleshoot-steps-list">
                          {troubleshootSteps.map((ts) => {
                            const isGood = ts.status === 'passed' || ts.status === 'healed';
                            const isBad = ts.status === 'blocked' || ts.status === 'failed';
                            const isRun = ts.status === 'running';
                            return (
                              <div key={ts.id} className={`dag-troubleshoot-step-row ${ts.status}`}>
                                <div className="dag-ts-step-icon">
                                  {isRun ? (
                                    <RotateCw size={12} className="spin" color="#f59e0b" />
                                  ) : isGood ? (
                                    <CheckCircle2 size={12} color="#34d399" />
                                  ) : isBad ? (
                                    <XCircle size={12} color="#f87171" />
                                  ) : (
                                    <Circle size={11} color="#64748b" />
                                  )}
                                </div>
                                <div style={{ flex: 1, minWidth: 0 }}>
                                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px' }}>
                                    <span style={{ fontSize: '11px', fontWeight: 700, color: '#f0f6fc' }}>
                                      {ts.step}. {ts.label}
                                    </span>
                                    <span className={`dag-ts-status-tag ${ts.status}`}>
                                      {ts.status.toUpperCase()}
                                      {ts.duration_ms ? ` · ${ts.duration_ms}ms` : ''}
                                    </span>
                                  </div>
                                  <div style={{ fontSize: '10px', color: isBad ? '#fecaca' : 'var(--text-secondary)', marginTop: '2px', lineHeight: 1.35 }}>
                                    {ts.detail || ts.description || 'Ready'}
                                  </div>
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}

                    {/* Dedicated Inspector for Node 0b: Consolidated Bundle Map Capture & Hydration (_map.md) */}
                    {popoverNodeId === 'part_metadata_scan' && (
                      <div className="dag-popover-section" data-testid="part-metadata-inspector" style={{ marginBottom: '10px' }}>
                        <div className="dag-popover-section-title" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                          <span>0b. Bundle Map Capture &amp; JSON Hydration (_map.md)</span>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '9.5px', color: '#c084fc' }}>
                            {partMetadataNodeState.verified_parts_count || 0}/{partMetadataNodeState.total_parts || 1} Hydrated
                            {Number(partMetadataNodeState.map_frames_captured || 0) > 0
                              ? ` · ${partMetadataNodeState.map_frames_captured}F Map`
                              : ''}
                            {Number(partMetadataNodeState.ocr_frames_total || 0) > 0
                              ? ` · OCR ${partMetadataNodeState.ocr_frames_processed || 0}/${partMetadataNodeState.ocr_frames_total}`
                              : ''}
                            {partMetadataNodeState.total_retries ? ` · ${partMetadataNodeState.total_retries} Retries` : ''}
                          </span>
                        </div>
                        {Array.isArray(partMetadataNodeState.parts_metadata) && partMetadataNodeState.parts_metadata.length > 0 ? (
                          <div style={{ maxHeight: '160px', overflowY: 'auto', border: '1px solid var(--border-color)', borderRadius: '6px', background: 'var(--bg-main)' }}>
                            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '10px', fontFamily: 'var(--font-mono)' }}>
                              <thead>
                                <tr style={{ borderBottom: '1px solid var(--border-color)', color: 'var(--text-muted)', textAlign: 'left' }}>
                                  <th style={{ padding: '4px 6px' }}>Part</th>
                                  <th style={{ padding: '4px 6px' }}>Files</th>
                                  <th style={{ padding: '4px 6px' }}>Size</th>
                                  <th style={{ padding: '4px 6px' }}>Lines</th>
                                  <th style={{ padding: '4px 6px' }}>Chars</th>
                                  <th style={{ padding: '4px 6px' }}>EOF</th>
                                </tr>
                              </thead>
                              <tbody>
                                {partMetadataNodeState.parts_metadata.map((pt: any) => (
                                  <tr key={`pm_row_${pt.part_number}`} style={{ borderBottom: '1px solid rgba(255,255,255,0.04)' }}>
                                    <td style={{ padding: '4px 6px', color: pt.header_verified ? '#00ff9d' : '#e3b341', fontWeight: 700 }}>
                                      {pt.part_label || `${pt.part_number} of ${pt.total_parts || '?'}`}
                                    </td>
                                    <td style={{ padding: '4px 6px', color: '#f0f6fc' }}>{pt.files_in_part ?? 0}</td>
                                    <td style={{ padding: '4px 6px', color: '#c9d1d9' }}>{pt.part_size_label || `${pt.part_size_kb ?? 0} KB`}</td>
                                    <td style={{ padding: '4px 6px', color: '#58a6ff' }}>{Number(pt.declared_lines || 0).toLocaleString()}</td>
                                    <td style={{ padding: '4px 6px', color: '#8b949e' }}>{Number(pt.declared_chars || 0).toLocaleString()}</td>
                                    <td style={{ padding: '4px 6px', color: '#22d3ee' }}>
                                      {pt.expected_markdown_lines ? `L${Number(pt.expected_markdown_lines).toLocaleString()}` : '—'}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        ) : (
                          <div style={{ fontSize: '10.5px', color: 'var(--text-muted)', padding: '6px 8px', background: 'var(--bg-main)', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
                            {partMetadataNodeState.skipped
                              ? 'Bundle map capture skipped for this run.'
                              : 'Run Phase 0 (Bundle & Map Detect) to capture and stitch consolidated `_map.md` once and recreate `map.json` for every part.'}
                          </div>
                        )}
                      </div>
                    )}

                    {/* Dedicated Inspector for Node 0c: Map directoryStructure Hydration */}
                    {popoverNodeId === 'part_directory_structure' && (
                      <div className="dag-popover-section" data-testid="part-directory-structure-inspector" style={{ marginBottom: '10px' }}>
                        <div className="dag-popover-section-title" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                          <span>0c. Map Directory Structure (from _map.md)</span>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '9.5px', color: '#a855f7' }}>
                            {partDirStructNodeState.parts_processed_count || 0}/{partDirStructNodeState.total_parts || 1} Parts ·{' '}
                            {partDirStructNodeState.total_directory_files || 0} Files
                          </span>
                        </div>
                        {Array.isArray(partDirStructNodeState.parts_directory_structure) && partDirStructNodeState.parts_directory_structure.length > 0 ? (
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                            <div style={{ maxHeight: '110px', overflowY: 'auto', border: '1px solid var(--border-color)', borderRadius: '6px', background: 'var(--bg-main)' }}>
                              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '10px', fontFamily: 'var(--font-mono)' }}>
                                <thead>
                                  <tr style={{ borderBottom: '1px solid var(--border-color)', color: 'var(--text-muted)', textAlign: 'left' }}>
                                    <th style={{ padding: '4px 6px' }}>Part</th>
                                    <th style={{ padding: '4px 6px' }}>Dir Files</th>
                                    <th style={{ padding: '4px 6px' }}>Declared</th>
                                    <th style={{ padding: '4px 6px' }}>Ranged</th>
                                    <th style={{ padding: '4px 6px' }}>Match</th>
                                  </tr>
                                </thead>
                                <tbody>
                                  {partDirStructNodeState.parts_directory_structure.map((pt: any) => (
                                    <tr key={`ds_row_${pt.part_number}`} style={{ borderBottom: '1px solid rgba(255,255,255,0.04)' }}>
                                      <td style={{ padding: '4px 6px', color: '#d2a8ff', fontWeight: 700 }}>{pt.part_label || `Part ${pt.part_number}`}</td>
                                      <td style={{ padding: '4px 6px', color: '#f0f6fc' }}>{pt.dir_file_count ?? 0}</td>
                                      <td style={{ padding: '4px 6px', color: '#8b949e' }}>{pt.header_files_in_part ?? 0}</td>
                                      <td style={{ padding: '4px 6px', color: '#58a6ff' }}>{pt.ranged_file_count ?? 0}</td>
                                      <td style={{ padding: '4px 6px', color: pt.count_matched ? '#00ff9d' : '#e3b341', fontWeight: 700 }}>
                                        {pt.count_matched ? 'MATCH' : (pt.status || 'CHECK').toUpperCase()}
                                      </td>
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            </div>
                            {Array.isArray(partDirStructNodeState.latest_file_ranges) && partDirStructNodeState.latest_file_ranges.length > 0 && (
                              <div style={{ maxHeight: '110px', overflowY: 'auto', border: '1px solid var(--border-color)', borderRadius: '6px', background: 'var(--bg-main)', padding: '4px 6px' }}>
                                {partDirStructNodeState.latest_file_ranges.slice(0, 12).map((fr: any, fIdx: number) => (
                                  <div
                                    key={`fr_${fIdx}_${fr.path}`}
                                    style={{ display: 'flex', justifyContent: 'space-between', gap: '8px', fontSize: '9.5px', fontFamily: 'var(--font-mono)', padding: '2px 0', borderBottom: '1px solid rgba(255,255,255,0.03)' }}
                                    title={fr.path}
                                  >
                                    <span style={{ color: '#e6edf3', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                      {fr.path || fr.short_name}
                                    </span>
                                    <span style={{ color: '#58a6ff', flexShrink: 0 }}>
                                      {fr.start_line > 0 ? `[L${fr.start_line}-L${fr.end_line}]` : '—'}
                                    </span>
                                  </div>
                                ))}
                              </div>
                            )}
                          </div>
                        ) : (
                          <div style={{ fontSize: '10.5px', color: 'var(--text-muted)', padding: '6px 8px', background: 'var(--bg-main)', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
                            Hydrates every part's nested <code>directoryStructure</code> (folder paths and <code>[Lstart-Lend]</code> bounds) directly from the consolidated <code>_map.md</code> JSON schema.
                          </div>
                        )}
                      </div>
                    )}

                    {/* Dedicated Inspector for Node 0d: Map code_scan_index & CODESCAN_MAP_END Stop Gate */}
                    {popoverNodeId === 'part_codescan_index' && (
                      <div className="dag-popover-section" data-testid="part-codescan-index-inspector" style={{ marginBottom: '10px' }}>
                        <div className="dag-popover-section-title" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                          <span>0d. Map code_scan_index &amp; CODESCAN_MAP_END Gate</span>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '9.5px', color: '#22d3ee' }}>
                            {partCodescanIdxNodeState.map_frames_captured || 0}F Map ·{' '}
                            {partCodescanIdxNodeState.total_indexed_files || 0} Files
                          </span>
                        </div>
                        {partCodescanIdxNodeState.last_stop_gate_reason && (
                          <div
                            data-testid="p0-stop-gate-banner"
                            style={{
                              marginBottom: '6px',
                              padding: '5px 8px',
                              borderRadius: '6px',
                              fontSize: '10px',
                              fontFamily: 'var(--font-mono)',
                              background: partCodescanIdxNodeState.stop_gate_active ? 'rgba(0, 255, 157, 0.08)' : 'rgba(227, 179, 65, 0.08)',
                              border: `1px solid ${partCodescanIdxNodeState.stop_gate_active ? 'rgba(0, 255, 157, 0.35)' : 'rgba(227, 179, 65, 0.35)'}`,
                              color: partCodescanIdxNodeState.stop_gate_active ? '#00ff9d' : '#e3b341',
                            }}
                          >
                            {partCodescanIdxNodeState.stop_gate_active ? '🛑 MAP STOP GATE ENGAGED: ' : 'ℹ️ '}
                            {partCodescanIdxNodeState.last_stop_gate_reason}
                          </div>
                        )}
                        {Array.isArray(partCodescanIdxNodeState.parts_index_summary) && partCodescanIdxNodeState.parts_index_summary.length > 0 ? (
                          <div style={{ maxHeight: '160px', overflowY: 'auto', border: '1px solid var(--border-color)', borderRadius: '6px', background: 'var(--bg-main)' }}>
                            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '10px', fontFamily: 'var(--font-mono)' }}>
                              <thead>
                                <tr style={{ borderBottom: '1px solid var(--border-color)', color: 'var(--text-muted)', textAlign: 'left' }}>
                                  <th style={{ padding: '4px 6px' }}>Part</th>
                                  <th style={{ padding: '4px 6px' }}>Map Frames</th>
                                  <th style={{ padding: '4px 6px' }}>Dir→Idx</th>
                                  <th style={{ padding: '4px 6px' }}>Map End</th>
                                  <th style={{ padding: '4px 6px' }}>Status</th>
                                </tr>
                              </thead>
                              <tbody>
                                {partCodescanIdxNodeState.parts_index_summary.map((pt: any) => (
                                  <tr key={`idx_row_${pt.part_number}`} style={{ borderBottom: '1px solid rgba(255,255,255,0.04)' }}>
                                    <td style={{ padding: '4px 6px', color: '#22d3ee', fontWeight: 700 }}>{pt.part_label || `Part ${pt.part_number}`}</td>
                                    <td style={{ padding: '4px 6px', color: '#f0f6fc' }}>{pt.map_frames_captured ?? 0}F</td>
                                    <td style={{ padding: '4px 6px', color: '#c9d1d9' }}>
                                      {pt.dir_structure_files_count ?? 0}→{pt.codescan_index_count ?? 0}
                                    </td>
                                    <td style={{ padding: '4px 6px', color: '#58a6ff' }}>
                                      {(pt.map_end_line || pt.codescan_index_end_line) > 0 ? `L${pt.map_end_line || pt.codescan_index_end_line}` : '—'}
                                    </td>
                                    <td
                                      style={{
                                        padding: '4px 6px',
                                        color:
                                          pt.correlation_status === 'matched'
                                            ? '#00ff9d'
                                            : pt.correlation_status === 'partial'
                                              ? '#e3b341'
                                              : '#f87171',
                                        fontWeight: 700,
                                      }}
                                    >
                                      {(pt.correlation_status || 'pending').toUpperCase()}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        ) : (
                          <div style={{ fontSize: '10.5px', color: 'var(--text-muted)', padding: '6px 8px', background: 'var(--bg-main)', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
                            Hydrates &amp; cross-validates every part's nested <code>code_scan_index</code> from <code>&lt;!-- CODESCAN_MAP_START --&gt;</code> ... <code>&lt;!-- CODESCAN_MAP_END --&gt;</code> in one pass without opening split parts, then hands off to Phase I.
                          </div>
                        )}
                      </div>
                    )}

                    {/* Dedicated Inspector for Node 5b: Live Bundle Page & CODESCAN_FILE_START Attributes */}
                    {popoverNodeId === 'file_marker_detect' && (
                      <div className="dag-popover-section" data-testid="file-marker-inspector" style={{ marginBottom: '10px' }}>
                        <div className="dag-popover-section-title" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                          <span>Current Bundle Page &amp; Active CODESCAN_FILE_START</span>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '9.5px', color: '#22d3ee' }}>
                            {fileMarkerNodeState.detected_files_count || 0}
                            {fileMarkerNodeState.files_in_part ? ` / ${fileMarkerNodeState.files_in_part}` : ''} Files
                          </span>
                        </div>
                        <div
                          style={{
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'space-between',
                            gap: '8px',
                            padding: '6px 8px',
                            borderRadius: '6px',
                            background: 'rgba(34, 211, 238, 0.08)',
                            border: '1px solid rgba(34, 211, 238, 0.28)',
                            fontSize: '10.5px',
                            fontFamily: 'var(--font-mono)',
                            marginBottom: '8px',
                            flexWrap: 'wrap',
                          }}
                        >
                          <span style={{ color: '#f0f6fc', fontWeight: 700 }}>
                            {liveScanPage
                              ? `Part ${liveScanPage.part_number}/${liveScanPage.total_parts} · Page ${liveScanPage.page_index} (Ln ${liveScanPage.top_line}–${liveScanPage.bottom_line})`
                              : 'Awaiting Phase II frame capture'}
                          </span>
                          {liveScanPage?.part_file_name && (
                            <span style={{ color: '#22d3ee', fontSize: '10px' }}>{liveScanPage.part_file_name}</span>
                          )}
                        </div>
                        {liveActiveFileMarker ? (
                          <div
                            data-testid="active-file-marker-card"
                            style={{
                              padding: '8px',
                              borderRadius: '6px',
                              background: 'var(--bg-main)',
                              border: '1px solid var(--border-color)',
                              marginBottom: '8px',
                              fontSize: '10.5px',
                            }}
                          >
                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px', marginBottom: '6px' }}>
                              <span style={{ fontWeight: 700, color: '#00ff9d', fontFamily: 'var(--font-mono)', wordBreak: 'break-all' }}>
                                {liveActiveFileMarker.file_number ? `### ${liveActiveFileMarker.file_number}. ` : ''}
                                `{liveActiveFileMarker.path || liveActiveFileMarker.normalized_path}`
                              </span>
                              {liveActiveFileMarker.needs_ai_recheck && (
                                <span className="ui-pill ui-pill-danger" style={{ fontSize: '9px', flexShrink: 0 }}>
                                  AI Recheck Flagged
                                </span>
                              )}
                            </div>
                            <div
                              style={{
                                display: 'grid',
                                gridTemplateColumns: 'repeat(4, minmax(0, 1fr))',
                                gap: '6px',
                                fontFamily: 'var(--font-mono)',
                                fontSize: '10px',
                              }}
                            >
                              <div style={{ padding: '4px 6px', borderRadius: '4px', background: 'rgba(255,255,255,0.03)' }}>
                                <div style={{ color: 'var(--text-muted)', fontSize: '9px' }}>type</div>
                                <div style={{ color: '#58a6ff', fontWeight: 700 }}>{liveActiveFileMarker.type || '—'}</div>
                              </div>
                              <div style={{ padding: '4px 6px', borderRadius: '4px', background: 'rgba(255,255,255,0.03)' }}>
                                <div style={{ color: 'var(--text-muted)', fontSize: '9px' }}>size</div>
                                <div style={{ color: '#f0f6fc', fontWeight: 700 }}>{Number(liveActiveFileMarker.size || 0).toLocaleString()} B</div>
                              </div>
                              <div style={{ padding: '4px 6px', borderRadius: '4px', background: 'rgba(255,255,255,0.03)' }}>
                                <div style={{ color: 'var(--text-muted)', fontSize: '9px' }}>lines</div>
                                <div style={{ color: '#00ff9d', fontWeight: 700 }}>{Number(liveActiveFileMarker.lines || 0).toLocaleString()}</div>
                              </div>
                              <div style={{ padding: '4px 6px', borderRadius: '4px', background: 'rgba(255,255,255,0.03)' }}>
                                <div style={{ color: 'var(--text-muted)', fontSize: '9px' }}>chars</div>
                                <div style={{ color: '#d2a8ff', fontWeight: 700 }}>{Number(liveActiveFileMarker.chars || 0).toLocaleString()}</div>
                              </div>
                            </div>
                          </div>
                        ) : (
                          <div style={{ fontSize: '10.5px', color: 'var(--text-muted)', padding: '6px 8px', background: 'var(--bg-main)', borderRadius: '6px', border: '1px solid var(--border-color)', marginBottom: '8px' }}>
                            No `### &lt;num&gt;. &lt;path&gt;` / `CODESCAN_FILE_START` marker detected yet on current frames.
                          </div>
                        )}
                        {Array.isArray(fileMarkerNodeState.detected_file_markers) && fileMarkerNodeState.detected_file_markers.length > 0 && (
                          <div style={{ maxHeight: '140px', overflowY: 'auto', border: '1px solid var(--border-color)', borderRadius: '6px', background: 'var(--bg-main)' }}>
                            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '9.5px', fontFamily: 'var(--font-mono)' }}>
                              <thead>
                                <tr style={{ borderBottom: '1px solid var(--border-color)', color: 'var(--text-muted)', textAlign: 'left' }}>
                                  <th style={{ padding: '4px 6px' }}>#</th>
                                  <th style={{ padding: '4px 6px' }}>path</th>
                                  <th style={{ padding: '4px 6px' }}>type</th>
                                  <th style={{ padding: '4px 6px' }}>size</th>
                                  <th style={{ padding: '4px 6px' }}>lines</th>
                                  <th style={{ padding: '4px 6px' }}>Pg/Ln</th>
                                </tr>
                              </thead>
                              <tbody>
                                {fileMarkerNodeState.detected_file_markers.map((fm: any, idxFm: number) => (
                                  <tr
                                    key={`fm_cat_${fm.file_number || idxFm}_${fm.md_line || idxFm}`}
                                    style={{
                                      borderBottom: '1px solid rgba(255,255,255,0.04)',
                                      background: liveActiveFileMarker && fm.path === liveActiveFileMarker.path ? 'rgba(34, 211, 238, 0.08)' : undefined,
                                    }}
                                  >
                                    <td style={{ padding: '3px 6px', color: '#22d3ee', fontWeight: 700 }}>{fm.file_number || idxFm + 1}</td>
                                    <td style={{ padding: '3px 6px', color: '#f0f6fc', maxWidth: '180px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={fm.path}>
                                      {fm.short_name || fm.path}
                                    </td>
                                    <td style={{ padding: '3px 6px', color: '#58a6ff' }}>{fm.type || '—'}</td>
                                    <td style={{ padding: '3px 6px', color: '#c9d1d9' }}>{Number(fm.size || 0).toLocaleString()}</td>
                                    <td style={{ padding: '3px 6px', color: '#00ff9d' }}>{Number(fm.lines || 0).toLocaleString()}</td>
                                    <td style={{ padding: '3px 6px', color: '#8b949e' }}>P{fm.page_index || 1}:L{fm.md_line || 0}</td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        )}
                      </div>
                    )}

                    {/* Primary Execution Controls */}
                    <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap', marginTop: '10px' }}>
                      <button
                        type="button"
                        className="btn btn-sm btn-primary"
                        onClick={() => handleRunNodeIsolated(popoverNodeId)}
                        disabled={runningNodeId === popoverNodeId}
                        style={{ padding: '5px 11px', fontSize: '11px' }}
                      >
                        {popoverNodeId === 'troubleshoot_recovery' ? <Wrench size={11} /> : <Play size={11} />}
                        <span>
                          {runningNodeId === popoverNodeId
                            ? 'Running...'
                            : popoverNodeId === 'troubleshoot_recovery'
                            ? 'Run Troubleshooter Now'
                            : 'Run Node in Isolation'}
                        </span>
                      </button>

                      <button
                        type="button"
                        className="btn btn-sm btn-outline"
                        onClick={() => setDetailTab('config')}
                        style={{ padding: '5px 9px', fontSize: '11px' }}
                      >
                        <Sliders size={11} />
                        <span>Configure Choices</span>
                      </button>

                      <button
                        type="button"
                        className="btn btn-sm btn-outline"
                        onClick={() => {
                          setPopoverNodeId(null);
                          setUniversalConfigNode(activePopoverMeta);
                        }}
                        style={{ padding: '5px 9px', fontSize: '11px' }}
                      >
                        <Zap size={11} />
                        <span>Observation Actions</span>
                      </button>
                    </div>
                  </>
                )}

                {detailTab === 'config' && (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                    {popoverNodeId === 'troubleshoot_recovery' && (
                      <div className="dag-config-panel-card" data-testid="troubleshoot-config-panel">
                        <div className="dag-popover-section-title">Troubleshooting &amp; PIN Lockout Guard Choices</div>
                        <div className="dag-toggle-list">
                          {(
                            [
                              {
                                key: 'auto_trigger_on_tracking_loss',
                                label: 'Auto-trigger when line-number or content tracking is lost',
                                desc: 'Routes directly to Node T on 0-gutter non-editor frames, blank white desktop screens, or tracking dropouts.',
                              },
                              {
                                key: 'check_phone_corporate_portal',
                                label: 'Wake & inspect Phone Display #0 for Teams Corporate Portal PIN',
                                desc: 'Checks Android OS Keyguard (1213 only) first, then checks Display #0 for Intune/Corporate Portal PIN or Biometric dialogs.',
                              },
                              {
                                key: 'auto_submit_teams_pin',
                                label: 'Allow single guarded auto-entry of Teams PIN (2992)',
                                desc: 'Submits 2992 at most ONCE per incident only when a verified Teams/Corporate Portal PIN prompt is confirmed.',
                              },
                              {
                                key: 'halt_on_pin_failure_lockout_guard',
                                label: 'Trip lockout circuit breaker immediately if PIN attempt fails',
                                desc: 'Verifies both displays after 2992; if rejected, persisted, or MFA requested, halts loop with zero retries to prevent account lockout.',
                              },
                              {
                                key: 'maximize_and_reposition_window',
                                label: 'Maximize & reposition unmaximized/shifted Markdown window (□ control)',
                                desc: 'Detects floating or off-screen-left windows that clip the line-number gutter, clicks the verified □ Maximize control (never ❐ Restore), and repositions via caption drag if needed.',
                              },
                              {
                                key: 'restore_editor_surface',
                                label: 'Restore Editor Window, Fullscreen, Edit Mode & Dark Mode',
                                desc: 'Only switches Dark/Edit modes after confirming the screen is the Markdown editor (never on white auth screens).',
                              },
                              {
                                key: 'align_to_frontier_line',
                                label: 'Re-align viewport to capture frontier line after recovery',
                                desc: 'Navigates back to the next expected line (e.g. Ln 99) before resuming the capture loop.',
                              },
                            ] as const
                          ).map((item) => (
                            <label key={item.key} className="dag-toggle-item">
                              <input
                                type="checkbox"
                                checked={Boolean(troubleshootCfg[item.key])}
                                onChange={(e) =>
                                  handleSaveTroubleshootConfig({
                                    ...troubleshootCfg,
                                    [item.key]: e.target.checked,
                                  })
                                }
                              />
                              <div>
                                <div className="dag-toggle-item-title">{item.label}</div>
                                <div className="dag-toggle-item-desc">{item.desc}</div>
                              </div>
                            </label>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Loop & Capture Parameters */}
                    <div className="dag-config-panel-card">
                      <div className="dag-popover-section-title">Loop Parameters &amp; Quick Heal</div>
                      <div className="dag-popover-params-grid">
                        <label>
                          <span>Lines / Page</span>
                          <input
                            type="number"
                            value={linesPerPage}
                            onChange={(e) => setLinesPerPage(Number(e.target.value) || 49)}
                          />
                        </label>
                        <label>
                          <span>Scroll Padding</span>
                          <input
                            type="number"
                            value={scrollPaddingLines}
                            onChange={(e) => setScrollPaddingLines(Number(e.target.value) || 0)}
                          />
                        </label>
                        <label>
                          <span>Settle Delay (ms)</span>
                          <input
                            type="number"
                            value={settleDelayMs}
                            onChange={(e) => setSettleDelayMs(Number(e.target.value) || 50)}
                          />
                        </label>
                        <label>
                          <span>Headless Mode</span>
                          <button
                            type="button"
                            className={`btn btn-sm ${headlessMode ? 'btn-primary' : 'btn-outline'}`}
                            onClick={() => setHeadlessMode((h) => !h)}
                            style={{ height: '26px', padding: '0 8px', fontSize: '10.5px', justifyContent: 'center' }}
                          >
                            <Zap size={10} />
                            <span>{headlessMode ? 'Enabled' : 'Disabled'}</span>
                          </button>
                        </label>
                      </div>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '10px', gap: '6px', flexWrap: 'wrap' }}>
                        <div style={{ display: 'flex', gap: '5px', flexWrap: 'wrap' }}>
                          <button
                            type="button"
                            className="btn btn-sm btn-outline"
                            onClick={() => handleSelfHealAction('autofix_viewport')}
                            style={{ padding: '3px 8px', fontSize: '10.5px' }}
                          >
                            <Sparkles size={10} color="var(--color-primary)" />
                            <span>Heal Viewport</span>
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm btn-outline"
                            onClick={() => handleSelfHealAction('prepare_editor')}
                            style={{ padding: '3px 8px', fontSize: '10.5px' }}
                          >
                            <span>Maximize + Dark</span>
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm btn-outline"
                            onClick={() => onToggleProhibitKeyboard?.(!desktopKeyboardProhibited)}
                            style={{ padding: '3px 8px', fontSize: '10.5px' }}
                          >
                            <span>IME Guard: {desktopKeyboardProhibited ? 'ON' : 'OFF'}</span>
                          </button>
                        </div>
                        <button
                          type="button"
                          className="btn btn-sm btn-primary"
                          onClick={handleSaveNodeParams}
                          disabled={isSavingParams}
                          style={{ padding: '4px 11px', fontSize: '10.5px' }}
                        >
                          <span>{isSavingParams ? 'Saving...' : 'Apply Params'}</span>
                        </button>
                      </div>
                    </div>

                    <button
                      type="button"
                      className="btn btn-sm btn-outline"
                      onClick={() => {
                        setPopoverNodeId(null);
                        setUniversalConfigNode(activePopoverMeta);
                      }}
                      style={{ alignSelf: 'flex-start', padding: '5px 10px', fontSize: '11px' }}
                    >
                      <Sliders size={11} />
                      <span>Open Full Node Config &amp; Attached Observation Actions</span>
                    </button>
                  </div>
                )}

                {detailTab === 'connectors' && (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                    <div className="dag-config-panel-card">
                      <div className="dag-popover-section-title">Outgoing Edges from {activePopoverMeta.shortName}</div>
                      {activePopoverEdges.length > 0 ? (
                        <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                          {activePopoverEdges.map((edge) => {
                            const enabled = edge.enabled !== false;
                            return (
                              <button
                                key={`${edge.from}->${edge.to}`}
                                type="button"
                                className={`btn btn-sm ${enabled ? 'btn-outline' : 'btn-danger'}`}
                                onClick={() => handleToggleOutgoingEdge(popoverNodeId, edge)}
                                style={{ padding: '4px 9px', fontSize: '10.5px' }}
                              >
                                <span>
                                  {edge.from} <ChevronRight size={10} /> {edge.to}
                                  {edge.condition ? ` [${edge.condition}]` : ''} ({enabled ? 'ON' : 'OFF'})
                                </span>
                              </button>
                            );
                          })}
                        </div>
                      ) : (
                        <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                          No outgoing edges configured for this node.
                        </div>
                      )}
                    </div>

                    <div className="dag-config-panel-card">
                      <div className="dag-popover-section-title">Pipeline Semaphore Gate</div>
                      <button
                        type="button"
                        className="btn btn-sm btn-outline"
                        onClick={() => handleToggleSemaphore('semaphore_group2_to_3')}
                        style={{ padding: '5px 10px', fontSize: '11px' }}
                      >
                        {dagStatus?.dag?.semaphore_group2_to_3 !== false ? (
                          <>
                            <Unlock size={11} color="#00ff9d" />
                            <span>Capture → Position Gate: OPEN</span>
                          </>
                        ) : (
                          <>
                            <Lock size={11} color="#f85149" />
                            <span>Capture → Position Gate: PAUSED</span>
                          </>
                        )}
                      </button>
                    </div>
                  </div>
                )}

                {nodeActionFeedback && (
                  <div
                    style={{
                      marginTop: '10px',
                      padding: '5px 9px',
                      borderRadius: '5px',
                      background: 'rgba(56, 189, 248, 0.1)',
                      border: '1px solid rgba(56, 189, 248, 0.3)',
                      fontSize: '10.5px',
                      color: '#38bdf8',
                      fontFamily: 'var(--font-mono)',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '6px',
                    }}
                  >
                    <Activity size={11} />
                    <span>{nodeActionFeedback}</span>
                  </div>
                )}
              </div>
            </div>
          </div>
        );
      })()}

      {/* Existing Capture Progress Modal (Replaces native window.confirm on Phase I Initialize) */}
      {showInitProgressGuardModal && (
        <div
          className="modal-backdrop"
          data-testid="init-progress-guard-modal"
          onClick={() => setShowInitProgressGuardModal(false)}
          style={{
            position: 'fixed',
            inset: 0,
            zIndex: 9999,
            background: 'rgba(5, 8, 14, 0.72)',
            backdropFilter: 'blur(4px)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '16px',
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Existing Capture Progress Detected"
            onClick={(e) => e.stopPropagation()}
            style={{
              width: '100%',
              maxWidth: '480px',
              borderRadius: 'var(--radius-lg)',
              background: 'var(--bg-surface)',
              border: '1px solid var(--border-highlight)',
              boxShadow: 'var(--shadow-lg)',
              overflow: 'hidden',
              color: 'var(--text-main)',
            }}
          >
            {/* Modal Header */}
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '13px 16px',
                background: 'var(--bg-card)',
                borderBottom: '1px solid var(--border-color)',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                <div
                  style={{
                    width: '30px',
                    height: '30px',
                    borderRadius: 'var(--radius-sm)',
                    background: 'var(--color-primary-soft)',
                    border: '1px solid var(--color-primary-border)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    color: 'var(--color-primary)',
                  }}
                >
                  <Sparkles size={15} />
                </div>
                <div>
                  <div style={{ fontSize: '13px', fontWeight: 700, color: 'var(--text-main)' }}>
                    Existing Capture Progress Detected
                  </div>
                  <div style={{ fontSize: '11px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                    {activeProject?.part_file_name || activeProject?.name || 'Active Markdown Project'}
                  </div>
                </div>
              </div>
              <button
                type="button"
                className="modal-close-btn"
                onClick={() => setShowInitProgressGuardModal(false)}
                title="Close"
                aria-label="Close"
              >
                <X size={15} />
              </button>
            </div>

            {/* Modal Body */}
            <div style={{ padding: '15px 16px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
              {(() => {
                const effTarget =
                  activeProject?.target_total_lines ||
                  dagStatus?.loop_diagnosis?.target_total_lines ||
                  dagStatus?.target_total_lines ||
                  targetTotalLines ||
                  0;
                const pct = effTarget > 0 ? Math.min(100, Math.round((frontierBottomLine / effTarget) * 100)) : 0;
                const frameCnt = dagStatus?.loop_diagnosis?.captured_frames_count ?? activeProject?.frame_count ?? 0;
                return (
                  <div className="ui-section-card" style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '11.5px' }}>
                      <span style={{ color: 'var(--text-muted)', fontWeight: 600 }}>Captured Frontier</span>
                      <span style={{ color: 'var(--color-primary)', fontWeight: 700, fontFamily: 'var(--font-mono)' }}>
                        Line 1 → Line {frontierBottomLine.toLocaleString()}
                        {effTarget > 0 ? ` / ${effTarget.toLocaleString()} (${pct}%)` : ''}
                      </span>
                    </div>
                    {effTarget > 0 && (
                      <div
                        style={{
                          width: '100%',
                          height: '6px',
                          borderRadius: '999px',
                          background: 'var(--bg-main)',
                          overflow: 'hidden',
                        }}
                      >
                        <div
                          style={{
                            width: `${pct}%`,
                            height: '100%',
                            borderRadius: '999px',
                            background: 'linear-gradient(90deg, var(--color-cyan), var(--color-primary))',
                          }}
                        />
                      </div>
                    )}
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        fontSize: '10.5px',
                        color: 'var(--text-muted)',
                        fontFamily: 'var(--font-mono)',
                      }}
                    >
                      <span>{frameCnt.toLocaleString()} Frames Captured</span>
                      <span style={{ color: 'var(--color-cyan)', fontWeight: 600 }}>
                        Next Target: Line {autoResumeTopLine.toLocaleString()}
                      </span>
                    </div>
                  </div>
                );
              })()}

              <div style={{ fontSize: '12px', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                This part already has captured lines up to{' '}
                <strong style={{ color: 'var(--color-primary)' }}>Line {frontierBottomLine.toLocaleString()}</strong>. How would you
                like to proceed?
              </div>

              {/* Action Buttons */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                <button
                  type="button"
                  className="btn btn-primary"
                  data-testid="init-modal-resume-btn"
                  onClick={async () => {
                    setShowInitProgressGuardModal(false);
                    await executePhaseRequest('G3', false);
                  }}
                  style={{
                    width: '100%',
                    padding: '9px 12px',
                    justifyContent: 'space-between',
                    fontSize: '12px',
                  }}
                >
                  <span style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <Play size={13} fill="currentColor" />
                    <span>Resume Capture at Line {autoResumeTopLine.toLocaleString()} (Recommended)</span>
                  </span>
                  <span style={{ fontSize: '10px', opacity: 0.85, fontFamily: 'var(--font-mono)' }}>
                    Keep {frontierBottomLine.toLocaleString()} lines
                  </span>
                </button>

                <button
                  type="button"
                  className="btn btn-outline"
                  data-testid="init-modal-recalibrate-keep-btn"
                  onClick={async () => {
                    setShowInitProgressGuardModal(false);
                    await executePhaseRequest('G2', false);
                  }}
                  style={{
                    width: '100%',
                    padding: '8px 12px',
                    justifyContent: 'space-between',
                    fontSize: '11.5px',
                    color: 'var(--color-cyan)',
                    borderColor: 'rgba(96, 165, 250, 0.35)',
                  }}
                >
                  <span style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <RotateCw size={12} />
                    <span>Align Viewport to Line {autoResumeTopLine.toLocaleString()} (Keep Progress)</span>
                  </span>
                  <span style={{ fontSize: '10px', opacity: 0.85, fontFamily: 'var(--font-mono)' }}>
                    Phase I Safe Sync
                  </span>
                </button>

                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginTop: '2px' }}>
                  <button
                    type="button"
                    className="btn btn-danger"
                    data-testid="init-modal-reset-clear-btn"
                    onClick={async () => {
                      setShowInitProgressGuardModal(false);
                      await executePhaseRequest('G2', true);
                    }}
                    style={{
                      flex: 1,
                      padding: '7px 12px',
                      justifyContent: 'center',
                      fontSize: '11px',
                    }}
                  >
                    Reset to Line 1 &amp; Clear {frontierBottomLine.toLocaleString()} Lines
                  </button>
                  <button
                    type="button"
                    className="btn btn-outline"
                    data-testid="init-modal-cancel-btn"
                    onClick={() => setShowInitProgressGuardModal(false)}
                    style={{ padding: '7px 14px', fontSize: '11px' }}
                  >
                    Cancel
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Full Node Configuration Modal (Dynamic Self-Describing SQL Schema) */}
      {universalConfigNode && (
        <UniversalNodeConfigModal
          isOpen={Boolean(universalConfigNode)}
          scopeType="node"
          nodeId={universalConfigNode.id}
          nodeTitle={universalConfigNode.fullName}
          apiBase={apiBase}
          activeSerial={activeDeviceSerial}
          nodeConfig={dagStatus?.dag?.nodes?.[universalConfigNode.id]?.config || {}}
          configDescriptors={dagStatus?.dag?.nodes?.[universalConfigNode.id]?.config_descriptors}
          logicSteps={dagStatus?.dag?.nodes?.[universalConfigNode.id]?.logic_steps}
          initialAttachedActions={dagStatus?.dag?.nodes?.[universalConfigNode.id]?.attached_actions || []}
          onClose={() => setUniversalConfigNode(null)}
          onSave={async (cfg, actions) => {
            try {
              await fetch(`${apiBase}/api/dag/nodes/${encodeURIComponent(universalConfigNode.id)}/config`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ config: cfg, attached_actions: actions }),
              });
            } catch {}
            await fetchDagStatus();
            onRefresh?.();
          }}
        />
      )}

      {/* Dynamic SQL Group Configuration Modal */}
      {groupConfigModal && (
        <UniversalNodeConfigModal
          isOpen={Boolean(groupConfigModal)}
          scopeType="group"
          nodeId={groupConfigModal.groupId}
          nodeTitle={`Group ${groupConfigModal.title}`}
          apiBase={apiBase}
          activeSerial={activeDeviceSerial}
          nodeConfig={dagStatus?.dag?.groups?.[groupConfigModal.groupId]?.config || {}}
          configDescriptors={dagStatus?.dag?.groups?.[groupConfigModal.groupId]?.config_descriptors}
          onClose={() => setGroupConfigModal(null)}
          onSave={async (cfg) => {
            try {
              await fetch(`${apiBase}/api/dag/groups/${encodeURIComponent(groupConfigModal.groupId)}/config`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ config: cfg }),
              });
            } catch {}
            await fetchDagStatus();
            onRefresh?.();
          }}
        />
      )}
    </div>
  );
};

export default FlowDag;
