import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  Bell,
  BellOff,
  Smartphone,
  AlertTriangle,
  RefreshCw,
  Send,
  Zap,
  CheckCircle2,
  Settings2,
  Plug,
  Save,
  ChevronDown,
  ChevronRight,
  Map as MapIcon,
  FileCode2,
  Play,
  ShieldCheck,
} from 'lucide-react';
import {
  parseAlertNavigationTargets,
  tokenizeAlertTextWithLinks,
  type AlertMapTarget,
  type AlertNavigationInput,
  type AlertPartTarget,
} from '../utils/stallAlertLinks';

interface MonitorConfig {
  enabled: boolean;
  secondary_alerts_enabled: boolean;
  secondary_status_updates_enabled: boolean;
  secondary_device_name?: string;
  secondary_device_model: string;
  secondary_device_host?: string;
  secondary_device_port?: string;
  secondary_device_serial: string;
  primary_device_name?: string;
  primary_device_model?: string;
  primary_device_host?: string;
  primary_device_port?: string;
  primary_device_serial?: string;
  primary_overlay_enabled: boolean;
  auto_start_primary_overlay: boolean;
  capture_delay_threshold_burst_s: number;
  capture_delay_threshold_coupled_s: number;
  dag_step_delay_threshold_s: number;
  alert_cooldown_s: number;
  live_status_min_interval_s?: number;
}

interface EnvDeviceDetails {
  name: string;
  model: string;
  host: string;
  port: string;
  serial: string;
  address: string;
}

interface AvailableAdbDevice {
  serial: string;
  model: string;
  displayName: string;
  status: string;
}

interface MonitorStatusSnapshot {
  config: MonitorConfig;
  backend_url?: string;
  env_devices?: {
    primary: EnvDeviceDetails;
    secondary: EnvDeviceDetails;
  };
  available_devices?: AvailableAdbDevice[];
  primary_device: {
    connected?: boolean;
    serial: string | null;
    name?: string | null;
    model?: string | null;
    host?: string | null;
    port?: string | null;
    configured_address?: string | null;
    overlay_enabled: boolean;
    auto_start: boolean;
  };
  secondary_device: {
    connected: boolean;
    serial: string | null;
    name?: string | null;
    model: string | null;
    host?: string | null;
    port?: string | null;
    configured_address?: string | null;
    alerts_enabled: boolean;
    status_updates_enabled?: boolean;
  };
  alert_active: boolean;
  last_resolution?: {
    summary: string;
    timestamp_iso: string;
  };
  evaluation: {
    is_running: boolean;
    status: string;
    bundle_id?: string;
    project_id?: string;
    project_name: string;
    part_number?: number;
    part_label: string;
    part_file_name?: string;
    part_line?: number;
    map_file_name?: string;
    map_page?: number;
    map_line?: number;
    active_file_name: string;
    line_label: string;
    active_node_label: string;
    map_summary: string;
    map_info?: {
      bundle_id?: string;
      map_file_name?: string;
      map_frames_captured?: number;
      map_eof_total_lines?: number;
    };
    activity?: {
      kind?: string;
      headline?: string;
      current_page?: number;
      current_line?: number;
    };
    capture_idle_seconds: number;
    process_idle_seconds: number;
    capture_threshold_seconds: number;
    dag_step_threshold_seconds: number;
    stall_detected: boolean;
    pipeline_halted?: boolean;
    is_halted?: boolean;
    severity?: string;
    halted_node_label?: string;
    halt_error?: string;
    halt_action_required?: string;
    pin_lockout_active?: boolean;
    waiting_for_manual_pin_resolution?: boolean;
    can_retry_continue_dag?: boolean;
    stall_source: string;
    stall_reason: string;
    root_cause?: string;
    resolution_banner?: string;
    delay_seconds: number;
  };
  recent_alerts: Array<{
    timestamp_iso: string;
    event_kind?: string;
    title: string;
    message: string;
    root_cause?: string;
    resolution_summary?: string;
    delivered: boolean;
    is_test: boolean;
    bundle_id?: string;
    project_id?: string;
    project_name?: string;
    map_file_name?: string;
    map_page?: number;
    map_line?: number;
    part_number?: number;
    part_label?: string;
    part_file_name?: string;
    part_line?: number;
    file_name?: string;
    line_label?: string;
    activity_headline?: string;
  }>;
}

type DeviceRole = 'secondary' | 'primary';

interface DeviceFormDraft {
  name: string;
  model: string;
  host: string;
  port: string;
  serial: string;
  pairingPort: string;
  pairingCode: string;
  saveToEnv: boolean;
  showPairing: boolean;
}

function splitHostAndPort(rawHost: string, existingPort: string): { host: string; port: string } {
  const h = rawHost.trim();
  if (h.includes(':') && !h.startsWith('[')) {
    const idx = h.lastIndexOf(':');
    const maybePort = h.slice(idx + 1).trim();
    if (/^\d+$/.test(maybePort)) {
      return { host: h.slice(0, idx).trim(), port: maybePort };
    }
  }
  return { host: rawHost, port: existingPort };
}

function buildDraftFromSnap(snap: MonitorStatusSnapshot | null, role: DeviceRole): DeviceFormDraft {
  const envDev = role === 'secondary' ? snap?.env_devices?.secondary : snap?.env_devices?.primary;
  const liveDev = role === 'secondary' ? snap?.secondary_device : snap?.primary_device;
  const cfg = snap?.config;
  const fallbackName = role === 'secondary' ? 'Pixel 10 Pro XL' : 'Pixel 8 Pro';
  const fallbackModel = role === 'secondary' ? 'pixel_10' : 'pixel_8';

  let host =
    envDev?.host ||
    liveDev?.host ||
    (role === 'secondary' ? cfg?.secondary_device_host : cfg?.primary_device_host) ||
    '';
  let port =
    envDev?.port ||
    liveDev?.port ||
    (role === 'secondary' ? cfg?.secondary_device_port : cfg?.primary_device_port) ||
    '';
  const serial =
    envDev?.serial ||
    liveDev?.serial ||
    (role === 'secondary' ? cfg?.secondary_device_serial : cfg?.primary_device_serial) ||
    '';

  if (!host && serial && serial.includes(':') && !serial.startsWith('adb-')) {
    const split = splitHostAndPort(serial, port);
    host = split.host;
    port = split.port;
  }

  return {
    name:
      envDev?.name ||
      liveDev?.name ||
      (role === 'secondary' ? cfg?.secondary_device_name : cfg?.primary_device_name) ||
      fallbackName,
    model:
      envDev?.model ||
      (role === 'secondary' ? cfg?.secondary_device_model : cfg?.primary_device_model) ||
      fallbackModel,
    host,
    port,
    serial,
    pairingPort: '',
    pairingCode: '',
    saveToEnv: true,
    showPairing: false,
  };
}

export interface DeviceMonitorPillProps {
  apiBase: string;
  onOpenMapAtTarget?: (target: AlertMapTarget) => void;
  onOpenPartAtLine?: (target: AlertPartTarget) => void;
}

export const DeviceMonitorPill: React.FC<DeviceMonitorPillProps> = ({
  apiBase,
  onOpenMapAtTarget,
  onOpenPartAtLine,
}) => {
  const [open, setOpen] = useState(false);
  const [snap, setSnap] = useState<MonitorStatusSnapshot | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ text: string; kind: 'ok' | 'err' | 'info' } | null>(null);
  const [retryStillLocked, setRetryStillLocked] = useState<boolean>(false);
  const [editingRole, setEditingRole] = useState<DeviceRole | null>(null);
  const [drafts, setDrafts] = useState<Record<DeviceRole, DeviceFormDraft>>({
    secondary: buildDraftFromSnap(null, 'secondary'),
    primary: buildDraftFromSnap(null, 'primary'),
  });

  const containerRef = useRef<HTMLDivElement>(null);
  const isFetchingMonitorRef = useRef<boolean>(false);
  const openRef = useRef<boolean>(open);
  const editingRoleRef = useRef<DeviceRole | null>(editingRole);
  useEffect(() => {
    openRef.current = open;
  }, [open]);
  useEffect(() => {
    editingRoleRef.current = editingRole;
  }, [editingRole]);

  const syncDraftsFromSnapshot = useCallback((data: MonitorStatusSnapshot, forceRole?: DeviceRole) => {
    setDrafts((prev) => ({
      secondary:
        forceRole === 'secondary' || editingRoleRef.current !== 'secondary'
          ? buildDraftFromSnap(data, 'secondary')
          : prev.secondary,
      primary:
        forceRole === 'primary' || editingRoleRef.current !== 'primary'
          ? buildDraftFromSnap(data, 'primary')
          : prev.primary,
    }));
  }, []);

  const fetchMonitorStatus = useCallback(
    async (refreshDevices = false) => {
      if (isFetchingMonitorRef.current) return;
      if (!refreshDevices && typeof document !== 'undefined' && document.hidden) return;
      isFetchingMonitorRef.current = true;
      try {
        const res = await fetch(
          `${apiBase}/api/monitor/status${refreshDevices ? '?refresh_devices=true' : ''}`
        );
        if (res.ok) {
          const data: MonitorStatusSnapshot = await res.json();
          if (data && data.config) {
            setSnap(data);
            syncDraftsFromSnapshot(data);
          }
        }
      } catch {
        // Ignore transient network errors while backend restarts
      } finally {
        isFetchingMonitorRef.current = false;
      }
    },
    [apiBase, syncDraftsFromSnapshot]
  );

  useEffect(() => {
    void fetchMonitorStatus(true);
    let tick = 0;
    const id = window.setInterval(() => {
      if (document.hidden) return;
      tick += 1;
      // Poll every 6s while popover is open; calm 12s cadence when collapsed
      if (!openRef.current && tick % 2 !== 0) return;
      void fetchMonitorStatus(false);
    }, 6000);
    return () => window.clearInterval(id);
  }, [fetchMonitorStatus]);

  useEffect(() => {
    if (!open) return;
    const onDocClick = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, [open]);

  const toggleRoleEditor = (role: DeviceRole) => {
    if (editingRole === role) {
      setEditingRole(null);
      return;
    }
    if (snap) {
      setDrafts((prev) => ({ ...prev, [role]: buildDraftFromSnap(snap, role) }));
    }
    setEditingRole(role);
  };

  const patchDraft = (role: DeviceRole, patch: Partial<DeviceFormDraft>) => {
    setDrafts((prev) => ({
      ...prev,
      [role]: { ...prev[role], ...patch },
    }));
  };

  const handleHostChange = (role: DeviceRole, rawValue: string) => {
    const cur = drafts[role];
    const { host, port } = splitHostAndPort(rawValue, cur.port);
    const composedSerial = host.trim() && port.trim() ? `${host.trim()}:${port.trim()}` : cur.serial;
    patchDraft(role, { host, port, serial: composedSerial });
  };

  const handlePortChange = (role: DeviceRole, rawPort: string) => {
    const cleanPort = rawPort.replace(/[^\d]/g, '');
    const cur = drafts[role];
    const composedSerial = cur.host.trim() && cleanPort ? `${cur.host.trim()}:${cleanPort}` : cur.serial;
    patchDraft(role, { port: cleanPort, serial: composedSerial });
  };

  const handlePickDiscoveredDevice = (role: DeviceRole, serial: string) => {
    if (!serial) return;
    const found = (snap?.available_devices || []).find((d) => d.serial === serial);
    const cur = drafts[role];
    let nextHost = cur.host;
    let nextPort = cur.port;
    if (serial.includes(':') && !serial.startsWith('adb-')) {
      const sp = splitHostAndPort(serial, '');
      nextHost = sp.host;
      nextPort = sp.port;
    }
    const low = `${serial} ${found?.model || ''} ${found?.displayName || ''}`.toLowerCase();
    const nextModel = low.includes('10') || low.includes('mustang')
      ? 'pixel_10'
      : low.includes('8') || low.includes('husky')
        ? 'pixel_8'
        : cur.model;
    const nextName = found?.displayName && found.displayName !== serial
      ? found.displayName
      : cur.name;
    patchDraft(role, {
      name: nextName,
      model: nextModel,
      host: nextHost,
      port: nextPort,
      serial,
    });
  };

  const handleSubmitDeviceConfig = async (role: DeviceRole, connectNow: boolean) => {
    const d = drafts[role];
    const endpoint = connectNow ? '/api/monitor/device/connect' : '/api/monitor/device/config';
    setBusyAction(`${role}_${connectNow ? 'connect' : 'save'}`);
    setFeedback(null);
    try {
      const res = await fetch(`${apiBase}${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          role,
          name: d.name.trim(),
          model: d.model.trim(),
          host: d.host.trim(),
          port: d.port.trim(),
          serial: d.serial.trim() || (d.host.trim() && d.port.trim() ? `${d.host.trim()}:${d.port.trim()}` : ''),
          pairing_port: d.pairingPort.trim() || undefined,
          pairing_code: d.pairingCode.trim() || undefined,
          save_to_env: d.saveToEnv,
          connect_now: connectNow,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (data?.monitor) {
        setSnap(data.monitor);
        syncDraftsFromSnapshot(data.monitor, role);
      }
      const envNote = data?.saved_to_env ? ' · Stored in .env' : '';
      const addrLabel = data?.address || data?.serial || `${d.host}:${d.port}`;
      if (!connectNow) {
        setFeedback({
          kind: res.ok ? 'ok' : 'err',
          text: res.ok
            ? `Saved ${d.name || role} (${addrLabel || 'auto'})${envNote} ✔`
            : `Failed to save device config: ${data?.detail || 'Server error'}`,
        });
      } else if (data?.connected) {
        const modelTag = data?.detected_model ? ` [${data.detected_model}]` : '';
        setFeedback({
          kind: 'ok',
          text: `Connected to ${addrLabel}${modelTag}${envNote} ✔`,
        });
      } else {
        setFeedback({
          kind: 'err',
          text: `ADB connect failed for ${addrLabel || 'device'}: ${data?.adb_output || data?.detail || 'Device unreachable'}${envNote}`,
        });
      }
    } catch {
      setFeedback({ kind: 'err', text: 'Failed to reach backend to update device connection' });
    } finally {
      setBusyAction(null);
    }
  };

  const updateConfig = async (patch: Partial<MonitorConfig>) => {
    setBusyAction('config');
    setFeedback(null);
    try {
      const res = await fetch(`${apiBase}/api/monitor/config`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(patch),
      });
      if (res.ok) {
        const data = await res.json();
        setSnap(data);
        syncDraftsFromSnapshot(data);
      }
    } finally {
      setBusyAction(null);
    }
  };

  const handleTestSecondaryAlert = async () => {
    setBusyAction('test_alert');
    setFeedback(null);
    try {
      const res = await fetch(`${apiBase}/api/monitor/test-alert`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      });
      const data = await res.json().catch(() => ({}));
      if (data?.monitor) setSnap(data.monitor);
      setFeedback({
        kind: data?.status === 'ok' ? 'ok' : 'err',
        text:
          data?.status === 'ok'
            ? `Sent Rehydrate alert to ${data?.alert?.secondary_model || 'Pixel 10'} ✔`
            : `Alert not delivered: ${data?.reason || 'Pixel 10 not connected'}`,
      });
    } catch {
      setFeedback({ kind: 'err', text: 'Failed to reach backend for test alert' });
    } finally {
      setBusyAction(null);
    }
  };

  const handleSendStatusUpdate = async () => {
    setBusyAction('send_status');
    setFeedback(null);
    try {
      const res = await fetch(`${apiBase}/api/monitor/send-status`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ event_kind: 'status_test', alert_user: true }),
      });
      const data = await res.json().catch(() => ({}));
      if (data?.monitor) setSnap(data.monitor);
      setFeedback({
        kind: data?.status === 'ok' ? 'ok' : 'err',
        text:
          data?.status === 'ok'
            ? `Sent live process status update to ${sec?.model || 'Pixel 10'} ✔`
            : `Status update skipped: ${data?.reason || 'Pixel 10 not connected'}`,
      });
    } catch {
      setFeedback({ kind: 'err', text: 'Failed to send status update to Pixel 10' });
    } finally {
      setBusyAction(null);
    }
  };

  const handlePushPrimaryOverlay = async (flashRed?: boolean) => {
    setBusyAction(flashRed ? 'flash_hud' : 'push_hud');
    setFeedback(null);
    try {
      const res = await fetch(`${apiBase}/api/monitor/push-overlay`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(flashRed !== undefined ? { flash_red: flashRed } : {}),
      });
      const data = await res.json().catch(() => ({}));
      setFeedback({
        kind: data?.status === 'ok' ? 'ok' : 'err',
        text:
          data?.status === 'ok'
            ? flashRed
              ? 'Flashed red stall test on Pixel 8 phone overlay ✔'
              : 'Synced Pixel 8 phone overlay ✔'
            : `Overlay push skipped: ${data?.reason || 'Pixel 8 unavailable'}`,
      });
    } catch {
      setFeedback({ kind: 'err', text: 'Failed to push overlay to Pixel 8' });
    } finally {
      setBusyAction(null);
    }
  };

  const handleRetryContinueDag = async (opts?: {
    projectId?: string;
    isPinHalt?: boolean;
    verifyScreenFirst?: boolean;
  }) => {
    const verifyFirst = opts?.verifyScreenFirst ?? true;
    const isPin = Boolean(opts?.isPinHalt);
    setBusyAction(verifyFirst ? 'retry_continue_dag' : 'force_continue_dag');
    setFeedback({
      kind: 'info',
      text: isPin
        ? verifyFirst
          ? 'Verifying Pixel 8 screen & continuing DAG flow...'
          : 'Clearing PIN lockout guard & continuing DAG flow...'
        : 'Retrying & continuing DAG flow from frontier...',
    });
    try {
      const res = await fetch(`${apiBase}/api/monitor/retry-continue-dag`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          project_id: opts?.projectId || snap?.evaluation?.project_id || undefined,
          reset_pin_lockout: true,
          verify_screen_first: verifyFirst,
          resume_mode: isPin ? 'continue_dag_pin_resolved' : 'continue_dag',
          trigger_source: verifyFirst ? 'web_stall_notice_retry_continue' : 'web_stall_notice_force_continue',
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (data?.monitor) setSnap(data.monitor);
      if (data?.status === 'still_locked' || data?.pin_still_required) {
        setRetryStillLocked(true);
        setFeedback({
          kind: 'err',
          text:
            data?.message ||
            "Teams PIN / 'Incorrect PIN' screen is still visible on Pixel 8. Unlock Teams manually first, or click Force Continue.",
        });
      } else if (res.ok && (data?.recovered || data?.status === 'resumed')) {
        setRetryStillLocked(false);
        setFeedback({
          kind: 'ok',
          text: data?.message || 'DAG flow resumed from frontier ✔',
        });
        void fetchMonitorStatus(false);
      } else {
        setFeedback({
          kind: 'err',
          text: data?.message || data?.detail || 'Unable to continue DAG flow right now',
        });
      }
    } catch {
      setFeedback({ kind: 'err', text: 'Failed to reach backend to retry & continue DAG flow' });
    } finally {
      setBusyAction(null);
    }
  };

  const sec = snap?.secondary_device;
  const pri = snap?.primary_device;
  const ev = snap?.evaluation;
  const cfg = snap?.config;
  const availableDevices = snap?.available_devices || [];
  const isHalted = Boolean(ev?.pipeline_halted || ev?.is_halted || ev?.status === 'HALTED');
  const isStalled = Boolean(ev?.stall_detected || isHalted);
  const isPinHalt = Boolean(
    ev?.pin_lockout_active ||
      ev?.stall_source === 'teams_incorrect_pin' ||
      ev?.stall_source === 'teams_pin_lockout' ||
      /incorrect\s*p[i1]n|teams\s*pin|pin\s*(?:lockout|rejected|guard|entry)/i.test(
        `${ev?.stall_reason || ''} ${ev?.halt_error || ''} ${ev?.root_cause || ''}`
      )
  );
  const alertsArmed = Boolean(cfg?.secondary_alerts_enabled && sec?.connected);

  const renderDeviceConnectionEditor = (role: DeviceRole) => {
    const d = drafts[role];
    const prefix = role === 'secondary' ? 'SECONDARY_DEVICE' : 'PRIMARY_DEVICE';
    const isConnecting = busyAction === `${role}_connect`;
    const isSaving = busyAction === `${role}_save`;

    return (
      <div
        data-testid={`${role}-device-config-panel`}
        style={{
          padding: '8px',
          borderRadius: '7px',
          background: 'rgba(15, 23, 42, 0.88)',
          border: '1px solid rgba(56, 189, 248, 0.3)',
          display: 'flex',
          flexDirection: 'column',
          gap: '6px',
          marginTop: '2px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px' }}>
          <span style={{ fontSize: '9.5px', fontWeight: 700, color: '#7dd3fc', letterSpacing: '0.2px' }}>
            Designate {role === 'secondary' ? 'Secondary' : 'Primary'} Device (.env)
          </span>
          {availableDevices.length > 0 && (
            <select
              data-testid={`${role}-discovered-device-select`}
              value=""
              onChange={(e) => handlePickDiscoveredDevice(role, e.target.value)}
              style={{
                maxWidth: '150px',
                background: '#090d16',
                color: '#cbd5e1',
                border: '1px solid #30363d',
                borderRadius: '4px',
                padding: '1px 4px',
                fontSize: '9.5px',
                fontFamily: 'var(--font-mono)',
              }}
              title="Auto-fill from discovered ADB devices"
            >
              <option value="">Pick ADB device...</option>
              {availableDevices.map((dev) => (
                <option key={dev.serial} value={dev.serial}>
                  {dev.serial} ({dev.displayName})
                </option>
              ))}
            </select>
          )}
        </div>

        {/* Row 1: Name + Model */}
        <div style={{ display: 'flex', gap: '5px' }}>
          <label style={{ flex: 1.35, display: 'flex', flexDirection: 'column', gap: '2px', fontSize: '9px', color: '#94a3b8' }}>
            <span>Device Name</span>
            <input
              type="text"
              data-testid={`${role}-device-name-input`}
              value={d.name}
              onChange={(e) => patchDraft(role, { name: e.target.value })}
              placeholder={role === 'secondary' ? 'Pixel 10 Pro XL' : 'Pixel 8 Pro'}
              style={{
                width: '100%',
                background: '#060a12',
                border: '1px solid #30363d',
                borderRadius: '4px',
                padding: '4px 6px',
                color: '#f1f5f9',
                fontSize: '10.5px',
                fontFamily: 'var(--font-mono)',
              }}
            />
          </label>
          <label style={{ flex: 0.9, display: 'flex', flexDirection: 'column', gap: '2px', fontSize: '9px', color: '#94a3b8' }}>
            <span>Profile</span>
            <select
              data-testid={`${role}-device-model-select`}
              value={d.model}
              onChange={(e) => patchDraft(role, { model: e.target.value })}
              style={{
                width: '100%',
                background: '#060a12',
                border: '1px solid #30363d',
                borderRadius: '4px',
                padding: '4px 5px',
                color: '#f1f5f9',
                fontSize: '10.5px',
                fontFamily: 'var(--font-mono)',
              }}
            >
              <option value="pixel_10">pixel_10</option>
              <option value="pixel_8">pixel_8</option>
              <option value="custom">custom</option>
            </select>
          </label>
        </div>

        {/* Row 2: Host / IP + Port (auto-splits ip:port on paste!) */}
        <div style={{ display: 'flex', gap: '5px' }}>
          <label style={{ flex: 1.5, display: 'flex', flexDirection: 'column', gap: '2px', fontSize: '9px', color: '#94a3b8' }}>
            <span>IP / Host (or IP:Port)</span>
            <input
              type="text"
              data-testid={`${role}-device-host-input`}
              value={d.host}
              onChange={(e) => handleHostChange(role, e.target.value)}
              placeholder={role === 'secondary' ? '192.168.86.99' : '192.168.86.98'}
              style={{
                width: '100%',
                background: '#060a12',
                border: '1px solid rgba(56, 189, 248, 0.45)',
                borderRadius: '4px',
                padding: '4px 6px',
                color: '#f8fafc',
                fontSize: '10.5px',
                fontFamily: 'var(--font-mono)',
              }}
            />
          </label>
          <label style={{ flex: 0.75, display: 'flex', flexDirection: 'column', gap: '2px', fontSize: '9px', color: '#94a3b8' }}>
            <span>Port</span>
            <input
              type="text"
              data-testid={`${role}-device-port-input`}
              value={d.port}
              onChange={(e) => handlePortChange(role, e.target.value)}
              placeholder={role === 'secondary' ? '41863' : '33037'}
              style={{
                width: '100%',
                background: '#060a12',
                border: '1px solid rgba(56, 189, 248, 0.45)',
                borderRadius: '4px',
                padding: '4px 6px',
                color: '#f8fafc',
                fontSize: '10.5px',
                fontFamily: 'var(--font-mono)',
              }}
            />
          </label>
        </div>

        {/* Row 3: Explicit Serial / ADB Target */}
        <label style={{ display: 'flex', flexDirection: 'column', gap: '2px', fontSize: '9px', color: '#94a3b8' }}>
          <span>ADB Serial / Address (auto from host:port)</span>
          <input
            type="text"
            data-testid={`${role}-device-serial-input`}
            value={d.serial}
            onChange={(e) => patchDraft(role, { serial: e.target.value })}
            placeholder="192.168.86.99:41863"
            style={{
              width: '100%',
              background: '#060a12',
              border: '1px solid #30363d',
              borderRadius: '4px',
              padding: '4px 6px',
              color: '#cbd5e1',
              fontSize: '10px',
              fontFamily: 'var(--font-mono)',
            }}
          />
        </label>

        {/* Optional Wireless ADB Pairing disclosure */}
        <div>
          <button
            type="button"
            onClick={() => patchDraft(role, { showPairing: !d.showPairing })}
            style={{
              background: 'transparent',
              border: 'none',
              color: '#94a3b8',
              fontSize: '9.5px',
              fontFamily: 'var(--font-mono)',
              cursor: 'pointer',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '3px',
              padding: 0,
            }}
          >
            {d.showPairing ? <ChevronDown size={10} /> : <ChevronRight size={10} />}
            <span>Wireless Pair Code (optional first-time pairing)</span>
          </button>
          {d.showPairing && (
            <div style={{ display: 'flex', gap: '5px', marginTop: '4px' }}>
              <input
                type="text"
                data-testid={`${role}-pair-port-input`}
                value={d.pairingPort}
                onChange={(e) => patchDraft(role, { pairingPort: e.target.value.replace(/[^\d]/g, '') })}
                placeholder="Pair Port"
                style={{
                  flex: 1,
                  background: '#060a12',
                  border: '1px solid #30363d',
                  borderRadius: '4px',
                  padding: '3px 6px',
                  color: '#f1f5f9',
                  fontSize: '10px',
                  fontFamily: 'var(--font-mono)',
                }}
              />
              <input
                type="text"
                data-testid={`${role}-pair-code-input`}
                value={d.pairingCode}
                onChange={(e) => patchDraft(role, { pairingCode: e.target.value.replace(/[^\d]/g, '') })}
                placeholder="6-digit Code"
                style={{
                  flex: 1,
                  background: '#060a12',
                  border: '1px solid #30363d',
                  borderRadius: '4px',
                  padding: '3px 6px',
                  color: '#f1f5f9',
                  fontSize: '10px',
                  fontFamily: 'var(--font-mono)',
                }}
              />
            </div>
          )}
        </div>

        {/* Store in .env checkbox + Actions */}
        <label
          style={{ display: 'flex', alignItems: 'center', gap: '6px', cursor: 'pointer', fontSize: '9.5px', color: '#cbd5e1' }}
          title={`Persists ${prefix}_NAME, ${prefix}_MODEL, ${prefix}_HOST, ${prefix}_PORT, ${prefix}_SERIAL into root .env`}
        >
          <input
            type="checkbox"
            data-testid={`${role}-save-env-checkbox`}
            checked={d.saveToEnv}
            onChange={(e) => patchDraft(role, { saveToEnv: e.target.checked })}
          />
          <span>
            Store in <code style={{ color: '#6ee7b7' }}>.env</code> ({prefix}_*)
          </span>
        </label>

        <div style={{ display: 'flex', gap: '6px' }}>
          <button
            type="button"
            data-testid={`${role}-connect-btn`}
            disabled={busyAction !== null || (!d.host.trim() && !d.serial.trim())}
            onClick={() => void handleSubmitDeviceConfig(role, true)}
            style={{
              flex: 1.4,
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '4px',
              padding: '5px 8px',
              borderRadius: '5px',
              border: '1px solid rgba(52, 211, 153, 0.55)',
              background: 'rgba(16, 185, 129, 0.2)',
              color: '#6ee7b7',
              fontSize: '10px',
              fontWeight: 700,
              cursor: busyAction !== null ? 'wait' : 'pointer',
            }}
          >
            <Plug size={10} />
            <span>{isConnecting ? 'Connecting...' : d.saveToEnv ? 'Connect & Save .env' : 'Connect'}</span>
          </button>
          <button
            type="button"
            data-testid={`${role}-save-env-btn`}
            disabled={busyAction !== null}
            onClick={() => void handleSubmitDeviceConfig(role, false)}
            style={{
              flex: 0.9,
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '4px',
              padding: '5px 7px',
              borderRadius: '5px',
              border: '1px solid rgba(56, 189, 248, 0.4)',
              background: 'rgba(14, 165, 233, 0.14)',
              color: '#7dd3fc',
              fontSize: '10px',
              fontWeight: 600,
              cursor: busyAction !== null ? 'wait' : 'pointer',
            }}
          >
            <Save size={10} />
            <span>{isSaving ? 'Saving...' : 'Save .env'}</span>
          </button>
        </div>
      </div>
    );
  };

  const secondaryAddrText = sec?.serial || sec?.configured_address || snap?.env_devices?.secondary?.address || '';
  const primaryAddrText = pri?.serial || pri?.configured_address || snap?.env_devices?.primary?.address || '';

  const triggerMapLink = (target: AlertMapTarget) => {
    if (!onOpenMapAtTarget) return;
    setOpen(false);
    onOpenMapAtTarget(target);
  };

  const triggerPartLink = (target: AlertPartTarget) => {
    if (!onOpenPartAtLine) return;
    setOpen(false);
    onOpenPartAtLine(target);
  };

  const renderLinkedAlertText = (text: string, navInput: AlertNavigationInput) => {
    if (!onOpenMapAtTarget && !onOpenPartAtLine) return text;
    const tokens = tokenizeAlertTextWithLinks(text, navInput);
    return tokens.map((tok, i) => {
      if (tok.kind === 'map' && onOpenMapAtTarget) {
        return (
          <button
            key={`map_tok_${i}`}
            type="button"
            data-testid="stall-alert-map-inline-link"
            onClick={(e) => {
              e.stopPropagation();
              triggerMapLink(tok.target);
            }}
            title="Open _map.md capture image & OCR at this line/page"
            style={{
              background: 'rgba(245, 158, 11, 0.16)',
              border: '1px solid rgba(245, 158, 11, 0.45)',
              borderRadius: '3px',
              color: '#fcd34d',
              padding: '0 3px',
              margin: '0 1px',
              fontFamily: 'inherit',
              fontSize: 'inherit',
              fontWeight: 700,
              cursor: 'pointer',
              textDecoration: 'underline',
              textUnderlineOffset: '2px',
            }}
          >
            {tok.text}
          </button>
        );
      }
      if (tok.kind === 'part' && onOpenPartAtLine) {
        return (
          <button
            key={`part_tok_${i}`}
            type="button"
            data-testid="stall-alert-part-inline-link"
            onClick={(e) => {
              e.stopPropagation();
              triggerPartLink(tok.target);
            }}
            title="Open part file capture image & OCR at this line"
            style={{
              background: 'rgba(56, 189, 248, 0.14)',
              border: '1px solid rgba(56, 189, 248, 0.42)',
              borderRadius: '3px',
              color: '#7dd3fc',
              padding: '0 3px',
              margin: '0 1px',
              fontFamily: 'inherit',
              fontSize: 'inherit',
              fontWeight: 700,
              cursor: 'pointer',
              textDecoration: 'underline',
              textUnderlineOffset: '2px',
            }}
          >
            {tok.text}
          </button>
        );
      }
      return <React.Fragment key={`txt_tok_${i}`}>{tok.text}</React.Fragment>;
    });
  };

  const renderQuickTargetChips = (navInput: AlertNavigationInput, testIdPrefix: string) => {
    const { mapTarget, partTarget } = parseAlertNavigationTargets(navInput);
    if ((!mapTarget || !onOpenMapAtTarget) && (!partTarget || !onOpenPartAtLine)) return null;
    return (
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px', marginTop: '4px' }}>
        {mapTarget && onOpenMapAtTarget && (
          <button
            type="button"
            data-testid={`${testIdPrefix}-open-map-btn`}
            onClick={(e) => {
              e.stopPropagation();
              triggerMapLink(mapTarget);
            }}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '4px',
              padding: '2px 7px',
              borderRadius: '4px',
              border: '1px solid rgba(245, 158, 11, 0.5)',
              background: 'rgba(245, 158, 11, 0.14)',
              color: '#fcd34d',
              fontSize: '9.5px',
              fontWeight: 700,
              cursor: 'pointer',
            }}
            title={`Open ${mapTarget.mapFileName || '_map.md'} capture & OCR`}
          >
            <MapIcon size={10} />
            <span>
              Map Capture &amp; OCR
              {mapTarget.lineNumber
                ? ` · L${mapTarget.lineNumber.toLocaleString()}`
                : mapTarget.pageIndex
                ? ` · Pg ${mapTarget.pageIndex}`
                : ''}
            </span>
          </button>
        )}
        {partTarget && onOpenPartAtLine && (
          <button
            type="button"
            data-testid={`${testIdPrefix}-open-part-btn`}
            onClick={(e) => {
              e.stopPropagation();
              triggerPartLink(partTarget);
            }}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '4px',
              padding: '2px 7px',
              borderRadius: '4px',
              border: '1px solid rgba(56, 189, 248, 0.48)',
              background: 'rgba(56, 189, 248, 0.14)',
              color: '#7dd3fc',
              fontSize: '9.5px',
              fontWeight: 700,
              cursor: 'pointer',
            }}
            title={`Open ${partTarget.partFileName || `Part ${partTarget.partNumber || ''}`} capture & OCR`}
          >
            <FileCode2 size={10} />
            <span>
              Part Capture &amp; OCR
              {partTarget.lineNumber ? ` · L${partTarget.lineNumber.toLocaleString()}` : ''}
            </span>
          </button>
        )}
      </div>
    );
  };

  return (
    <div ref={containerRef} style={{ position: 'relative', display: 'inline-flex', alignItems: 'center' }}>
      <button
        type="button"
        data-testid="device-monitor-pill-btn"
        onClick={() => {
          const next = !open;
          setOpen(next);
          if (next) void fetchMonitorStatus(true);
        }}
        title={
          isStalled
            ? `Pipeline stalled: ${ev?.stall_reason}`
            : `Pixel 10 Alert: ${alertsArmed ? 'Armed' : sec?.connected ? 'Muted' : 'Disconnected'} (${secondaryAddrText || 'unset'}) · Pixel 8 Phone HUD: ${cfg?.primary_overlay_enabled ? 'ON' : 'OFF'}`
        }
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: '5px',
          height: '28px',
          padding: '0 8px',
          borderRadius: '6px',
          fontSize: '10.5px',
          fontFamily: 'var(--font-mono)',
          fontWeight: 600,
          cursor: 'pointer',
          border: `1px solid ${
            isStalled
              ? 'rgba(248, 81, 73, 0.8)'
              : alertsArmed
              ? 'rgba(52, 211, 153, 0.4)'
              : 'rgba(148, 163, 184, 0.25)'
          }`,
          background: isStalled
            ? 'rgba(220, 38, 38, 0.25)'
            : alertsArmed
            ? 'rgba(16, 185, 129, 0.1)'
            : 'rgba(30, 41, 59, 0.6)',
          color: isStalled ? '#fecaca' : alertsArmed ? '#6ee7b7' : '#94a3b8',
        }}
      >
        {isStalled ? (
          <AlertTriangle size={12} color="#f87171" />
        ) : cfg?.secondary_alerts_enabled ? (
          <Bell size={11} color={sec?.connected ? '#34d399' : '#94a3b8'} />
        ) : (
          <BellOff size={11} color="#94a3b8" />
        )}
        <span>{isHalted ? 'PIPELINE HALTED' : isStalled ? 'STALL ALERT' : 'P10 · HUD'}</span>
      </button>

      {open && (
        <div
          data-testid="device-monitor-popover"
          style={{
            position: 'absolute',
            top: '34px',
            right: 0,
            width: '382px',
            maxHeight: '82vh',
            overflowY: 'auto',
            zIndex: 9999,
            background: '#0d1117',
            border: `1px solid ${isStalled ? 'rgba(248, 81, 73, 0.6)' : '#30363d'}`,
            borderRadius: '10px',
            padding: '12px',
            boxShadow: '0 14px 36px rgba(0,0,0,0.65)',
            fontFamily: 'var(--font-mono)',
            fontSize: '11px',
            color: '#e6edf3',
            display: 'flex',
            flexDirection: 'column',
            gap: '10px',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span style={{ fontWeight: 700, fontSize: '11.5px', color: '#f0f6fc' }}>
              Data-Driven Stall Monitor &amp; Phone HUD
            </span>
            <button
              type="button"
              onClick={() => void fetchMonitorStatus(true)}
              style={{
                background: 'transparent',
                border: '1px solid #30363d',
                borderRadius: '4px',
                color: '#94a3b8',
                padding: '2px 5px',
                cursor: 'pointer',
                display: 'inline-flex',
                alignItems: 'center',
              }}
              title="Refresh connected ADB devices"
            >
              <RefreshCw size={11} />
            </button>
          </div>

          {ev && (() => {
            const evNavInput: AlertNavigationInput = {
              bundle_id: ev.bundle_id || ev.map_info?.bundle_id,
              project_id: ev.project_id,
              project_name: ev.project_name,
              map_file_name: ev.map_file_name || ev.map_info?.map_file_name,
              map_page: ev.map_page || ev.activity?.current_page,
              map_line: ev.map_line || ev.activity?.current_line,
              part_number: ev.part_number,
              part_label: ev.part_label,
              part_file_name: ev.part_file_name,
              part_line: ev.part_line,
              active_file_name: ev.active_file_name,
              line_label: ev.line_label,
              map_summary: ev.map_summary,
              stall_reason: ev.stall_reason,
              root_cause: ev.root_cause,
              halt_error: ev.halt_error,
              activity_headline: ev.activity?.headline,
            };
            return (
              <div
                style={{
                  padding: '8px',
                  borderRadius: '6px',
                  background: isStalled ? 'rgba(185, 28, 28, 0.22)' : 'rgba(22, 27, 34, 0.9)',
                  border: `1px solid ${isStalled ? 'rgba(248, 113, 113, 0.5)' : '#21262d'}`,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '3px',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700 }}>
                  <span style={{ color: isStalled ? '#fca5a5' : '#34d399' }}>
                    {ev.project_name} · {ev.part_label}
                  </span>
                  <span style={{ color: isHalted ? '#f87171' : '#60a5fa' }}>
                    {isHalted ? `⛔ HALTED · ${ev.halted_node_label || ev.active_node_label}` : ev.active_node_label}
                  </span>
                </div>
                <div style={{ color: '#cbd5e1', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  File: {renderLinkedAlertText(ev.active_file_name || '—', evNavInput)}
                </div>
                <div style={{ color: '#94a3b8', fontSize: '10px', lineHeight: 1.45 }}>
                  {renderLinkedAlertText(`${ev.line_label} · ${ev.map_summary}`, evNavInput)}
                </div>
                <div style={{ color: '#94a3b8', fontSize: '10px' }}>
                  Capture idle: <strong>{ev.capture_idle_seconds}s</strong>/{ev.capture_threshold_seconds}s · Step idle:{' '}
                  <strong>{ev.process_idle_seconds}s</strong>/{ev.dag_step_threshold_seconds}s
                </div>
                {isStalled && ev.stall_reason && (
                  <div style={{ color: '#fecaca', fontWeight: 700, fontSize: '10px', marginTop: '2px', lineHeight: 1.45 }}>
                    ⚠ {renderLinkedAlertText(ev.stall_reason, evNavInput)}
                  </div>
                )}
                {(isStalled || isHalted || isPinHalt) && (
                  <div
                    data-testid="stall-retry-continue-actions"
                    style={{ display: 'flex', flexDirection: 'column', gap: '5px', marginTop: '5px' }}
                  >
                    {isPinHalt && (
                      <div
                        data-testid="pin-auto-continue-hint"
                        style={{
                          display: 'flex',
                          alignItems: 'flex-start',
                          gap: '5px',
                          padding: '5px 6px',
                          borderRadius: '5px',
                          background: 'rgba(16, 185, 129, 0.12)',
                          border: '1px solid rgba(52, 211, 153, 0.35)',
                          color: '#a7f3d0',
                          fontSize: '9.5px',
                          lineHeight: 1.35,
                        }}
                      >
                        <ShieldCheck size={12} style={{ flexShrink: 0, marginTop: '1px', color: '#34d399' }} />
                        <span>
                          <strong>Auto-continue active (read-only):</strong> resumes automatically once Teams is unlocked on Pixel 8 — or click below right after entering the PIN.
                        </span>
                      </div>
                    )}
                    <div style={{ display: 'flex', gap: '5px' }}>
                      <button
                        type="button"
                        data-testid="stall-retry-continue-dag-btn"
                        disabled={busyAction !== null}
                        onClick={() =>
                          void handleRetryContinueDag({
                            projectId: ev.project_id,
                            isPinHalt,
                            verifyScreenFirst: true,
                          })
                        }
                        style={{
                          flex: 1,
                          display: 'inline-flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          gap: '5px',
                          padding: '6px 8px',
                          borderRadius: '5px',
                          border: '1px solid rgba(52, 211, 153, 0.65)',
                          background: 'rgba(16, 185, 129, 0.24)',
                          color: '#ecfdf5',
                          fontSize: '10.5px',
                          fontWeight: 800,
                          cursor: busyAction !== null ? 'wait' : 'pointer',
                        }}
                        title={
                          isPinHalt
                            ? 'Verify Pixel 8 screen is unlocked, clear PIN lockout guard, and continue the DAG flow from the frontier line'
                            : 'Clear halt/stall state and retry continuing the DAG flow from the frontier line'
                        }
                      >
                        <Play size={11} />
                        <span>
                          {busyAction === 'retry_continue_dag'
                            ? 'Continuing DAG...'
                            : isPinHalt
                            ? 'PIN Resolved · Continue DAG'
                            : 'Retry & Continue DAG'}
                        </span>
                      </button>
                      {retryStillLocked && (
                        <button
                          type="button"
                          data-testid="stall-force-continue-dag-btn"
                          disabled={busyAction !== null}
                          onClick={() =>
                            void handleRetryContinueDag({
                              projectId: ev.project_id,
                              isPinHalt: true,
                              verifyScreenFirst: false,
                            })
                          }
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            justifyContent: 'center',
                            gap: '4px',
                            padding: '6px 8px',
                            borderRadius: '5px',
                            border: '1px solid rgba(251, 191, 36, 0.65)',
                            background: 'rgba(217, 119, 6, 0.22)',
                            color: '#fef3c7',
                            fontSize: '10px',
                            fontWeight: 700,
                            cursor: busyAction !== null ? 'wait' : 'pointer',
                            flexShrink: 0,
                          }}
                          title="Skip desktop screen check, clear the PIN lockout guard, and resume the DAG immediately"
                        >
                          <span>{busyAction === 'force_continue_dag' ? 'Forcing...' : 'Force Continue'}</span>
                        </button>
                      )}
                    </div>
                  </div>
                )}
                {renderQuickTargetChips(evNavInput, 'stall-ev')}
                {!isStalled && snap?.last_resolution?.summary && (
                  <div style={{ color: '#6ee7b7', fontSize: '10px', marginTop: '2px', display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <CheckCircle2 size={10} />
                    <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      Last resolved: {snap.last_resolution.summary}
                    </span>
                  </div>
                )}
              </div>
            );
          })()}

          {/* Secondary Pixel 10 Alert & Connection Details */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', borderTop: '1px solid #21262d', paddingTop: '8px' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px' }}>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', fontWeight: 700, minWidth: 0 }}>
                <Bell size={11} color={sec?.connected ? '#34d399' : '#f87171'} style={{ flexShrink: 0 }} />
                <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  Secondary ({sec?.name || 'Pixel 10'})
                </span>
              </span>
              <div style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', flexShrink: 0 }}>
                <span
                  data-testid="secondary-connection-status"
                  style={{ fontSize: '9.5px', fontWeight: 700, color: sec?.connected ? '#6ee7b7' : '#fca5a5' }}
                >
                  {sec?.connected ? 'Connected' : 'Offline'}
                </span>
                <button
                  type="button"
                  data-testid="secondary-device-config-toggle"
                  onClick={() => toggleRoleEditor('secondary')}
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '3px',
                    padding: '2px 6px',
                    borderRadius: '4px',
                    border: `1px solid ${editingRole === 'secondary' ? 'rgba(56, 189, 248, 0.7)' : '#30363d'}`,
                    background: editingRole === 'secondary' ? 'rgba(56, 189, 248, 0.16)' : 'rgba(30, 41, 59, 0.6)',
                    color: editingRole === 'secondary' ? '#7dd3fc' : '#cbd5e1',
                    fontSize: '9.5px',
                    cursor: 'pointer',
                  }}
                  title="Designate secondary device IP, Port, Name & store in .env"
                >
                  <Settings2 size={10} />
                  <span>{editingRole === 'secondary' ? 'Close' : 'Device'}</span>
                </button>
              </div>
            </div>

            {secondaryAddrText && (
              <div
                data-testid="secondary-device-address-summary"
                style={{ fontSize: '9.5px', color: '#8b949e', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px' }}
              >
                <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {sec?.model || 'pixel_10'} · <code style={{ color: '#7dd3fc' }}>{secondaryAddrText}</code>
                </span>
                {!sec?.connected && editingRole !== 'secondary' && (
                  <button
                    type="button"
                    onClick={() => void handleSubmitDeviceConfig('secondary', true)}
                    disabled={busyAction !== null}
                    style={{
                      background: 'rgba(16, 185, 129, 0.16)',
                      border: '1px solid rgba(52, 211, 153, 0.45)',
                      borderRadius: '4px',
                      color: '#6ee7b7',
                      fontSize: '9px',
                      padding: '1px 5px',
                      cursor: 'pointer',
                      flexShrink: 0,
                    }}
                  >
                    Reconnect
                  </button>
                )}
              </div>
            )}

            {editingRole === 'secondary' && renderDeviceConnectionEditor('secondary')}

            <label style={{ display: 'flex', alignItems: 'center', gap: '6px', cursor: 'pointer', fontSize: '10.5px' }}>
              <input
                type="checkbox"
                checked={Boolean(cfg?.secondary_alerts_enabled)}
                disabled={busyAction === 'config'}
                onChange={(e) => void updateConfig({ secondary_alerts_enabled: e.target.checked })}
              />
              <span>Notify Pixel 10 on stall / delay</span>
            </label>
            <label style={{ display: 'flex', alignItems: 'center', gap: '6px', cursor: 'pointer', fontSize: '10.5px' }}>
              <input
                type="checkbox"
                checked={cfg?.secondary_status_updates_enabled !== false}
                disabled={busyAction === 'config'}
                onChange={(e) => void updateConfig({ secondary_status_updates_enabled: e.target.checked })}
              />
              <span>Notify stall resolutions &amp; live process status</span>
            </label>
            <div style={{ display: 'flex', gap: '6px' }}>
              <button
                type="button"
                disabled={!sec?.connected || busyAction !== null}
                onClick={() => void handleTestSecondaryAlert()}
                style={{
                  flex: 1,
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: '4px',
                  padding: '5px 7px',
                  borderRadius: '5px',
                  border: '1px solid rgba(248, 113, 113, 0.4)',
                  background: 'rgba(220, 38, 38, 0.14)',
                  color: '#fca5a5',
                  fontSize: '10px',
                  fontWeight: 600,
                  cursor: sec?.connected ? 'pointer' : 'not-allowed',
                  opacity: sec?.connected ? 1 : 0.5,
                }}
              >
                <Send size={10} />
                <span>{busyAction === 'test_alert' ? 'Sending...' : 'Test Stall Alert'}</span>
              </button>
              <button
                type="button"
                disabled={!sec?.connected || busyAction !== null}
                onClick={() => void handleSendStatusUpdate()}
                style={{
                  flex: 1,
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: '4px',
                  padding: '5px 7px',
                  borderRadius: '5px',
                  border: '1px solid rgba(52, 211, 153, 0.4)',
                  background: 'rgba(16, 185, 129, 0.14)',
                  color: '#6ee7b7',
                  fontSize: '10px',
                  fontWeight: 600,
                  cursor: sec?.connected ? 'pointer' : 'not-allowed',
                  opacity: sec?.connected ? 1 : 0.5,
                }}
              >
                <CheckCircle2 size={10} />
                <span>{busyAction === 'send_status' ? 'Sending...' : 'Push P10 Status'}</span>
              </button>
            </div>
          </div>

          {/* Recent Pixel 10 Stall & Resolution Feed */}
          {snap?.recent_alerts && snap.recent_alerts.length > 0 && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', borderTop: '1px solid #21262d', paddingTop: '8px' }}>
              <span style={{ fontSize: '10px', fontWeight: 700, color: '#94a3b8' }}>
                Recent Pixel 10 Notifications ({snap.recent_alerts.length})
              </span>
              <div style={{ maxHeight: '115px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '4px' }}>
                {snap.recent_alerts.slice(0, 6).map((item, idx) => {
                  const kind = item.event_kind || 'stall';
                  const isGood = kind === 'recovered' || kind === 'issue_resolved' || kind === 'bundle_complete';
                  const isWarn = kind === 'auto_recovering';
                  const isStall = kind === 'stall' || kind === 'pipeline_halted';
                  const itemIsPin = /incorrect\s*p[i1]n|teams\s*pin|pin\s*(?:lockout|rejected|guard|entry)/i.test(
                    `${item.title || ''} ${item.message || ''} ${item.root_cause || ''}`
                  );
                  const borderCol = isGood
                    ? 'rgba(52, 211, 153, 0.35)'
                    : isWarn
                    ? 'rgba(251, 191, 36, 0.35)'
                    : isStall
                    ? 'rgba(248, 113, 113, 0.35)'
                    : 'rgba(96, 165, 250, 0.35)';
                  const titleCol = isGood ? '#6ee7b7' : isWarn ? '#fcd34d' : isStall ? '#fca5a5' : '#93c5fd';
                  const ts = item.timestamp_iso ? item.timestamp_iso.slice(11, 19) : '';
                  const itemNavInput: AlertNavigationInput = {
                    bundle_id: item.bundle_id,
                    project_id: item.project_id,
                    project_name: item.project_name,
                    map_file_name: item.map_file_name,
                    map_page: item.map_page,
                    map_line: item.map_line,
                    part_number: item.part_number,
                    part_label: item.part_label,
                    part_file_name: item.part_file_name,
                    part_line: item.part_line,
                    file_name: item.file_name,
                    line_label: item.line_label,
                    activity_headline: item.activity_headline,
                    title: item.title,
                    message: item.message,
                    root_cause: item.root_cause,
                  };
                  return (
                    <div
                      key={`${item.timestamp_iso}-${idx}`}
                      style={{
                        padding: '5px 6px',
                        borderRadius: '5px',
                        background: 'rgba(22, 27, 34, 0.85)',
                        border: `1px solid ${borderCol}`,
                        fontSize: '9.5px',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '6px', color: titleCol, fontWeight: 700 }}>
                        <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{item.title}</span>
                        <span style={{ color: '#64748b', flexShrink: 0 }}>{ts}</span>
                      </div>
                      <div style={{ color: '#cbd5e1', lineHeight: 1.4, wordBreak: 'break-word' }}>
                        {renderLinkedAlertText(item.message, itemNavInput)}
                      </div>
                      {renderQuickTargetChips(itemNavInput, `recent-alert-${idx}`)}
                      {(isStall || itemIsPin) && (
                        <div style={{ marginTop: '4px', display: 'flex', gap: '4px' }}>
                          <button
                            type="button"
                            data-testid={`recent-alert-retry-continue-btn-${idx}`}
                            disabled={busyAction !== null}
                            onClick={() =>
                              void handleRetryContinueDag({
                                projectId: item.project_id || ev?.project_id,
                                isPinHalt: itemIsPin || isPinHalt,
                                verifyScreenFirst: true,
                              })
                            }
                            style={{
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '4px',
                              padding: '3px 7px',
                              borderRadius: '4px',
                              border: '1px solid rgba(52, 211, 153, 0.55)',
                              background: 'rgba(16, 185, 129, 0.18)',
                              color: '#6ee7b7',
                              fontSize: '9.5px',
                              fontWeight: 700,
                              cursor: busyAction !== null ? 'wait' : 'pointer',
                            }}
                          >
                            <Play size={9} />
                            <span>{itemIsPin ? 'PIN Resolved · Continue DAG' : 'Retry & Continue DAG'}</span>
                          </button>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Primary Pixel 8 Phone Overlay & Connection Details */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', borderTop: '1px solid #21262d', paddingTop: '8px' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px' }}>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', fontWeight: 700, minWidth: 0 }}>
                <Smartphone size={11} color="#22d3ee" style={{ flexShrink: 0 }} />
                <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  Primary HUD ({pri?.name || 'Pixel 8'})
                </span>
              </span>
              <div style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', flexShrink: 0 }}>
                <span
                  data-testid="primary-connection-status"
                  style={{ fontSize: '9.5px', fontWeight: 700, color: pri?.serial ? '#6ee7b7' : '#94a3b8' }}
                >
                  {pri?.serial ? 'Ready' : 'No Device'}
                </span>
                <button
                  type="button"
                  data-testid="primary-device-config-toggle"
                  onClick={() => toggleRoleEditor('primary')}
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '3px',
                    padding: '2px 6px',
                    borderRadius: '4px',
                    border: `1px solid ${editingRole === 'primary' ? 'rgba(56, 189, 248, 0.7)' : '#30363d'}`,
                    background: editingRole === 'primary' ? 'rgba(56, 189, 248, 0.16)' : 'rgba(30, 41, 59, 0.6)',
                    color: editingRole === 'primary' ? '#7dd3fc' : '#cbd5e1',
                    fontSize: '9.5px',
                    cursor: 'pointer',
                  }}
                  title="Designate primary capture phone IP, Port, Name & store in .env"
                >
                  <Settings2 size={10} />
                  <span>{editingRole === 'primary' ? 'Close' : 'Device'}</span>
                </button>
              </div>
            </div>

            {primaryAddrText && (
              <div
                data-testid="primary-device-address-summary"
                style={{ fontSize: '9.5px', color: '#8b949e', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px' }}
              >
                <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {pri?.model || 'pixel_8'} · <code style={{ color: '#22d3ee' }}>{primaryAddrText}</code>
                </span>
                {!pri?.serial && editingRole !== 'primary' && (
                  <button
                    type="button"
                    onClick={() => void handleSubmitDeviceConfig('primary', true)}
                    disabled={busyAction !== null}
                    style={{
                      background: 'rgba(16, 185, 129, 0.16)',
                      border: '1px solid rgba(52, 211, 153, 0.45)',
                      borderRadius: '4px',
                      color: '#6ee7b7',
                      fontSize: '9px',
                      padding: '1px 5px',
                      cursor: 'pointer',
                      flexShrink: 0,
                    }}
                  >
                    Reconnect
                  </button>
                )}
              </div>
            )}

            {editingRole === 'primary' && renderDeviceConnectionEditor('primary')}

            <label style={{ display: 'flex', alignItems: 'center', gap: '6px', cursor: 'pointer', fontSize: '10.5px' }}>
              <input
                type="checkbox"
                checked={Boolean(cfg?.primary_overlay_enabled)}
                disabled={busyAction === 'config'}
                onChange={(e) => void updateConfig({ primary_overlay_enabled: e.target.checked })}
              />
              <span>Show Part/File/Line HUD &amp; red stall flash</span>
            </label>
            <div style={{ display: 'flex', gap: '6px' }}>
              <button
                type="button"
                disabled={!pri?.serial || busyAction !== null}
                onClick={() => void handlePushPrimaryOverlay()}
                style={{
                  flex: 1,
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: '4px',
                  padding: '5px 7px',
                  borderRadius: '5px',
                  border: '1px solid rgba(52, 211, 153, 0.35)',
                  background: 'rgba(16, 185, 129, 0.12)',
                  color: '#6ee7b7',
                  fontSize: '10px',
                  fontWeight: 600,
                  cursor: pri?.serial ? 'pointer' : 'not-allowed',
                  opacity: pri?.serial ? 1 : 0.5,
                }}
              >
                <Zap size={10} />
                <span>Sync P8 HUD</span>
              </button>
              <button
                type="button"
                disabled={!pri?.serial || busyAction !== null}
                onClick={() => void handlePushPrimaryOverlay(true)}
                style={{
                  flex: 1,
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: '4px',
                  padding: '5px 7px',
                  borderRadius: '5px',
                  border: '1px solid rgba(248, 81, 73, 0.45)',
                  background: 'rgba(220, 38, 38, 0.18)',
                  color: '#fca5a5',
                  fontSize: '10px',
                  fontWeight: 600,
                  cursor: pri?.serial ? 'pointer' : 'not-allowed',
                  opacity: pri?.serial ? 1 : 0.5,
                }}
              >
                <AlertTriangle size={10} />
                <span>Test Red Flash</span>
              </button>
            </div>
          </div>

          {feedback && (
            <div
              data-testid="device-monitor-feedback"
              style={{
                fontSize: '10px',
                lineHeight: 1.4,
                whiteSpace: 'normal',
                wordBreak: 'break-word',
                color: feedback.kind === 'ok' ? '#6ee7b7' : feedback.kind === 'err' ? '#fca5a5' : '#93c5fd',
                borderTop: '1px solid #21262d',
                paddingTop: '6px',
              }}
            >
              {feedback.text}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default DeviceMonitorPill;
