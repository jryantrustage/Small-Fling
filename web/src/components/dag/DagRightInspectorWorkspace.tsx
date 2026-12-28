import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Check,
  CheckCircle2,
  Circle,
  Clock,
  Database,
  Eye,
  GitBranch,
  HardDrive,
  Link2,
  Lock,
  Monitor,
  Network,
  Play,
  RefreshCw,
  RotateCcw,
  RotateCw,
  Save,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  Smartphone,
  Sparkles,
  Unlink,
  Unlock,
  Wrench,
  X,
  XCircle,
  Zap,
} from 'lucide-react';
import type { ProjectData } from '../../types';
import type {
  DagConfigDescriptor,
  DagEdge,
  DagLogicStep,
  DagStatusData,
  TeamsPinGuardState,
  TroubleshootingStepState,
} from '../../types/dag';
import { NODES_METADATA } from '../../types/dag';
import { calculateNodeLiveStatus } from '../../utils/dagDiagnostics';
import {
  DATA_STORES,
  GROUP_STAGES,
  NODE_PLACEMENTS,
  PIPELINE_EDGES,
  type DagInspectionTarget,
  type FlowEdgeSpec,
  type PipelineGroupCode,
} from './ComprehensiveDagCanvas';

export const DAG_REFRESH_REQUEST_EVENT = 'rehydrate:dag-refresh-request';

interface ObservationActionItem {
  action_id: string;
  label: string;
  description: string;
  hook_phase: string;
  is_compounding: boolean;
  priority: number;
}

const DEFAULT_OBSERVATION_ACTIONS: ObservationActionItem[] = [
  {
    action_id: 'keyboard_detected_close',
    label: 'Virtual Keyboard Guard',
    description: 'Dismisses active soft keyboard so line numbers & viewport stay unobstructed.',
    hook_phase: 'pre',
    is_compounding: false,
    priority: 10,
  },
  {
    action_id: 'view_mode_to_edit_mode',
    label: 'Edit Mode Enforcer',
    description: 'Detects read-only viewer or split panes and switches to single-pane Edit Mode.',
    hook_phase: 'pre',
    is_compounding: false,
    priority: 20,
  },
  {
    action_id: 'light_mode_to_dark_mode',
    label: 'Dark Theme Enforcer',
    description: 'Switches light editor canvas to Dark Mode for optimal OCR contrast.',
    hook_phase: 'pre',
    is_compounding: false,
    priority: 25,
  },
  {
    action_id: 'top_line_missing_detect',
    label: 'Top Line Gutter Detector',
    description: 'Recovers missing top gutter numbers via pitch extrapolation and fallback OCR.',
    hook_phase: 'error',
    is_compounding: false,
    priority: 30,
  },
  {
    action_id: 'bottom_line_missing_detect',
    label: 'Bottom Line Gutter Validator',
    description: 'Validates bottom gutter visibility and applies calibrated sub-line nudge.',
    hook_phase: 'error',
    is_compounding: false,
    priority: 35,
  },
  {
    action_id: 'markdown_not_open_navigate_onedrive',
    label: 'OneDrive Document Recovery',
    description: 'Autonomous 5-step Teams/OneDrive recovery to reopen the target Markdown file.',
    hook_phase: 'pre',
    is_compounding: true,
    priority: 5,
  },
];

const ACTION_ALIASES: Record<string, string> = {
  view_mode_detected_switch_to_edit: 'view_mode_to_edit_mode',
  light_mode_detected_switch_to_dark: 'light_mode_to_dark_mode',
  keyboard_detected_close_keyboard: 'keyboard_detected_close',
  line_number_top_not_detected_detect_top: 'top_line_missing_detect',
  line_number_bottom_not_detected_detect_bottom: 'bottom_line_missing_detect',
};

function normalizeActionId(id: string): string {
  return ACTION_ALIASES[id] || id;
}

const DEFAULT_TROUBLESHOOT_STEPS: TroubleshootingStepState[] = [
  { id: 'tracking_audit', step: 1, label: 'Line & Content Tracking Check', status: 'pending', detail: 'Verify gutter line-number tracking and editor surface continuity' },
  { id: 'phone_portal_audit', step: 2, label: 'Phone & Desktop Corporate Portal Audit', status: 'pending', detail: 'Check Display #0 (OS Keyguard 1213 vs Corporate Portal 2992)' },
  { id: 'teams_pin_guarded', step: 3, label: 'Guarded Teams PIN (2992) & Lockout Breaker', status: 'pending', detail: 'Single-shot guarded PIN submission (max 1 attempt per incident)' },
  { id: 'surface_restore', step: 4, label: 'Restore Editor Window, Maximize (□) & Visual Mode', status: 'pending', detail: 'Ensure maximized window, Fullscreen, Dark Mode & Edit Mode' },
  { id: 'frontier_realign', step: 5, label: 'Re-Verify Tracking & Align Frontier', status: 'pending', detail: 'Confirm monotonic gutter frontier before resuming capture loop' },
];

export interface DagRightInspectorWorkspaceProps {
  apiBase: string;
  target: DagInspectionTarget;
  dagStatus: DagStatusData | null;
  activeProjectId?: string | null;
  activeProject?: ProjectData | null;
  activeDeviceSerial?: string | null;
  targetTotalLines?: number;
  desktopKeyboardProhibited?: boolean;
  onToggleProhibitKeyboard?: (prohibit?: boolean) => void;
  eventsLog?: Array<{ id: string; timestamp: string; category: string; message: string; dag?: string }>;
  onSelectTarget: (next: DagInspectionTarget) => void;
  onClose: () => void;
  onRefresh?: () => void;
  onOpenLiveViewport?: () => void;
  onOpenVerifiedLines?: () => void;
  onOpenBundleMap?: () => void;
  onOpenAnalyzerSurface?: (viewMode?: 'bridge' | 'editor' | 'diff' | 'lineage') => void;
}

type SurfaceLayoutMode = 'all' | 'p12' | 'p23';

export const DagRightInspectorWorkspace: React.FC<DagRightInspectorWorkspaceProps> = ({
  apiBase,
  target,
  dagStatus,
  activeProjectId,
  activeProject,
  activeDeviceSerial,
  targetTotalLines = 0,
  desktopKeyboardProhibited = true,
  onToggleProhibitKeyboard,
  eventsLog = [],
  onSelectTarget,
  onClose,
  onRefresh,
  onOpenLiveViewport,
  onOpenVerifiedLines,
  onOpenBundleMap,
  onOpenAnalyzerSurface,
}) => {
  const [layoutMode, setLayoutMode] = useState<SurfaceLayoutMode>('all');
  const [feedback, setFeedback] = useState<{ tone: 'info' | 'ok' | 'err'; text: string } | null>(null);
  const [runningNodeId, setRunningNodeId] = useState<string | null>(null);
  const [runningGroupCode, setRunningGroupCode] = useState<PipelineGroupCode | null>(null);
  const [togglingEdgeKey, setTogglingEdgeKey] = useState<string | null>(null);
  const [isEvaluatingQualifiers, setIsEvaluatingQualifiers] = useState(false);

  // Dynamic SQL Node Config state (surfaced directly in Column 2 — zero tabs or nested modals)
  const [sqlConfig, setSqlConfig] = useState<Record<string, any>>({});
  const [configDescriptors, setConfigDescriptors] = useState<DagConfigDescriptor[]>([]);
  const [logicSteps, setLogicSteps] = useState<DagLogicStep[]>([]);
  const [isLoadingConfig, setIsLoadingConfig] = useState(false);
  const [isSavingConfig, setIsSavingConfig] = useState(false);
  const [isResettingDefaults, setIsResettingDefaults] = useState(false);

  // Loop parameters (inline in Column 2)
  const [linesPerPage, setLinesPerPage] = useState<number>(activeProject?.lines_per_page || 49);
  const [scrollPaddingLines, setScrollPaddingLines] = useState<number>(activeProject?.scroll_padding_lines ?? 4);
  const [settleDelayMs, setSettleDelayMs] = useState<number>(activeProject?.settle_delay_ms || 50);
  const [headlessMode, setHeadlessMode] = useState<boolean>(Boolean(dagStatus?.dag?.headless_mode ?? dagStatus?.headless_mode));
  const [isSavingParams, setIsSavingParams] = useState(false);

  // Observation actions catalog & attached list (surfaced directly in Column 3)
  const [allActions, setAllActions] = useState<ObservationActionItem[]>(DEFAULT_OBSERVATION_ACTIONS);
  const [attachedActions, setAttachedActions] = useState<string[]>([]);
  const [isScanningScreen, setIsScanningScreen] = useState(false);
  const [scanResultSummary, setScanResultSummary] = useState<string | null>(null);
  const [remediatingId, setRemediatingId] = useState<string | null>(null);

  // Troubleshoot config & PIN guard
  const [isResettingPinGuard, setIsResettingPinGuard] = useState(false);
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

  const requestDagRefresh = useCallback(() => {
    try {
      window.dispatchEvent(new CustomEvent(DAG_REFRESH_REQUEST_EVENT));
    } catch {}
    onRefresh?.();
  }, [onRefresh]);

  useEffect(() => {
    if (activeProject) {
      if (activeProject.lines_per_page) setLinesPerPage(activeProject.lines_per_page);
      if (activeProject.scroll_padding_lines !== undefined && activeProject.scroll_padding_lines !== null) {
        setScrollPaddingLines(activeProject.scroll_padding_lines);
      }
      if (activeProject.settle_delay_ms) setSettleDelayMs(activeProject.settle_delay_ms);
    }
  }, [activeProject?.id, activeProject?.lines_per_page, activeProject?.scroll_padding_lines, activeProject?.settle_delay_ms]);

  useEffect(() => {
    const hm = Boolean(dagStatus?.dag?.headless_mode ?? dagStatus?.headless_mode);
    setHeadlessMode(hm);
  }, [dagStatus?.dag?.headless_mode, dagStatus?.headless_mode]);

  useEffect(() => {
    const trCfg = dagStatus?.dag?.nodes?.troubleshoot_recovery?.config;
    if (trCfg && typeof trCfg === 'object') {
      setTroubleshootCfg((prev) => ({ ...prev, ...trCfg }));
    }
  }, [dagStatus?.dag?.nodes?.troubleshoot_recovery?.config]);

  const activeNodeId = target.kind === 'node' ? target.nodeId : null;
  const dagStatusRef = useRef(dagStatus);
  dagStatusRef.current = dagStatus;

  // Hydrate dynamic SQL schema & observation actions ONLY when selected node changes (or manual refresh)
  // Uses dagStatusRef so background polling NEVER wipes user edits or fetched SQL descriptors!
  const fetchNodeConfigAndCatalog = useCallback(async (nodeId: string) => {
    setIsLoadingConfig(true);
    setFeedback(null);
    setScanResultSummary(null);
    const seedNode = dagStatusRef.current?.dag?.nodes?.[nodeId] || {};
    setSqlConfig(seedNode.config || {});
    setConfigDescriptors(Array.isArray(seedNode.config_descriptors) ? seedNode.config_descriptors : []);
    setLogicSteps(Array.isArray(seedNode.logic_steps) ? seedNode.logic_steps : []);
    setAttachedActions(
      Array.isArray(seedNode.attached_actions)
        ? Array.from(new Set(seedNode.attached_actions.map(normalizeActionId)))
        : []
    );

    try {
      const [cfgRes, actRes] = await Promise.allSettled([
        fetch(`${apiBase}/api/dag/nodes/${encodeURIComponent(nodeId)}/config`),
        fetch(`${apiBase}/api/dag/observations/actions`),
      ]);
      if (cfgRes.status === 'fulfilled' && cfgRes.value.ok) {
        const data = await cfgRes.value.json();
        if (Array.isArray(data.config_descriptors)) setConfigDescriptors(data.config_descriptors);
        if (Array.isArray(data.logic_steps)) setLogicSteps(data.logic_steps);
        if (data.config && typeof data.config === 'object') setSqlConfig(data.config);
        if (Array.isArray(data.attached_actions)) {
          setAttachedActions(Array.from(new Set(data.attached_actions.map(normalizeActionId))));
        }
      }
      if (actRes.status === 'fulfilled' && actRes.value.ok) {
        const aData = await actRes.value.json();
        if (Array.isArray(aData.actions) && aData.actions.length > 0) {
          setAllActions(aData.actions);
        }
      }
    } catch {
      // Keep local fallback descriptors and catalog
    } finally {
      setIsLoadingConfig(false);
    }
  }, [apiBase]);

  useEffect(() => {
    setFeedback(null);
    if (activeNodeId) {
      void fetchNodeConfigAndCatalog(activeNodeId);
    }
  }, [activeNodeId, fetchNodeConfigAndCatalog]);

  const edges: DagEdge[] = dagStatus?.dag?.edges || [];
  const isEdgeConnected = useCallback(
    (fromId: string, toId: string): boolean => {
      const found = edges.find((e) => e.from === fromId && e.to === toId);
      return found ? found.enabled !== false : true;
    },
    [edges]
  );

  const getStepStatus = useCallback(
    (nid: string) => {
      const meta = NODES_METADATA.find((n) => n.id === nid);
      if (!meta || !dagStatus) {
        return {
          isRunning: false,
          isActive: false,
          isDone: false,
          isError: false,
          statusLabel: 'READY',
          metricLabel: meta?.subhead || 'Ready',
          telemetryInsight: null as string | null,
        };
      }
      return calculateNodeLiveStatus(nid, dagStatus, runningNodeId, targetTotalLines);
    },
    [dagStatus, runningNodeId, targetTotalLines]
  );

  // Actions
  const handleRunNodeIsolated = async (nodeId: string) => {
    setRunningNodeId(nodeId);
    setFeedback({ tone: 'info', text: `Running ${nodeId}...` });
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
        setFeedback({ tone: 'ok', text: `Completed ${nodeId}` });
        requestDagRefresh();
      } else {
        setFeedback({ tone: 'err', text: data.detail || data.error || 'Execution error' });
      }
    } catch (e: any) {
      setFeedback({ tone: 'err', text: e?.message || 'Network error' });
    } finally {
      setRunningNodeId(null);
    }
  };

  const handleRunGroup = async (code: PipelineGroupCode) => {
    const stage = GROUP_STAGES.find((g) => g.code === code);
    if (!stage) return;
    setRunningGroupCode(code);
    setFeedback({ tone: 'info', text: `Running ${stage.title}...` });
    try {
      const res = await fetch(`${apiBase}/api/dag/groups/${encodeURIComponent(stage.groupId)}/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          project_id: code === 'G1' ? undefined : activeProjectId,
          serial: activeDeviceSerial,
        }),
      });
      if (res.ok) {
        setFeedback({ tone: 'ok', text: `Triggered ${stage.title}` });
        requestDagRefresh();
      } else {
        setFeedback({ tone: 'err', text: `Failed to trigger ${code}` });
      }
    } catch (e: any) {
      setFeedback({ tone: 'err', text: e?.message || 'Network error' });
    } finally {
      setRunningGroupCode(null);
    }
  };

  const handleToggleConnector = async (fromId: string, toId: string, nextEnabled: boolean) => {
    const key = `${fromId}->${toId}`;
    setTogglingEdgeKey(key);
    try {
      const res = await fetch(`${apiBase}/api/dag/connectors/toggle`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ from_node: fromId, to_node: toId, enabled: nextEnabled }),
      });
      if (res.ok) {
        setFeedback({
          tone: 'ok',
          text: `${fromId} → ${toId} ${nextEnabled ? 'LINKED' : 'SEVERED'} in SQLite`,
        });
        requestDagRefresh();
      } else {
        setFeedback({ tone: 'err', text: `Failed to update connector ${key}` });
      }
    } catch (e: any) {
      setFeedback({ tone: 'err', text: e?.message || 'Connector toggle failed' });
    } finally {
      setTogglingEdgeKey(null);
    }
  };

  const handleToggleSemaphore = async (semKey: 'semaphore_group2_to_3' | 'semaphore_group3_to_4') => {
    const curVal = Boolean(dagStatus?.dag?.[semKey] ?? true);
    try {
      const res = await fetch(`${apiBase}/api/dag/semaphore`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ [semKey]: !curVal }),
      });
      if (res.ok) {
        setFeedback({
          tone: 'ok',
          text: `${semKey === 'semaphore_group2_to_3' ? 'Capture → Position' : '0-Gap · G3 → G4'} Gate ${!curVal ? 'OPENED' : 'PAUSED'}`,
        });
        requestDagRefresh();
      }
    } catch (e: any) {
      setFeedback({ tone: 'err', text: e?.message || 'Semaphore toggle failed' });
    }
  };

  const handleEvaluateQualifiers = async () => {
    setIsEvaluatingQualifiers(true);
    try {
      const qs = activeDeviceSerial ? `?serial=${encodeURIComponent(activeDeviceSerial)}` : '';
      const res = await fetch(`${apiBase}/api/dag/nodes/verification_trigger/qualifiers${qs}`, { method: 'POST' });
      const data = await res.json().catch(() => ({}));
      setFeedback({
        tone: data.allowed ? 'ok' : 'err',
        text: data.message || (data.allowed ? 'Qualifiers passed' : 'Qualifiers blocked'),
      });
      requestDagRefresh();
    } catch (e: any) {
      setFeedback({ tone: 'err', text: e?.message || 'Qualifier check error' });
    } finally {
      setIsEvaluatingQualifiers(false);
    }
  };

  const handleSaveSqlConfig = async (overrideActions?: string[]) => {
    if (!activeNodeId) return;
    setIsSavingConfig(true);
    try {
      const res = await fetch(`${apiBase}/api/dag/nodes/${encodeURIComponent(activeNodeId)}/config`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          config: sqlConfig,
          attached_actions: overrideActions ?? attachedActions,
        }),
      });
      if (res.ok) {
        setFeedback({ tone: 'ok', text: `Saved SQL configuration for ${activeNodeId}` });
        requestDagRefresh();
      } else {
        setFeedback({ tone: 'err', text: 'Failed to save node SQL configuration' });
      }
    } catch (e: any) {
      setFeedback({ tone: 'err', text: e?.message || 'Save failed' });
    } finally {
      setIsSavingConfig(false);
    }
  };

  const handleResetSqlDefaults = async () => {
    if (!activeNodeId) return;
    setIsResettingDefaults(true);
    try {
      const res = await fetch(`${apiBase}/api/dag/nodes/${encodeURIComponent(activeNodeId)}/config/reset`, {
        method: 'POST',
      });
      if (res.ok) {
        const data = await res.json().catch(() => ({}));
        if (data.config && typeof data.config === 'object') setSqlConfig(data.config);
        setFeedback({ tone: 'ok', text: `Reset ${activeNodeId} to SQL defaults` });
        requestDagRefresh();
      }
    } catch (e: any) {
      setFeedback({ tone: 'err', text: e?.message || 'Reset failed' });
    } finally {
      setIsResettingDefaults(false);
    }
  };

  const handleSaveLoopParams = async () => {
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
      setFeedback({ tone: 'ok', text: 'Loop & device parameters applied' });
      requestDagRefresh();
    } catch (e: any) {
      setFeedback({ tone: 'err', text: e?.message || 'Failed saving parameters' });
    } finally {
      setIsSavingParams(false);
    }
  };

  const handleSaveTroubleshootConfig = async (nextCfg: typeof troubleshootCfg) => {
    setTroubleshootCfg(nextCfg);
    try {
      const res = await fetch(`${apiBase}/api/dag/nodes/troubleshoot_recovery/config`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ config: nextCfg }),
      });
      if (res.ok) {
        setFeedback({ tone: 'ok', text: 'Troubleshooting PIN guard configuration saved' });
        requestDagRefresh();
      }
    } catch (e: any) {
      setFeedback({ tone: 'err', text: e?.message || 'Failed saving recovery config' });
    }
  };

  const handleResetTeamsPinGuard = async () => {
    setIsResettingPinGuard(true);
    try {
      const res = await fetch(`${apiBase}/api/device/teams-pin-guard/reset`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reason: 'User reset PIN guard from DAG Inspector sidebar' }),
      });
      if (res.ok) {
        setFeedback({ tone: 'ok', text: 'Teams PIN (2992) lockout guard reset (armed for 1 attempt)' });
        requestDagRefresh();
      }
    } catch (e: any) {
      setFeedback({ tone: 'err', text: e?.message || 'Reset failed' });
    } finally {
      setIsResettingPinGuard(false);
    }
  };

  const handleSelfHeal = async (action: 'autofix_viewport' | 'prepare_editor') => {
    setFeedback({ tone: 'info', text: 'Running quick self-heal...' });
    try {
      if (action === 'autofix_viewport') {
        await fetch(`${apiBase}/api/device/autofix-viewport`, { method: 'POST' });
        setFeedback({ tone: 'ok', text: 'Viewport & IME healed' });
      } else {
        await fetch(`${apiBase}/api/device/kiosk/prepare-markdown-editor`, { method: 'POST' });
        setFeedback({ tone: 'ok', text: 'Editor maximized + dark mode enforced' });
      }
      requestDagRefresh();
    } catch (e: any) {
      setFeedback({ tone: 'err', text: e?.message || 'Self-heal error' });
    }
  };

  const handleToggleAttachedAction = async (actionId: string) => {
    const norm = normalizeActionId(actionId);
    const next = attachedActions.includes(norm)
      ? attachedActions.filter((a) => a !== norm)
      : [...attachedActions, norm];
    setAttachedActions(next);
    await handleSaveSqlConfig(next);
  };

  const handleScanLiveScreen = async () => {
    setIsScanningScreen(true);
    setScanResultSummary(null);
    try {
      const res = await fetch(`${apiBase}/api/dag/observations/scan`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ serial: activeDeviceSerial }),
      });
      if (res.ok) {
        const d = await res.json();
        const detCount = Array.isArray(d.detected) ? d.detected.length : 0;
        setScanResultSummary(
          detCount > 0
            ? `Detected ${detCount} screen issue(s): ${d.detected.map((x: any) => x.label || x.action_id).join(', ')}`
            : 'Live viewport scan clean — no modal/theme/IME obstructions detected'
        );
      } else {
        setScanResultSummary('Screen scan unavailable (no connected device)');
      }
    } catch {
      setScanResultSummary('Screen scan unavailable');
    } finally {
      setIsScanningScreen(false);
    }
  };

  const handleRunObservationAction = async (actionId: string) => {
    setRemediatingId(actionId);
    try {
      const res = await fetch(`${apiBase}/api/dag/observations/execute`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action_id: actionId, serial: activeDeviceSerial }),
      });
      const d = await res.json().catch(() => ({}));
      setFeedback({
        tone: res.ok && d.success !== false ? 'ok' : 'err',
        text: d.message || (res.ok ? `Executed ${actionId}` : `Action ${actionId} failed`),
      });
      requestDagRefresh();
    } catch (e: any) {
      setFeedback({ tone: 'err', text: e?.message || 'Execution failed' });
    } finally {
      setRemediatingId(null);
    }
  };

  const openDataStoreSurface = (storeId: string) => {
    if (storeId === 'store_bundle_maps') onOpenBundleMap?.();
    else if (storeId === 'store_frames') onOpenLiveViewport?.();
    else if (storeId === 'store_document_lines') onOpenVerifiedLines?.();
    else if (storeId === 'store_vfs_sandbox' || storeId === 'store_verification_runs') onOpenAnalyzerSurface?.('bridge');
  };

  // Render dynamic SQL config field control using canonical DagConfigDescriptor schema
  const renderSqlDescriptorInput = (desc: DagConfigDescriptor) => {
    const fKey = desc.field_key;
    const val = sqlConfig[fKey] !== undefined ? sqlConfig[fKey] : (desc.value !== undefined ? desc.value : desc.default_value);
    const isModified = desc.default_value !== undefined && val !== desc.default_value;

    if (desc.data_type === 'boolean') {
      return (
        <label
          key={fKey}
          className={`dag-sql-field-card bool ${isModified ? 'modified' : ''}`}
          data-testid={`dynamic-field-${fKey}`}
        >
          <input
            type="checkbox"
            data-testid={`dynamic-input-${fKey}`}
            checked={Boolean(val)}
            onChange={(e) => setSqlConfig((prev) => ({ ...prev, [fKey]: e.target.checked }))}
          />
          <div style={{ minWidth: 0, flex: 1 }}>
            <div className="dag-sql-field-label">
              <span>{desc.label}</span>
              <span className="dag-sql-field-key">{fKey}</span>
            </div>
            {desc.description && <div className="dag-sql-field-desc">{desc.description}</div>}
          </div>
        </label>
      );
    }

    return (
      <div
        key={fKey}
        className={`dag-sql-field-card ${isModified ? 'modified' : ''}`}
        data-testid={`dynamic-field-${fKey}`}
      >
        <div className="dag-sql-field-label">
          <span>{desc.label}</span>
          {desc.unit && <span className="dag-sql-field-unit">{desc.unit}</span>}
          <span className="dag-sql-field-key">{fKey}</span>
        </div>
        {desc.data_type === 'select' && Array.isArray(desc.options) ? (
          <select
            className="dag-sql-input"
            data-testid={`dynamic-input-${fKey}`}
            value={String(val ?? '')}
            onChange={(e) => setSqlConfig((prev) => ({ ...prev, [fKey]: e.target.value }))}
          >
            {desc.options.map((opt) => (
              <option key={String(opt.value)} value={String(opt.value)}>
                {opt.label || opt.value}
              </option>
            ))}
          </select>
        ) : desc.data_type === 'integer' || desc.data_type === 'number' ? (
          <input
            type="number"
            className="dag-sql-input"
            data-testid={`dynamic-input-${fKey}`}
            value={val ?? ''}
            min={desc.min_value ?? undefined}
            max={desc.max_value ?? undefined}
            step={desc.step_value ?? (desc.data_type === 'number' ? 0.1 : 1)}
            onChange={(e) => {
              const raw = e.target.value;
              const num = desc.data_type === 'integer' ? parseInt(raw, 10) : parseFloat(raw);
              setSqlConfig((prev) => ({ ...prev, [fKey]: Number.isNaN(num) ? raw : num }));
            }}
          />
        ) : (
          <input
            type="text"
            className="dag-sql-input"
            data-testid={`dynamic-input-${fKey}`}
            value={typeof val === 'object' && val !== null ? JSON.stringify(val) : String(val ?? '')}
            onChange={(e) => setSqlConfig((prev) => ({ ...prev, [fKey]: e.target.value }))}
          />
        )}
        {desc.description && <div className="dag-sql-field-desc">{desc.description}</div>}
      </div>
    );
  };

  const groupedDescriptors = useMemo(() => {
    if (logicSteps.length === 0) {
      return [{ step: null as DagLogicStep | null, fields: configDescriptors }];
    }
    const usedKeys = new Set<string>();
    const sections = logicSteps.map((st) => {
      const fields = configDescriptors.filter((d) => {
        const hit = d.logic_step_key === st.step_key;
        if (hit) usedKeys.add(d.field_key);
        return hit;
      });
      return { step: st as DagLogicStep | null, fields };
    });
    const leftover = configDescriptors.filter((d) => !usedKeys.has(d.field_key));
    if (leftover.length > 0) {
      sections.push({ step: null, fields: leftover });
    }
    return sections.filter((s) => s.step || s.fields.length > 0);
  }, [configDescriptors, logicSteps]);

  // =========================================================================
  // VIEW A: NODE INSPECTION (3 Simultaneous Map-Style Columns — ZERO Tabs!)
  // =========================================================================
  if (target.kind === 'node') {
    const nodeMeta = NODES_METADATA.find((n) => n.id === target.nodeId) || NODES_METADATA[0];
    const placement = NODE_PLACEMENTS.find((p) => p.id === target.nodeId);
    const liveStatus = getStepStatus(target.nodeId);
    const nodeData = dagStatus?.dag?.nodes?.[target.nodeId] || {};
    const timings = nodeData.timings || null;
    const traceInsights: string[] = Array.isArray(nodeData.trace_insights) ? nodeData.trace_insights : [];
    const accent = liveStatus.isError ? '#f87171' : nodeMeta.accentColor || '#38bdf8';

    const incomingEdges = PIPELINE_EDGES.filter((e) => e.to === target.nodeId);
    const outgoingEdges = PIPELINE_EDGES.filter((e) => e.from === target.nodeId);
    const readStores = DATA_STORES.filter((s) => placement?.reads.includes(s.id));
    const writeStores = DATA_STORES.filter((s) => placement?.writes.includes(s.id));

    const troubleshootNodeState = dagStatus?.dag?.nodes?.troubleshoot_recovery || {};
    const teamsPinGuard: TeamsPinGuardState | null =
      troubleshootNodeState.teams_pin_guard || dagStatus?.teams_pin_guard || null;
    const isTroubleshootLockout = Boolean(teamsPinGuard?.locked);
    const troubleshootSteps: TroubleshootingStepState[] =
      Array.isArray(troubleshootNodeState.steps) && troubleshootNodeState.steps.length > 0
        ? troubleshootNodeState.steps
        : DEFAULT_TROUBLESHOOT_STEPS;

    const partMetadataNodeState = dagStatus?.dag?.nodes?.part_metadata_scan || {};
    const partDirStructNodeState = dagStatus?.dag?.nodes?.part_directory_structure || {};
    const partCodescanIdxNodeState = dagStatus?.dag?.nodes?.part_codescan_index || {};
    const fileMarkerNodeState = dagStatus?.dag?.nodes?.file_marker_detect || {};
    const liveScanPage = fileMarkerNodeState.current_scan_page || dagStatus?.current_scan_page || null;
    const liveActiveFileMarker = fileMarkerNodeState.active_file_marker || dagStatus?.active_file_marker || null;

    const nodeEvents = eventsLog
      .filter((ev) => {
        const m = `${ev.message || ''} ${ev.category || ''}`.toLowerCase();
        return m.includes(target.nodeId.replace(/_/g, ' ')) || m.includes(nodeMeta.shortName.toLowerCase()) || ev.dag === nodeMeta.group;
      })
      .slice(-8)
      .reverse();

    return (
      <div
        className="dag-right-inspector-workspace"
        data-testid="dag-inspector-workspace"
        data-inspector-kind="node"
        data-inspector-node-id={target.nodeId}
        style={{ ['--inspector-accent' as any]: accent }}
      >
        {/* Top Tinted Header Banner (Mimicking Bundle Map Header) */}
        <div className="dag-inspector-header" data-testid={`dag-inspector-node-${target.nodeId}`}>
          <div className="dag-inspector-header-left">
            <div className="bundle-map-title-line">
              <GitBranch size={15} color={accent} />
              <span
                className="dag-inspector-kind-badge"
                style={{ background: `${accent}26`, color: accent, borderColor: `${accent}66` }}
              >
                NODE {placement?.groupCode || 'G'}.{nodeMeta.step}
              </span>
              <h2 className="bundle-map-filename" data-testid="dag-inspector-title">
                {nodeMeta.fullName}
              </h2>
              <span
                className={`bundle-map-meta-tag ${
                  liveStatus.isError
                    ? 'tag-gap-alert'
                    : liveStatus.isRunning
                      ? 'tag-parse'
                      : liveStatus.isDone
                        ? 'tag-stopgate'
                        : 'tag-eof'
                }`}
                data-testid="dag-inspector-status-badge"
              >
                {liveStatus.isRunning ? <RotateCw size={10} className="spin" /> : liveStatus.isDone ? <Check size={10} /> : null}
                <span>{liveStatus.isRunning ? 'ACTIVE' : liveStatus.statusLabel || 'READY'}</span>
              </span>
              {placement?.triggerTag && (
                <span className="bundle-map-meta-tag tag-eof">
                  <Zap size={9} />
                  <span>{placement.triggerTag}</span>
                </span>
              )}
            </div>

            <div className="bundle-map-kpis-row">
              <span className="bundle-map-kpi">
                Group: <strong>{placement?.groupCode || nodeMeta.group}</strong>
              </span>
              <span className="bundle-map-kpi">
                Duration:{' '}
                <strong>
                  {typeof nodeData.duration_ms === 'number' ? `${nodeData.duration_ms}ms` : 'Idle'}
                </strong>
              </span>
              <span className="bundle-map-kpi kpi-cyan">
                <strong>{incomingEdges.length}</strong> In · <strong>{outgoingEdges.length}</strong> Out
              </span>
              <span className="bundle-map-kpi kpi-amber">
                <strong>{readStores.length}</strong>R / <strong>{writeStores.length}</strong>W Stores
              </span>
              <span className="bundle-map-kpi">
                <strong>{configDescriptors.length}</strong> SQL Params
              </span>
              <span className="bundle-map-kpi">
                <strong>{attachedActions.length}</strong> Actions
              </span>
            </div>
          </div>

          <div className="bundle-map-header-actions">
            {/* Multi-Surface Column Toggle (Zero Tabs — ALL 3 Visible by Default!) */}
            <div className="bundle-map-layout-toggle" role="group" aria-label="DAG Inspector Surface Columns">
              <button
                type="button"
                className={layoutMode === 'all' ? 'active' : ''}
                data-testid="dag-inspector-layout-all"
                onClick={() => setLayoutMode('all')}
                title="Show Details, Dynamic SQL Config, and Connectors & Actions simultaneously side-by-side"
              >
                All 3
              </button>
              <button
                type="button"
                className={layoutMode === 'p12' ? 'active' : ''}
                onClick={() => setLayoutMode('p12')}
                title="Focus on Details + Dynamic SQL Config"
              >
                Details + Config
              </button>
              <button
                type="button"
                className={layoutMode === 'p23' ? 'active' : ''}
                onClick={() => setLayoutMode('p23')}
                title="Focus on Dynamic SQL Config + Connectors & Actions"
              >
                Config + Edges
              </button>
            </div>

            <button
              type="button"
              className="bundle-map-action-btn reocr-highlight"
              data-testid="dag-inspector-run-node-btn"
              disabled={runningNodeId === target.nodeId}
              onClick={() => void handleRunNodeIsolated(target.nodeId)}
              title={`Execute ${nodeMeta.shortName} in isolation`}
            >
              {runningNodeId === target.nodeId ? (
                <RotateCw size={12} className="spin" />
              ) : target.nodeId === 'troubleshoot_recovery' ? (
                <Wrench size={12} />
              ) : (
                <Play size={12} />
              )}
              <span>{runningNodeId === target.nodeId ? 'Running...' : 'Run Node'}</span>
            </button>

            <button
              type="button"
              className="bundle-map-action-btn"
              data-testid="dag-inspector-save-config-btn"
              disabled={isSavingConfig}
              onClick={() => void handleSaveSqlConfig()}
              title="Save dynamic SQL node configuration & attached observation actions"
            >
              <Save size={12} />
              <span>{isSavingConfig ? 'Saving...' : 'Save Configuration'}</span>
            </button>

            <button
              type="button"
              className="bundle-map-action-btn icon-only"
              onClick={() => {
                void fetchNodeConfigAndCatalog(target.nodeId);
                requestDagRefresh();
              }}
              disabled={isLoadingConfig}
              title="Reload live node state & SQL config"
            >
              <RefreshCw size={12} className={isLoadingConfig ? 'spin' : ''} />
            </button>

            <button
              type="button"
              className="bundle-map-action-btn icon-only close-btn"
              data-testid="close-dag-inspector-btn"
              onClick={onClose}
              title="Close DAG Inspector Sidebar"
            >
              <X size={14} />
            </button>
          </div>
        </div>

        {feedback && (
          <div className={`dag-inspector-feedback tone-${feedback.tone}`} data-testid="dag-inspector-feedback">
            <Activity size={12} />
            <span>{feedback.text}</span>
            <button type="button" onClick={() => setFeedback(null)} aria-label="Dismiss notice">
              <X size={11} />
            </button>
          </div>
        )}

        {/* 3 Simultaneous Side-by-Side Full-Height Surface Columns (ZERO Tabs!) */}
        <div className={`dag-inspector-panes layout-${layoutMode}`}>
          {/* COLUMN 1: Details, Logic Steps, Specialized Inspector & Data Stores */}
          {layoutMode !== 'p23' && (
            <section className="bundle-map-pane dag-inspector-pane" data-testid="dag-inspector-pane-details">
              <div className="bundle-map-pane-header">
                <div className="bundle-map-pane-title">
                  <Activity size={13} color={accent} />
                  <span>1. Details, Logic &amp; Telemetry</span>
                </div>
                <span className="dag-pane-subpill">{liveStatus.metricLabel || nodeMeta.subhead}</span>
              </div>

              <div className="dag-inspector-pane-body">
                <p className="dag-inspector-desc">{nodeMeta.desc}</p>

                {/* Timings strip */}
                {timings && (
                  <div className="dag-detail-timings-grid">
                    <div><span>TOTAL</span><strong>{timings.duration_ms ?? 0}ms</strong></div>
                    <div><span>PRECHECK</span><strong>{timings.precheck_ms ?? 0}ms</strong></div>
                    <div><span>ACTION</span><strong>{timings.action_ms ?? 0}ms</strong></div>
                    <div>
                      <span>HEALING</span>
                      <strong style={{ color: (timings.healing_ms || 0) > 0 ? '#fbbf24' : undefined }}>
                        {timings.healing_ms ?? 0}ms
                      </strong>
                    </div>
                  </div>
                )}

                {/* Diagnostic Error / Trace Insights */}
                {(nodeData.error || traceInsights.length > 0) && (
                  <div className="dag-detail-error-box">
                    <div style={{ display: 'flex', alignItems: 'center', gap: '5px', fontWeight: 700, color: '#fca5a5', marginBottom: '4px' }}>
                      <AlertTriangle size={12} />
                      <span>Diagnostic Alert</span>
                    </div>
                    {nodeData.error && <div style={{ fontSize: '11px', color: '#fecaca', lineHeight: 1.4 }}>{nodeData.error}</div>}
                    {traceInsights.slice(0, 4).map((ins, i) => (
                      <div key={i} style={{ fontSize: '10px', color: '#e2e8f0', fontFamily: 'var(--font-mono)', marginTop: '3px' }}>
                        • {ins}
                      </div>
                    ))}
                  </div>
                )}

                {/* Specialized Live Node Telemetry Cards */}
                {target.nodeId === 'troubleshoot_recovery' && (
                  <div className="dag-surface-card" data-testid="troubleshoot-inspector">
                    <div className={`dag-pin-guard-card ${isTroubleshootLockout ? 'locked' : 'armed'}`}>
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px', flexWrap: 'wrap' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                          {isTroubleshootLockout ? <ShieldAlert size={14} color="#f87171" /> : <ShieldCheck size={14} color="#34d399" />}
                          <div>
                            <div style={{ fontSize: '11px', fontWeight: 700, color: isTroubleshootLockout ? '#fca5a5' : '#6ee7b7' }}>
                              PIN 2992 Guard: {isTroubleshootLockout ? 'TRIPPED' : 'ARMED (1x MAX)'}
                            </div>
                            <div style={{ fontSize: '9.5px', color: '#94a3b8', fontFamily: 'var(--font-mono)' }}>
                              Attempts: {teamsPinGuard?.attempts_this_incident ?? 0}/{teamsPinGuard?.max_auto_attempts ?? 1} · {teamsPinGuard?.last_outcome || 'idle'}
                            </div>
                          </div>
                        </div>
                        <button
                          type="button"
                          className="bundle-map-action-btn"
                          data-testid="reset-teams-pin-guard-btn"
                          disabled={isResettingPinGuard}
                          onClick={() => void handleResetTeamsPinGuard()}
                        >
                          <RotateCw size={10} className={isResettingPinGuard ? 'spin' : ''} />
                          <span>Reset Guard</span>
                        </button>
                      </div>
                      <div style={{ marginTop: '6px', display: 'flex', flexDirection: 'column', gap: '3px', fontSize: '9.5px', color: '#94a3b8', fontFamily: 'var(--font-mono)' }}>
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                          <Smartphone size={10} /> Display #0: OS Keyguard (1213) vs Corporate Portal (2992)
                        </span>
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                          <Monitor size={10} /> Desktop: Blank-White Auth vs Editor Gutter
                        </span>
                      </div>
                    </div>

                    <div className="dag-troubleshoot-steps-list" data-testid="troubleshoot-steps-list" style={{ marginTop: '8px' }}>
                      {troubleshootSteps.map((ts) => {
                        const isGood = ts.status === 'passed' || ts.status === 'healed';
                        const isBad = ts.status === 'blocked' || ts.status === 'failed';
                        const isRun = ts.status === 'running';
                        return (
                          <div key={ts.id} className={`dag-troubleshoot-step-row ${ts.status}`}>
                            <div className="dag-ts-step-icon">
                              {isRun ? <RotateCw size={11} className="spin" color="#f59e0b" /> : isGood ? <CheckCircle2 size={11} color="#34d399" /> : isBad ? <XCircle size={11} color="#f87171" /> : <Circle size={10} color="#64748b" />}
                            </div>
                            <div style={{ flex: 1, minWidth: 0 }}>
                              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px' }}>
                                <span style={{ fontSize: '10.5px', fontWeight: 700, color: '#f0f6fc' }}>{ts.step}. {ts.label}</span>
                                <span className={`dag-ts-status-tag ${ts.status}`}>{ts.status.toUpperCase()}</span>
                              </div>
                              <div style={{ fontSize: '9.5px', color: isBad ? '#fecaca' : '#94a3b8', marginTop: '1px' }}>
                                {ts.detail || ts.description || 'Ready'}
                              </div>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                {target.nodeId === 'part_metadata_scan' && Array.isArray(partMetadataNodeState.parts_metadata) && partMetadataNodeState.parts_metadata.length > 0 && (
                  <div className="dag-surface-card" data-testid="part-metadata-inspector">
                    <div className="dag-surface-card-title">Hydrated Bundle Parts (_map.md)</div>
                    <div className="dag-mini-table-wrap">
                      <table className="dag-mini-table">
                        <thead>
                          <tr><th>Part</th><th>Files</th><th>Lines</th><th>Size</th></tr>
                        </thead>
                        <tbody>
                          {partMetadataNodeState.parts_metadata.map((pt: any) => (
                            <tr key={`pm_${pt.part_number}`}>
                              <td style={{ color: pt.header_verified ? '#34d399' : '#fbbf24', fontWeight: 700 }}>Pt {pt.part_number}</td>
                              <td>{pt.files_in_part ?? 0}</td>
                              <td style={{ color: '#38bdf8' }}>{Number(pt.declared_lines || 0).toLocaleString()}</td>
                              <td>{pt.part_size_label || `${pt.part_size_kb ?? 0} KB`}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                {target.nodeId === 'part_directory_structure' && Array.isArray(partDirStructNodeState.parts_directory_structure) && partDirStructNodeState.parts_directory_structure.length > 0 && (
                  <div className="dag-surface-card" data-testid="part-directory-structure-inspector">
                    <div className="dag-surface-card-title">Map directoryStructure Coverage</div>
                    <div className="dag-mini-table-wrap">
                      <table className="dag-mini-table">
                        <thead>
                          <tr><th>Part</th><th>Dir Files</th><th>Ranged</th><th>Match</th></tr>
                        </thead>
                        <tbody>
                          {partDirStructNodeState.parts_directory_structure.map((pt: any) => (
                            <tr key={`ds_${pt.part_number}`}>
                              <td style={{ color: '#c084fc', fontWeight: 700 }}>Pt {pt.part_number}</td>
                              <td>{pt.dir_file_count ?? 0}</td>
                              <td style={{ color: '#38bdf8' }}>{pt.ranged_file_count ?? 0}</td>
                              <td style={{ color: pt.count_matched ? '#34d399' : '#fbbf24' }}>{pt.count_matched ? 'MATCH' : 'CHECK'}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                {target.nodeId === 'part_codescan_index' && partCodescanIdxNodeState.last_stop_gate_reason && (
                  <div className="dag-surface-card" data-testid="part-codescan-index-inspector">
                    <div className="dag-surface-card-title">CODESCAN_MAP_END Stop Gate</div>
                    <div style={{ fontSize: '10.5px', fontFamily: 'var(--font-mono)', color: partCodescanIdxNodeState.stop_gate_active ? '#34d399' : '#fbbf24' }}>
                      {partCodescanIdxNodeState.last_stop_gate_reason}
                    </div>
                  </div>
                )}

                {target.nodeId === 'file_marker_detect' && (
                  <div className="dag-surface-card" data-testid="active-file-marker-card">
                    <div className="dag-surface-card-title">Live File Marker Tracking</div>
                    <div style={{ fontSize: '10.5px', fontFamily: 'var(--font-mono)', color: '#38bdf8', marginBottom: '6px' }}>
                      {liveScanPage
                        ? `Part ${liveScanPage.part_number}/${liveScanPage.total_parts} · Pg ${liveScanPage.page_index} (L${liveScanPage.top_line}–L${liveScanPage.bottom_line})`
                        : 'Awaiting frame capture'}
                    </div>
                    {liveActiveFileMarker && (
                      <div style={{ fontSize: '10.5px', color: '#34d399', fontFamily: 'var(--font-mono)', wordBreak: 'break-all' }}>
                        #{liveActiveFileMarker.file_number || 1} {liveActiveFileMarker.path || liveActiveFileMarker.normalized_path} ({liveActiveFileMarker.lines || 0}L · {liveActiveFileMarker.size || 0}B)
                      </div>
                    )}
                  </div>
                )}

                {/* Underlying Atomic Actions */}
                {placement && placement.actions.length > 0 && (
                  <div className="dag-surface-card">
                    <div className="dag-surface-card-title">Underlying Atomic Actions ({placement.actions.length})</div>
                    <div className="dag-atomic-actions-list">
                      {placement.actions.map((act, i) => (
                        <div key={act.key} className="dag-atomic-action-row">
                          <span className="dag-atomic-step-num">{i + 1}</span>
                          <div style={{ minWidth: 0, flex: 1 }}>
                            <div className="dag-atomic-action-label">{act.label}</div>
                            <div className="dag-atomic-action-fn">{act.handler}()</div>
                          </div>
                          {liveStatus.isDone && <CheckCircle2 size={11} color="#34d399" />}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Data Table Stores (Reads & Writes) */}
                {(readStores.length > 0 || writeStores.length > 0) && (
                  <div className="dag-surface-card">
                    <div className="dag-surface-card-title">Data Table Stores &amp; Persistence</div>
                    <div className="dag-stores-chip-list">
                      {readStores.map((st) => (
                        <button
                          key={`r_${st.id}`}
                          type="button"
                          className="dag-store-link-row read"
                          onClick={() => openDataStoreSurface(st.id)}
                          title={`Reads ${st.tables}`}
                        >
                          <span className="dag-io-badge read">READ</span>
                          {st.engine.includes('Disk') ? <HardDrive size={11} color={st.accent} /> : <Database size={11} color={st.accent} />}
                          <span className="dag-store-link-name">{st.title}</span>
                          <span className="dag-store-link-tables">{st.tables}</span>
                        </button>
                      ))}
                      {writeStores.map((st) => (
                        <button
                          key={`w_${st.id}`}
                          type="button"
                          className="dag-store-link-row write"
                          onClick={() => openDataStoreSurface(st.id)}
                          title={`Writes ${st.tables}`}
                        >
                          <span className="dag-io-badge write">WRITE</span>
                          {st.engine.includes('Disk') ? <HardDrive size={11} color={st.accent} /> : <Database size={11} color={st.accent} />}
                          <span className="dag-store-link-name">{st.title}</span>
                          <span className="dag-store-link-tables">{st.tables}</span>
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {/* Recent Live Events for this Node */}
                {nodeEvents.length > 0 && (
                  <div className="dag-surface-card">
                    <div className="dag-surface-card-title">Recent Live Operations</div>
                    <div className="dag-node-events-mini">
                      {nodeEvents.map((ev) => (
                        <div key={ev.id} className="dag-node-event-line" title={ev.message}>
                          <span className="dag-node-event-ts">{ev.timestamp}</span>
                          <span className="dag-node-event-msg">{ev.message}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </section>
          )}

          {/* COLUMN 2: Dynamic SQL Config, Logic Steps & Loop Parameters (NO Tabs!) */}
          <section
            className="bundle-map-pane dag-inspector-pane"
            data-testid="dag-inspector-pane-config"
          >
            <div className="bundle-map-pane-header">
              <div className="bundle-map-pane-title">
                <Sliders size={13} color="#a78bfa" />
                <span>2. Dynamic SQL Config &amp; Parameters</span>
              </div>
              <button
                type="button"
                className="dag-pane-mini-btn"
                data-testid="reset-sql-defaults-btn"
                disabled={isResettingDefaults}
                onClick={() => void handleResetSqlDefaults()}
                title="Reset all SQL parameters for this node to factory defaults"
              >
                <RotateCcw size={10} className={isResettingDefaults ? 'spin' : ''} />
                <span>Reset Defaults</span>
              </button>
            </div>

            <div className="dag-inspector-pane-body" data-testid="dynamic-sql-config-panel">
              {groupedDescriptors.length > 0 && configDescriptors.length > 0 ? (
                groupedDescriptors.map((sec, sIdx) => (
                  <div
                    key={sec.step ? sec.step.step_key : `unscoped_${sIdx}`}
                    className="dag-surface-card"
                    data-testid={sec.step ? `logic-step-section-${sec.step.step_key}` : undefined}
                  >
                    {sec.step ? (
                      <div className="dag-logic-step-header">
                        <div className="dag-surface-card-title" style={{ marginBottom: '2px' }}>
                          Step {sec.step.step_order}: {sec.step.title}
                        </div>
                        {sec.step.description && (
                          <div className="dag-sql-field-desc">{sec.step.description}</div>
                        )}
                      </div>
                    ) : (
                      <div className="dag-surface-card-title">Node SQL Parameters</div>
                    )}
                    <div className="dag-sql-fields-stack">
                      {sec.fields.map((d) => renderSqlDescriptorInput(d))}
                    </div>
                  </div>
                ))
              ) : (
                <div className="dag-surface-card">
                  <div className="dag-surface-card-title">Dynamic SQL Schema</div>
                  <div className="dag-sql-field-desc">
                    {isLoadingConfig
                      ? 'Loading dynamic SQL parameter descriptors...'
                      : 'No custom SQL override fields registered for this node — use Loop & Surface controls below.'}
                  </div>
                </div>
              )}

              {/* Troubleshooting Toggle Checklist (directly visible for Recovery Node) */}
              {target.nodeId === 'troubleshoot_recovery' && (
                <div className="dag-surface-card" data-testid="troubleshoot-config-panel">
                  <div className="dag-surface-card-title">Recovery &amp; PIN Lockout Guard Choices</div>
                  <div className="dag-toggle-list">
                    {(
                      [
                        { key: 'auto_trigger_on_tracking_loss', label: 'Auto-trigger on line-tracking loss' },
                        { key: 'check_phone_corporate_portal', label: 'Inspect Phone Display #0 for Corporate Portal PIN' },
                        { key: 'auto_submit_teams_pin', label: 'Allow single guarded Teams PIN (2992) entry' },
                        { key: 'halt_on_pin_failure_lockout_guard', label: 'Trip lockout breaker immediately if PIN fails' },
                        { key: 'maximize_and_reposition_window', label: 'Maximize & reposition unmaximized editor window' },
                        { key: 'restore_editor_surface', label: 'Restore Fullscreen, Edit Mode & Dark Mode' },
                        { key: 'align_to_frontier_line', label: 'Re-align viewport to capture frontier after recovery' },
                      ] as const
                    ).map((item) => (
                      <label key={item.key} className="dag-sql-field-card bool">
                        <input
                          type="checkbox"
                          checked={Boolean(troubleshootCfg[item.key])}
                          onChange={(e) =>
                            void handleSaveTroubleshootConfig({
                              ...troubleshootCfg,
                              [item.key]: e.target.checked,
                            })
                          }
                        />
                        <span className="dag-sql-field-label">{item.label}</span>
                      </label>
                    ))}
                  </div>
                </div>
              )}

              {/* Loop & Quick-Heal Surface Parameters */}
              <div className="dag-surface-card">
                <div className="dag-surface-card-title">Loop Pacing &amp; Quick Self-Heal</div>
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
                    <span>Settle (ms)</span>
                    <input
                      type="number"
                      value={settleDelayMs}
                      onChange={(e) => setSettleDelayMs(Number(e.target.value) || 50)}
                    />
                  </label>
                  <label>
                    <span>Headless</span>
                    <button
                      type="button"
                      className={`dag-pane-mini-btn ${headlessMode ? 'active' : ''}`}
                      onClick={() => setHeadlessMode((h) => !h)}
                      style={{ height: '26px', justifyContent: 'center' }}
                    >
                      <Zap size={10} />
                      <span>{headlessMode ? 'ON' : 'OFF'}</span>
                    </button>
                  </label>
                </div>

                <div className="dag-quick-heal-row">
                  <button type="button" className="dag-pane-mini-btn" onClick={() => void handleSelfHeal('autofix_viewport')}>
                    <Sparkles size={10} color="#34d399" />
                    <span>Heal Viewport</span>
                  </button>
                  <button type="button" className="dag-pane-mini-btn" onClick={() => void handleSelfHeal('prepare_editor')}>
                    <span>Maximize + Dark</span>
                  </button>
                  <button
                    type="button"
                    className="dag-pane-mini-btn"
                    onClick={() => onToggleProhibitKeyboard?.(!desktopKeyboardProhibited)}
                  >
                    <span>IME: {desktopKeyboardProhibited ? 'GUARDED' : 'OPEN'}</span>
                  </button>
                  <button
                    type="button"
                    className="dag-pane-mini-btn primary"
                    disabled={isSavingParams}
                    onClick={() => void handleSaveLoopParams()}
                    style={{ marginLeft: 'auto' }}
                  >
                    <span>{isSavingParams ? 'Applying...' : 'Apply Loop'}</span>
                  </button>
                </div>
              </div>
            </div>
          </section>

          {/* COLUMN 3: Connectors, Pipeline Semaphores & Observation Actions */}
          {layoutMode !== 'p12' && (
            <section className="bundle-map-pane dag-inspector-pane" data-testid="dag-inspector-pane-connectors">
              <div className="bundle-map-pane-header">
                <div className="bundle-map-pane-title">
                  <Network size={13} color="#22d3ee" />
                  <span>3. Connectors, Gates &amp; Actions</span>
                </div>
                <span className="dag-pane-subpill">
                  {incomingEdges.length + outgoingEdges.length} edges
                </span>
              </div>

              <div className="dag-inspector-pane-body">
                {/* Incoming & Outgoing Connectors */}
                <div className="dag-surface-card">
                  <div className="dag-surface-card-title">
                    Outgoing Connectors ({outgoingEdges.length})
                  </div>
                  {outgoingEdges.length > 0 ? (
                    <div className="dag-edges-surface-list">
                      {outgoingEdges.map((edge) => {
                        const enabled = isEdgeConnected(edge.from, edge.to);
                        const toMeta = NODES_METADATA.find((n) => n.id === edge.to);
                        const busy = togglingEdgeKey === `${edge.from}->${edge.to}`;
                        return (
                          <div key={`out_${edge.from}_${edge.to}`} className={`dag-edge-surface-row ${enabled ? 'linked' : 'severed'}`}>
                            <button
                              type="button"
                              className="dag-edge-surface-jump"
                              onClick={() => onSelectTarget({ kind: 'connector', from: edge.from, to: edge.to })}
                              title="Inspect this connector in detail"
                            >
                              <ArrowRight size={11} color={enabled ? edge.accent : '#f87171'} />
                              <span className="dag-edge-surface-name">
                                {edge.bridgeLabel || edge.label || toMeta?.shortName || edge.to}
                              </span>
                              {(edge.bridgeLabel || edge.label) && (
                                <span className="dag-edge-surface-target">→ {toMeta?.shortName || edge.to}</span>
                              )}
                            </button>
                            <button
                              type="button"
                              className={`dag-edge-toggle-chip ${enabled ? 'on' : 'off'}`}
                              disabled={busy}
                              onClick={() => void handleToggleConnector(edge.from, edge.to, !enabled)}
                            >
                              {busy ? '...' : enabled ? 'ON' : 'OFF'}
                            </button>
                          </div>
                        );
                      })}
                    </div>
                  ) : (
                    <div className="dag-sql-field-desc">Terminal node (no outgoing edges).</div>
                  )}

                  <div className="dag-surface-card-title" style={{ marginTop: '10px' }}>
                    Incoming Connectors ({incomingEdges.length})
                  </div>
                  {incomingEdges.length > 0 ? (
                    <div className="dag-edges-surface-list">
                      {incomingEdges.map((edge) => {
                        const enabled = isEdgeConnected(edge.from, edge.to);
                        const fromMeta = NODES_METADATA.find((n) => n.id === edge.from);
                        const busy = togglingEdgeKey === `${edge.from}->${edge.to}`;
                        return (
                          <div key={`in_${edge.from}_${edge.to}`} className={`dag-edge-surface-row ${enabled ? 'linked' : 'severed'}`}>
                            <button
                              type="button"
                              className="dag-edge-surface-jump"
                              onClick={() => onSelectTarget({ kind: 'connector', from: edge.from, to: edge.to })}
                              title="Inspect incoming connector"
                            >
                              <Link2 size={11} color={enabled ? edge.accent : '#f87171'} />
                              <span className="dag-edge-surface-name">{fromMeta?.shortName || edge.from}</span>
                              {edge.bridgeLabel && <span className="dag-edge-surface-target">{edge.bridgeLabel}</span>}
                            </button>
                            <button
                              type="button"
                              className={`dag-edge-toggle-chip ${enabled ? 'on' : 'off'}`}
                              disabled={busy}
                              onClick={() => void handleToggleConnector(edge.from, edge.to, !enabled)}
                            >
                              {busy ? '...' : enabled ? 'ON' : 'OFF'}
                            </button>
                          </div>
                        );
                      })}
                    </div>
                  ) : (
                    <div className="dag-sql-field-desc">Pipeline entry node (triggered externally).</div>
                  )}
                </div>

                {/* Pipeline Semaphore Gates */}
                <div className="dag-surface-card">
                  <div className="dag-surface-card-title">Pipeline Semaphore Gates</div>
                  <div className="dag-semaphores-stack">
                    <button
                      type="button"
                      className={`dag-semaphore-btn ${dagStatus?.dag?.semaphore_group2_to_3 !== false ? 'open' : 'paused'}`}
                      onClick={() => void handleToggleSemaphore('semaphore_group2_to_3')}
                    >
                      {dagStatus?.dag?.semaphore_group2_to_3 !== false ? <Unlock size={11} color="#34d399" /> : <Lock size={11} color="#f87171" />}
                      <span>Capture → Position Gate</span>
                      <strong>{dagStatus?.dag?.semaphore_group2_to_3 !== false ? 'OPEN' : 'PAUSED'}</strong>
                    </button>
                    <button
                      type="button"
                      className={`dag-semaphore-btn ${dagStatus?.dag?.semaphore_group3_to_4 !== false ? 'open' : 'paused'}`}
                      onClick={() => void handleToggleSemaphore('semaphore_group3_to_4')}
                    >
                      {dagStatus?.dag?.semaphore_group3_to_4 !== false ? <Unlock size={11} color="#22d3ee" /> : <Lock size={11} color="#f87171" />}
                      <span>0-Gap · G3 → G4 OCR Gate</span>
                      <strong>{dagStatus?.dag?.semaphore_group3_to_4 !== false ? 'OPEN' : 'PAUSED'}</strong>
                    </button>
                  </div>
                </div>

                {/* Attached Observation & Self-Healing Plugins */}
                <div className="dag-surface-card">
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px', marginBottom: '6px' }}>
                    <div className="dag-surface-card-title" style={{ margin: 0 }}>
                      Observation Actions ({attachedActions.length}/{allActions.length})
                    </div>
                    <button
                      type="button"
                      className="dag-pane-mini-btn"
                      disabled={isScanningScreen}
                      onClick={() => void handleScanLiveScreen()}
                    >
                      <Eye size={10} />
                      <span>{isScanningScreen ? 'Scanning...' : 'Scan Screen'}</span>
                    </button>
                  </div>
                  {scanResultSummary && (
                    <div className="dag-scan-summary-note">{scanResultSummary}</div>
                  )}
                  <div className="dag-obs-actions-list">
                    {allActions.map((act) => {
                      const normId = normalizeActionId(act.action_id);
                      const isAttached = attachedActions.includes(normId);
                      const isRunningAct = remediatingId === act.action_id;
                      return (
                        <div key={act.action_id} className={`dag-obs-action-row ${isAttached ? 'attached' : ''}`}>
                          <label className="dag-obs-action-toggle">
                            <input
                              type="checkbox"
                              checked={isAttached}
                              onChange={() => void handleToggleAttachedAction(act.action_id)}
                            />
                            <div style={{ minWidth: 0, flex: 1 }}>
                              <div className="dag-obs-action-title">
                                <span>{act.label}</span>
                                <span className="dag-obs-phase-tag">{act.hook_phase}</span>
                              </div>
                              <div className="dag-obs-action-desc">{act.description}</div>
                            </div>
                          </label>
                          <button
                            type="button"
                            className="dag-pane-mini-btn"
                            disabled={isRunningAct}
                            onClick={() => void handleRunObservationAction(act.action_id)}
                            title={`Run ${act.label} immediately`}
                          >
                            {isRunningAct ? <RotateCw size={10} className="spin" /> : <Play size={9} />}
                          </button>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>
            </section>
          )}
        </div>
      </div>
    );
  }

  // =========================================================================
  // VIEW B: CONNECTOR / EDGE INSPECTION (3 Simultaneous Map-Style Columns!)
  // =========================================================================
  const spec: FlowEdgeSpec | undefined = PIPELINE_EDGES.find(
    (e) => e.from === target.from && e.to === target.to
  );
  const dbEdge = edges.find((e) => e.from === target.from && e.to === target.to);
  const connected = isEdgeConnected(target.from, target.to);
  const fromMeta = NODES_METADATA.find((n) => n.id === target.from);
  const toMeta = NODES_METADATA.find((n) => n.id === target.to);
  const fromPlacement = NODE_PLACEMENTS.find((p) => p.id === target.from);
  const toPlacement = NODE_PLACEMENTS.find((p) => p.id === target.to);
  const fromStatus = getStepStatus(target.from);
  const toStatus = getStepStatus(target.to);
  const accent = !connected ? '#f87171' : spec?.accent || '#22d3ee';
  const connectorLabel =
    spec?.bridgeLabel ||
    spec?.label ||
    `${fromMeta?.shortName || target.from} → ${toMeta?.shortName || target.to}`;
  const connectorKind = spec?.isDetour
    ? 'Recovery Detour'
    : spec?.isLoopback
      ? 'Loopback Cycle'
      : spec?.isBridge
        ? 'Inter-Group Bridge'
        : spec?.label
          ? 'Conditional Branch'
          : 'Sequential Flow';
  const busyToggle = togglingEdgeKey === `${target.from}->${target.to}`;

  // Shared stores bridged between source & target
  const sharedStores = DATA_STORES.filter(
    (st) =>
      (fromPlacement?.writes.includes(st.id) && toPlacement?.reads.includes(st.id)) ||
      (fromPlacement?.reads.includes(st.id) && toPlacement?.writes.includes(st.id))
  );
  const endpointStores = DATA_STORES.filter(
    (st) =>
      fromPlacement?.writes.includes(st.id) ||
      fromPlacement?.reads.includes(st.id) ||
      toPlacement?.writes.includes(st.id) ||
      toPlacement?.reads.includes(st.id)
  );

  const qualifierDecision = dagStatus?.trigger_decision || null;
  const connEvents = eventsLog
    .filter((ev) => {
      const m = `${ev.message || ''}`.toLowerCase();
      return (
        m.includes(target.from.replace(/_/g, ' ')) ||
        m.includes(target.to.replace(/_/g, ' ')) ||
        (fromMeta && m.includes(fromMeta.shortName.toLowerCase())) ||
        (toMeta && m.includes(toMeta.shortName.toLowerCase())) ||
        m.includes('semaphore') ||
        m.includes('connector')
      );
    })
    .slice(-8)
    .reverse();

  return (
    <div
      className="dag-right-inspector-workspace"
      data-testid="dag-inspector-workspace"
      data-inspector-kind="connector"
      data-inspector-connector={`${target.from}->${target.to}`}
      style={{ ['--inspector-accent' as any]: accent }}
    >
      {/* Top Tinted Header Banner (Mimicking Bundle Map Header) */}
      <div className="dag-inspector-header" data-testid={`dag-inspector-connector-${target.from}-${target.to}`}>
        <div className="dag-inspector-header-left">
          <div className="bundle-map-title-line">
            <Link2 size={15} color={accent} />
            <span
              className="dag-inspector-kind-badge"
              style={{ background: `${accent}26`, color: accent, borderColor: `${accent}66` }}
            >
              CONNECTOR
            </span>
            <h2 className="bundle-map-filename" data-testid="dag-inspector-title">
              {connectorLabel}
            </h2>
            <span
              className={`bundle-map-meta-tag ${connected ? 'tag-stopgate' : 'tag-gap-alert'}`}
              data-testid="dag-connector-status-badge"
            >
              {connected ? <Check size={10} /> : <AlertTriangle size={10} />}
              <span>{connected ? 'LINKED' : 'SEVERED'}</span>
            </span>
            <span className="bundle-map-meta-tag tag-parse">
              <span>{connectorKind}</span>
            </span>
          </div>

          <div className="bundle-map-kpis-row">
            <span className="bundle-map-kpi">
              From: <strong>{fromPlacement?.groupCode}.{fromMeta?.step} {fromMeta?.shortName || target.from}</strong>
            </span>
            <span className="bundle-map-kpi">
              To: <strong>{toPlacement?.groupCode}.{toMeta?.step} {toMeta?.shortName || target.to}</strong>
            </span>
            <span className="bundle-map-kpi kpi-cyan">
              <strong>{sharedStores.length}</strong> Shared Store{sharedStores.length === 1 ? '' : 's'}
            </span>
            {spec?.hasSemaphore && (
              <span className="bundle-map-kpi kpi-amber">
                <strong>Semaphore Gated</strong>
              </span>
            )}
          </div>
        </div>

        <div className="bundle-map-header-actions">
          <div className="bundle-map-layout-toggle" role="group" aria-label="Connector Inspector Surface Columns">
            <button
              type="button"
              className={layoutMode === 'all' ? 'active' : ''}
              data-testid="dag-inspector-layout-all"
              onClick={() => setLayoutMode('all')}
            >
              All 3
            </button>
            <button
              type="button"
              className={layoutMode === 'p12' ? 'active' : ''}
              onClick={() => setLayoutMode('p12')}
            >
              Flow + Gate
            </button>
            <button
              type="button"
              className={layoutMode === 'p23' ? 'active' : ''}
              onClick={() => setLayoutMode('p23')}
            >
              Gate + Endpoints
            </button>
          </div>

          <button
            type="button"
            className={`bundle-map-action-btn ${connected ? '' : 'reocr-highlight'}`}
            data-testid="dag-connector-toggle-btn"
            disabled={busyToggle}
            onClick={() => void handleToggleConnector(target.from, target.to, !connected)}
            title={connected ? 'Sever this connector in SQLite dag_edges' : 'Reconnect this connector in SQLite dag_edges'}
          >
            {connected ? <Unlink size={12} color="#f87171" /> : <Link2 size={12} color="#34d399" />}
            <span>{busyToggle ? 'Updating...' : connected ? 'Sever Connector' : 'Link Connector'}</span>
          </button>

          <button
            type="button"
            className="bundle-map-action-btn icon-only"
            onClick={requestDagRefresh}
            title="Refresh live connector & DAG state"
          >
            <RefreshCw size={12} />
          </button>

          <button
            type="button"
            className="bundle-map-action-btn icon-only close-btn"
            data-testid="close-dag-inspector-btn"
            onClick={onClose}
            title="Close DAG Inspector Sidebar"
          >
            <X size={14} />
          </button>
        </div>
      </div>

      {feedback && (
        <div className={`dag-inspector-feedback tone-${feedback.tone}`} data-testid="dag-inspector-feedback">
          <Activity size={12} />
          <span>{feedback.text}</span>
          <button type="button" onClick={() => setFeedback(null)} aria-label="Dismiss notice">
            <X size={11} />
          </button>
        </div>
      )}

      {/* 3 Simultaneous Side-by-Side Full-Height Surface Columns (ZERO Tabs!) */}
      <div className={`dag-inspector-panes layout-${layoutMode}`}>
        {/* COLUMN 1: Connector Flow, State & Live Semantics */}
        {layoutMode !== 'p23' && (
          <section className="bundle-map-pane dag-inspector-pane" data-testid="dag-inspector-pane-connector-flow">
            <div className="bundle-map-pane-header">
              <div className="bundle-map-pane-title">
                <Link2 size={13} color={accent} />
                <span>1. Connector Flow &amp; Trigger</span>
              </div>
              <span className="dag-pane-subpill">{connected ? 'LINKED' : 'SEVERED'}</span>
            </div>

            <div className="dag-inspector-pane-body">
              {/* Visual Source -> Edge -> Target Handoff Card */}
              <div className="dag-connector-flow-diagram">
                <button
                  type="button"
                  className="dag-connector-endpoint-pill"
                  onClick={() => onSelectTarget({ kind: 'node', nodeId: target.from })}
                  title={`Click to inspect source node ${fromMeta?.fullName || target.from}`}
                >
                  <span className="dag-endpoint-code" style={{ color: fromMeta?.accentColor }}>
                    {fromPlacement?.groupCode}.{fromMeta?.step}
                  </span>
                  <span className="dag-endpoint-name">{fromMeta?.shortName || target.from}</span>
                  <span className={`dag-endpoint-state ${fromStatus.isRunning ? 'active' : fromStatus.isDone ? 'done' : 'idle'}`}>
                    {fromStatus.statusLabel || 'READY'}
                  </span>
                </button>

                <div className={`dag-connector-wire ${connected ? 'linked' : 'severed'}`}>
                  <span className="dag-connector-wire-line" />
                  <span className="dag-connector-wire-pill" style={{ borderColor: accent, color: accent }}>
                    {spec?.bridgeLabel || spec?.label || 'NEXT'}
                  </span>
                  <ArrowRight size={13} color={accent} />
                </div>

                <button
                  type="button"
                  className="dag-connector-endpoint-pill"
                  onClick={() => onSelectTarget({ kind: 'node', nodeId: target.to })}
                  title={`Click to inspect target node ${toMeta?.fullName || target.to}`}
                >
                  <span className="dag-endpoint-code" style={{ color: toMeta?.accentColor }}>
                    {toPlacement?.groupCode}.{toMeta?.step}
                  </span>
                  <span className="dag-endpoint-name">{toMeta?.shortName || target.to}</span>
                  <span className={`dag-endpoint-state ${toStatus.isRunning ? 'active' : toStatus.isDone ? 'done' : 'idle'}`}>
                    {toStatus.statusLabel || 'READY'}
                  </span>
                </button>
              </div>

              {/* Metadata Grid */}
              <div className="dag-surface-card">
                <div className="dag-surface-card-title">Connector Contract &amp; SQLite State</div>
                <div className="dag-connector-kv-grid">
                  <div><span>Edge ID</span><code>{target.from} → {target.to}</code></div>
                  <div><span>Classification</span><strong>{connectorKind}</strong></div>
                  <div><span>Trigger Tag</span><code>{toPlacement?.triggerTag || 'ON_COMPLETE'}</code></div>
                  <div><span>Condition</span><code>{dbEdge?.condition || (spec?.label ? `WHEN_${spec.label.replace(/\s+/g, '_')}` : 'UNCONDITIONAL')}</code></div>
                  <div><span>SQLite Persistence</span><strong>dag_edges (enabled={connected ? '1' : '0'})</strong></div>
                </div>
              </div>

              {/* Recent Live Events */}
              <div className="dag-surface-card">
                <div className="dag-surface-card-title">Recent Handoff &amp; Edge Events</div>
                {connEvents.length > 0 ? (
                  <div className="dag-node-events-mini">
                    {connEvents.map((ev) => (
                      <div key={ev.id} className="dag-node-event-line" title={ev.message}>
                        <span className="dag-node-event-ts">{ev.timestamp}</span>
                        <span className="dag-node-event-msg">{ev.message}</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="dag-sql-field-desc">No recent events recorded for this connector yet.</div>
                )}
              </div>
            </div>
          </section>
        )}

        {/* COLUMN 2: Semaphore Gates, Qualifiers & Shared Data Stores */}
        <section className="bundle-map-pane dag-inspector-pane" data-testid="dag-inspector-pane-connector-gate">
          <div className="bundle-map-pane-header">
            <div className="bundle-map-pane-title">
              <ShieldCheck size={13} color="#34d399" />
              <span>2. Semaphore, Qualifiers &amp; Data</span>
            </div>
            <button
              type="button"
              className="dag-pane-mini-btn"
              disabled={isEvaluatingQualifiers}
              onClick={() => void handleEvaluateQualifiers()}
              title="Run live qualifier & 0-gap gate check"
            >
              <Clock size={10} className={isEvaluatingQualifiers ? 'spin' : ''} />
              <span>Check Gate</span>
            </button>
          </div>

          <div className="dag-inspector-pane-body">
            {/* Semaphore Controls */}
            <div className="dag-surface-card">
              <div className="dag-surface-card-title">Pipeline Semaphore Gates</div>
              <div className="dag-semaphores-stack">
                <button
                  type="button"
                  className={`dag-semaphore-btn ${dagStatus?.dag?.semaphore_group2_to_3 !== false ? 'open' : 'paused'}`}
                  onClick={() => void handleToggleSemaphore('semaphore_group2_to_3')}
                >
                  {dagStatus?.dag?.semaphore_group2_to_3 !== false ? <Unlock size={11} color="#34d399" /> : <Lock size={11} color="#f87171" />}
                  <span>G2 → G3 Capture Semaphore</span>
                  <strong>{dagStatus?.dag?.semaphore_group2_to_3 !== false ? 'OPEN' : 'PAUSED'}</strong>
                </button>
                <button
                  type="button"
                  className={`dag-semaphore-btn ${dagStatus?.dag?.semaphore_group3_to_4 !== false ? 'open' : 'paused'}`}
                  onClick={() => void handleToggleSemaphore('semaphore_group3_to_4')}
                >
                  {dagStatus?.dag?.semaphore_group3_to_4 !== false ? <Unlock size={11} color="#22d3ee" /> : <Lock size={11} color="#f87171" />}
                  <span>G3 → G4 Pre-OCR 0-Gap Gate</span>
                  <strong>{dagStatus?.dag?.semaphore_group3_to_4 !== false ? 'OPEN' : 'PAUSED'}</strong>
                </button>
              </div>
              {qualifierDecision && (
                <div className={`dag-qualifier-box ${qualifierDecision.allowed ? 'ok' : 'blocked'}`}>
                  <strong>{qualifierDecision.allowed ? 'Qualifier Passed ✔' : 'Qualifier Prevented ⛔'}</strong>
                  {Array.isArray(qualifierDecision.reasons) && qualifierDecision.reasons.length > 0 && (
                    <div style={{ marginTop: '3px', fontSize: '10px' }}>{qualifierDecision.reasons.join(' · ')}</div>
                  )}
                </div>
              )}
            </div>

            {/* Shared & Endpoint Data Table Stores */}
            <div className="dag-surface-card">
              <div className="dag-surface-card-title">
                Data Stores Bridged ({sharedStores.length} shared · {endpointStores.length} total)
              </div>
              <div className="dag-stores-chip-list">
                {(sharedStores.length > 0 ? sharedStores : endpointStores).map((st) => (
                  <button
                    key={`cs_${st.id}`}
                    type="button"
                    className="dag-store-link-row write"
                    onClick={() => openDataStoreSurface(st.id)}
                  >
                    <span className="dag-io-badge write">{sharedStores.includes(st) ? 'SHARED' : 'LINKED'}</span>
                    {st.engine.includes('Disk') ? <HardDrive size={11} color={st.accent} /> : <Database size={11} color={st.accent} />}
                    <span className="dag-store-link-name">{st.title}</span>
                    <span className="dag-store-link-tables">{st.tables}</span>
                  </button>
                ))}
              </div>
            </div>

            {/* Direct Group & Endpoint Execution Controls */}
            <div className="dag-surface-card">
              <div className="dag-surface-card-title">Direct Handoff Execution</div>
              <div className="dag-quick-heal-row">
                {fromPlacement && (
                  <button
                    type="button"
                    className="dag-pane-mini-btn"
                    disabled={runningGroupCode === fromPlacement.groupCode}
                    onClick={() => void handleRunGroup(fromPlacement.groupCode)}
                  >
                    <Play size={10} />
                    <span>Run Group {fromPlacement.groupCode}</span>
                  </button>
                )}
                {toPlacement && toPlacement.groupCode !== fromPlacement?.groupCode && (
                  <button
                    type="button"
                    className="dag-pane-mini-btn primary"
                    disabled={runningGroupCode === toPlacement.groupCode}
                    onClick={() => void handleRunGroup(toPlacement.groupCode)}
                  >
                    <Play size={10} />
                    <span>Run Group {toPlacement.groupCode}</span>
                  </button>
                )}
                <button
                  type="button"
                  className="dag-pane-mini-btn"
                  disabled={runningNodeId === target.from}
                  onClick={() => void handleRunNodeIsolated(target.from)}
                >
                  <span>Run Source Node</span>
                </button>
                <button
                  type="button"
                  className="dag-pane-mini-btn"
                  disabled={runningNodeId === target.to}
                  onClick={() => void handleRunNodeIsolated(target.to)}
                >
                  <span>Run Target Node</span>
                </button>
              </div>
            </div>
          </div>
        </section>

        {/* COLUMN 3: Connected Endpoints & Complete DAG Connectors Directory */}
        {layoutMode !== 'p12' && (
          <section className="bundle-map-pane dag-inspector-pane" data-testid="dag-inspector-pane-connector-endpoints">
            <div className="bundle-map-pane-header">
              <div className="bundle-map-pane-title">
                <Network size={13} color="#a78bfa" />
                <span>3. Endpoints &amp; All Connectors ({PIPELINE_EDGES.length})</span>
              </div>
            </div>

            <div className="dag-inspector-pane-body">
              {/* Source & Target Node Jump Cards */}
              <div className="dag-surface-card">
                <div className="dag-surface-card-title">Connected Endpoint Nodes</div>
                <div className="dag-endpoints-pair">
                  <button
                    type="button"
                    className="dag-endpoint-detail-card"
                    data-testid="dag-connector-jump-source"
                    onClick={() => onSelectTarget({ kind: 'node', nodeId: target.from })}
                  >
                    <div className="dag-endpoint-detail-head">
                      <span className="dag-io-badge read">SOURCE</span>
                      <strong>{fromMeta?.fullName || target.from}</strong>
                    </div>
                    <div className="dag-sql-field-desc">{fromStatus.metricLabel || fromMeta?.subhead}</div>
                  </button>
                  <button
                    type="button"
                    className="dag-endpoint-detail-card"
                    data-testid="dag-connector-jump-target"
                    onClick={() => onSelectTarget({ kind: 'node', nodeId: target.to })}
                  >
                    <div className="dag-endpoint-detail-head">
                      <span className="dag-io-badge write">TARGET</span>
                      <strong>{toMeta?.fullName || target.to}</strong>
                    </div>
                    <div className="dag-sql-field-desc">{toStatus.metricLabel || toMeta?.subhead}</div>
                  </button>
                </div>
              </div>

              {/* All DAG Connectors Quick-Switch Directory */}
              <div className="dag-surface-card">
                <div className="dag-surface-card-title">All Pipeline Connectors ({PIPELINE_EDGES.length})</div>
                <div className="dag-edges-surface-list">
                  {PIPELINE_EDGES.map((edge) => {
                    const isCur = edge.from === target.from && edge.to === target.to;
                    const enabled = isEdgeConnected(edge.from, edge.to);
                    const fM = NODES_METADATA.find((n) => n.id === edge.from);
                    const tM = NODES_METADATA.find((n) => n.id === edge.to);
                    const busy = togglingEdgeKey === `${edge.from}->${edge.to}`;
                    return (
                      <div
                        key={`all_${edge.from}_${edge.to}`}
                        className={`dag-edge-surface-row ${enabled ? 'linked' : 'severed'} ${isCur ? 'current' : ''}`}
                      >
                        <button
                          type="button"
                          className="dag-edge-surface-jump"
                          onClick={() => onSelectTarget({ kind: 'connector', from: edge.from, to: edge.to })}
                        >
                          <span className="dag-edge-dot" style={{ background: enabled ? edge.accent : '#f87171' }} />
                          <span className="dag-edge-surface-name">
                            {edge.bridgeLabel || edge.label || `${fM?.shortName || edge.from} → ${tM?.shortName || edge.to}`}
                          </span>
                        </button>
                        <button
                          type="button"
                          className={`dag-edge-toggle-chip ${enabled ? 'on' : 'off'}`}
                          disabled={busy}
                          onClick={() => void handleToggleConnector(edge.from, edge.to, !enabled)}
                        >
                          {busy ? '...' : enabled ? 'ON' : 'OFF'}
                        </button>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          </section>
        )}
      </div>
    </div>
  );
};
