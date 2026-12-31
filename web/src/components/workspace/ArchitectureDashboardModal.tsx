import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Cpu,
  Database,
  HardDrive,
  Layers,
  Monitor,
  Network,
  RefreshCw,
  Server,
  ShieldCheck,
  Smartphone,
  Tablet,
  X,
} from 'lucide-react';
import { apiJson } from '../../utils/apiClient';

export const ARCH_DASHBOARD_HIDE_STORAGE_KEY = 'rehydrate_hide_arch_dashboard_on_launch';

export function readHideArchDashboardOnLaunch(): boolean {
  try {
    return window.localStorage.getItem(ARCH_DASHBOARD_HIDE_STORAGE_KEY) === 'true';
  } catch {
    return false;
  }
}

export function writeHideArchDashboardOnLaunch(hide: boolean): void {
  try {
    window.localStorage.setItem(ARCH_DASHBOARD_HIDE_STORAGE_KEY, hide ? 'true' : 'false');
  } catch {
    // Ignore storage quota errors
  }
}

export interface PgDatabaseStat {
  name: string;
  role: string;
  size_bytes: number;
  size_mb: number;
  table_count: number;
  total_rows: number;
  tables: Array<{ name: string; rows: number }>;
}

export interface TopSessionDbStat {
  name: string;
  size_mb: number;
  table_count: number;
  dynamic_project_tables: number;
  bundle_maps: number;
  map_parts: number;
  map_files: number;
  frame_images: number;
  file_verification_runs: number;
}

export interface AndroidDeviceArchInfo {
  device_key: string;
  display_name: string;
  codename: string;
  role: string;
  role_badge: string;
  connected: boolean;
  serial: string;
  model: string;
  android_version: string;
  active_displays: Array<{
    name: string;
    width: number;
    height: number;
    dpi: number;
    is_external: boolean;
    label: string;
  }>;
  running_services: string[];
  overlay_hud_running: boolean;
  persisted_ui_data: {
    store_engine: string;
    monitor_prefs_bytes: number;
    legacy_prefs_bytes: number;
    total_prefs_bytes: number;
    discovered_backend_url: string;
    custom_server_host: string;
    legacy_server_host: string;
    pipeline_mode: string;
    engine_mode: string;
    cached_notifications_count: number;
    dismissed_alerts_count: number;
    escalated_alerts_count: number;
    has_cached_broadcast_snapshot: boolean;
    cached_snapshot_summary: string;
    hide_arch_dashboard_on_launch: boolean;
    keys_present: string[];
  };
  capabilities: string[];
}

export interface InterfaceCapabilityRow {
  id: string;
  name: string;
  platform: string;
  role: string;
  authority: string;
  transport: string;
  persisted_data: string;
  capabilities: string[];
}

export interface ArchitectureDashboardPayload {
  status: string;
  generated_at_iso: string;
  fallback_synthesized?: boolean;
  elephant_summary: {
    severity: 'ok' | 'warning' | string;
    title: string;
    detail: string;
  };
  backend: {
    status: string;
    backend_url: string;
    ws_clients_total: number;
    ws_clients_web_full: number;
    ws_clients_mobile_lite: number;
    ws_lite_supported?: boolean;
    sessions: {
      total: number;
      running: number;
      stalled: number;
      halted: number;
      active_session_name: string;
      active_project_name: string;
      active_stage: string;
      line_label?: string;
    };
  };
  persistence: {
    active_driver: string;
    configured_backend: string;
    postgres: {
      configured_backend: string;
      active_driver: string;
      reachable: boolean;
      fallback_active: boolean;
      host: string;
      port: number;
      control_db: string;
      session_db_prefix: string;
      databases: PgDatabaseStat[];
      database_count: number;
      total_size_mb: number;
      total_tables: number;
      total_rows: number;
      error: string;
    };
    sqlite: {
      core_db?: {
        exists: boolean;
        name: string;
        path: string;
        size_mb: number;
        table_count: number;
        total_rows: number;
        tables: Array<{ name: string; rows: number; dynamic?: boolean }>;
      };
      core_metrics?: Record<string, number>;
      control_db?: {
        name: string;
        size_mb: number;
        session_registry_count: number;
        recent_sessions: Array<{
          session_id: string;
          name: string;
          db_name: string;
          db_backend: string;
          device_model: string;
          active_project_name: string;
        }>;
      };
      session_dbs?: {
        total_db_files: number;
        populated_db_files: number;
        total_size_mb: number;
        total_size_gb: number;
        sampled_frame_blobs: number;
        sampled_map_files: number;
        sampled_verifications: number;
        top_dbs: TopSessionDbStat[];
      };
      total_sqlite_size_mb?: number;
    };
    disk?: {
      frames_png?: { file_count: number; size_mb: number };
      thumbnails_webp?: { file_count: number; size_mb: number };
      sandbox_workspaces?: { file_count: number; size_mb: number };
      total_artifact_mb?: number;
    };
  };
  devices: {
    pixel_8: AndroidDeviceArchInfo;
    pixel_10: AndroidDeviceArchInfo;
  };
  interfaces: InterfaceCapabilityRow[];
}

export interface ArchitectureDashboardModalProps {
  isOpen: boolean;
  apiBase: string;
  hideOnStartup: boolean;
  onChangeHideOnStartup: (hide: boolean) => void;
  onClose: () => void;
}

type ArchTab = 'overview' | 'persistence' | 'devices' | 'capabilities';

function readBrowserPersistenceStats(): { keyCount: number; totalBytes: number; keys: string[] } {
  try {
    const keys: string[] = [];
    let totalBytes = 0;
    for (let i = 0; i < window.localStorage.length; i += 1) {
      const k = window.localStorage.key(i);
      if (!k) continue;
      keys.push(k);
      const val = window.localStorage.getItem(k) || '';
      totalBytes += k.length + val.length;
    }
    return { keyCount: keys.length, totalBytes, keys: keys.sort().slice(0, 12) };
  } catch {
    return { keyCount: 0, totalBytes: 0, keys: [] };
  }
}

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

async function fetchWithLegacyFallback(apiBase: string, forceRefresh: boolean): Promise<ArchitectureDashboardPayload> {
  const q = forceRefresh ? '?refresh=true' : '';
  try {
    const res = await apiJson<ArchitectureDashboardPayload>(`${apiBase}/api/architecture/dashboard${q}`);
    if (res && res.persistence) return res;
  } catch {
    // Fall through to legacy synthesis
  }
  {
    // Graceful compatibility fallback if the live debugpy FastAPI server hasn't restarted yet
    const [mob, devInfo] = await Promise.all([
      apiJson<any>(`${apiBase}/api/monitor/mobile-dashboard`).catch(() => null),
      apiJson<any>(`${apiBase}/api/device/info`).catch(() => null),
    ]);
    const sessions: any[] = Array.isArray(mob?.sessions) ? mob.sessions : [];
    const sel = mob?.selected_session || {};
    const dbBackends = new Set(sessions.map((s) => String(s?.db_backend || 'sqlite').toLowerCase()));
    const isPg = dbBackends.has('postgres');
    const p8Connected = Boolean(devInfo?.connected && String(devInfo?.active_model || '').includes('8'));
    const p10Connected = Boolean(mob?.secondary_device?.connected);

    return {
      status: 'success',
      generated_at_iso: new Date().toISOString(),
      fallback_synthesized: true,
      elephant_summary: {
        severity: isPg ? 'ok' : 'warning',
        title: isPg
          ? 'PostgreSQL Active (Restart backend to enable deep table/ADB prefs probe)'
          : `Active Session Driver: ${Array.from(dbBackends).join(', ') || 'SQLite'} (Restart backend for deep PostgreSQL + ADB SharedPreferences introspection)`,
        detail:
          'The currently running FastAPI backend process predates /api/architecture/dashboard. Live session & device counts below were synthesized from /api/monitor/mobile-dashboard; restart server/main.py to unlock live PostgreSQL pg_stat_user_tables & Pixel 8/10 SharedPreferences byte inspection.',
      },
      backend: {
        status: mob ? 'online' : 'unreachable',
        backend_url: mob?.backend_url || apiBase || window.location.origin,
        ws_clients_total: sessions.reduce((acc, s) => acc + Number(s?.ws_connections || 0), 0),
        ws_clients_web_full: sessions.reduce((acc, s) => acc + Number(s?.ws_connections || 0), 0),
        ws_clients_mobile_lite: 0,
        sessions: {
          total: Number(mob?.active_session_count || sessions.length || 0),
          running: Number(mob?.running_session_count || 0),
          stalled: Number(mob?.stalled_session_count || 0),
          halted: Number(mob?.halted_session_count || 0),
          active_session_name: String(sel?.session_name || ''),
          active_project_name: String(sel?.project_name || ''),
          active_stage: String(sel?.activity?.headline || sel?.status || ''),
          line_label: String(sel?.line_label || ''),
        },
      },
      persistence: {
        active_driver: isPg ? 'postgres' : 'sqlite',
        configured_backend: 'auto',
        postgres: {
          configured_backend: 'auto',
          active_driver: isPg ? 'postgres' : 'sqlite',
          reachable: isPg,
          fallback_active: !isPg,
          host: '127.0.0.1',
          port: 5432,
          control_db: 'rehydrate_control',
          session_db_prefix: 'rehydrate_sess_',
          databases: [],
          database_count: 0,
          total_size_mb: 0,
          total_tables: 0,
          total_rows: 0,
          error: isPg ? '' : 'Restart FastAPI backend to run live PostgreSQL probe',
        },
        sqlite: {
          core_metrics: {
            projects: sessions.reduce((acc, s) => acc + Number(s?.projects_count || 0), 0),
            frames: Number(sel?.captured_frames_count || 0),
            document_lines: Number(sel?.verified_lines_count || 0),
            sessions: sessions.length,
          },
          control_db: {
            name: 'rehydrate_control.db',
            size_mb: 0,
            session_registry_count: sessions.length,
            recent_sessions: sessions.slice(0, 8).map((s) => ({
              session_id: String(s?.session_id || ''),
              name: String(s?.name || ''),
              db_name: String(s?.db_name || ''),
              db_backend: String(s?.db_backend || 'sqlite'),
              device_model: String(s?.device_model || ''),
              active_project_name: String(s?.project_name || ''),
            })),
          },
        },
      },
      devices: {
        pixel_8: {
          device_key: 'pixel_8',
          display_name: 'Pixel 8 Pro',
          codename: 'husky',
          role: 'Primary Capture Target & Display 0 HUD',
          role_badge: 'PRIMARY SOURCE + HUD',
          connected: p8Connected || Boolean(mob?.primary_device?.serial),
          serial: String(mob?.primary_device?.serial || devInfo?.serial || ''),
          model: 'Pixel 8 Pro',
          android_version: '17',
          active_displays: [],
          running_services: ['FloatingOverlayService'],
          overlay_hud_running: true,
          persisted_ui_data: {
            store_engine: 'Android SharedPreferences (com.rehydrate.app)',
            monitor_prefs_bytes: 0,
            legacy_prefs_bytes: 0,
            total_prefs_bytes: 0,
            discovered_backend_url: mob?.backend_url || '',
            custom_server_host: '',
            legacy_server_host: '',
            pipeline_mode: 'LOCAL_PIPELINE',
            engine_mode: 'LOCAL_OLLAMA',
            cached_notifications_count: 0,
            dismissed_alerts_count: 0,
            escalated_alerts_count: 0,
            has_cached_broadcast_snapshot: true,
            cached_snapshot_summary: String(sel?.project_name || ''),
            hide_arch_dashboard_on_launch: false,
            keys_present: ['backend_url', 'last_broadcast_snapshot_json', 'server_host'],
          },
          capabilities: [
            'Primary Markdown Source Host: Microsoft Teams / OneDrive on External Desktop Display',
            'ADB / HID Pagination & Screencap Target for G1 Map Scan & G3 Capture',
            'Display #0 Floating HUD Overlay (FloatingOverlayService) with red stall flash',
            'KioskPresentationActivity, DesktopPaginationService & Broadcast RPC',
          ],
        },
        pixel_10: {
          device_key: 'pixel_10',
          display_name: 'Pixel 10 Pro XL',
          codename: 'mustang',
          role: 'Secondary Companion Monitor & 1080p Studio',
          role_badge: 'MONITOR + 1080p STUDIO',
          connected: p10Connected,
          serial: String(mob?.secondary_device?.serial || ''),
          model: 'Pixel 10 Pro XL',
          android_version: '17',
          active_displays: [],
          running_services: [],
          overlay_hud_running: false,
          persisted_ui_data: {
            store_engine: 'Android SharedPreferences (com.rehydrate.app)',
            monitor_prefs_bytes: 0,
            legacy_prefs_bytes: 0,
            total_prefs_bytes: 0,
            discovered_backend_url: mob?.backend_url || '',
            custom_server_host: '',
            legacy_server_host: '',
            pipeline_mode: 'LOCAL_PIPELINE',
            engine_mode: 'LOCAL_OLLAMA',
            cached_notifications_count: Array.isArray(mob?.notifications) ? mob.notifications.length : 0,
            dismissed_alerts_count: 0,
            escalated_alerts_count: 0,
            has_cached_broadcast_snapshot: true,
            cached_snapshot_summary: String(sel?.project_name || ''),
            hide_arch_dashboard_on_launch: false,
            keys_present: ['backend_url', 'notifications_json', 'dismissed_alert_keys_json', 'escalated_alert_priorities_json'],
          },
          capabilities: [
            'Adaptive Phone View + 1080p Desktop Mode 3-Pane Simultaneous Workbench',
            'Strictly Read-Only Live CoverFlow, Interactive Mini-Map & Go L# jump',
            'Side-by-Side OCR Line Inspector & 1-Tap Stall Alert Jump Links',
            'Priority Swipe Triage, Remote File Skip/Unskip & phone/deploy10.ps1',
          ],
        },
      },
      interfaces: [
        {
          id: 'web_ui',
          name: 'Web UI Studio',
          platform: 'React 19 + Vite',
          role: 'Primary Control Plane & Simultaneous IDE',
          authority: 'Full Read / Write Control',
          transport: 'HTTP REST + Full /ws',
          persisted_data: 'Browser localStorage (layout, session ID, OCR inspector, touch toggle, startup flag)',
          capabilities: [
            '5-Pane Simultaneous Workbench (Explorer, DAG, Capture, OCR, Sandbox) + Platform Master',
            'Full G1–G5 Pipeline Orchestration, Touch Control Lock, Stall Jump Links & Unload Protection',
          ],
        },
        {
          id: 'backend_persistence',
          name: 'FastAPI Backend & Dual-Driver DB',
          platform: `FastAPI :8000 · Driver: ${isPg ? 'POSTGRES' : 'SQLITE'}`,
          role: 'Orchestration Engine & Source of Truth',
          authority: 'Authoritative Persistence & ADB Controller',
          transport: 'REST /api/* · Full /ws · ?lite=1 /ws · ADB/HID',
          persisted_data: 'PostgreSQL (rehydrate_control + rehydrate_sess_*) with automatic SQLite WAL fallback + disk frames/sandbox',
          capabilities: [
            'Multi-session isolated DBs + dynamic per-project prj_* tables & PNG/WebP BLOBs',
            'Data-driven stall monitor pushing broadcasts to Pixel 8 HUD & Pixel 10 alerts',
          ],
        },
        {
          id: 'pixel_8',
          name: 'Pixel 8 Pro',
          platform: 'Android 17 · husky',
          role: 'Primary Capture Host + Display 0 HUD',
          authority: 'Capture Source + Passive HUD',
          transport: 'ADB Wireless/USB + Broadcast RPC',
          persisted_data: 'SharedPreferences (rehydrate_monitor_prefs.xml + rehydrate_prefs.xml) + Teams/OneDrive Markdown target',
          capabilities: [
            'Teams/OneDrive Markdown external desktop host + Display 0 Floating HUD with red stall flash',
          ],
        },
        {
          id: 'pixel_10',
          name: 'Pixel 10 Pro XL',
          platform: 'Android 17 · mustang',
          role: 'Secondary Monitor + 1080p Studio',
          authority: 'Read-Only Inspector + Alert Triage & Skip',
          transport: 'ADB Reverse / LAN HTTP + /ws?lite=1',
          persisted_data: 'SharedPreferences (local alerts, dismissed/escalated, snapshot, host, startup pref) + 28MB Bitmap LRU',
          capabilities: [
            'Adaptive Phone & 1080p 3-Pane Desktop Studio, CoverFlow, Mini-Map, Side-by-Side OCR & Remote Skip',
          ],
        },
      ],
    };
  }
}

export const ArchitectureDashboardModal: React.FC<ArchitectureDashboardModalProps> = ({
  isOpen,
  apiBase,
  hideOnStartup,
  onChangeHideOnStartup,
  onClose,
}) => {
  const [data, setData] = useState<ArchitectureDashboardPayload | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string>('');
  const [activeTab, setActiveTab] = useState<ArchTab>('overview');
  const [browserStats, setBrowserStats] = useState(() => readBrowserPersistenceStats());

  const loadDashboard = useCallback(
    async (forceRefresh: boolean) => {
      setLoading(true);
      setError('');
      try {
        const snap = await fetchWithLegacyFallback(apiBase, forceRefresh);
        setData(snap);
        setBrowserStats(readBrowserPersistenceStats());
      } catch (err: any) {
        setError(err?.message || 'Unable to inspect live architecture state');
      } finally {
        setLoading(false);
      }
    },
    [apiBase]
  );

  useEffect(() => {
    if (!isOpen) return;
    void loadDashboard(false);
  }, [isOpen, loadDashboard]);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, onClose]);

  const pg = data?.persistence?.postgres;
  const sq = data?.persistence?.sqlite;
  const disk = data?.persistence?.disk;
  const p8 = data?.devices?.pixel_8;
  const p10 = data?.devices?.pixel_10;
  const coreMetrics = sq?.core_metrics || {};

  const coreMetricItems = useMemo(
    () => [
      { label: 'Projects', value: coreMetrics.projects ?? 0, accent: '#a78bfa' },
      { label: 'Captured Frames', value: coreMetrics.frames ?? 0, accent: '#22d3ee' },
      { label: 'OCR Document Lines', value: coreMetrics.document_lines ?? 0, accent: '#34d399' },
      { label: 'VFS Hydrated Files', value: coreMetrics.vfs_files ?? 0, accent: '#38bdf8' },
      { label: 'Platform Master Files', value: coreMetrics.platform_master_files ?? 0, accent: '#10b981' },
      { label: 'File Audits', value: coreMetrics.platform_scan_file_audits ?? 0, accent: '#f59e0b' },
      { label: 'Sessions', value: coreMetrics.sessions ?? 0, accent: '#c084fc' },
      { label: 'DAG Nodes / Edges', value: `${coreMetrics.dag_nodes ?? 0} / ${coreMetrics.dag_edges ?? 0}`, accent: '#94a3b8' },
    ],
    [coreMetrics]
  );

  if (!isOpen) return null;

  const isPgOnline = Boolean(pg?.reachable);

  return (
    <div
      className="arch-dash-overlay"
      data-testid="architecture-dashboard-modal"
      role="dialog"
      aria-modal="true"
      aria-labelledby="arch-dash-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="arch-dash-panel">
        {/* Top Studio Header */}
        <div className="arch-dash-header">
          <div className="arch-dash-title-group">
            <div className="arch-dash-logo">
              <Network size={18} />
            </div>
            <div>
              <h2 id="arch-dash-title" className="arch-dash-title">
                Rehydrate Live Architecture &amp; Persistence Dashboard
              </h2>
              <div className="arch-dash-subtitle">
                Real-time topology across PostgreSQL / SQLite, FastAPI Backend, Web UI Studio, Pixel 8 Pro, and Pixel 10 Pro XL
                {data?.generated_at_iso ? ` · Synced ${new Date(data.generated_at_iso).toLocaleTimeString()}` : ''}
              </div>
            </div>
          </div>

          <div className="arch-dash-header-actions">
            <span className={`arch-pill ${isPgOnline ? 'is-emerald' : 'is-amber'}`} data-testid="arch-db-driver-badge">
              <Database size={11} />
              <span>{isPgOnline ? 'PostgreSQL LIVE' : `PG OFFLINE → ${(data?.persistence?.active_driver || 'SQLITE').toUpperCase()}`}</span>
            </span>
            <span className={`arch-pill ${p8?.connected ? 'is-cyan' : 'is-muted'}`}>
              <Smartphone size={11} />
              <span>P8 {p8?.connected ? 'ONLINE' : 'OFFLINE'}</span>
            </span>
            <span className={`arch-pill ${p10?.connected ? 'is-violet' : 'is-muted'}`}>
              <Tablet size={11} />
              <span>P10 {p10?.connected ? 'ONLINE' : 'OFFLINE'}</span>
            </span>
            <button
              type="button"
              className="arch-icon-btn"
              data-testid="arch-dashboard-refresh-btn"
              onClick={() => { void loadDashboard(true); }}
              disabled={loading}
              title="Re-probe PostgreSQL, SQLite, Disk, and Pixel 8 / Pixel 10 ADB state"
            >
              <RefreshCw size={13} className={loading ? 'spin' : ''} />
              <span>Refresh</span>
            </button>
            <button
              type="button"
              className="arch-close-btn"
              data-testid="arch-dashboard-close-x"
              onClick={onClose}
              aria-label="Close Architecture Dashboard"
            >
              <X size={16} />
            </button>
          </div>
        </div>

        {/* Section Tabs */}
        <div className="arch-dash-tabs" role="tablist">
          {([
            ['overview', 'Live Architecture Overview', Layers],
            ['persistence', 'PostgreSQL, SQLite & Disk Data', Database],
            ['devices', 'Pixel 8 & Pixel 10 Mobile UI', Smartphone],
            ['capabilities', 'Interface Capabilities Matrix', ShieldCheck],
          ] as Array<[ArchTab, string, React.ComponentType<{ size?: number }>]>).map(([id, label, IconComp]) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={activeTab === id}
              className={`arch-tab-btn ${activeTab === id ? 'is-active' : ''}`}
              data-testid={`arch-tab-${id}`}
              onClick={() => setActiveTab(id)}
            >
              <IconComp size={13} />
              <span>{label}</span>
            </button>
          ))}
        </div>

        {/* Scrollable Body */}
        <div className="arch-dash-body">
          {error && (
            <div className="arch-alert-banner is-danger">
              <AlertTriangle size={15} />
              <span>{error}</span>
            </div>
          )}

          {loading && !data ? (
            <div className="arch-loading-state">
              <RefreshCw size={22} className="spin" />
              <span>Probing PostgreSQL, SQLite session DBs, and live ADB SharedPreferences on Pixel 8 &amp; Pixel 10…</span>
            </div>
          ) : data ? (
            <>
              {/* Elephant-in-the-Room Live Persistence Diagnosis */}
              <div
                className={`arch-elephant-banner ${data.elephant_summary.severity === 'ok' ? 'is-ok' : 'is-warn'}`}
                data-testid="arch-elephant-banner"
              >
                <div className="arch-elephant-icon">
                  {data.elephant_summary.severity === 'ok' ? <CheckCircle2 size={18} /> : <AlertTriangle size={18} />}
                </div>
                <div className="arch-elephant-copy">
                  <div className="arch-elephant-title">{data.elephant_summary.title}</div>
                  <div className="arch-elephant-detail">{data.elephant_summary.detail}</div>
                </div>
              </div>

              {/* 1. LIVE TOPOLOGY DIAGRAM (Overview) */}
              {activeTab === 'overview' && (
                <section className="arch-section">
                  <div className="arch-section-hdr">
                    <Network size={14} />
                    <span>Live System Topology (Current State)</span>
                  </div>
                  <div className="arch-topology-grid">
                    <div className={`arch-topo-node ${p8?.connected ? 'is-online' : 'is-offline'}`} onClick={() => setActiveTab('devices')}>
                      <div className="arch-topo-eyebrow">PRIMARY SOURCE + HUD</div>
                      <div className="arch-topo-title">
                        <Smartphone size={14} /> Pixel 8 Pro ({p8?.codename || 'husky'})
                      </div>
                      <div className="arch-topo-meta">
                        <span>{p8?.connected ? `ADB ${p8.serial}` : 'Disconnected'}</span>
                        <span>{formatBytes(p8?.persisted_ui_data?.total_prefs_bytes || 0)} local prefs</span>
                      </div>
                      <div className="arch-topo-sub">
                        Teams/OneDrive Markdown host · {p8?.overlay_hud_running ? 'HUD Active (Display 0)' : 'HUD Standby'}
                      </div>
                    </div>

                    <div className="arch-topo-arrow" aria-hidden="true">
                      <span>ADB / HID</span>
                      <ArrowRight size={15} />
                    </div>

                    <div className="arch-topo-node is-core" onClick={() => setActiveTab('capabilities')}>
                      <div className="arch-topo-eyebrow">ORCHESTRATOR &amp; WS HUB</div>
                      <div className="arch-topo-title">
                        <Server size={14} /> FastAPI Backend (:8000)
                      </div>
                      <div className="arch-topo-meta">
                        <span>{data.backend.sessions.total} sessions</span>
                        <span>{data.backend.ws_clients_total} WS ({data.backend.ws_clients_web_full} web / {data.backend.ws_clients_mobile_lite} lite)</span>
                      </div>
                      <div className="arch-topo-sub">
                        {data.backend.sessions.active_project_name
                          ? `${data.backend.sessions.active_project_name} · ${data.backend.sessions.line_label || data.backend.sessions.active_stage}`
                          : 'G1–G5 DAG Orchestrator Ready'}
                      </div>
                    </div>

                    <div className="arch-topo-arrow" aria-hidden="true">
                      <span>{isPgOnline ? 'PG Pool' : 'SQLite WAL'}</span>
                      <ArrowRight size={15} />
                    </div>

                    <div className={`arch-topo-node ${isPgOnline ? 'is-online' : 'is-warn'}`} onClick={() => setActiveTab('persistence')}>
                      <div className="arch-topo-eyebrow">PERSISTENCE LAYER</div>
                      <div className="arch-topo-title">
                        <Database size={14} /> {isPgOnline ? 'PostgreSQL + Disk' : 'PostgreSQL (Off) → SQLite'}
                      </div>
                      <div className="arch-topo-meta">
                        <span>{isPgOnline ? `${pg?.database_count} PG DBs` : `${sq?.session_dbs?.total_db_files ?? 0} Session DBs`}</span>
                        <span>{isPgOnline ? `${pg?.total_size_mb} MB` : `${(sq?.total_sqlite_size_mb ?? 0).toLocaleString()} MB`}</span>
                      </div>
                      <div className="arch-topo-sub">
                        {(coreMetrics.document_lines ?? 0).toLocaleString()} OCR lines · {(coreMetrics.frames ?? 0).toLocaleString()} frames · {disk?.total_artifact_mb ?? 0} MB disk
                      </div>
                    </div>

                    <div className="arch-topo-arrow" aria-hidden="true">
                      <span>REST + WS</span>
                      <ArrowRight size={15} />
                    </div>

                    <div className="arch-topo-stack">
                      <div className="arch-topo-node is-web" onClick={() => setActiveTab('capabilities')}>
                        <div className="arch-topo-eyebrow">PRIMARY CONTROL PLANE</div>
                        <div className="arch-topo-title">
                          <Monitor size={13} /> Web UI Studio (React + Vite)
                        </div>
                        <div className="arch-topo-sub">
                          5-Pane Workbench · {browserStats.keyCount} localStorage keys ({formatBytes(browserStats.totalBytes)})
                        </div>
                      </div>
                      <div className={`arch-topo-node ${p10?.connected ? 'is-violet' : 'is-offline'}`} onClick={() => setActiveTab('devices')}>
                        <div className="arch-topo-eyebrow">MONITOR + 1080p STUDIO</div>
                        <div className="arch-topo-title">
                          <Tablet size={13} /> Pixel 10 Pro XL ({p10?.codename || 'mustang'})
                        </div>
                        <div className="arch-topo-sub">
                          {p10?.connected ? `${p10.active_displays.length || 1} display(s) · ${formatBytes(p10.persisted_ui_data.total_prefs_bytes)} prefs · ${p10.persisted_ui_data.cached_notifications_count} cached alerts` : 'Disconnected'}
                        </div>
                      </div>
                    </div>
                  </div>
                </section>
              )}

              {/* 2. POSTGRESQL, SQLITE & DISK PERSISTENCE */}
              {(activeTab === 'overview' || activeTab === 'persistence') && (
                <section className="arch-section" data-testid="arch-persistence-section">
                  <div className="arch-section-hdr">
                    <Database size={14} />
                    <span>Persisted Data: PostgreSQL Engine, Active SQLite Databases &amp; Disk Storage</span>
                  </div>

                  <div className="arch-two-col">
                    {/* PostgreSQL Panel */}
                    <div className={`arch-card ${isPgOnline ? 'accent-emerald' : 'accent-amber'}`}>
                      <div className="arch-card-hdr">
                        <div className="arch-card-title">
                          <Database size={14} />
                          <span>PostgreSQL Persistence</span>
                        </div>
                        <span className={`arch-badge ${isPgOnline ? 'emerald' : 'amber'}`}>
                          {isPgOnline ? 'ONLINE' : 'OFFLINE · FALLBACK'}
                        </span>
                      </div>

                      <div className="arch-kv-grid">
                        <div><span className="arch-k">Host / Port</span><span className="arch-v">{pg?.host}:{pg?.port}</span></div>
                        <div><span className="arch-k">Configured Mode</span><span className="arch-v">{pg?.configured_backend}</span></div>
                        <div><span className="arch-k">Control DB</span><span className="arch-v">{pg?.control_db}</span></div>
                        <div><span className="arch-k">Session Prefix</span><span className="arch-v">{pg?.session_db_prefix}*</span></div>
                      </div>

                      {isPgOnline && pg && pg.databases.length > 0 ? (
                        <div className="arch-mini-table-wrap">
                          <table className="arch-mini-table">
                            <thead>
                              <tr><th>Database</th><th>Role</th><th>Tables</th><th>Rows</th><th>Size</th></tr>
                            </thead>
                            <tbody>
                              {pg.databases.map((db) => (
                                <tr key={db.name}>
                                  <td className="mono">{db.name}</td>
                                  <td>{db.role}</td>
                                  <td className="mono">{db.table_count}</td>
                                  <td className="mono">{db.total_rows.toLocaleString()}</td>
                                  <td className="mono">{db.size_mb} MB</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      ) : (
                        <div className="arch-pg-offline-box">
                          <div className="arch-pg-offline-reason">
                            <strong>Live Probe:</strong> {pg?.error || 'Connection refused on port 5432 (Docker Postgres not running)'}
                          </div>
                          <div className="arch-pg-offline-hint">
                            To activate PostgreSQL (<code>rehydrate-postgres</code>), start Docker Desktop and run <code>docker compose up -d postgres</code>. Until then, all writes persist safely to SQLite WAL below with the identical normalized schema.
                          </div>
                        </div>
                      )}
                    </div>

                    {/* Active SQLite Core + Disk Summary */}
                    <div className="arch-card accent-cyan">
                      <div className="arch-card-hdr">
                        <div className="arch-card-title">
                          <HardDrive size={14} />
                          <span>Active Core DB ({sq?.core_db?.name || 'rehydrate.db'}) &amp; Disk</span>
                        </div>
                        <span className="arch-badge cyan">
                          {sq?.core_db?.size_mb ?? 0} MB · {sq?.core_db?.table_count ?? 0} tables
                        </span>
                      </div>

                      <div className="arch-metrics-grid">
                        {coreMetricItems.map((m) => (
                          <div key={m.label} className="arch-metric-tile">
                            <span className="arch-metric-val" style={{ color: m.accent }}>
                              {typeof m.value === 'number' ? m.value.toLocaleString() : m.value}
                            </span>
                            <span className="arch-metric-lbl">{m.label}</span>
                          </div>
                        ))}
                      </div>

                      {disk && (
                        <div className="arch-disk-strip">
                          <span><strong>Disk PNG Frames:</strong> {(disk.frames_png?.file_count ?? 0).toLocaleString()} ({disk.frames_png?.size_mb ?? 0} MB)</span>
                          <span><strong>WebP Thumbs:</strong> {(disk.thumbnails_webp?.file_count ?? 0).toLocaleString()} ({disk.thumbnails_webp?.size_mb ?? 0} MB)</span>
                          <span><strong>Sandboxes:</strong> {disk.sandbox_workspaces?.file_count ?? 0} dirs</span>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Per-Session Dynamic Databases Breakdown */}
                  {sq?.session_dbs && (sq.session_dbs.top_dbs?.length ?? 0) > 0 && (
                    <div className="arch-card" style={{ marginTop: '10px' }}>
                      <div className="arch-card-hdr">
                        <div className="arch-card-title">
                          <Cpu size={14} />
                          <span>Dynamic Per-Session Databases ({sq.session_dbs.total_db_files} DBs · {sq.session_dbs.total_size_gb} GB Total)</span>
                        </div>
                        <span className="arch-badge violet">
                          Control Registry: {sq.control_db?.session_registry_count ?? 0} sessions
                        </span>
                      </div>
                      <div className="arch-mini-table-wrap">
                        <table className="arch-mini-table">
                          <thead>
                            <tr>
                              <th>Session DB</th>
                              <th>Size</th>
                              <th>Tables (Dynamic prj_*)</th>
                              <th>Map Files</th>
                              <th>Frame Image BLOBs</th>
                              <th>Verifications</th>
                            </tr>
                          </thead>
                          <tbody>
                            {sq.session_dbs.top_dbs.map((sdb) => (
                              <tr key={sdb.name}>
                                <td className="mono">{sdb.name}</td>
                                <td className="mono">{sdb.size_mb.toLocaleString()} MB</td>
                                <td className="mono">{sdb.table_count} ({sdb.dynamic_project_tables} prj)</td>
                                <td className="mono">{sdb.map_files.toLocaleString()}</td>
                                <td className="mono">{sdb.frame_images.toLocaleString()}</td>
                                <td className="mono">{sdb.file_verification_runs.toLocaleString()}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}
                </section>
              )}

              {/* 3. PIXEL 8 PRO & PIXEL 10 PRO XL MOBILE UI PERSISTENCE & CAPABILITIES */}
              {(activeTab === 'overview' || activeTab === 'devices') && p8 && p10 && (
                <section className="arch-section" data-testid="arch-devices-section">
                  <div className="arch-section-hdr">
                    <Smartphone size={14} />
                    <span>Mobile Interfaces: Persisted On-Device UI Data &amp; Capabilities (Pixel 8 Pro vs. Pixel 10 Pro XL)</span>
                  </div>
                  <div className="arch-two-col">
                    {[p8, p10].map((dev) => {
                      const isP10 = dev.device_key === 'pixel_10';
                      const prefs = dev.persisted_ui_data;
                      return (
                        <div key={dev.device_key} className={`arch-card ${isP10 ? 'accent-violet' : 'accent-cyan'}`} data-testid={`arch-device-card-${dev.device_key}`}>
                          <div className="arch-card-hdr">
                            <div className="arch-card-title">
                              {isP10 ? <Tablet size={14} /> : <Smartphone size={14} />}
                              <span>{dev.display_name}</span>
                              <span className="arch-codename">({dev.codename})</span>
                            </div>
                            <span className={`arch-badge ${dev.connected ? (isP10 ? 'violet' : 'emerald') : 'muted'}`}>
                              {dev.connected ? 'ONLINE' : 'OFFLINE'}
                            </span>
                          </div>

                          <div className="arch-role-pill">{dev.role_badge} — {dev.role}</div>

                          <div className="arch-kv-grid">
                            <div><span className="arch-k">ADB Serial</span><span className="arch-v mono">{dev.serial || 'Not attached'}</span></div>
                            <div><span className="arch-k">Android OS</span><span className="arch-v">{dev.android_version ? `Android ${dev.android_version}` : '—'}</span></div>
                            <div><span className="arch-k">Active Displays</span><span className="arch-v">{dev.active_displays.length > 0 ? dev.active_displays.map((d) => `${d.width}x${d.height}`).join(' + ') : '—'}</span></div>
                            <div><span className="arch-k">Running Services</span><span className="arch-v mono">{dev.running_services.length > 0 ? dev.running_services.join(', ') : 'None foreground'}</span></div>
                          </div>

                          <div className="arch-subbox">
                            <div className="arch-subbox-hdr">
                              <span>Persisted Mobile UI Data ({formatBytes(prefs.total_prefs_bytes)})</span>
                              <span className="mono">{prefs.store_engine}</span>
                            </div>
                            <div className="arch-kv-grid compact">
                              <div><span className="arch-k">rehydrate_monitor_prefs.xml</span><span className="arch-v mono">{formatBytes(prefs.monitor_prefs_bytes)}</span></div>
                              <div><span className="arch-k">rehydrate_prefs.xml</span><span className="arch-v mono">{formatBytes(prefs.legacy_prefs_bytes)}</span></div>
                              <div><span className="arch-k">Cached Alerts / Dismissed / Escalated</span><span className="arch-v mono">{prefs.cached_notifications_count} / {prefs.dismissed_alerts_count} / {prefs.escalated_alerts_count}</span></div>
                              <div><span className="arch-k">Backend Endpoint</span><span className="arch-v mono">{prefs.discovered_backend_url || prefs.legacy_server_host || '—'}</span></div>
                            </div>
                            {prefs.cached_snapshot_summary && (
                              <div className="arch-snapshot-chip">
                                <strong>Cached Broadcast Snapshot:</strong> {prefs.cached_snapshot_summary}
                              </div>
                            )}
                            {prefs.keys_present.length > 0 && (
                              <div className="arch-key-chips">
                                {prefs.keys_present.map((k) => (
                                  <span key={k} className="arch-key-chip">{k}</span>
                                ))}
                              </div>
                            )}
                          </div>

                          <div className="arch-cap-list-wrap">
                            <div className="arch-cap-hdr">Interface Capabilities</div>
                            <ul className="arch-cap-list">
                              {dev.capabilities.map((cap, idx) => (
                                <li key={idx}>{cap}</li>
                              ))}
                            </ul>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </section>
              )}

              {/* 4. INTERFACE CAPABILITIES MATRIX (All 4 Interfaces) */}
              {(activeTab === 'overview' || activeTab === 'capabilities') && (
                <section className="arch-section" data-testid="arch-capabilities-section">
                  <div className="arch-section-hdr">
                    <ShieldCheck size={14} />
                    <span>Interface Capabilities &amp; Persistence Summary Matrix</span>
                  </div>
                  <div className="arch-mini-table-wrap">
                    <table className="arch-cap-table">
                      <thead>
                        <tr>
                          <th>Interface</th>
                          <th>Role &amp; Authority</th>
                          <th>Persisted Data</th>
                          <th>Transport</th>
                          <th>Key Capabilities</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.interfaces.map((iface) => (
                          <tr key={iface.id}>
                            <td>
                              <div className="arch-iface-name">{iface.name}</div>
                              <div className="arch-iface-plat">{iface.platform}</div>
                            </td>
                            <td>
                              <div className="arch-iface-role">{iface.role}</div>
                              <div className="arch-iface-auth">{iface.authority}</div>
                            </td>
                            <td className="arch-iface-data">
                              {iface.id === 'web_ui'
                                ? `${iface.persisted_data} (Live browser: ${browserStats.keyCount} keys · ${formatBytes(browserStats.totalBytes)})`
                                : iface.persisted_data}
                            </td>
                            <td className="mono arch-iface-transport">{iface.transport}</td>
                            <td>
                              <ul className="arch-cap-list compact">
                                {iface.capabilities.map((c, idx) => (
                                  <li key={idx}>{c}</li>
                                ))}
                              </ul>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              )}
            </>
          ) : null}
        </div>

        {/* Sticky Footer with "Don't show on startup" Checkbox */}
        <div className="arch-dash-footer">
          <label className="arch-startup-checkbox-label" data-testid="arch-dashboard-dont-show-label">
            <input
              type="checkbox"
              data-testid="arch-dashboard-dont-show-checkbox"
              checked={hideOnStartup}
              onChange={(e) => onChangeHideOnStartup(e.target.checked)}
            />
            <span>Don&apos;t show this architecture dashboard on startup</span>
            <span className="arch-startup-hint">(Reopen anytime from the top navbar &ldquo;Arch&rdquo; button)</span>
          </label>

          <button
            type="button"
            className="arch-primary-btn"
            data-testid="arch-dashboard-continue-btn"
            onClick={onClose}
          >
            <span>Continue to Studio</span>
            <ArrowRight size={14} />
          </button>
        </div>
      </div>
    </div>
  );
};
