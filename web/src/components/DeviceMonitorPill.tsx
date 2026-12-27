import React, { useState, useEffect, useCallback, useRef } from 'react';
import { Bell, BellOff, Smartphone, AlertTriangle, RefreshCw, Send, Zap, CheckCircle2 } from 'lucide-react';

interface MonitorConfig {
  enabled: boolean;
  secondary_alerts_enabled: boolean;
  secondary_status_updates_enabled: boolean;
  secondary_device_model: string;
  secondary_device_serial: string;
  primary_overlay_enabled: boolean;
  auto_start_primary_overlay: boolean;
  capture_delay_threshold_burst_s: number;
  capture_delay_threshold_coupled_s: number;
  dag_step_delay_threshold_s: number;
  alert_cooldown_s: number;
  live_status_min_interval_s?: number;
}

interface MonitorStatusSnapshot {
  config: MonitorConfig;
  primary_device: {
    serial: string | null;
    overlay_enabled: boolean;
    auto_start: boolean;
  };
  secondary_device: {
    connected: boolean;
    serial: string | null;
    model: string | null;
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
    project_name: string;
    part_label: string;
    active_file_name: string;
    line_label: string;
    active_node_label: string;
    map_summary: string;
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
  }>;
}

export interface DeviceMonitorPillProps {
  apiBase: string;
}

export const DeviceMonitorPill: React.FC<DeviceMonitorPillProps> = ({ apiBase }) => {
  const [open, setOpen] = useState(false);
  const [snap, setSnap] = useState<MonitorStatusSnapshot | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const isFetchingMonitorRef = useRef<boolean>(false);
  const openRef = useRef<boolean>(open);
  useEffect(() => {
    openRef.current = open;
  }, [open]);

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
          const data = await res.json();
          if (data && data.config) {
            setSnap(data);
          }
        }
      } catch {
        // Ignore transient network errors while backend restarts
      } finally {
        isFetchingMonitorRef.current = false;
      }
    },
    [apiBase]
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
      setFeedback(
        data?.status === 'ok'
          ? `Sent Rehydrate alert to ${data?.alert?.secondary_model || 'Pixel 10'} ✔`
          : `Alert not delivered: ${data?.reason || 'Pixel 10 not connected'}`
      );
    } catch {
      setFeedback('Failed to reach backend for test alert');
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
      setFeedback(
        data?.status === 'ok'
          ? `Sent live process status update to ${sec?.model || 'Pixel 10'} ✔`
          : `Status update skipped: ${data?.reason || 'Pixel 10 not connected'}`
      );
    } catch {
      setFeedback('Failed to send status update to Pixel 10');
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
      setFeedback(
        data?.status === 'ok'
          ? flashRed
            ? 'Flashed red stall test on Pixel 8 phone overlay ✔'
            : 'Synced Pixel 8 phone overlay ✔'
          : `Overlay push skipped: ${data?.reason || 'Pixel 8 unavailable'}`
      );
    } catch {
      setFeedback('Failed to push overlay to Pixel 8');
    } finally {
      setBusyAction(null);
    }
  };

  const sec = snap?.secondary_device;
  const ev = snap?.evaluation;
  const cfg = snap?.config;
  const isHalted = Boolean(ev?.pipeline_halted || ev?.is_halted || ev?.status === 'HALTED');
  const isStalled = Boolean(ev?.stall_detected || isHalted);
  const alertsArmed = Boolean(cfg?.secondary_alerts_enabled && sec?.connected);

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
            : `Pixel 10 Alert: ${alertsArmed ? 'Armed' : sec?.connected ? 'Muted' : 'Disconnected'} · Pixel 8 Phone HUD: ${cfg?.primary_overlay_enabled ? 'ON' : 'OFF'}`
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
            width: '340px',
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

          {ev && (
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
                File: {ev.active_file_name || '—'}
              </div>
              <div style={{ color: '#94a3b8', fontSize: '10px' }}>
                {ev.line_label} · {ev.map_summary}
              </div>
              <div style={{ color: '#94a3b8', fontSize: '10px' }}>
                Capture idle: <strong>{ev.capture_idle_seconds}s</strong>/{ev.capture_threshold_seconds}s · Step idle:{' '}
                <strong>{ev.process_idle_seconds}s</strong>/{ev.dag_step_threshold_seconds}s
              </div>
              {isStalled && ev.stall_reason && (
                <div style={{ color: '#fecaca', fontWeight: 700, fontSize: '10px', marginTop: '2px' }}>
                  ⚠ {ev.stall_reason}
                </div>
              )}
              {!isStalled && snap?.last_resolution?.summary && (
                <div style={{ color: '#6ee7b7', fontSize: '10px', marginTop: '2px', display: 'flex', alignItems: 'center', gap: '4px' }}>
                  <CheckCircle2 size={10} />
                  <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    Last resolved: {snap.last_resolution.summary}
                  </span>
                </div>
              )}
            </div>
          )}

          {/* Secondary Pixel 10 Alert & Resolution Controls */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', borderTop: '1px solid #21262d', paddingTop: '8px' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', fontWeight: 700 }}>
                <Bell size={11} color={sec?.connected ? '#34d399' : '#f87171'} />
                <span>Secondary Notifications (Pixel 10)</span>
              </span>
              <span style={{ fontSize: '9.5px', color: sec?.connected ? '#6ee7b7' : '#fca5a5' }}>
                {sec?.connected ? 'Connected' : 'Offline'}
              </span>
            </div>
            {sec?.serial && (
              <div style={{ fontSize: '9.5px', color: '#8b949e', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {sec.model || 'Pixel 10'} · {sec.serial}
              </div>
            )}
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
                  const borderCol = isGood
                    ? 'rgba(52, 211, 153, 0.35)'
                    : isWarn
                    ? 'rgba(251, 191, 36, 0.35)'
                    : isStall
                    ? 'rgba(248, 113, 113, 0.35)'
                    : 'rgba(96, 165, 250, 0.35)';
                  const titleCol = isGood ? '#6ee7b7' : isWarn ? '#fcd34d' : isStall ? '#fca5a5' : '#93c5fd';
                  const ts = item.timestamp_iso ? item.timestamp_iso.slice(11, 19) : '';
                  return (
                    <div
                      key={`${item.timestamp_iso}-${idx}`}
                      style={{
                        padding: '4px 6px',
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
                      <div style={{ color: '#cbd5e1', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        {item.message}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Primary Pixel 8 Phone Overlay Controls */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', borderTop: '1px solid #21262d', paddingTop: '8px' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', fontWeight: 700 }}>
                <Smartphone size={11} color="#22d3ee" />
                <span>Pixel 8 Phone Overlay</span>
              </span>
              <span style={{ fontSize: '9.5px', color: snap?.primary_device?.serial ? '#6ee7b7' : '#94a3b8' }}>
                {snap?.primary_device?.serial ? 'Ready' : 'No Device'}
              </span>
            </div>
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
                disabled={!snap?.primary_device?.serial || busyAction !== null}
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
                  cursor: 'pointer',
                }}
              >
                <Zap size={10} />
                <span>Sync P8 HUD</span>
              </button>
              <button
                type="button"
                disabled={!snap?.primary_device?.serial || busyAction !== null}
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
                  cursor: 'pointer',
                }}
              >
                <AlertTriangle size={10} />
                <span>Test Red Flash</span>
              </button>
            </div>
          </div>

          {feedback && (
            <div style={{ fontSize: '10px', color: '#93c5fd', borderTop: '1px solid #21262d', paddingTop: '6px' }}>
              {feedback}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default DeviceMonitorPill;
