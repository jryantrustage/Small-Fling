import React, { useState, useEffect, useRef, useMemo } from 'react';
import {
  Activity, ChevronUp, Radio, Coins, Terminal, Copy, Check,
  AlertTriangle, Play, Camera, ArrowDownCircle, Maximize2
} from 'lucide-react';
import { StructuredLogEntry } from './components/StructuredLogEntry';
import { WindowControls } from './components/common/WindowControls';

type TelemetryDagKey =
  | 'all'
  | 'markdown_file_change'
  | 'initialize'
  | 'capture_entire_markdown'
  | 'position_navigation'
  | 'verify_assemble'
  | 'post_capture_analyzer';

export interface TelemetryEvent {
  id: string;
  timestamp: string;
  ts?: number;
  category: 'PACER' | 'FRAME' | 'OCR' | 'WS' | 'SYSTEM' | 'ERROR';
  message: string;
  data?: any;
  dag?: TelemetryDagKey | 'system';
  device?: string;
  nodeId?: string;
  level?: 'info' | 'warning' | 'error' | 'success';
  traceInsights?: string[];
  troubleshootingSteps?: Array<{ step: number; title: string; description: string; action?: string; action_label?: string }>;
  markdownPrompt?: string;
  statusCode?: number | string;
}

export interface CaptureTelemetry {
  status?: 'idle' | 'capturing' | 'completed' | 'error';
  last_latency_ms?: number;
  last_capture_time?: string | null;
  display_id?: string | null;
  display_name?: string | null;
  resolution?: string | null;
  frame_bytes?: number;
  cache_hit?: boolean;
  settle_delay_ms?: number;
  total_captures?: number;
  page?: number;
  active_dpi?: number;
  dpi_factor?: number;
  detected_part_header?: Record<string, any> | null;
  codescan_starts?: Array<Record<string, any>>;
  codescan_starts_count?: number;
  codescan_ends_count?: number;
  active_codescan_file?: Record<string, any> | null;
  error?: string | null;
}

interface EventMatchRule {
  categories?: string[];
  keywords: string[];
  categoryGuard?: (msg: string) => boolean;
}

const DAG_EVENT_RULES: Partial<Record<TelemetryDagKey, EventMatchRule>> = {
  markdown_file_change: { keywords: ['markdown_file_change', 'file change', 'folder', 'multi-part', 'bundle'] },
  initialize: { keywords: ['init', 'calibrat', 'ctrl+end', 'ctrl+home', 'gutter bounds', 'line 1', 'node 1', 'node 2', 'workspace'] },
  capture_entire_markdown: { categories: ['FRAME'], keywords: ['frame_acquire', 'local_ai_ocr', 'minicpm', 'node 3', 'node 4'] },
  position_navigation: { categories: ['PACER'], keywords: ['position', 'gutter ocr', 'arrow', 'semaphore', 'node 5', 'node 6'] },
  verify_assemble: { keywords: ['verification', 'assemble', 'qualifier', 'reconstruct', 'node 7', 'node 8'] },
};

const NODE_EVENT_RULES: Record<string, EventMatchRule> = {
  markdown_file_change: { keywords: ['markdown_file_change', 'file change', 'folder', 'multi-part', 'node 0'] },
  part_metadata_scan: { keywords: ['part_metadata', 'bundle map', 'map capture', '_map.md', 'codescan_map', '0b'] },
  part_directory_structure: { keywords: ['directory structure', 'map dir tree', 'dirtree', 'part_directory_structure', '0c'] },
  part_codescan_index: { keywords: ['codescan_index', 'map index', 'stop gate', 'part_codescan_index', '0d'] },
  init_end: { keywords: ['init', 'calibrat', 'ctrl+end', 'end', 'eof', 'node 1', 'total_lines'] },
  reset_home: { keywords: ['home', 'ctrl+home', 'node 2', 'line 1', 'reset_home'] },
  frame_acquire: { categories: ['FRAME'], keywords: ['frame_acquire', 'capture', 'screenshot', 'grab', 'node 3'] },
  local_ai_ocr: { keywords: ['local_ai', 'minicpm', 'ollama', 'ai ocr', 'node 4', 'verbatim'] },
  frame_ocr: { categories: ['OCR'], categoryGuard: (msg) => !msg.includes('local_ai'), keywords: ['frame_ocr', 'gutter', 'line reader', 'node 5'] },
  arrow_down: { categories: ['PACER'], keywords: ['arrow_down', 'down arrow', 'arrow', 'step', 'pacer', 'node 6'] },
  verification_trigger: { keywords: ['verification_trigger', 'qualifier', 'trigger', 'decision', 'node 7'] },
  document_assemble: { keywords: ['document_assemble', 'assemble', 'reconstruct', 'markdown', 'node 8'] },
  batch_frames_ocr: { keywords: ['batch', 'rescan', 'sequential', 'node 9'] },
};

const matchesEventRule = (ev: TelemetryEvent, rule?: EventMatchRule): boolean => {
  if (!rule) return true;
  const msg = (ev.message || '').toLowerCase();
  const cat = (ev.category || '').toUpperCase();
  if (rule.categories?.includes(cat) && (!rule.categoryGuard || rule.categoryGuard(msg))) return true;
  return rule.keywords.some((kw) => msg.includes(kw));
};

const isEventForDag = (ev: TelemetryEvent, targetDag: TelemetryDagKey): boolean => {
  if (targetDag === 'all') return true;
  if (ev.dag) return ev.dag === 'all' || ev.dag === targetDag;
  return matchesEventRule(ev, DAG_EVENT_RULES[targetDag]);
};

const isEventForNode = (ev: TelemetryEvent, nodeId: string): boolean =>
  matchesEventRule(ev, NODE_EVENT_RULES[nodeId]);

const NODE_LABELS: Record<string, { step: string; name: string }> = {
  markdown_file_change: { step: '0', name: 'Bundle & Map' },
  part_metadata_scan: { step: '0b', name: 'Map Capture' },
  part_directory_structure: { step: '0c', name: 'Map Dir Tree' },
  part_codescan_index: { step: '0d', name: 'Map Index' },
  init_end: { step: '1', name: 'Determine Lines' },
  reset_home: { step: '2', name: 'Reset Line 1' },
  frame_acquire: { step: '3', name: 'Capture Screen' },
  local_ai_ocr: { step: '4', name: 'Local AI OCR' },
  frame_ocr: { step: '5', name: 'Gutter OCR' },
  arrow_down: { step: '6', name: 'Navigation Step' },
  verification_trigger: { step: '7', name: 'Verify Trigger' },
  document_assemble: { step: '8', name: 'Document Assemble' },
  batch_frames_ocr: { step: '9', name: 'Batch Rescan' },
};

const DAG_FILTER_PILLS: Array<{ key: TelemetryDagKey; label: string; activeClass: string; title: string }> = [
  { key: 'all', label: 'ALL', activeClass: 'active', title: 'Show all telemetry activity' },
  { key: 'initialize', label: 'DAG 1: INIT', activeClass: 'active-dag1', title: 'Filter to DAG Group 1 (Initialize) activity' },
  { key: 'capture_entire_markdown', label: 'DAG 2: CAPTURE', activeClass: 'active-dag2', title: 'Filter to DAG Group 2 (Capture & OCR) activity' },
  { key: 'position_navigation', label: 'DAG 3: NAV', activeClass: 'active-dag3', title: 'Filter to DAG Group 3 (Line Positioning & Navigation) activity' },
  { key: 'verify_assemble', label: 'DAG 4: ASSEMBLE', activeClass: 'active-dag4', title: 'Filter to DAG Group 4 (Verify & Assemble) activity' },
];

const DAG_OVERVIEW_LABELS: Partial<Record<TelemetryDagKey, string>> = {
  initialize: 'DAG 1 Overview',
  capture_entire_markdown: 'DAG 2 Overview',
  position_navigation: 'DAG 3 Overview',
  verify_assemble: 'DAG 4 Overview',
};

const PHASE_COLORS: Record<string, { bg: string; text: string; border: string }> = {
  PACING: { bg: 'var(--color-primary-soft)', text: 'var(--color-primary)', border: 'var(--color-primary-border)' },
  RUNNING: { bg: 'var(--color-primary-soft)', text: 'var(--color-primary)', border: 'var(--color-primary-border)' },
  STANDBY: { bg: 'var(--color-cyan-soft)', text: 'var(--color-cyan)', border: 'rgba(96, 165, 250, 0.32)' },
  IDLE: { bg: 'var(--color-cyan-soft)', text: 'var(--color-cyan)', border: 'rgba(96, 165, 250, 0.32)' },
  PAUSED: { bg: 'var(--color-warning-soft)', text: 'var(--color-warning)', border: 'rgba(234, 179, 8, 0.32)' },
  COMPLETED: { bg: 'var(--color-purple-soft)', text: 'var(--color-purple)', border: 'rgba(167, 139, 250, 0.32)' },
};

export interface TelemetryData {
  device_id?: string;
  is_pacing?: boolean;
  current_page?: number;
  current_top_line?: number;
  current_bottom_line?: number;
  target_total_lines?: number;
  dwell_countdown_ms?: number;
  phase?: string;
  status_message?: string;
  last_heartbeat?: string | null;
  capture_telemetry?: CaptureTelemetry;
  pacer_calibration?: {
    auto_tune_factor?: number;
    line_pitch_px?: number;
    bottom_to_top_error?: number;
    wrapped_lines_detected?: number;
  };
  orchestration?: {
    status?: string;
    active_step?: string;
    device_model?: string;
    lines_per_page?: number;
    top_line?: number;
    bottom_line?: number;
    next_target_top?: number;
  };
  codescan_hierarchy?: {
    bundle?: {
      name?: string;
      is_multipart?: boolean;
      total_parts?: number;
      total_project_files?: number;
      bundle_files_captured?: number;
      total_bundle_size_kb?: number;
      bundle_size_kb_captured?: number;
      total_bundle_lines?: number;
      bundle_lines_captured?: number;
      total_bundle_chars?: number;
      bundle_chars_captured?: number;
      parts_overview?: Array<Record<string, any>>;
    };
    part?: {
      number?: number;
      total_parts?: number;
      part_label?: string;
      file_name?: string;
      files_captured?: number;
      files_declared?: number;
      size_kb_captured?: number;
      size_kb_declared?: number;
      lines_captured?: number;
      lines_declared?: number;
      chars_captured?: number;
      chars_declared?: number;
      overall_accuracy_pct?: number;
      process_accuracy?: Record<string, any>;
    };
    active_file?: {
      index?: number;
      total_in_part?: number;
      path?: string;
      short_name?: string;
      type?: string;
      size?: number;
      lines?: number;
      chars?: number;
      md_line?: number;
      status?: string;
      expected_size?: number;
      actual_size?: number;
      expected_lines?: number;
      actual_lines?: number;
      expected_chars?: number;
      actual_chars?: number;
      distinct_accuracy_pct?: number;
      process_accuracy?: Record<string, any>;
      lifecycle_status?: string;
      start_md_line?: number;
      end_md_line?: number | null;
      source_frame_ids?: string[];
    } | null;
  };
  part_header_metadata?: Record<string, any>;
  ocr_steering_guide?: Record<string, any>;
  active_codescan_file?: Record<string, any> | null;
  process_accuracy?: Record<string, any>;
}

export interface TelemetryToasterProps {
  telemetry: TelemetryData;
  tokenStats: {
    total_prompt_tokens: number;
    total_candidates_tokens: number;
    total_tokens: number;
    total_api_calls: number;
    estimated_cost_usd: number;
    mobile_tokens?: { prompt_tokens: number; candidates_tokens: number; total_tokens: number };
  };
  documentSummary: {
    total_lines: number;
    min_line: number;
    max_line: number;
    total_frames: number;
    issue_count: number;
    verified_overlap_lines?: number;
  };
  wsConnected: boolean;
  backendConnected: boolean;
  latencyMs: number;
  pipelineMode: 'cloud' | 'local';
  deviceModel: string;
  eventsLog: TelemetryEvent[];
  onClearEvents?: () => void;
  onExpandedChange?: (expanded: boolean) => void;
  isAlignmentDismissed?: boolean;
  isAligned?: boolean;
  onReturnAlignmentOverlay?: () => void;
  onOpenStudio?: () => void;
  selectedDag?: TelemetryDagKey;
  onSelectDag?: (dag: TelemetryDagKey) => void;
  selectedNodeId?: string | null;
  onSelectNodeId?: (nodeId: string | null) => void;
  apiBase?: string;
  onRefresh?: () => void;
  onOpenPromptModal?: (nodeId: string) => void;
  isExpanded?: boolean;
  isMaximized?: boolean;
  onMaximizedChange?: (maximized: boolean) => void;
  activeTab?: 'overview' | 'pacer' | 'tokens' | 'events';
  onActiveTabChange?: (tab: 'overview' | 'pacer' | 'tokens' | 'events') => void;
  hideMinimizedBar?: boolean;
}

export const TelemetryToaster: React.FC<TelemetryToasterProps> = ({
  telemetry, tokenStats, documentSummary, wsConnected, latencyMs, pipelineMode, deviceModel,
  eventsLog, onClearEvents, onExpandedChange, isAlignmentDismissed = false, isAligned = true,
  onReturnAlignmentOverlay, onOpenStudio, selectedDag = 'all', onSelectDag,
  selectedNodeId, onSelectNodeId, apiBase, onRefresh, onOpenPromptModal,
  isExpanded: controlledExpanded, isMaximized: controlledMaximized, onMaximizedChange,
  activeTab: controlledActiveTab, onActiveTabChange, hideMinimizedBar = false,
}) => {
  const [internalSelectedDag, setInternalSelectedDag] = useState<TelemetryDagKey>(selectedDag);
  const currentDag = onSelectDag ? selectedDag : internalSelectedDag;
  const [isNodeTracingActive, setIsNodeTracingActive] = useState<boolean>(Boolean(selectedNodeId));
  const [isGrabbingNode3, setIsGrabbingNode3] = useState(false);
  const [node3TriggerFeedback, setNode3TriggerFeedback] = useState<string | null>(null);

  const handleTriggerNode3 = async () => {
    setIsGrabbingNode3(true);
    setNode3TriggerFeedback('Capturing external display frame...');
    try {
      const res = await fetch(`${apiBase || ''}/api/dag/nodes/frame_acquire/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ fast_loop: true }),
      });
      const data = await res.json();
      if (res.ok) {
        setNode3TriggerFeedback(data.message || `Acquired in ${data.duration_ms}ms ✔`);
        onRefresh?.();
      } else {
        setNode3TriggerFeedback(`Error: ${data.message || data.detail || 'Capture failed'}`);
      }
    } catch (err: any) {
      setNode3TriggerFeedback(`Failed: ${err.message}`);
    } finally {
      setIsGrabbingNode3(false);
      setTimeout(() => setNode3TriggerFeedback(null), 4000);
    }
  };

  useEffect(() => {
    if (selectedDag) {
      setInternalSelectedDag(selectedDag);
      if (selectedDag !== 'all') setIsNodeTracingActive(false);
    }
  }, [selectedDag]);

  const handleSelectDag = (dag: TelemetryDagKey) => {
    setIsNodeTracingActive(false);
    if (onSelectDag) onSelectDag(dag);
    else setInternalSelectedDag(dag);
  };

  useEffect(() => {
    if (selectedNodeId) setIsNodeTracingActive(true);
  }, [selectedNodeId]);

  const [internalExpanded, setInternalExpanded] = useState<boolean>(() => {
    try { return localStorage.getItem('mc_telemetry_expanded') === 'true'; } catch { return false; }
  });
  const isExpanded = controlledExpanded !== undefined ? controlledExpanded : internalExpanded;
  useEffect(() => { if (controlledExpanded !== undefined) setInternalExpanded(controlledExpanded); }, [controlledExpanded]);

  const [internalMaximized, setInternalMaximized] = useState<boolean>(() => {
    try { return localStorage.getItem('mc_telemetry_maximized') === 'true'; } catch { return false; }
  });
  const isMaximized = controlledMaximized !== undefined ? controlledMaximized : internalMaximized;
  useEffect(() => { if (controlledMaximized !== undefined) setInternalMaximized(controlledMaximized); }, [controlledMaximized]);

  const toggleMaximized = () => {
    const next = !isMaximized;
    setInternalMaximized(next);
    try { localStorage.setItem('mc_telemetry_maximized', String(next)); } catch {}
    onMaximizedChange?.(next);
  };

  const [internalActiveTab, setInternalActiveTab] = useState<'overview' | 'pacer' | 'tokens' | 'events'>('overview');
  const activeTab = controlledActiveTab !== undefined ? controlledActiveTab : internalActiveTab;
  const setActiveTab = (tab: 'overview' | 'pacer' | 'tokens' | 'events') => {
    if (onActiveTabChange) onActiveTabChange(tab);
    else setInternalActiveTab(tab);
  };

  const [copied, setCopied] = useState(false);
  const [now, setNow] = useState<number>(() => Date.now());
  const logEndRef = useRef<HTMLDivElement>(null);
  const logContainerRef = useRef<HTMLDivElement>(null);
  const [isUserScrolledUp, setIsUserScrolledUp] = useState(false);

  const handleLogScroll = () => {
    const el = logContainerRef.current;
    if (!el) return;
    setIsUserScrolledUp(el.scrollHeight - el.scrollTop - el.clientHeight >= 45);
  };

  const scrollToLatest = () => {
    setIsUserScrolledUp(false);
    logContainerRef.current?.scrollTo({ top: logContainerRef.current.scrollHeight, behavior: 'smooth' });
  };

  const filteredEventsLog = useMemo(() => {
    const raw = (selectedNodeId && isNodeTracingActive)
      ? eventsLog.filter((ev) => isEventForNode(ev, selectedNodeId))
      : eventsLog.filter((ev) => isEventForDag(ev, currentDag));
    const seen = new Set<string>();
    return raw.filter((ev, idx) => {
      const k = ev.id || `ev-${ev.timestamp}-${ev.category}-${idx}`;
      if (seen.has(k)) return false;
      seen.add(k);
      return true;
    });
  }, [eventsLog, selectedNodeId, isNodeTracingActive, currentDag]);

  const toggleExpanded = () => {
    const next = !isExpanded;
    setInternalExpanded(next);
    try { localStorage.setItem('mc_telemetry_expanded', String(next)); } catch {}
    onExpandedChange?.(next);
  };

  useEffect(() => { onExpandedChange?.(isExpanded); }, [isExpanded, onExpandedChange]);
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 2000);
    return () => clearInterval(t);
  }, []);

  useEffect(() => {
    if (isExpanded && activeTab === 'events' && !isUserScrolledUp) {
      logContainerRef.current?.scrollTo({ top: logContainerRef.current.scrollHeight, behavior: 'smooth' });
    }
  }, [filteredEventsLog, isExpanded, activeTab, isUserScrolledUp]);

  const handleCopySnapshot = () => {
    navigator.clipboard.writeText(JSON.stringify({ timestamp: new Date().toISOString(), selectedDag: currentDag, selectedNodeId, telemetry, tokenStats, documentSummary, latencyMs, wsConnected, pipelineMode, deviceModel, recentEvents: filteredEventsLog.slice(-10) }, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const targetLines = telemetry.target_total_lines || 0;
  const currentBottom = telemetry.current_bottom_line || documentSummary.max_line || 0;
  const progressPercent = targetLines > 0 ? Math.min(100, Math.max(0, Math.round((currentBottom / targetLines) * 100))) : 0;
  const totalTokens = tokenStats.total_tokens + (tokenStats.mobile_tokens?.total_tokens || 0);
  const cap = telemetry.capture_telemetry;

  const getHeartbeatAge = () => {
    if (!telemetry.last_heartbeat) return 'None';
    try {
      const s = Math.floor((now - new Date(telemetry.last_heartbeat).getTime()) / 1000);
      return s < 0 ? 'Just now' : s < 60 ? `${s}s ago` : `${Math.floor(s / 60)}m ago`;
    } catch { return 'Unknown'; }
  };

  const phaseStyle = PHASE_COLORS[(telemetry.phase || 'STANDBY').toUpperCase()] || { bg: 'var(--bg-subtle)', text: 'var(--text-muted)', border: 'var(--border-color)' };

  if (!isExpanded && hideMinimizedBar) return null;

  const isTracingNode3 = selectedNodeId === 'frame_acquire' && isNodeTracingActive;
  const capLatency = cap?.last_latency_ms || 0;
  const capBusy = cap?.status === 'capturing' || isGrabbingNode3;

  const isStandbyPhase = (telemetry.phase || 'STANDBY').toUpperCase() === 'STANDBY';

  return (
    <div
      className={`telemetry-toaster-wrapper ${isExpanded ? 'expanded' : 'collapsed'} ${isExpanded && isMaximized ? 'maximized' : ''}`}
      data-testid="telemetry-toaster"
    >
      {!isExpanded ? (
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', pointerEvents: 'none' }}>
          {isAlignmentDismissed && !isAligned && onReturnAlignmentOverlay && (
            <button
              type="button"
              className="telemetry-toaster-alert-pill"
              style={{ pointerEvents: 'auto' }}
              onClick={(e) => { e.stopPropagation(); onReturnAlignmentOverlay(); }}
            >
              <AlertTriangle size={13} color="#fca5a5" /><span>NOT ALIGNED (Show Overlay ↗)</span>
            </button>
          )}
          <div
            className="telemetry-toaster-minimized-bar"
            onClick={toggleExpanded}
            onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggleExpanded(); } }}
            title="Click to open Telemetry Monitor"
            role="button"
            tabIndex={0}
          >
            <div className="pill-pulse-wrapper"><span className={`pill-pulse-dot ${wsConnected ? 'live' : 'offline'}`} /></div>
            <span className="pill-title">TELEMETRY</span>
            <span className="pill-divider">|</span>
            <span className="pill-stat" style={{ color: phaseStyle.text, fontWeight: 700 }}>{telemetry.phase || 'STANDBY'}</span>

            {selectedNodeId && isNodeTracingActive && !isStandbyPhase ? (
              <>
                <span className="pill-divider">|</span>
                <span className="ui-pill ui-pill-info" style={{ fontSize: '9px', padding: '1px 6px' }}>
                  Tracing: Node {NODE_LABELS[selectedNodeId]?.step || selectedNodeId}
                </span>
              </>
            ) : currentDag !== 'all' && !isStandbyPhase ? (
              <>
                <span className="pill-divider">|</span>
                <span className={`ui-pill ${currentDag === 'initialize' ? 'ui-pill-info' : 'ui-pill-primary'}`} style={{ fontSize: '9px', padding: '1px 5px' }}>
                  {currentDag === 'initialize' ? 'DAG 1' : currentDag === 'position_navigation' ? 'DAG 3' : currentDag === 'verify_assemble' ? 'DAG 4' : 'DAG 2'}
                </span>
              </>
            ) : null}

            <span className="pill-divider">|</span>
            <span className="pill-stat">{latencyMs > 0 ? `${latencyMs}ms` : '<10ms'}</span>
            {totalTokens > 0 && (
              <>
                <span className="pill-divider">|</span>
                <span className="pill-stat">{totalTokens.toLocaleString()} tok</span>
              </>
            )}

            <div className="minimized-bar-actions" style={{ display: 'flex', alignItems: 'center', gap: '3px', marginLeft: '4px' }}>
              <button type="button" className="minimized-action-btn" onClick={(e) => { e.stopPropagation(); toggleExpanded(); }} title="Restore window">
                <ChevronUp size={13} />
              </button>
              <button
                type="button"
                className="minimized-action-btn"
                onClick={(e) => {
                  e.stopPropagation();
                  setInternalExpanded(true);
                  onExpandedChange?.(true);
                  setInternalMaximized(true);
                  try { localStorage.setItem('mc_telemetry_maximized', 'true'); } catch {}
                  onMaximizedChange?.(true);
                }}
                title="Maximize directly to Full Window Dashboard"
              >
                <Maximize2 size={11} />
              </button>
            </div>
          </div>
        </div>
      ) : (
        <div className={`telemetry-toaster-card ${isMaximized ? 'maximized' : 'standard'}`}>
          {/* Header Row */}
          <div className="toaster-header">
            <div className="toaster-header-title-area">
              <div className="pill-pulse-wrapper"><span className={`pill-pulse-dot ${wsConnected ? 'live' : 'offline'}`} /></div>
              <span className="toaster-title">{isMaximized ? 'TELEMETRY MONITOR · DASHBOARD' : 'TELEMETRY MONITOR'}</span>
              <span className="toaster-phase-badge" style={{ background: phaseStyle.bg, color: phaseStyle.text, borderColor: phaseStyle.border }}>
                {telemetry.phase || 'STANDBY'}
              </span>
            </div>

            <div className="toaster-header-actions">
              <WindowControls windowName="Telemetry Monitor" onMinimize={toggleExpanded} onMaximize={toggleMaximized} isMaximized={isMaximized} onClose={toggleExpanded}>
                {onOpenStudio && (
                  <button
                    type="button"
                    className="toaster-btn-icon"
                    onClick={() => { toggleExpanded(); onOpenStudio(); }}
                    title="Open in Full Studio Drawer"
                    style={{ color: 'var(--color-primary)', fontSize: '10px', display: 'flex', alignItems: 'center', gap: '3px' }}
                  >
                    <span>STUDIO</span>
                  </button>
                )}
                <span className="toaster-latency-pill">{latencyMs > 0 ? `${latencyMs}ms RTT` : 'synced'}</span>
                <button className="toaster-btn-icon" onClick={handleCopySnapshot} title="Copy Snapshot">
                  {copied ? <Check size={13} color="var(--color-primary)" /> : <Copy size={13} />}
                </button>
              </WindowControls>
            </div>
          </div>

          {/* Dedicated Filter & Trace Sub-Header Bar */}
          {(activeTab === 'overview' || activeTab === 'events') && (
            <div className="toaster-filter-bar">
              <div className="toaster-filter-bar-pills">
                {DAG_FILTER_PILLS.map((pill) => (
                  <button
                    key={pill.key}
                    type="button"
                    className={`toaster-filter-pill ${!isNodeTracingActive && currentDag === pill.key ? pill.activeClass : ''}`}
                    onClick={() => handleSelectDag(pill.key)}
                    title={pill.title}
                  >
                    {pill.label}
                  </button>
                ))}

                {selectedNodeId && (
                  <button
                    type="button"
                    onClick={() => setIsNodeTracingActive((p) => !p)}
                    className={`ui-pill ${isNodeTracingActive ? 'ui-pill-info' : ''}`}
                    style={{ fontSize: '9px', cursor: 'pointer', maxWidth: '240px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}
                    title={`Process tracing for Node ${NODE_LABELS[selectedNodeId]?.step || selectedNodeId}: ${NODE_LABELS[selectedNodeId]?.name || selectedNodeId}. Click to toggle filter.`}
                  >
                    <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      NODE {NODE_LABELS[selectedNodeId]?.step || ''}: {NODE_LABELS[selectedNodeId]?.name || selectedNodeId}
                    </span>
                    {isNodeTracingActive && (
                      <span
                        onClick={(e) => { e.stopPropagation(); onSelectNodeId?.(null); setIsNodeTracingActive(false); }}
                        style={{ marginLeft: '2px', opacity: 0.8, cursor: 'pointer', fontWeight: 800 }}
                        title="Clear node tracing filter"
                      >
                        ×
                      </span>
                    )}
                  </button>
                )}
              </div>

              {activeTab === 'events' && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexShrink: 0 }}>
                  <span style={{ fontSize: '9.5px', color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>
                    {filteredEventsLog.length} {currentDag !== 'all' ? 'filtered' : 'events'}
                  </span>
                  {onClearEvents && (
                    <button type="button" className="events-clear-btn" onClick={onClearEvents} title="Clear live events log">Clear</button>
                  )}
                </div>
              )}
            </div>
          )}

          <div className="toaster-tabs">
            {([
              ['overview', Activity, isTracingNode3 ? 'Node 3 Telemetry' : (DAG_OVERVIEW_LABELS[currentDag] || 'Overview')],
              ['pacer', Radio, 'Device'],
              ['tokens', Coins, 'Tokens & Cost'],
              ['events', Terminal, filteredEventsLog.length > 0 ? `Log (${filteredEventsLog.length})` : 'Log'],
            ] as const).map(([tab, Icon, label]) => (
              <button key={tab} className={`toaster-tab ${activeTab === tab ? 'active' : ''}`} onClick={() => setActiveTab(tab)}>
                <Icon size={12} /><span>{label}</span>
              </button>
            ))}
          </div>

          <div className="toaster-body">
            {activeTab === 'overview' && (
              <div className="toaster-tab-content">
                {isTracingNode3 ? (
                  <div className="telemetry-section-card" style={{ borderColor: 'var(--color-primary-border)', background: 'var(--bg-card)' }}>
                    <div className="section-card-header">
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                        <span style={{ width: '6px', height: '6px', borderRadius: '50%', background: capBusy ? 'var(--color-warning)' : 'var(--color-primary)' }} />
                        <span style={{ color: 'var(--color-primary)', fontWeight: 700 }}>NODE 3: SCREEN CAPTURE TELEMETRY</span>
                      </div>
                      <span className="progress-percent" style={{ color: capBusy ? 'var(--color-warning)' : (cap?.status === 'error' ? 'var(--color-danger)' : 'var(--color-primary)'), fontSize: '10px', fontWeight: 700 }}>
                        {capBusy ? 'CAPTURING' : (cap?.last_latency_ms ? `ACQUIRED (${cap.last_latency_ms}ms)` : 'READY')}
                      </span>
                    </div>

                    <div className="tt-metric-grid">
                      {[
                        {
                          label: 'ACQUISITION RTT (LATENCY)',
                          value: (
                            <div className="tt-metric-value" style={{ fontSize: '15px', color: capLatency < 150 ? 'var(--color-primary)' : (capLatency < 1500 ? 'var(--color-cyan)' : 'var(--color-warning)') }}>
                              {cap?.last_latency_ms ? `${cap.last_latency_ms}ms` : 'Ready'}
                              {cap?.cache_hit && <span style={{ fontSize: '9px', color: 'var(--color-primary)', marginLeft: '5px', fontWeight: 600 }}>Hot Cache</span>}
                            </div>
                          ),
                        },
                        {
                          label: 'FRAME PAYLOAD & RES',
                          value: (
                            <div className="tt-metric-value">
                              {cap?.frame_bytes ? `${(cap.frame_bytes / 1024).toFixed(1)} KB` : 'Pending'}
                              <span style={{ fontSize: '9.5px', color: 'var(--text-muted)', marginLeft: '4px' }}>({cap?.resolution || '1080p'})</span>
                            </div>
                          ),
                        },
                        {
                          label: 'TARGET DISPLAY PIPELINE',
                          value: (
                            <div className="tt-metric-value" style={{ fontSize: '11px', fontWeight: 600, color: 'var(--color-purple)', marginTop: '3px', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }} title={cap?.display_id || ''}>
                              {cap?.display_name || 'MB16AMTR'} <span style={{ color: 'var(--text-faint)', fontSize: '9.5px' }}>#{String(cap?.display_id || '').slice(-6)}</span>
                            </div>
                          ),
                        },
                        {
                          label: 'CAPTURE SETTLE & SYNC',
                          value: (
                            <div className="tt-metric-value" style={{ fontSize: '12px', fontWeight: 600, color: 'var(--color-cyan)', marginTop: '3px' }}>
                              {cap?.settle_delay_ms ?? 40}ms <span style={{ color: 'var(--text-muted)', fontSize: '9.5px' }}>(Fast Settle)</span>
                            </div>
                          ),
                        },
                      ].map((m) => (
                        <div key={m.label} className="tt-metric-card">
                          <div className="tt-metric-label">{m.label}</div>
                          {m.value}
                        </div>
                      ))}
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: '8px', paddingTop: '6px', borderTop: '1px solid var(--border-color)' }}>
                      <div style={{ fontSize: '9px', color: 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '4px' }}>
                        <span>Frame #{cap?.page || telemetry.current_page || 1}</span>
                        <span>•</span>
                        <span>{cap?.total_captures || 0} grabs</span>
                        {node3TriggerFeedback && (
                          <span style={{ color: node3TriggerFeedback.startsWith('Error') || node3TriggerFeedback.startsWith('Failed') ? 'var(--color-danger)' : 'var(--color-primary)', fontWeight: 600, marginLeft: '4px' }}>
                            {node3TriggerFeedback}
                          </span>
                        )}
                      </div>
                      <button
                        type="button"
                        onClick={handleTriggerNode3}
                        disabled={isGrabbingNode3}
                        className={`tt-node3-test-btn ${isGrabbingNode3 ? 'grabbing' : ''}`}
                        title="Execute high-speed screen capture on external display and stream telemetry"
                      >
                        <Play size={9} />
                        <span>{isGrabbingNode3 ? 'Capturing...' : 'Test Capture (Node 3)'}</span>
                      </button>
                    </div>
                  </div>
                ) : currentDag === 'initialize' ? (
                  <div className="telemetry-section-card" style={{ borderColor: 'rgba(96, 165, 250, 0.36)' }}>
                    <div className="section-card-header">
                      <span style={{ color: 'var(--color-cyan)' }}>DAG 1 INITIALIZATION TELEMETRY</span>
                      <span className="progress-percent" style={{ color: 'var(--color-cyan)' }}>
                        {targetLines > 0 ? 'CALIBRATED' : 'PENDING'}
                      </span>
                    </div>
                    <div className="tt-metric-grid" style={{ gap: '8px' }}>
                      <div className="tt-metric-card" style={{ padding: '8px' }}>
                        <div style={{ fontSize: '10px', color: 'var(--text-muted)' }}>EOF TOTAL LINES (CTRL+END)</div>
                        <div className="tt-metric-value" style={{ fontSize: '15px', color: targetLines > 0 ? 'var(--color-primary)' : 'var(--text-muted)' }}>
                          {targetLines > 0 ? `${targetLines.toLocaleString()} Lines` : 'Not Calibrated'}
                        </div>
                      </div>
                      <div className="tt-metric-card" style={{ padding: '8px' }}>
                        <div style={{ fontSize: '10px', color: 'var(--text-muted)' }}>HOME POSITION (CTRL+HOME)</div>
                        <div className="tt-metric-value" style={{ fontSize: '15px', color: 'var(--color-purple)' }}>
                          Top Gutter Ln {telemetry.current_top_line || documentSummary.min_line || 1}
                        </div>
                      </div>
                    </div>
                    <div className="telemetry-progress-sub" style={{ marginTop: '8px' }}>
                      <span>Sub-10s Deterministic Navigation Actuator Active</span>
                      <span>Filtered to DAG Group 1</span>
                    </div>
                  </div>
                ) : (
                  <div className="telemetry-section-card">
                    <div className="section-card-header"><span>DOCUMENT CAPTURE PROGRESS</span><span className="progress-percent">{targetLines > 0 ? `${progressPercent}%` : '—'}</span></div>
                    <div className="telemetry-progress-bar-bg"><div className="telemetry-progress-bar-fill" style={{ width: targetLines > 0 ? `${progressPercent}%` : '0%' }} /></div>
                    <div className="telemetry-progress-sub"><span>{targetLines > 0 ? `Line ${currentBottom} of ${targetLines} target lines` : 'Awaiting calibration (Ctrl+End)'}</span><span>{documentSummary.total_frames} frames captured</span></div>

                    <div className="tt-node3-strip">
                      <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
                        <Camera size={11} color="var(--color-primary)" />
                        <span style={{ fontWeight: 600, color: 'var(--color-primary)' }}>Node 3 Screen Grab:</span>
                        <span style={{ color: capLatency < 150 ? 'var(--color-primary)' : 'var(--color-warning)', fontWeight: 700 }}>
                          {cap?.last_latency_ms ? `${cap.last_latency_ms}ms` : 'Ready'}
                        </span>
                        {cap?.cache_hit && <span style={{ fontSize: '8.5px', color: 'var(--color-primary)', background: 'var(--color-primary-soft)', padding: '0 4px', borderRadius: '3px' }}>Cache</span>}
                        {cap?.frame_bytes ? <span style={{ color: 'var(--text-muted)' }}>• {(cap.frame_bytes / 1024).toFixed(0)} KB</span> : null}
                        <span style={{ color: 'var(--text-muted)' }}>• {cap?.display_name || 'MB16AMTR'}</span>
                      </div>
                      <button type="button" onClick={handleTriggerNode3} disabled={isGrabbingNode3} className="tt-node3-grab-btn" style={{ cursor: isGrabbingNode3 ? 'wait' : 'pointer' }}>
                        <Play size={9} />
                        <span>{isGrabbingNode3 ? 'Grabbing...' : 'Grab'}</span>
                      </button>
                    </div>
                  </div>
                )}

                <div className="telemetry-tiles-grid">
                  <div className="telemetry-tile"><span className="tile-label">STATUS</span><span className="tile-value" style={{ color: phaseStyle.text, fontSize: '11px' }}>{telemetry.status_message || 'Rehydrate Studio ready'}</span></div>
                  <div className="telemetry-tile"><span className="tile-label">VERIFIED LINES</span><span className="tile-value text-primary">{documentSummary.total_lines}{documentSummary.issue_count > 0 && <span className="tile-sub text-warning" style={{ marginLeft: '4px' }}>({documentSummary.issue_count} issues)</span>}</span></div>
                  <div className="telemetry-tile"><span className="tile-label">ESTIMATED SPEND</span><span className="tile-value text-cyan">${tokenStats.estimated_cost_usd.toFixed(4)}</span></div>
                  <div className="telemetry-tile"><span className="tile-label">NETWORK & WS</span><span className="tile-value">{wsConnected ? <span style={{ color: 'var(--color-primary)' }}>● WS Online</span> : <span style={{ color: 'var(--color-danger)' }}>○ WS Disconnected</span>}</span></div>
                </div>
              </div>
            )}

            {activeTab === 'pacer' && (
              <div className="toaster-tab-content" style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                <div className="telemetry-pacer-grid">
                  {[
                    ['Target Device:', deviceModel === 'pixel_8' ? 'Google Pixel 8 (49L)' : 'Google Pixel 10 (49L)', 'val highlight'],
                    ['Active Step:', telemetry.orchestration?.active_step || telemetry.phase || 'IDLE', 'val font-mono'],
                    ['Current Page:', `Page #${telemetry.current_page || 1}`, 'val'],
                    ['Gutter Window:', `Ln ${telemetry.current_top_line || documentSummary.min_line || 0} – ${telemetry.current_bottom_line || documentSummary.max_line || 0}`, 'val font-mono'],
                    ['Last Heartbeat:', getHeartbeatAge(), 'val font-mono'],
                  ].map(([lbl, val, cls]) => (
                    <div key={lbl} className="pacer-detail-row"><span className="lbl">{lbl}</span><span className={cls}>{val}</span></div>
                  ))}
                </div>

                <details className="ui-disclosure">
                  <summary className="ui-disclosure-summary">
                    <span>Pacer Calibration Metrics</span>
                    <span style={{ fontSize: '10px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                      {telemetry.pacer_calibration?.auto_tune_factor?.toFixed(2) || '1.00'}x &middot; {telemetry.pacer_calibration?.line_pitch_px || 44}px
                    </span>
                  </summary>
                  <div className="ui-disclosure-body" style={{ display: 'flex', flexDirection: 'column', gap: '5px' }}>
                    {[
                      ['Dwell Countdown:', `${telemetry.dwell_countdown_ms || 0}ms`, 'val'],
                      ['Pacer Auto-Tune Factor:', `${telemetry.pacer_calibration?.auto_tune_factor?.toFixed(2) || '1.00'}x`, 'val font-mono'],
                      ['Line Pitch (px):', `${telemetry.pacer_calibration?.line_pitch_px || 44}px`, 'val font-mono'],
                      ['Bottom-to-Top Error:', `${telemetry.pacer_calibration?.bottom_to_top_error || 0}px`, 'val font-mono'],
                      ['Wrapped Lines Detected:', String(telemetry.pacer_calibration?.wrapped_lines_detected || 0), 'val font-mono'],
                    ].map(([lbl, val, cls]) => (
                      <div key={lbl} className="pacer-detail-row"><span className="lbl">{lbl}</span><span className={cls}>{val}</span></div>
                    ))}
                  </div>
                </details>

                <details className="ui-disclosure">
                  <summary className="ui-disclosure-summary">
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
                      <Camera size={11} color="var(--color-primary)" />
                      <span>Node 3 Screen Capture Subsystem</span>
                    </span>
                    <span style={{ fontSize: '10px', color: 'var(--color-primary)', fontFamily: 'var(--font-mono)' }}>
                      {cap?.last_latency_ms || 0}ms &middot; {cap?.total_captures || 0} grabs
                    </span>
                  </summary>
                  <div className="ui-disclosure-body" style={{ display: 'flex', flexDirection: 'column', gap: '5px' }}>
                    {[
                      ['Capture Engine:', 'Direct SurfaceFlinger / ADB screencap', 'val font-mono'],
                      ['Last Screen Grab RTT:', `${cap?.last_latency_ms || 0}ms`, 'val highlight font-mono'],
                      ['Target Display ID:', String(cap?.display_id || 'External Desktop'), 'val font-mono'],
                      ['Display Friendly Name:', cap?.display_name || 'MB16AMTR', 'val'],
                      ['Frame Payload Size:', cap?.frame_bytes ? `${(cap.frame_bytes / 1024).toFixed(1)} KB` : '0 KB', 'val font-mono'],
                      ['Frame Resolution:', cap?.resolution || '1920x1080', 'val font-mono'],
                      ['Hot Cache Reused:', cap?.cache_hit ? 'Yes (<60ms)' : 'No (Fresh HW Grab)', 'val font-mono'],
                      ['Total Node 3 Captures:', String(cap?.total_captures || 0), 'val font-mono'],
                    ].map(([lbl, val, cls]) => (
                      <div key={lbl} className="pacer-detail-row"><span className="lbl">{lbl}</span><span className={cls}>{val}</span></div>
                    ))}
                  </div>
                </details>
              </div>
            )}

            {activeTab === 'tokens' && (
              <div className="toaster-tab-content">
                <div className="telemetry-cost-banner">
                  <div className="cost-banner-left"><span className="cost-label">Total Estimated Cost</span><span className="cost-amount">${tokenStats.estimated_cost_usd.toFixed(4)} USD</span></div>
                  <span className="cost-engine-tag">{pipelineMode === 'cloud' ? 'Gemini 2.5 Flash' : 'Local MiniCPM-V 2.6'}</span>
                </div>
                <div className="telemetry-tokens-breakdown">
                  <div className="token-row"><span className="token-type">Total Combined Tokens</span><span className="token-count font-bold text-primary">{totalTokens.toLocaleString()}</span></div>
                  <div className="token-row sub"><span>↳ Cloud Server Prompt</span><span className="font-mono">{tokenStats.total_prompt_tokens.toLocaleString()}</span></div>
                  <div className="token-row sub"><span>↳ Cloud Server Candidates</span><span className="font-mono">{tokenStats.total_candidates_tokens.toLocaleString()}</span></div>
                  <div className="token-row sub"><span>↳ Mobile On-Device Tokens</span><span className="font-mono">{(tokenStats.mobile_tokens?.total_tokens || 0).toLocaleString()}</span></div>
                  <div className="token-row"><span className="token-type">Total Pipeline API Calls</span><span className="token-count font-bold text-cyan">{tokenStats.total_api_calls}</span></div>
                </div>
              </div>
            )}

            {activeTab === 'events' && (
              <div className="toaster-tab-content events-tab">
                <div className="events-log-container" ref={logContainerRef} onScroll={handleLogScroll} style={{ position: 'relative' }}>
                  {filteredEventsLog.length === 0 ? (
                    <div className="events-empty">
                      {currentDag !== 'all' ? `No telemetry events for ${currentDag === 'initialize' ? 'DAG 1 (Initialize)' : 'DAG 2 (Capture)'} yet.` : 'No telemetry events recorded yet.'}
                    </div>
                  ) : filteredEventsLog.map((ev, index) => (
                    <StructuredLogEntry
                      key={ev.id || `ev-${index}`}
                      ev={ev}
                      deviceModel={deviceModel}
                      onOpenPromptModal={onOpenPromptModal}
                      onReturnAlignmentOverlay={onReturnAlignmentOverlay}
                    />
                  ))}
                  <div ref={logEndRef} />

                  {isUserScrolledUp && (
                    <button type="button" className="events-scroll-latest-pill" onClick={scrollToLatest} title="Jump to latest telemetry events">
                      <ArrowDownCircle size={12} />
                      <span>Scroll to latest ({filteredEventsLog.length})</span>
                    </button>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
