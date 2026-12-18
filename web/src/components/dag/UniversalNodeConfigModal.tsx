import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  Settings, RefreshCw, Sliders,
  ArrowUp, ArrowDown, Play, Wrench, AlertTriangle, CheckCircle2,
  Zap, Sparkles, ShieldCheck, Plus, X, Moon, Edit3, Keyboard,
  FolderGit2
} from 'lucide-react';
import { Modal } from '../../ConfirmModal';
import type { DagConfigDescriptor, DagLogicStep } from '../../types/dag';

export interface ObservationActionItem {
  action_id: string;
  label: string;
  description: string;
  hook_phase: string;
  is_compounding: boolean;
  priority: number;
}

export interface UniversalNodeConfigModalProps {
  isOpen: boolean;
  onClose: () => void;
  nodeId: string;
  nodeTitle?: string;
  scopeType?: 'node' | 'group';
  apiBase: string;
  activeSerial?: string | null;
  nodeConfig: Record<string, any>;
  configDescriptors?: DagConfigDescriptor[];
  logicSteps?: DagLogicStep[];
  initialAttachedActions?: string[];
  onSave: (config: Record<string, any>, attachedActions: string[]) => Promise<void>;
}

// Canonical backend action IDs and aliases
const ACTION_ID_ALIASES: Record<string, string> = {
  'view_mode_detected_switch_to_edit': 'view_mode_to_edit_mode',
  'light_mode_detected_switch_to_dark': 'light_mode_to_dark_mode',
  'keyboard_detected_close_keyboard': 'keyboard_detected_close',
  'line_number_top_not_detected_detect_top': 'top_line_missing_detect',
  'line_number_bottom_not_detected_detect_bottom': 'bottom_line_missing_detect',
  'view_mode_to_edit': 'view_mode_to_edit_mode',
  'light_mode_to_dark': 'light_mode_to_dark_mode',
  'close_keyboard': 'keyboard_detected_close',
};

function normalizeActionId(id: string): string {
  return ACTION_ID_ALIASES[id] || id;
}

const STANDARD_RECOMMENDED_ACTIONS = [
  'keyboard_detected_close',
  'view_mode_to_edit_mode',
  'light_mode_to_dark_mode',
  'top_line_missing_detect',
  'bottom_line_missing_detect'
];

interface ActionUiMeta {
  title: string;
  category: string;
  badgeColor: string;
  explanation: string;
  icon: 'keyboard' | 'edit' | 'moon' | 'top' | 'bottom' | 'onedrive';
  recommended: boolean;
}

const ACTION_UI_META: Record<string, ActionUiMeta> = {
  keyboard_detected_close: {
    title: 'Virtual Keyboard Guard',
    category: 'Screen & Viewport',
    badgeColor: '#388bfd',
    explanation: 'Detects active soft keyboard via dumpsys input_method and dismisses it so line numbers and viewport are never obscured.',
    icon: 'keyboard',
    recommended: true,
  },
  view_mode_to_edit_mode: {
    title: 'Edit Mode Enforcer',
    category: 'Screen & Viewport',
    badgeColor: '#58a6ff',
    explanation: 'Detects read-only viewer mode or split panes and taps the pencil icon in MarkdownToolbar to enforce single-pane edit mode.',
    icon: 'edit',
    recommended: true,
  },
  light_mode_to_dark_mode: {
    title: 'Dark Theme Enforcer',
    category: 'Screen & Viewport',
    badgeColor: '#a371f7',
    explanation: 'Detects light canvas luminance (>= 55.0) and switches editor theme to dark mode for optimal OCR contrast and line extraction.',
    icon: 'moon',
    recommended: true,
  },
  top_line_missing_detect: {
    title: 'Top Line Gutter Detector',
    category: 'Gutter OCR & Heuristics',
    badgeColor: '#3fb950',
    explanation: 'Inspects top line gutter ROI; recovers missing top numbers via median pitch extrapolation and fallback OCR.',
    icon: 'top',
    recommended: true,
  },
  bottom_line_missing_detect: {
    title: 'Bottom Line Gutter Validator',
    category: 'Gutter OCR & Heuristics',
    badgeColor: '#3fb950',
    explanation: 'Validates bottom line visibility in the current viewport and applies calibrated line capacity and sub-line scroll adjustments.',
    icon: 'bottom',
    recommended: true,
  },
  markdown_not_open_navigate_onedrive: {
    title: 'OneDrive Document Recovery (Compounding)',
    category: 'Autonomous Navigation',
    badgeColor: '#ffa657',
    explanation: '5-step autonomous recovery: launches Teams on external display, navigates OneDrive folders, and opens the target Markdown file.',
    icon: 'onedrive',
    recommended: false,
  }
};

const DEFAULT_OBSERVATION_PLUGINS: ObservationActionItem[] = [
  {
    action_id: 'keyboard_detected_close',
    label: 'keyboard detected, closing keyboard',
    description: 'Detects if soft virtual keyboard is visible or obscuring viewport and dismisses it.',
    hook_phase: 'pre',
    is_compounding: false,
    priority: 10
  },
  {
    action_id: 'view_mode_to_edit_mode',
    label: 'view mode detected, switching to edit mode',
    description: 'Detects if Markdown viewer is in read-only view mode and taps Edit Mode pencil button.',
    hook_phase: 'pre',
    is_compounding: false,
    priority: 20
  },
  {
    action_id: 'light_mode_to_dark_mode',
    label: 'light mode detected, switching to dark mode',
    description: 'Detects if editor is rendered in light theme and switches to dark mode for optimal OCR contrast.',
    hook_phase: 'pre',
    is_compounding: false,
    priority: 25
  },
  {
    action_id: 'top_line_missing_detect',
    label: 'line number at top not detected, detecting line number at top',
    description: 'Inspects top line gutter region and applies fallback OCR or nudge heuristics to detect the top line.',
    hook_phase: 'error',
    is_compounding: false,
    priority: 30
  },
  {
    action_id: 'bottom_line_missing_detect',
    label: 'line number at bottom not detected',
    description: 'Validates visibility of bottom line in current viewport and performs sub-line scroll adjustments.',
    hook_phase: 'error',
    is_compounding: false,
    priority: 35
  },
  {
    action_id: 'markdown_not_open_navigate_onedrive',
    label: 'markdown editor not open, selecting one drive and navigating to folder to open the target file',
    description: 'Compounding 5-step recovery: launches Teams on external display, navigates OneDrive folders, and opens target Markdown file.',
    hook_phase: 'pre',
    is_compounding: true,
    priority: 5
  }
];

// In-memory catalog cache across modal opens
let cachedCatalog: ObservationActionItem[] | null = null;

export const UniversalNodeConfigModal: React.FC<UniversalNodeConfigModalProps> = ({
  isOpen,
  onClose,
  nodeId,
  nodeTitle,
  scopeType = 'node',
  apiBase,
  activeSerial,
  nodeConfig,
  configDescriptors,
  logicSteps,
  initialAttachedActions = [],
  onSave,
}) => {
  const [activeTab, setActiveTab] = useState<'actions' | 'params'>('params');
  const [localConfig, setLocalConfig] = useState<Record<string, any>>(nodeConfig || {});
  const [descriptors, setDescriptors] = useState<DagConfigDescriptor[]>(configDescriptors || []);
  const [stepsMeta, setStepsMeta] = useState<DagLogicStep[]>(logicSteps || []);
  const [isLoadingSchema, setIsLoadingSchema] = useState<boolean>(false);
  const [isResettingDefaults, setIsResettingDefaults] = useState<boolean>(false);
  const [attachedActions, setAttachedActions] = useState<string[]>([]);
  const [allActions, setAllActions] = useState<ObservationActionItem[]>(cachedCatalog || DEFAULT_OBSERVATION_PLUGINS);
  const [isLoadingActions, setIsLoadingActions] = useState(false);
  const [isScanning, setIsScanning] = useState(false);
  const [scanResults, setScanResults] = useState<{
    detected: Array<{ action_id: string; label: string; reason?: string }>;
    clean: Array<{ action_id: string; label: string }>;
    recommended_actions?: string[];
  } | null>(null);
  const [remediatingId, setRemediatingId] = useState<string | null>(null);
  const [remediationMsg, setRemediationMsg] = useState<{ id: string; success: boolean; msg: string } | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  // References to prevent background WebSocket / timer polling from resetting user inputs
  const prevIsOpenRef = useRef(false);
  const prevNodeIdRef = useRef<string | null>(null);
  const nodeConfigRef = useRef(nodeConfig);
  const initialActionsRef = useRef(initialAttachedActions);

  useEffect(() => {
    nodeConfigRef.current = nodeConfig;
    initialActionsRef.current = initialAttachedActions;
  });

  const fetchCatalog = useCallback(async (force = false) => {
    if (cachedCatalog && !force) {
      setAllActions(cachedCatalog);
      return;
    }
    setIsLoadingActions(true);
    try {
      // 1. Fetch from canonical /api/dag/observations/actions
      const res = await fetch(`${apiBase}/api/dag/observations/actions`);
      if (res.ok) {
        const data = await res.json();
        if (data.actions && data.actions.length > 0) {
          cachedCatalog = data.actions;
          setAllActions(data.actions);
          return;
        }
      }
      // 2. Fallback to /api/dag/observation-actions
      const res2 = await fetch(`${apiBase}/api/dag/observation-actions`);
      if (res2.ok) {
        const data2 = await res2.json();
        if (data2.actions && data2.actions.length > 0) {
          cachedCatalog = data2.actions;
          setAllActions(data2.actions);
          return;
        }
      }
    } catch (err) {
      console.warn('[UniversalConfig] Using default observation actions catalog:', err);
      if (!cachedCatalog) {
        setAllActions(DEFAULT_OBSERVATION_PLUGINS);
      }
    } finally {
      setIsLoadingActions(false);
    }
  }, [apiBase]);

  const fetchDynamicSchema = useCallback(async () => {
    setIsLoadingSchema(true);
    try {
      const endpoint =
        scopeType === 'group'
          ? `${apiBase}/api/dag/groups/${encodeURIComponent(nodeId)}/config`
          : `${apiBase}/api/dag/nodes/${encodeURIComponent(nodeId)}/config`;
      const res = await fetch(endpoint);
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data.config_descriptors)) {
          setDescriptors(data.config_descriptors);
        }
        if (Array.isArray(data.logic_steps)) {
          setStepsMeta(data.logic_steps);
        }
        if (data.config && typeof data.config === 'object') {
          setLocalConfig(prev => ({ ...data.config, ...prev }));
        }
      }
    } catch {
      // Retain prop descriptors if backend endpoint unavailable
    } finally {
      setIsLoadingSchema(false);
    }
  }, [apiBase, nodeId, scopeType]);

  // Sync state ONCE when modal transitions to open, or when nodeId changes.
  useEffect(() => {
    const isJustOpening = isOpen && !prevIsOpenRef.current;
    const isNodeChanged = isOpen && prevNodeIdRef.current !== nodeId;

    if (isJustOpening || isNodeChanged) {
      setLocalConfig({ ...(nodeConfigRef.current || {}) });
      setDescriptors(configDescriptors || []);
      setStepsMeta(logicSteps || []);
      setActiveTab('params');
      const normalized = (initialActionsRef.current || []).map(normalizeActionId);
      setAttachedActions(normalized);
      setScanResults(null);
      setRemediationMsg(null);
      fetchDynamicSchema();
      if (scopeType === 'node') {
        fetchCatalog(false);
      }
    }

    prevIsOpenRef.current = isOpen;
    prevNodeIdRef.current = nodeId;
  }, [isOpen, nodeId, scopeType, configDescriptors, logicSteps, fetchCatalog, fetchDynamicSchema]);

  const handleResetToSqlDefaults = async () => {
    setIsResettingDefaults(true);
    try {
      await fetch(`${apiBase}/api/dag/catalog/reset`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scope_type: scopeType, scope_id: nodeId }),
      });
      const resetCfg: Record<string, any> = {};
      for (const d of descriptors) {
        resetCfg[d.field_key] = d.default_value;
      }
      setLocalConfig(prev => ({ ...prev, ...resetCfg }));
      await fetchDynamicSchema();
      setRemediationMsg({
        id: 'reset_defaults',
        success: true,
        msg: 'Reset parameters to SQL seed defaults.',
      });
    } catch (e: any) {
      setRemediationMsg({
        id: 'reset_defaults',
        success: false,
        msg: `Reset failed: ${e.message}`,
      });
    } finally {
      setIsResettingDefaults(false);
    }
  };

  const handleRunScan = async () => {
    setIsScanning(true);
    setRemediationMsg(null);
    try {
      let res = await fetch(`${apiBase}/api/dag/observations/discover`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          serial: activeSerial,
          node_id: nodeId
        })
      });

      if (!res.ok) {
        res = await fetch(`${apiBase}/api/dag/observation-actions/scan`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            serial: activeSerial,
            node_id: nodeId
          })
        });
      }

      if (res.ok) {
        const data = await res.json();
        const detected = (data.detected_issues || data.detected || []).map((d: any) => ({
          action_id: normalizeActionId(d.action_id || d.id),
          label: d.label || d.config_label || d.action_id,
          reason: d.reason || d.message || d.diagnostic
        }));
        const clean = (data.clean_invariants || data.clean || []).map((c: any) => ({
          action_id: normalizeActionId(c.action_id || c.id),
          label: c.label || c.config_label || c.action_id
        }));
        const recommended = (data.recommended_actions || []).map(normalizeActionId);

        setScanResults({
          detected,
          clean,
          recommended_actions: recommended
        });
      }
    } catch (err: any) {
      console.error('[UniversalConfig] Scan error:', err);
      setRemediationMsg({
        id: 'scan_error',
        success: false,
        msg: `Failed to complete live screen scan: ${err.message}`
      });
    } finally {
      setIsScanning(false);
    }
  };

  const handleAutoAttachRecommended = () => {
    const recommendedIds = scanResults?.recommended_actions || scanResults?.detected.map(d => d.action_id) || [];
    if (recommendedIds.length === 0) return;
    setAttachedActions(prev => {
      const combined = [...prev];
      for (const rawId of recommendedIds) {
        const id = normalizeActionId(rawId);
        if (!combined.includes(id)) {
          combined.push(id);
        }
      }
      return combined;
    });
    setRemediationMsg({
      id: 'auto_attach',
      success: true,
      msg: `Auto-attached ${recommendedIds.length} recommended workaround action(s) to ${nodeId}!`
    });
  };

  const handleTestRemediate = async (actionId: string) => {
    const canonicalId = normalizeActionId(actionId);
    setRemediatingId(canonicalId);
    setRemediationMsg(null);
    try {
      const res = await fetch(`${apiBase}/api/dag/observation-actions/${canonicalId}/remediate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          serial: activeSerial,
          node_id: nodeId
        })
      });
      const data = await res.json();
      if (res.ok && data.status === 'success') {
        setRemediationMsg({
          id: canonicalId,
          success: true,
          msg: data.result?.message || 'Workaround remediation succeeded!'
        });
        setTimeout(() => handleRunScan(), 800);
      } else {
        setRemediationMsg({
          id: canonicalId,
          success: false,
          msg: data.result?.message || data.detail || 'Remediation failed'
        });
      }
    } catch (err: any) {
      setRemediationMsg({
        id: canonicalId,
        success: false,
        msg: err.message || 'Network error executing workaround'
      });
    } finally {
      setRemediatingId(null);
    }
  };

  const attachAction = (actionId: string) => {
    const canonicalId = normalizeActionId(actionId);
    setAttachedActions(prev => prev.includes(canonicalId) ? prev : [...prev, canonicalId]);
  };

  const detachAction = (actionId: string) => {
    const canonicalId = normalizeActionId(actionId);
    setAttachedActions(prev => prev.filter(id => id !== canonicalId));
  };


  const handleEnableStandard = () => {
    setAttachedActions([...STANDARD_RECOMMENDED_ACTIONS]);
    setRemediationMsg({
      id: 'enable_standard',
      success: true,
      msg: 'Attached 5 standard self-healing workarounds (Keyboard, Edit Mode, Dark Theme, Top Line, Bottom Line)!'
    });
  };

  const handleAttachAll = () => {
    const allIds = allActions.map(a => normalizeActionId(a.action_id));
    setAttachedActions(allIds);
    setRemediationMsg({
      id: 'attach_all',
      success: true,
      msg: `Attached all ${allIds.length} workaround plugins to this node!`
    });
  };

  const handleClearAll = () => {
    setAttachedActions([]);
    setRemediationMsg({
      id: 'clear_all',
      success: false,
      msg: 'Detached all workaround plugins from this node.'
    });
  };

  const moveAction = (index: number, direction: 'up' | 'down') => {
    const targetIdx = direction === 'up' ? index - 1 : index + 1;
    if (targetIdx < 0 || targetIdx >= attachedActions.length) return;
    const next = [...attachedActions];
    const temp = next[index];
    next[index] = next[targetIdx];
    next[targetIdx] = temp;
    setAttachedActions(next);
  };

  const handleSave = async () => {
    setIsSaving(true);
    try {
      await onSave(localConfig, attachedActions);
      onClose();
    } catch (err) {
      console.error('[UniversalConfig] Save error:', err);
    } finally {
      setIsSaving(false);
    }
  };

  if (!isOpen) return null;

  // Active attached vs available catalog
  const attachedItems: ObservationActionItem[] = attachedActions.map(id => {
    const found = allActions.find(a => normalizeActionId(a.action_id) === id);
    if (found) return found;
    const defaultFound = DEFAULT_OBSERVATION_PLUGINS.find(a => a.action_id === id);
    if (defaultFound) return defaultFound;
    return {
      action_id: id,
      label: id.replace(/_/g, ' '),
      description: 'Custom attached observation & workaround plugin',
      hook_phase: 'pre',
      is_compounding: false,
      priority: 99
    };
  });

  const unattachedItems: ObservationActionItem[] = allActions.filter(
    a => !attachedActions.includes(normalizeActionId(a.action_id))
  );

  const renderActionIcon = (actionId: string) => {
    const canonicalId = normalizeActionId(actionId);
    const meta = ACTION_UI_META[canonicalId];
    if (!meta) return <Wrench size={13} color="#58a6ff" />;
    switch (meta.icon) {
      case 'keyboard':
        return <Keyboard size={13} color="#388bfd" />;
      case 'edit':
        return <Edit3 size={13} color="#58a6ff" />;
      case 'moon':
        return <Moon size={13} color="#a371f7" />;
      case 'top':
        return <ArrowUp size={13} color="#3fb950" />;
      case 'bottom':
        return <ArrowDown size={13} color="#3fb950" />;
      case 'onedrive':
        return <FolderGit2 size={13} color="#ffa657" />;
      default:
        return <Wrench size={13} color="#58a6ff" />;
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <Settings size={16} color="var(--color-cyan)" />
          <span>Configure Node: {nodeTitle || nodeId}</span>
        </div>
      }
      subtitle={`Workaround plugins and execution parameters for ${nodeId}`}
      confirmText={isSaving ? 'Saving...' : 'Save Configuration & Actions'}
      cancelText="Cancel"
      onConfirm={handleSave}
      disabled={isSaving}
      maxWidth="720px"
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: '12px', color: 'var(--text-main)' }}>
        {/* Tab Navigation */}
        <div style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          borderBottom: '1px solid var(--border-color)',
          paddingBottom: '8px',
          gap: '8px',
          flexWrap: 'wrap'
        }}>
          <div className="ui-segmented">
            <button
              type="button"
              className={`ui-segmented-btn ${activeTab === 'params' ? 'active' : ''}`}
              data-testid="config-tab-dynamic-params"
              onClick={() => setActiveTab('params')}
            >
              <Sliders size={12} />
              <span>Dynamic Logic Config ({descriptors.length})</span>
            </button>
            {scopeType === 'node' && (
              <button
                type="button"
                className={`ui-segmented-btn ${activeTab === 'actions' ? 'active' : ''}`}
                data-testid="config-tab-observations"
                onClick={() => setActiveTab('actions')}
              >
                <Zap size={12} />
                <span>Observation &amp; Workarounds ({attachedActions.length})</span>
              </button>
            )}
          </div>
          <span style={{ fontSize: '10.5px', color: 'var(--text-muted)', display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
            <ShieldCheck size={13} color="var(--color-primary)" />
            <span>
              {activeTab === 'params'
                ? `${descriptors.length} SQL-described field${descriptors.length === 1 ? '' : 's'}`
                : `${attachedActions.length} of ${allActions.length} guards active`}
            </span>
          </span>
        </div>

        {/* TAB 1: OBSERVATION & WORKAROUND ACTIONS */}
        {activeTab === 'actions' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', maxHeight: '480px', overflowY: 'auto', paddingRight: '4px' }}>
            {/* Compact Actions Toolbar */}
            <div className="ui-compact-bar" style={{ borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)', padding: '6px 10px' }}>
              <button
                type="button"
                className="btn btn-sm btn-primary"
                onClick={handleEnableStandard}
                style={{ padding: '3px 9px', fontSize: '10.5px' }}
                title="Enable the 5 standard self-healing guards (Keyboard, Edit Mode, Dark Theme, Top Line, Bottom Line)"
              >
                <Zap size={11} />
                <span>Enable Standard (5)</span>
              </button>

              <button
                type="button"
                className="btn btn-sm btn-outline"
                onClick={handleAttachAll}
                style={{ padding: '3px 8px', fontSize: '10.5px' }}
                title="Attach all registered workaround plugins"
              >
                Attach All ({allActions.length})
              </button>

              <button
                type="button"
                className="btn btn-sm btn-outline"
                onClick={handleClearAll}
                style={{ padding: '3px 8px', fontSize: '10.5px' }}
                title="Detach all workarounds from this node"
              >
                Clear All
              </button>

              <div style={{ marginLeft: 'auto' }}>
                <button
                  type="button"
                  className="btn btn-sm btn-outline"
                  onClick={handleRunScan}
                  disabled={isScanning}
                  style={{ padding: '3px 9px', fontSize: '10.5px', color: 'var(--color-cyan)', borderColor: 'rgba(96, 165, 250, 0.35)' }}
                  title="Diagnose active device display for anomalies"
                >
                  <Sparkles size={11} className={isScanning ? 'spin' : ''} />
                  <span>{isScanning ? 'Scanning...' : 'Live Scan'}</span>
                </button>
              </div>
            </div>

            {/* Scan Results Banner */}
            {scanResults && (
              <div style={{
                background: scanResults.detected.length > 0 ? 'var(--color-danger-soft)' : 'var(--color-primary-soft)',
                border: `1px solid ${scanResults.detected.length > 0 ? 'rgba(248, 113, 113, 0.4)' : 'var(--color-primary-border)'}`,
                borderRadius: 'var(--radius-sm)',
                padding: '9px 11px',
                display: 'flex',
                flexDirection: 'column',
                gap: '8px'
              }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '11px', fontWeight: 700, color: scanResults.detected.length > 0 ? 'var(--color-danger)' : 'var(--color-primary)' }}>
                    {scanResults.detected.length > 0 ? <AlertTriangle size={14} /> : <CheckCircle2 size={14} />}
                    <span>
                      {scanResults.detected.length > 0
                        ? `Live Scan found ${scanResults.detected.length} environmental anomaly(ies)`
                        : 'Display invariants clean: no keyboard, dark mode active, edit mode confirmed.'}
                    </span>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                    {scanResults.detected.length > 0 && (
                      <button
                        type="button"
                        className="btn btn-sm btn-primary"
                        onClick={handleAutoAttachRecommended}
                        style={{ padding: '2px 8px', fontSize: '10px' }}
                        title="Attach all detected and recommended workarounds to this DAG node"
                      >
                        <Zap size={10} />
                        <span>Auto-Attach</span>
                      </button>
                    )}
                    <button
                      type="button"
                      className="ui-icon-btn"
                      onClick={() => setScanResults(null)}
                      title="Dismiss scan results"
                      aria-label="Dismiss scan results"
                    >
                      <X size={12} />
                    </button>
                  </div>
                </div>

                {scanResults.detected.map(issue => (
                  <div
                    key={issue.action_id}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      background: 'rgba(22, 27, 34, 0.9)',
                      padding: '6px 10px',
                      borderRadius: '6px',
                      fontSize: '11px',
                      border: '1px solid rgba(248, 81, 73, 0.3)'
                    }}
                  >
                    <div>
                      <div style={{ fontWeight: 700, color: '#f0f6fc' }}>{issue.label}</div>
                      {issue.reason && <div style={{ fontSize: '10px', color: '#8b949e' }}>{issue.reason}</div>}
                    </div>
                    <div style={{ display: 'flex', gap: '6px' }}>
                      <button
                        type="button"
                        onClick={() => handleTestRemediate(issue.action_id)}
                        disabled={remediatingId === issue.action_id}
                        style={{
                          background: '#238636',
                          color: '#fff',
                          border: 'none',
                          borderRadius: '4px',
                          padding: '3px 8px',
                          fontSize: '10px',
                          fontWeight: 700,
                          cursor: 'pointer',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '4px'
                        }}
                      >
                        {remediatingId === issue.action_id ? <RefreshCw size={10} className="spin" /> : <Wrench size={10} />}
                        <span>Remediate Now</span>
                      </button>
                      {!attachedActions.includes(issue.action_id) && (
                        <button
                          type="button"
                          onClick={() => attachAction(issue.action_id)}
                          style={{
                            background: 'rgba(88, 166, 255, 0.2)',
                            color: '#58a6ff',
                            border: '1px solid rgba(88, 166, 255, 0.4)',
                            borderRadius: '4px',
                            padding: '3px 8px',
                            fontSize: '10px',
                            fontWeight: 700,
                            cursor: 'pointer'
                          }}
                        >
                          + Attach
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* Remediation message alert */}
            {remediationMsg && (
              <div style={{
                background: remediationMsg.success ? 'rgba(35, 134, 54, 0.15)' : 'rgba(248, 81, 73, 0.15)',
                border: `1px solid ${remediationMsg.success ? '#238636' : '#f85149'}`,
                borderRadius: '6px',
                padding: '7px 12px',
                fontSize: '11px',
                color: remediationMsg.success ? '#3fb950' : '#f85149',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between'
              }}>
                <span>{remediationMsg.msg}</span>
                <button
                  type="button"
                  onClick={() => setRemediationMsg(null)}
                  style={{ background: 'transparent', border: 'none', color: '#8b949e', cursor: 'pointer', padding: 0 }}
                >
                  <X size={12} />
                </button>
              </div>
            )}

            {/* SECTION 1: ACTIVE ATTACHED WORKAROUNDS */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <span style={{ fontSize: '11px', fontWeight: 800, color: '#f0f6fc', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                    Active Attached Workarounds ({attachedItems.length})
                  </span>
                  <span style={{ fontSize: '10px', color: '#8b949e' }}>
                    (Runs in sequence before/after this node)
                  </span>
                </div>
                {isLoadingActions && (
                  <div style={{ display: 'flex', alignItems: 'center', gap: '5px', color: '#58a6ff', fontSize: '10px' }}>
                    <RefreshCw size={10} className="spin" />
                    <span>Syncing catalog...</span>
                  </div>
                )}
              </div>

              {attachedItems.length === 0 ? (
                <div style={{
                  padding: '14px',
                  background: '#161b22',
                  border: '1px dashed #30363d',
                  borderRadius: '8px',
                  textAlign: 'center',
                  fontSize: '11px',
                  color: '#8b949e'
                }}>
                  No workarounds currently attached to this node. Click <strong>"Enable Standard (5)"</strong> above to guard against keyboards, theme resets, and unreadable lines.
                </div>
              ) : (
                attachedItems.map((action, index) => {
                  const canonicalId = normalizeActionId(action.action_id);
                  const meta = ACTION_UI_META[canonicalId];
                  const isOneDrive = canonicalId === 'markdown_not_open_navigate_onedrive';

                  return (
                    <div
                      key={action.action_id}
                      style={{
                        background: 'var(--bg-card)',
                        border: '1px solid var(--border-highlight)',
                        borderLeft: '3px solid var(--color-cyan)',
                        borderRadius: 'var(--radius-sm)',
                        padding: '9px 11px',
                        display: 'flex',
                        flexDirection: 'column',
                        gap: '8px'
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '10px' }}>
                        {/* Left: Priority badge + Icon + Titles */}
                        <div style={{ display: 'flex', alignItems: 'center', gap: '9px', flex: 1, minWidth: 0 }}>
                          <span style={{
                            fontSize: '9.5px',
                            fontWeight: 800,
                            padding: '2px 6px',
                            borderRadius: '4px',
                            background: '#21262d',
                            color: '#58a6ff',
                            border: '1px solid #30363d',
                            fontFamily: 'monospace'
                          }}>
                            #{index + 1}
                          </span>

                          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', width: '22px', height: '22px', borderRadius: '5px', background: '#21262d' }}>
                            {renderActionIcon(canonicalId)}
                          </div>

                          <div style={{ display: 'flex', flexDirection: 'column', gap: '1px', minWidth: 0 }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                              <span style={{ fontSize: '12px', fontWeight: 800, color: '#f0f6fc' }}>
                                {meta?.title || action.label}
                              </span>
                              <span style={{
                                fontSize: '8.5px',
                                fontWeight: 800,
                                padding: '1px 5px',
                                borderRadius: '4px',
                                background: action.hook_phase === 'error' ? 'rgba(163, 113, 247, 0.2)' : 'rgba(56, 139, 253, 0.15)',
                                color: action.hook_phase === 'error' ? '#a371f7' : '#58a6ff',
                                textTransform: 'uppercase'
                              }}>
                                {action.hook_phase === 'error' ? 'ON-ERROR' : 'PRE-EXECUTION'}
                              </span>
                              {action.is_compounding && (
                                <span style={{
                                  fontSize: '8.5px',
                                  fontWeight: 800,
                                  padding: '1px 5px',
                                  borderRadius: '4px',
                                  background: 'rgba(255, 166, 87, 0.2)',
                                  color: '#ffa657'
                                }}>
                                  COMPOUNDING
                                </span>
                              )}
                            </div>
                            <span style={{ fontSize: '10.5px', color: '#8b949e', lineHeight: 1.3 }}>
                              {meta?.explanation || action.description}
                            </span>
                          </div>
                        </div>

                        {/* Right: Order controls, Test button, and Detach */}
                        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexShrink: 0 }}>
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '2px' }}>
                            <button
                              type="button"
                              onClick={() => moveAction(index, 'up')}
                              disabled={index === 0}
                              style={{
                                background: '#21262d', border: '1px solid #30363d', borderRadius: '3px',
                                color: index === 0 ? '#484f58' : '#c9d1d9', padding: '1px 4px',
                                cursor: index === 0 ? 'not-allowed' : 'pointer'
                              }}
                              title="Run this workaround earlier"
                            >
                              <ArrowUp size={10} />
                            </button>
                            <button
                              type="button"
                              onClick={() => moveAction(index, 'down')}
                              disabled={index === attachedItems.length - 1}
                              style={{
                                background: '#21262d', border: '1px solid #30363d', borderRadius: '3px',
                                color: index === attachedItems.length - 1 ? '#484f58' : '#c9d1d9', padding: '1px 4px',
                                cursor: index === attachedItems.length - 1 ? 'not-allowed' : 'pointer'
                              }}
                              title="Run this workaround later"
                            >
                              <ArrowDown size={10} />
                            </button>
                          </div>

                          <button
                            type="button"
                            onClick={() => handleTestRemediate(action.action_id)}
                            disabled={remediatingId === canonicalId}
                            style={{
                              background: '#21262d',
                              border: '1px solid #30363d',
                              borderRadius: '5px',
                              padding: '5px 8px',
                              fontSize: '10px',
                              fontWeight: 700,
                              color: '#c9d1d9',
                              cursor: 'pointer',
                              display: 'flex',
                              alignItems: 'center',
                              gap: '4px'
                            }}
                            title="Test-fire this workaround directly on the active device"
                          >
                            {remediatingId === canonicalId ? <RefreshCw size={10} className="spin" /> : <Play size={10} />}
                            <span>Test</span>
                          </button>

                          <button
                            type="button"
                            onClick={() => detachAction(action.action_id)}
                            style={{
                              background: 'rgba(248, 81, 73, 0.1)',
                              border: '1px solid rgba(248, 81, 73, 0.3)',
                              borderRadius: '5px',
                              padding: '5px 8px',
                              fontSize: '10px',
                              fontWeight: 700,
                              color: '#ff7b72',
                              cursor: 'pointer',
                              display: 'flex',
                              alignItems: 'center',
                              gap: '3px'
                            }}
                            title="Detach workaround from this node"
                          >
                            <X size={11} />
                            <span>Detach</span>
                          </button>
                        </div>
                      </div>

                      {/* If OneDrive compounding action: show folder and filename */}
                      {isOneDrive && (
                        <div
                          style={{
                            marginTop: '2px',
                            padding: '8px 10px',
                            background: 'rgba(13, 17, 23, 0.85)',
                            border: '1px solid #30363d',
                            borderRadius: '6px',
                            display: 'flex',
                            flexDirection: 'column',
                            gap: '6px'
                          }}
                        >
                          <div style={{ fontSize: '10px', fontWeight: 800, color: '#ffa657' }}>
                            OneDrive Navigation Parameters:
                          </div>
                          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px' }}>
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '3px' }}>
                              <label style={{ fontSize: '9px', fontWeight: 700, color: '#8b949e' }}>Target OneDrive Folder</label>
                              <input
                                type="text"
                                value={localConfig.target_folder_path ?? localConfig.folder_path ?? ''}
                                placeholder="e.g. Internal_Open_Source"
                                onChange={(e) => {
                                  const val = e.target.value;
                                  setLocalConfig(prev => ({ ...prev, target_folder_path: val, folder_path: val }));
                                }}
                                style={{
                                  background: '#161b22',
                                  border: '1px solid #30363d',
                                  borderRadius: '4px',
                                  padding: '4px 8px',
                                  fontSize: '11px',
                                  color: '#f0f6fc'
                                }}
                              />
                            </div>
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '3px' }}>
                              <label style={{ fontSize: '9px', fontWeight: 700, color: '#8b949e' }}>Target Markdown Filename</label>
                              <input
                                type="text"
                                value={localConfig.target_filename ?? localConfig.filename ?? ''}
                                placeholder="e.g. Matrix_main_26-09-17-8-19am.md"
                                onChange={(e) => {
                                  const val = e.target.value;
                                  setLocalConfig(prev => ({ ...prev, target_filename: val, filename: val }));
                                }}
                                style={{
                                  background: '#161b22',
                                  border: '1px solid #30363d',
                                  borderRadius: '4px',
                                  padding: '4px 8px',
                                  fontSize: '11px',
                                  color: '#f0f6fc'
                                }}
                              />
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })
              )}
            </div>

            {/* SECTION 2: AVAILABLE WORKAROUNDS (CATALOG) */}
            {unattachedItems.length > 0 && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginTop: '6px' }}>
                <div style={{ fontSize: '11px', fontWeight: 800, color: '#8b949e', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                  Available Workaround Plugins ({unattachedItems.length})
                </div>

                {unattachedItems.map((action) => {
                  const canonicalId = normalizeActionId(action.action_id);
                  const meta = ACTION_UI_META[canonicalId];

                  return (
                    <div
                      key={action.action_id}
                      style={{
                        background: 'var(--bg-card)',
                        border: '1px solid var(--border-color)',
                        borderRadius: 'var(--radius-sm)',
                        padding: '8px 11px',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        gap: '12px',
                        transition: 'border-color 0.15s ease'
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: '9px', flex: 1, minWidth: 0 }}>
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', width: '22px', height: '22px', borderRadius: '5px', background: '#21262d' }}>
                          {renderActionIcon(canonicalId)}
                        </div>

                        <div style={{ display: 'flex', flexDirection: 'column', gap: '1px', minWidth: 0 }}>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                            <span style={{ fontSize: '11.5px', fontWeight: 700, color: '#c9d1d9' }}>
                              {meta?.title || action.label}
                            </span>
                            {meta?.recommended && (
                              <span style={{
                                fontSize: '8px',
                                fontWeight: 800,
                                padding: '1px 5px',
                                borderRadius: '4px',
                                background: 'rgba(63, 185, 80, 0.15)',
                                color: '#3fb950',
                                textTransform: 'uppercase'
                              }}>
                                RECOMMENDED
                              </span>
                            )}
                            <span style={{
                              fontSize: '8.5px',
                              fontWeight: 700,
                              padding: '1px 4px',
                              borderRadius: '3px',
                              background: '#21262d',
                              color: '#8b949e'
                            }}>
                              {action.hook_phase}
                            </span>
                          </div>
                          <span style={{ fontSize: '10px', color: '#8b949e', lineHeight: 1.3 }}>
                            {meta?.explanation || action.description}
                          </span>
                        </div>
                      </div>

                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexShrink: 0 }}>
                        <button
                          type="button"
                          onClick={() => handleTestRemediate(action.action_id)}
                          disabled={remediatingId === canonicalId}
                          style={{
                            background: '#21262d',
                            border: '1px solid #30363d',
                            borderRadius: '4px',
                            padding: '4px 7px',
                            fontSize: '9.5px',
                            fontWeight: 700,
                            color: '#8b949e',
                            cursor: 'pointer',
                            display: 'flex',
                            alignItems: 'center',
                            gap: '3px'
                          }}
                          title="Test-fire this workaround on the active device before attaching"
                        >
                          {remediatingId === canonicalId ? <RefreshCw size={9} className="spin" /> : <Play size={9} />}
                          <span>Test</span>
                        </button>

                        <button
                          type="button"
                          onClick={() => attachAction(action.action_id)}
                          style={{
                            background: 'rgba(88, 166, 255, 0.15)',
                            color: '#58a6ff',
                            border: '1px solid rgba(88, 166, 255, 0.4)',
                            borderRadius: '5px',
                            padding: '4px 9px',
                            fontSize: '10px',
                            fontWeight: 800,
                            cursor: 'pointer',
                            display: 'flex',
                            alignItems: 'center',
                            gap: '4px'
                          }}
                        >
                          <Plus size={11} />
                          <span>Attach to Node</span>
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* TAB 2: SELF-DESCRIBING DYNAMIC SQL PARAMETERS */}
        {activeTab === 'params' && (
          <div
            data-testid="dynamic-sql-config-panel"
            style={{ display: 'flex', flexDirection: 'column', gap: '12px', maxHeight: '460px', overflowY: 'auto', paddingRight: '4px' }}
          >
            {descriptors.length > 0 ? (
              <>
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    background: 'rgba(56, 189, 248, 0.08)',
                    border: '1px solid rgba(56, 189, 248, 0.25)',
                    borderRadius: '6px',
                    padding: '7px 10px',
                    fontSize: '10.5px',
                    color: '#93c5fd',
                  }}
                >
                  <span>
                    Self-describing SQL schema ({scopeType}: <strong>{nodeId}</strong>) · {descriptors.length} configurable field(s)
                    {stepsMeta.length > 0 ? ` across ${stepsMeta.length} logic step(s)` : ''}
                  </span>
                  <button
                    type="button"
                    className="btn btn-sm btn-outline"
                    data-testid="reset-sql-defaults-btn"
                    onClick={handleResetToSqlDefaults}
                    disabled={isResettingDefaults}
                    style={{ padding: '2px 8px', fontSize: '10px' }}
                  >
                    {isResettingDefaults ? 'Resetting...' : 'Reset SQL Defaults'}
                  </button>
                </div>

                {(() => {
                  const stepByKey = new Map(stepsMeta.map((s) => [s.step_key, s]));
                  const grouped = new Map<string, DagConfigDescriptor[]>();
                  for (const d of descriptors) {
                    const sk = d.logic_step_key || 'general';
                    if (!grouped.has(sk)) grouped.set(sk, []);
                    grouped.get(sk)!.push(d);
                  }
                  const orderedKeys = [
                    ...stepsMeta.map((s) => s.step_key).filter((k) => grouped.has(k)),
                    ...Array.from(grouped.keys()).filter((k) => !stepByKey.has(k)),
                  ];

                  return orderedKeys.map((stepKey) => {
                    const stepInfo = stepByKey.get(stepKey);
                    const fields = grouped.get(stepKey) || [];
                    return (
                      <div
                        key={stepKey}
                        data-testid={`logic-step-section-${stepKey}`}
                        style={{
                          background: 'rgba(13, 17, 23, 0.7)',
                          border: '1px solid var(--border-color)',
                          borderRadius: '8px',
                          padding: '10px 12px',
                          display: 'flex',
                          flexDirection: 'column',
                          gap: '9px',
                        }}
                      >
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px' }}>
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '2px' }}>
                            <span style={{ fontSize: '11px', fontWeight: 800, color: '#e2e8f0', textTransform: 'uppercase', letterSpacing: '0.4px' }}>
                              {stepInfo ? `Step ${stepInfo.step_order}: ${stepInfo.title}` : stepKey.replace(/_/g, ' ')}
                            </span>
                            {stepInfo?.description && (
                              <span style={{ fontSize: '10px', color: '#8b949e' }}>{stepInfo.description}</span>
                            )}
                          </div>
                          {stepInfo?.handler_hint && (
                            <span style={{ fontSize: '9px', fontFamily: 'var(--font-mono)', color: '#60a5fa', background: 'rgba(56, 139, 253, 0.12)', padding: '2px 6px', borderRadius: '4px' }}>
                              {stepInfo.handler_hint}
                            </span>
                          )}
                        </div>

                        {fields.map((desc) => {
                          const curVal =
                            localConfig[desc.field_key] !== undefined
                              ? localConfig[desc.field_key]
                              : desc.value !== undefined
                              ? desc.value
                              : desc.default_value;

                          if (desc.data_type === 'boolean') {
                            const boolVal = Boolean(curVal);
                            return (
                              <div
                                key={desc.descriptor_id}
                                data-testid={`dynamic-field-${desc.field_key}`}
                                style={{
                                  display: 'flex',
                                  alignItems: 'center',
                                  justifyContent: 'space-between',
                                  gap: '12px',
                                  background: '#161b22',
                                  padding: '8px 10px',
                                  borderRadius: '6px',
                                  border: '1px solid #30363d',
                                }}
                              >
                                <div style={{ minWidth: 0 }}>
                                  <div style={{ fontSize: '11.5px', fontWeight: 700, color: '#f0f6fc', display: 'flex', alignItems: 'center', gap: '6px' }}>
                                    <span>{desc.label}</span>
                                    {desc.is_overridden && (
                                      <span style={{ fontSize: '8.5px', color: '#34d399', background: 'rgba(52, 211, 153, 0.14)', padding: '1px 4px', borderRadius: '3px' }}>
                                        CUSTOM
                                      </span>
                                    )}
                                  </div>
                                  <div style={{ fontSize: '10px', color: '#8b949e', lineHeight: 1.3 }}>{desc.description}</div>
                                </div>
                                <button
                                  type="button"
                                  data-testid={`dynamic-input-${desc.field_key}`}
                                  onClick={() => setLocalConfig(prev => ({ ...prev, [desc.field_key]: !boolVal }))}
                                  style={{
                                    background: boolVal ? '#238636' : '#21262d',
                                    color: '#fff',
                                    border: '1px solid rgba(255,255,255,0.1)',
                                    borderRadius: '14px',
                                    padding: '4px 11px',
                                    fontSize: '10.5px',
                                    fontWeight: 700,
                                    cursor: 'pointer',
                                    flexShrink: 0,
                                  }}
                                >
                                  {boolVal ? 'ENABLED' : 'DISABLED'}
                                </button>
                              </div>
                            );
                          }

                          if (desc.data_type === 'select' && Array.isArray(desc.options) && desc.options.length > 0) {
                            return (
                              <div key={desc.descriptor_id} data-testid={`dynamic-field-${desc.field_key}`} style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                                <label style={{ fontSize: '10.5px', fontWeight: 700, color: '#c9d1d9', display: 'flex', alignItems: 'center', gap: '6px' }}>
                                  <span>{desc.label}</span>
                                  {desc.is_overridden && (
                                    <span style={{ fontSize: '8.5px', color: '#34d399', background: 'rgba(52, 211, 153, 0.14)', padding: '1px 4px', borderRadius: '3px' }}>
                                      CUSTOM
                                    </span>
                                  )}
                                </label>
                                <select
                                  data-testid={`dynamic-input-${desc.field_key}`}
                                  value={String(curVal ?? '')}
                                  onChange={(e) => setLocalConfig(prev => ({ ...prev, [desc.field_key]: e.target.value }))}
                                  style={{
                                    background: '#161b22',
                                    border: '1px solid #30363d',
                                    borderRadius: '6px',
                                    padding: '7px 10px',
                                    color: '#f0f6fc',
                                    fontSize: '11.5px',
                                  }}
                                >
                                  {desc.options.map((opt) => (
                                    <option key={opt.value} value={opt.value}>
                                      {opt.label}
                                    </option>
                                  ))}
                                </select>
                                <span style={{ fontSize: '10px', color: '#8b949e' }}>{desc.description}</span>
                              </div>
                            );
                          }

                          if (desc.data_type === 'integer' || desc.data_type === 'number') {
                            return (
                              <div key={desc.descriptor_id} data-testid={`dynamic-field-${desc.field_key}`} style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                                <label style={{ fontSize: '10.5px', fontWeight: 700, color: '#c9d1d9', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                                  <span>
                                    {desc.label}
                                    {desc.unit ? ` (${desc.unit})` : ''}
                                  </span>
                                  {(desc.min_value != null || desc.max_value != null) && (
                                    <span style={{ fontSize: '9.5px', color: '#8b949e', fontFamily: 'var(--font-mono)' }}>
                                      [{desc.min_value ?? '−∞'} .. {desc.max_value ?? '∞'}]
                                    </span>
                                  )}
                                </label>
                                <input
                                  type="number"
                                  data-testid={`dynamic-input-${desc.field_key}`}
                                  value={curVal ?? ''}
                                  min={desc.min_value ?? undefined}
                                  max={desc.max_value ?? undefined}
                                  step={desc.step_value ?? (desc.data_type === 'integer' ? 1 : 0.1)}
                                  onChange={(e) => {
                                    const parsed = desc.data_type === 'integer' ? parseInt(e.target.value, 10) : parseFloat(e.target.value);
                                    setLocalConfig(prev => ({
                                      ...prev,
                                      [desc.field_key]: Number.isNaN(parsed) ? desc.default_value : parsed,
                                    }));
                                  }}
                                  style={{
                                    background: '#161b22',
                                    border: '1px solid #30363d',
                                    borderRadius: '6px',
                                    padding: '7px 10px',
                                    color: '#f0f6fc',
                                    fontSize: '11.5px',
                                  }}
                                />
                                <span style={{ fontSize: '10px', color: '#8b949e' }}>{desc.description}</span>
                              </div>
                            );
                          }

                          return (
                            <div key={desc.descriptor_id} data-testid={`dynamic-field-${desc.field_key}`} style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                              <label style={{ fontSize: '10.5px', fontWeight: 700, color: '#c9d1d9' }}>{desc.label}</label>
                              <input
                                type="text"
                                data-testid={`dynamic-input-${desc.field_key}`}
                                value={String(curVal ?? '')}
                                onChange={(e) => setLocalConfig(prev => ({ ...prev, [desc.field_key]: e.target.value }))}
                                style={{
                                  background: '#161b22',
                                  border: '1px solid #30363d',
                                  borderRadius: '6px',
                                  padding: '7px 10px',
                                  color: '#f0f6fc',
                                  fontSize: '11.5px',
                                }}
                              />
                              <span style={{ fontSize: '10px', color: '#8b949e' }}>{desc.description}</span>
                            </div>
                          );
                        })}
                      </div>
                    );
                  });
                })()}
              </>
            ) : (
              <div style={{ padding: '12px', color: '#8b949e', fontSize: '11px' }}>
                {isLoadingSchema ? 'Loading self-describing SQL schema...' : 'No SQL descriptors loaded for this scope.'}
              </div>
            )}
          </div>
        )}
      </div>
    </Modal>
  );
};
