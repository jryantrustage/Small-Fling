import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  Monitor, Shield, ShieldAlert, ShieldCheck, Lock, Unlock, AlertTriangle,
  RefreshCw, Check, Loader2, X, Laptop, Smartphone, Eye, EyeOff, Sliders,
  Key, Cpu, Zap, Activity, Clock, Layers, Keyboard, CheckCircle2, Copy, Trash2,
  Maximize2, ArrowDownCircle, FileText, Layout
} from 'lucide-react';
import type {
  ConnectedDisplay, KioskTelemetry, DeviceInfoData, AlignmentData,
  TokenStats, LiveViewMeta, ProcessAttributeItem
} from '../types';
import type { TelemetryData, TelemetryEvent } from '../TelemetryToaster';
import { useAgoTimer } from '../hooks/useAgoTimer';
import { LiveResponsiveViewport } from './LiveResponsiveViewport';
import { StructuredLogEntry } from './StructuredLogEntry';
import { WindowControls } from './common/WindowControls';

export interface DeviceStudioDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  apiBase: string;
  initialTab?: 'kiosk' | 'device' | 'processes' | 'telemetry';
  deviceInfo: DeviceInfoData | null;
  deviceModel: 'pixel_8' | 'pixel_10';
  onSelectDevice: (model: 'pixel_8' | 'pixel_10') => void;
  onSelectSerial?: (serial: string) => void;
  onConnectAdbIp: (ip?: string, model?: 'pixel_8' | 'pixel_10') => Promise<void> | void;
  isConnectingIp: boolean;
  connectStatusMsg: string;
  onPairAdb?: (target: string, code: string, model?: 'pixel_8' | 'pixel_10') => Promise<void> | void;
  isPairing?: boolean;
  pairStatusMsg?: string;
  pixel8Ip: string;
  setPixel8Ip: (ip: string) => void;
  pixel10Ip: string;
  setPixel10Ip: (ip: string) => void;
  alignmentData: AlignmentData;
  onTriggerAlignmentCheck: () => void;
  onOpenAlignmentModal: () => void;
  liveMode: 'desktop' | 'phone';
  onSwitchLiveMode: (mode: 'desktop' | 'phone') => void;
  streamKey: number;
  onRefreshStream: () => void;
  showBoundingBoxes: boolean;
  onToggleBoundingBoxes: () => void;
  onCloseKeyboard: () => Promise<void> | void;
  isClosingKeyboard: boolean;
  telemetry: TelemetryData;
  tokenStats: TokenStats;
  documentSummary: {
    total_lines: number;
    min_line: number;
    max_line: number;
    total_frames: number;
    issue_count: number;
    verified_overlap_lines: number;
  };
  wsConnected: boolean;
  latencyMs: number;
  eventsLog: TelemetryEvent[];
  onClearEvents: () => void;
  onShowToast?: (type: 'success' | 'error' | 'info', message: string) => void;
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
  isIntegrated?: boolean;
  isMinimized?: boolean;
  onToggleMinimize?: () => void;
  isMaximized?: boolean;
  onToggleMaximize?: () => void;
  desktopModeEnabled?: boolean;
  onToggleDesktopMode?: (enable: boolean) => void;
  desktopKeyboardProhibited?: boolean;
  onToggleProhibitKeyboard?: (prohibit?: boolean) => void;
  desktopVerification?: any;
  onVerifyDesktopMode?: () => void;
  disableDeviceFallback?: boolean;
  disabledDevices?: string[];
  onToggleDisableFallback?: (disable: boolean) => void;
  onToggleDisableDeviceModel?: (model: 'pixel_8' | 'pixel_10', disable?: boolean) => void;
}

export const DeviceStudioDrawer: React.FC<DeviceStudioDrawerProps> = ({
  isOpen,
  onClose,
  apiBase,
  initialTab = 'kiosk',
  deviceInfo,
  deviceModel,
  onSelectDevice,
  onSelectSerial,
  onConnectAdbIp,
  isConnectingIp,
  connectStatusMsg,
  onPairAdb,
  isPairing = false,
  pairStatusMsg = '',
  pixel8Ip,
  setPixel8Ip,
  pixel10Ip,
  setPixel10Ip,
  alignmentData,
  onTriggerAlignmentCheck,
  onOpenAlignmentModal,
  liveMode,
  onSwitchLiveMode,
  streamKey,
  onRefreshStream,
  showBoundingBoxes,
  onToggleBoundingBoxes,
  onCloseKeyboard,
  isClosingKeyboard,
  telemetry,
  tokenStats,
  documentSummary,
  wsConnected,
  latencyMs,
  eventsLog,
  onClearEvents,
  onShowToast,
  projectInitProgress,
  onDismissInitProgress,
  isIntegrated = false,
  isMinimized = false,
  onToggleMinimize,
  isMaximized: controlledMaximized,
  onToggleMaximize,
  desktopModeEnabled = true,
  onToggleDesktopMode,
  desktopKeyboardProhibited = true,
  onToggleProhibitKeyboard,
  desktopVerification,
  onVerifyDesktopMode,
  disableDeviceFallback,
  disabledDevices,
  onToggleDisableFallback,
  onToggleDisableDeviceModel,
}) => {
  // Tabs
  const [activeTab, setActiveTab] = useState<'kiosk' | 'device' | 'processes' | 'telemetry'>(initialTab);
  useEffect(() => {
    if (isOpen && initialTab) {
      setActiveTab(initialTab);
    }
  }, [isOpen, initialTab]);

  // Window state
  const [internalMaximized, setInternalMaximized] = useState(false);
  const isMaximized = controlledMaximized !== undefined ? controlledMaximized : internalMaximized;
  const toggleMaximize = onToggleMaximize || (() => setInternalMaximized(p => !p));
  const [viewportSize, setViewportSize] = useState<'sm' | 'md' | 'lg' | 'fit' | 'full'>('fit');
  const [showAiAreasStrip, setShowAiAreasStrip] = useState(false);

  // Kiosk state
  const [kioskLoading, setKioskLoading] = useState(false);
  const [kioskTelemetry, setKioskTelemetry] = useState<KioskTelemetry | null>(null);
  const [displays, setDisplays] = useState<ConnectedDisplay[]>([]);
  const [selectedDisplayId, setSelectedDisplayId] = useState<number>(4);
  const [targetPackage, setTargetPackage] = useState('com.microsoft.teams');
  const [targetType, setTargetType] = useState<'auto' | 'markdown_viewer' | 'teams_app'>('markdown_viewer');
  const [kioskMode, setKioskMode] = useState<'freeform' | 'mirrored' | 'kiosk'>('kiosk');
  const [suppressHotkeys, setSuppressHotkeys] = useState(true);
  const [disableStatusBar, setDisableStatusBar] = useState(true);
  const [preventSleep, setPreventSleep] = useState(true);
  const [showConfirmLockModal, setShowConfirmLockModal] = useState(false);
  const [showEmergencyModal, setShowEmergencyModal] = useState(false);
  const [adminPin, setAdminPin] = useState('');
  const [isLocking, setIsLocking] = useState(false);
  const [isReleasing, setIsReleasing] = useState(false);
  const [isProvisioning, setIsProvisioning] = useState(false);
  const [provisionMessage, setProvisionMessage] = useState<string | null>(null);
  const [lastActionLatencyMs, setLastActionLatencyMs] = useState<number | null>(null);
  const [isRefreshingViewport, setIsRefreshingViewport] = useState(false);

  // Device & ADB Configuration State
  const [activeConfigureDevice, setActiveConfigureDevice] = useState<'pixel_8' | 'pixel_10' | null>(null);
  const [deviceConfigTab, setDeviceConfigTab] = useState<'connect' | 'pair'>('connect');
  const [connectIpInput, setConnectIpInput] = useState('');
  const [pairIpInput, setPairIpInput] = useState('');
  const [pairCodeInput, setPairCodeInput] = useState('');
  const [isScanningMdns, setIsScanningMdns] = useState(false);
  const [mdnsInfo, setMdnsInfo] = useState<{
    pixel_8_connect_address?: string | null;
    pixel_8_pairing_address?: string | null;
    pixel_10_connect_address?: string | null;
    pixel_10_pairing_address?: string | null;
  } | null>(null);

  const refreshMdnsPorts = useCallback(async (targetDev?: 'pixel_8' | 'pixel_10') => {
    setIsScanningMdns(true);
    try {
      const res = await fetch(`${apiBase}/api/device/mdns-discovery`);
      if (res.ok) {
        const d = await res.json();
        setMdnsInfo(d);
        const dev = targetDev || activeConfigureDevice;
        if (dev === 'pixel_8') {
          if (d.pixel_8_connect_address) {
            setConnectIpInput(d.pixel_8_connect_address);
            setPixel8Ip(d.pixel_8_connect_address);
          }
          if (d.pixel_8_pairing_address) {
            setPairIpInput(d.pixel_8_pairing_address);
          }
        } else if (dev === 'pixel_10') {
          if (d.pixel_10_connect_address) {
            setConnectIpInput(d.pixel_10_connect_address);
            setPixel10Ip(d.pixel_10_connect_address);
          }
          if (d.pixel_10_pairing_address) {
            setPairIpInput(d.pixel_10_pairing_address);
          }
        }
      }
    } catch {} finally {
      setIsScanningMdns(false);
    }
  }, [apiBase, activeConfigureDevice, setPixel8Ip, setPixel10Ip]);

  // Automatically sync live mDNS pairing/connect ports into inputs when open
  useEffect(() => {
    if (!activeConfigureDevice) return;
    const p8Pair = mdnsInfo?.pixel_8_pairing_address || deviceInfo?.pixel_8_pairing_address;
    const p8Conn = mdnsInfo?.pixel_8_connect_address || deviceInfo?.pixel_8_address;
    const p10Pair = mdnsInfo?.pixel_10_pairing_address || deviceInfo?.pixel_10_pairing_address;
    const p10Conn = mdnsInfo?.pixel_10_connect_address || deviceInfo?.pixel_10_address;

    if (activeConfigureDevice === 'pixel_8') {
      if (p8Pair) setPairIpInput(p8Pair);
      if (p8Conn && !p8Conn.endsWith(':5555')) setConnectIpInput(p8Conn);
    } else if (activeConfigureDevice === 'pixel_10') {
      if (p10Pair) setPairIpInput(p10Pair);
      if (p10Conn && !p10Conn.endsWith(':5555')) setConnectIpInput(p10Conn);
    }
  }, [
    activeConfigureDevice,
    mdnsInfo?.pixel_8_pairing_address,
    mdnsInfo?.pixel_8_connect_address,
    mdnsInfo?.pixel_10_pairing_address,
    mdnsInfo?.pixel_10_connect_address,
    deviceInfo?.pixel_8_pairing_address,
    deviceInfo?.pixel_8_address,
    deviceInfo?.pixel_10_pairing_address,
    deviceInfo?.pixel_10_address,
  ]);

  // Clear local pairing code input only when pairing genuinely succeeds
  useEffect(() => {
    if (pairStatusMsg && pairStatusMsg.trim().startsWith('✔')) {
      setPairCodeInput('');
    }
  }, [pairStatusMsg]);

  // Live Metadata & Process Telemetry
  const [meta, setMeta] = useState<LiveViewMeta | null>(null);
  const [metaLoading, setMetaLoading] = useState(false);
  const { secondsAgo: streamSecondsAgo, resetTimer: resetStreamTimer } = useAgoTimer(streamKey);

  // Telemetry log snapshot copy feedback
  const [copiedSnapshot, setCopiedSnapshot] = useState(false);
  const logEndRef = useRef<HTMLDivElement>(null);

  const activeSerial = deviceInfo?.active_serial;

  // Fetch Kiosk Status
  const fetchKioskStatus = useCallback(async () => {
    try {
      setKioskLoading(true);
      const res = await fetch(`${apiBase}/api/device/kiosk/status${activeSerial ? `?serial=${encodeURIComponent(activeSerial)}` : ''}`);
      if (res.ok) {
        const d: KioskTelemetry = await res.json();
        setKioskTelemetry(d);
        if (d.displays?.length) {
          setDisplays(d.displays);
          const ext = d.displays.find(x => x.isExternal);
          setSelectedDisplayId(ext ? ext.displayId : d.displays[0].displayId);
        }
        if (d.kiosk_mode) setKioskMode(d.kiosk_mode);
        if (d.locked_package) setTargetPackage(d.locked_package);
        if (d.peripheral_restrictions) {
          setSuppressHotkeys(d.peripheral_restrictions.suppress_hotkeys ?? true);
          setDisableStatusBar(d.peripheral_restrictions.disable_status_bar ?? true);
          setPreventSleep(d.peripheral_restrictions.prevent_sleep ?? true);
        }
      }
    } catch (e) {
      console.error('Failed to fetch kiosk status:', e);
    } finally {
      setKioskLoading(false);
    }
  }, [apiBase, activeSerial]);

  // Fetch Live Meta & Processes
  const fetchLiveMeta = useCallback(async () => {
    try {
      setMetaLoading(true);
      const res = await fetch(`${apiBase}/api/device/live-meta?mode=${liveMode}&t=${Date.now()}`);
      if (res.ok) {
        setMeta(await res.json());
        resetStreamTimer();
      }
    } catch (e) {
      console.error('Failed to fetch live meta:', e);
    } finally {
      setMetaLoading(false);
    }
  }, [apiBase, liveMode, resetStreamTimer]);

  useEffect(() => {
    if (isOpen) {
      fetchKioskStatus();
      fetchLiveMeta();
    }
  }, [isOpen, streamKey, fetchKioskStatus, fetchLiveMeta]);

  // Auto-scroll log if telemetry tab is active and user has not scrolled up
  const studioLogContainerRef = useRef<HTMLDivElement>(null);
  const [isStudioUserScrolledUp, setIsStudioUserScrolledUp] = useState(false);

  const handleStudioLogScroll = () => {
    const el = studioLogContainerRef.current;
    if (!el) return;
    const isNearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 45;
    setIsStudioUserScrolledUp(!isNearBottom);
  };

  const scrollToStudioLatest = () => {
    setIsStudioUserScrolledUp(false);
    studioLogContainerRef.current?.scrollTo({ top: studioLogContainerRef.current.scrollHeight, behavior: 'smooth' });
  };

  useEffect(() => {
    if (isOpen && activeTab === 'telemetry' && !isStudioUserScrolledUp) {
      studioLogContainerRef.current?.scrollTo({ top: studioLogContainerRef.current.scrollHeight, behavior: 'smooth' });
    }
  }, [eventsLog, isOpen, activeTab, isStudioUserScrolledUp]);

  // Execute Lock
  const handleExecuteLock = async () => {
    setIsLocking(true);
    setShowConfirmLockModal(false);
    const start = performance.now();
    try {
      const res = await fetch(`${apiBase}/api/device/kiosk/lock`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          display_id: selectedDisplayId,
          package_id: targetPackage,
          target_type: targetType,
          mode: kioskMode,
          restrictions: {
            suppress_hotkeys: suppressHotkeys,
            disable_status_bar: disableStatusBar,
            prevent_sleep: preventSleep,
          },
          serial: activeSerial || null,
        }),
      });
      const elapsed = Math.round(performance.now() - start);
      setLastActionLatencyMs(elapsed);
      if (res.ok) {
        const d = await res.json();
        if (d.kiosk_state) setKioskTelemetry(d.kiosk_state);
        onShowToast?.('success', `Kiosk lock engaged on Display #${selectedDisplayId} in ${elapsed}ms ✔`);
        onRefreshStream();
      } else {
        const err = await res.json().catch(() => ({ detail: 'Failed to engage lock' }));
        onShowToast?.('error', `Failed to engage lock: ${err.detail || 'Unknown error'}`);
      }
    } catch (e: any) {
      onShowToast?.('error', `Error executing kiosk lock: ${e.message}`);
    } finally {
      setIsLocking(false);
      fetchKioskStatus();
    }
  };

  // Execute Release
  const handleExecuteRelease = async () => {
    setIsReleasing(true);
    setShowEmergencyModal(false);
    const start = performance.now();
    try {
      const res = await fetch(`${apiBase}/api/device/kiosk/release`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          admin_pin: adminPin || 'admin',
          serial: activeSerial || null,
        }),
      });
      const elapsed = Math.round(performance.now() - start);
      setLastActionLatencyMs(elapsed);
      if (res.ok) {
        const d = await res.json();
        if (d.kiosk_state) setKioskTelemetry(d.kiosk_state);
        setAdminPin('');
        onShowToast?.('success', `Kiosk lock safely released in ${elapsed}ms ✔`);
        onRefreshStream();
      } else {
        const err = await res.json().catch(() => ({ detail: 'Failed to release lock' }));
        onShowToast?.('error', `Release error: ${err.detail}`);
      }
    } catch (e: any) {
      onShowToast?.('error', `Error releasing lock: ${e.message}`);
    } finally {
      setIsReleasing(false);
      fetchKioskStatus();
    }
  };

  // Provision Admin
  const handleProvisionAdmin = async () => {
    setIsProvisioning(true);
    setProvisionMessage(null);
    try {
      const res = await fetch(`${apiBase}/api/device/kiosk/provision-admin`, { method: 'POST' });
      if (res.ok) {
        const d = await res.json();
        setProvisionMessage(d.admin_output || 'Active Admin configured successfully');
        onShowToast?.('success', 'Kiosk Admin provisioning verified');
      }
    } catch (e: any) {
      setProvisionMessage(`Provisioning failed: ${e.message}`);
    } finally {
      setIsProvisioning(false);
      fetchKioskStatus();
    }
  };

  // Auto-Refresh Viewport
  const handleAutoRefreshViewport = async () => {
    setIsRefreshingViewport(true);
    try {
      const res = await fetch(`${apiBase}/api/device/kiosk/auto-refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ display_id: selectedDisplayId, serial: activeSerial || null }),
      });
      if (res.ok) {
        onShowToast?.('success', `Display #${selectedDisplayId} viewport auto-refreshed successfully ✔`);
        onRefreshStream();
      } else {
        const err = await res.json().catch(() => ({ detail: 'Auto-refresh error' }));
        onShowToast?.('error', `Failed to refresh viewport: ${err.detail || 'Unknown error'}`);
      }
    } catch (e: any) {
      onShowToast?.('error', `Error refreshing display viewport: ${e.message}`);
    } finally {
      setIsRefreshingViewport(false);
      fetchKioskStatus();
    }
  };

  const handleCopySnapshot = () => {
    navigator.clipboard.writeText(
      JSON.stringify(
        {
          timestamp: new Date().toISOString(),
          kioskTelemetry,
          telemetry,
          tokenStats,
          documentSummary,
          latencyMs,
          wsConnected,
          deviceModel,
          recentEvents: eventsLog.slice(-15),
        },
        null,
        2
      )
    );
    setCopiedSnapshot(true);
    setTimeout(() => setCopiedSnapshot(false), 2000);
  };

  if (!isOpen) return null;

  // Determine availability
  const isP8Available = Boolean(
    deviceInfo?.pixel_8_available ??
    deviceInfo?.devices?.some(d => d.displayName === 'Pixel 8' || d.model.toLowerCase().includes('pixel_8') || (pixel8Ip && d.serial === pixel8Ip))
  );
  const isP10Available = Boolean(
    deviceInfo?.pixel_10_available ??
    deviceInfo?.devices?.some(d => d.displayName === 'Pixel 10' || d.model.toLowerCase().includes('pixel_10') || (pixel10Ip && d.serial === pixel10Ip))
  );

  const isLocked = kioskTelemetry?.lock_status === 'PINNED' || kioskTelemetry?.lock_status === 'LOCKED_TASK_EXTERNAL';
  const lockBadge = kioskTelemetry?.lock_status === 'LOCKED_TASK_EXTERNAL'
    ? { label: 'COSU DEVICE OWNER LOCK', color: 'var(--color-primary)', bg: 'var(--color-primary-soft)' }
    : kioskTelemetry?.lock_status === 'PINNED'
    ? { label: 'PINNED LOCK TASK (ACTIVE)', color: 'var(--color-cyan)', bg: 'var(--color-cyan-soft)' }
    : { label: 'STANDARD FREEFORM (UNLOCKED)', color: 'var(--text-muted)', bg: 'var(--bg-subtle)' };

  // Gutter stats from meta or fallback to alignmentData
  const gutterStats = meta?.gutter_stats || {
    first_line_number: alignmentData?.first_line_number || 0,
    last_line_number: alignmentData?.last_line_number || 0,
    visible_lines: (alignmentData?.last_line_number && alignmentData?.first_line_number) ? (alignmentData.last_line_number - alignmentData.first_line_number + 1) : 0,
    alignment_status: alignmentData?.status || 'pending',
    is_aligned: alignmentData?.is_aligned || false,
    file_name: alignmentData?.file_name || 'Matrix_main_26-09-17-8-19am.md',
    dark_mode: alignmentData?.boxes?.dark_mode?.passed ?? true,
    edit_mode: alignmentData?.boxes?.edit_mode?.passed ?? true,
  };

  const procs: ProcessAttributeItem[] = meta?.processes?.running_processes || [];
  const focusedApp = meta?.processes?.focused_app || meta?.processes?.focused_window || '';

  // Telemetry Progress
  const targetLines = telemetry.target_total_lines || 0;
  const currentBottom = telemetry.current_bottom_line || documentSummary.max_line || 0;
  const captureProgressPercent = targetLines > 0 ? Math.min(100, Math.max(0, Math.round((currentBottom / targetLines) * 100))) : 0;
  const totalTokens = tokenStats.total_tokens + (tokenStats.mobile_tokens?.total_tokens || 0);

  if (isMinimized) {
    return (
      <div className="device-studio-minimized-bar" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '8px 14px', background: '#161b22', border: '1px solid #1f6feb', borderRadius: '8px', margin: isIntegrated ? '0 20px 12px 20px' : '0' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <Shield size={14} color="#00ff9d" />
          <span style={{ fontSize: '11px', fontWeight: 800, color: '#f0f6fc' }}>DEVICE & KIOSK STUDIO</span>
          <span style={{ fontSize: '10px', color: '#8b949e' }}>({deviceModel === 'pixel_8' ? 'Pixel 8' : 'Pixel 10'} · {isLocked ? 'Locked' : 'Unlocked'})</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
          <button type="button" className="btn btn-sm btn-outline" onClick={onToggleMinimize} style={{ fontSize: '10.5px', padding: '2px 8px' }}>
            <Maximize2 size={11} style={{ marginRight: '4px' }} /> Restore Studio
          </button>
          <button type="button" className="win-btn win-btn-close" onClick={onClose} title="Close Studio">
            <X size={13} />
          </button>
        </div>
      </div>
    );
  }

  return (
    <>
      {!isIntegrated && <div className="device-studio-drawer-overlay" onClick={onClose} />}
      <div className={`device-studio-drawer ${isIntegrated ? 'integrated' : ''} ${isMaximized ? 'maximized' : ''}`}>
        {/* Top Header */}
        <div className="device-studio-header">
          {/* Row 1: Title & Sticky Window Actions */}
          <div className="studio-header-top-row">
            <div className="studio-header-title-group">
              <div className="studio-icon-badge">
                <Shield size={16} color="#00ff9d" />
              </div>
              <div className="studio-title-text-wrap">
                <div className="studio-title-row">
                  <h3>DEVICE & KIOSK STUDIO</h3>
                  <span className="studio-version-tag">HARDWARE & TELEMETRY</span>
                </div>
                {!isIntegrated && <p>Desktop Isolation, Live Viewport, Gutter Alignment & Hardware Control</p>}
              </div>
            </div>

            <div className="studio-header-window-actions" style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <div className="live-refreshed-badge">
                <span className="dot" />
                <span>{streamSecondsAgo <= 1 ? 'LIVE' : `${streamSecondsAgo}s ago`}</span>
              </div>
              <WindowControls
                windowName="Device Studio"
                onMinimize={onToggleMinimize}
                isMinimized={isMinimized}
                onMaximize={toggleMaximize}
                isMaximized={isMaximized}
                onClose={onClose}
              >
                <button
                  type="button"
                  className="win-btn"
                  onClick={() => { onRefreshStream(); fetchKioskStatus(); fetchLiveMeta(); }}
                  title="Refresh Stream & Telemetry"
                  disabled={kioskLoading || metaLoading}
                  style={{ width: '22px', height: '22px' }}
                >
                  <RefreshCw size={11} className={kioskLoading || metaLoading ? 'spin' : ''} />
                </button>
              </WindowControls>
            </div>
          </div>

          {/* Row 2: Center Quick Bar (Wraps cleanly without pushing or overlapping window actions) */}
          <div className="studio-header-center-bar">
            {/* Quick Device Indicator */}
            <button
              type="button"
              className={`studio-quick-pill ${deviceModel === 'pixel_8' ? (isP8Available ? 'online' : 'offline') : (isP10Available ? 'online' : 'offline')}`}
              onClick={() => setActiveTab('device')}
              title="Click to manage target device"
            >
              <Smartphone size={12} />
              <span>{deviceModel === 'pixel_8' ? 'PIXEL 8 (49L)' : 'PIXEL 10 (49L)'}</span>
              <span className="status-dot-mini" />
            </button>

            {/* Quick Live Mode & Hardware Display Switcher */}
            <div className="studio-mode-pill-group">
              <button
                type="button"
                className={`studio-mode-btn ${liveMode === 'desktop' ? 'active' : ''}`}
                onClick={() => {
                  onSwitchLiveMode('desktop');
                  onRefreshStream();
                }}
                title="Desktop Mode: Viewport on external monitor (1080p landscape)"
              >
                <Monitor size={11} />
                <span>DESKTOP</span>
              </button>
              <button
                type="button"
                className={`studio-mode-btn ${liveMode === 'phone' ? 'active' : ''}`}
                onClick={() => {
                  onSwitchLiveMode('phone');
                  onRefreshStream();
                }}
                title="Phone Screen Mode: Viewport on phone screen (portrait mirror)"
              >
                <Smartphone size={11} />
                <span>PHONE</span>
              </button>
            </div>

            {/* Quick Kiosk Status Pill */}
            <button
              type="button"
              className="studio-quick-kiosk-pill"
              style={{ background: lockBadge.bg, color: lockBadge.color }}
              onClick={() => setActiveTab('kiosk')}
              title="Click to manage kiosk lock"
            >
              {isLocked ? <Lock size={12} /> : <Unlock size={12} />}
              <span>{isLocked ? 'LOCKED TASK' : 'UNLOCKED'}</span>
            </button>

            {/* Auto-Fix Viewport Quick Action */}
            <button
              type="button"
              className="btn btn-sm btn-outline studio-quick-action-btn"
              onClick={handleAutoRefreshViewport}
              disabled={isRefreshingViewport}
              title="Fix shrunk WebView viewport on external desktop display"
            >
              <RefreshCw size={11} className={isRefreshingViewport ? 'spin' : ''} />
              <span>AUTO-FIX VIEWPORT</span>
            </button>
          </div>
        </div>

        {/* Main Body: Split View */}
        <div className="device-studio-split-body">
          {/* Left Column: Live Visual Viewport & Gutter Alignment */}
          <div className="device-studio-left-pane">
            <div className="studio-viewport-card">
              {/* Viewport Toolbar */}
              <div className="studio-viewport-toolbar">
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span className="studio-toolbar-label">
                    {liveMode === 'desktop' ? 'EXTERNAL DESKTOP VIEWPORT' : 'PHONE SCREEN MIRROR'}
                  </span>
                  <span className="studio-toolbar-sub">
                    Display #{selectedDisplayId} • {liveMode === 'desktop' ? '1920×1080 @ 60Hz' : 'Phone Mode'}
                  </span>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  {liveMode === 'desktop' && (
                    <>
                      <button
                        type="button"
                        className={`live-ai-boxes-btn ${showBoundingBoxes ? 'active' : ''}`}
                        onClick={onToggleBoundingBoxes}
                        title="Toggle Content Framing overlay"
                      >
                        {showBoundingBoxes ? <Eye size={11} /> : <EyeOff size={11} />}
                        <span>FRAMING</span>
                      </button>
                      {alignmentData.boxes && (
                        <button
                          type="button"
                          className={`ui-icon-btn ${showAiAreasStrip ? 'active' : ''}`}
                          onClick={() => setShowAiAreasStrip(p => !p)}
                          title="Toggle AI Verification Area Chips"
                        >
                          <span>Areas ({Object.values(alignmentData.boxes).filter(b => b.passed !== false).length}/{Object.keys(alignmentData.boxes).length})</span>
                        </button>
                      )}
                    </>
                  )}

                  <div className="live-size-pill-group">
                    {(['sm', 'md', 'lg', 'fit', 'full'] as const).map(s => (
                      <button
                        key={s}
                        type="button"
                        className={`live-size-btn ${viewportSize === s ? 'active' : ''}`}
                        onClick={() => setViewportSize(s)}
                      >
                        {s.toUpperCase()}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* AI Areas Diagnostic Strip (collapsible) */}
              {liveMode === 'desktop' && showAiAreasStrip && (
                <div className="alignment-diagnostics-strip">
                  <span
                    style={{ fontSize: '10px', color: 'var(--text-muted)', fontWeight: 700, letterSpacing: '0.4px', cursor: 'pointer' }}
                    onClick={onOpenAlignmentModal}
                  >
                    AREAS:
                  </span>
                  {alignmentData.boxes && Object.entries(alignmentData.boxes).map(([key, b]) => {
                    const isPassed = b.passed !== false;
                    const label = key === 'first_line'
                      ? `Ln ${b.line_number || alignmentData.first_line_number || '?'} (Top)`
                      : key === 'last_line'
                      ? `Ln ${b.line_number || alignmentData.last_line_number || '?'} (Bottom)`
                      : key === 'file_name'
                      ? b.text || 'Filename'
                      : key === 'teams_logo'
                      ? b.text || 'Teams Logo'
                      : key === 'edit_mode'
                      ? 'Edit Mode'
                      : key === 'dark_mode'
                      ? 'Dark Mode'
                      : b.name;
                    return (
                      <div
                        key={key}
                        className={`alignment-chip ${isPassed ? 'passed' : 'failed'}`}
                        onClick={onOpenAlignmentModal}
                        style={{ cursor: 'pointer' }}
                        title="Click to view detailed alignment diagnostics"
                      >
                        <span style={{ color: b.hex || (isPassed ? 'var(--color-primary)' : 'var(--color-danger)') }}>●</span>
                        <span>{label}</span>
                        {!isPassed && <span style={{ fontSize: '9px', fontWeight: 700, color: '#fca5a5', marginLeft: '2px' }}>FAIL</span>}
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Screen Feed Viewport */}
              <div className={`live-screen-viewport ${liveMode === 'phone' ? 'phone-mode' : ''} size-${viewportSize}`}>
                <LiveResponsiveViewport
                  streamUrl={`${apiBase}/api/device/stream?mode=${liveMode}&t=${streamKey}`}
                  fallbackUrl={`${apiBase}/api/device/screen?mode=${liveMode}&t=${streamKey}`}
                  liveMode={liveMode}
                  onSwitchLiveMode={onSwitchLiveMode}
                  alignmentData={alignmentData}
                  showBoundingBoxes={showBoundingBoxes}
                  deviceInfo={deviceInfo}
                  metaResolution={meta?.display?.resolution || alignmentData?.resolution}
                  onRefreshStream={onRefreshStream}
                />
              </div>

              {/* Collapsible Real-Time Gutter Stats & Viewport Alignment Bar */}
              <details className="ui-disclosure" style={{ margin: '6px 8px 8px' }}>
                <summary className="ui-disclosure-summary" style={{ padding: '6px 10px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                    <Layers size={12} color="var(--color-primary)" />
                    <span style={{ fontSize: '10.5px', fontWeight: 700, color: 'var(--text-main)' }}>
                      Gutter &amp; Alignment
                    </span>
                    <span className="ui-pill" style={{ fontSize: '9.5px' }}>
                      Ln {gutterStats.first_line_number || '—'} &rarr; {gutterStats.last_line_number || '—'} ({gutterStats.visible_lines || 0}L)
                    </span>
                    <span className={`ui-pill ${gutterStats.is_aligned ? 'ui-pill-primary' : 'ui-pill-danger'}`} style={{ fontSize: '9.5px' }}>
                      {gutterStats.is_aligned ? <CheckCircle2 size={10} /> : <AlertTriangle size={10} />}
                      {gutterStats.is_aligned ? 'Aligned' : 'Not Aligned'}
                    </span>
                  </div>
                  <button
                    type="button"
                    className="ui-icon-btn"
                    onClick={(e) => { e.preventDefault(); e.stopPropagation(); onTriggerAlignmentCheck(); }}
                  >
                    Verify
                  </button>
                </summary>
                <div className="ui-disclosure-body" style={{ padding: '8px 10px' }}>
                  <div className="live-meta-grid" style={{ gridTemplateColumns: 'repeat(4, 1fr)', gap: '6px' }}>
                    <div className="live-meta-stat-item gutter-top">
                      <span className="stat-label">TOP GUTTER</span>
                      <span className="stat-value gutter-green">Line #{gutterStats.first_line_number || '—'}</span>
                    </div>
                    <div className="live-meta-stat-item gutter-bottom">
                      <span className="stat-label">BOTTOM GUTTER</span>
                      <span className="stat-value gutter-red">Line #{gutterStats.last_line_number || '—'}</span>
                    </div>
                    <div className="live-meta-stat-item">
                      <span className="stat-label">SPAN</span>
                      <span className="stat-value">{gutterStats.visible_lines > 0 ? `${gutterStats.visible_lines} lines` : 'Awaiting OCR'}</span>
                    </div>
                    <div className="live-meta-stat-item">
                      <span className="stat-label">DOCUMENT</span>
                      <span className="stat-value mono-filename" style={{ fontSize: '10.5px' }}>{gutterStats.file_name || 'Markdown'}</span>
                    </div>
                  </div>
                  <div className="live-meta-pills-row" style={{ marginTop: '6px' }}>
                    <div className={`live-meta-pill ${gutterStats.dark_mode ? 'pill-passed' : 'pill-failed'}`}><span>Dark Mode</span><span className="pill-dot">●</span></div>
                    <div className={`live-meta-pill ${gutterStats.edit_mode ? 'pill-passed' : 'pill-failed'}`}><span>Edit Mode</span><span className="pill-dot">●</span></div>
                    <div className={`live-meta-pill ${gutterStats.first_line_number > 0 ? 'pill-passed' : 'pill-pending'}`}><span>Top Gutter</span><span className="pill-dot">●</span></div>
                    <div className={`live-meta-pill ${gutterStats.last_line_number > 0 ? 'pill-passed' : 'pill-pending'}`}><span>Bottom Gutter</span><span className="pill-dot">●</span></div>
                  </div>
                </div>
              </details>
            </div>
          </div>

          {/* Right Column: Interactive Tabs for Kiosk, Device, Processes & Telemetry */}
          <div className="device-studio-right-pane">
            {/* Tab Selector */}
            <div className="studio-tabs-bar">
              <button
                type="button"
                className={`studio-tab-nav-btn ${activeTab === 'kiosk' ? 'active' : ''}`}
                onClick={() => setActiveTab('kiosk')}
              >
                <Shield size={13} />
                <span>KIOSK LOCK</span>
              </button>
              <button
                type="button"
                className={`studio-tab-nav-btn ${activeTab === 'device' ? 'active' : ''}`}
                onClick={() => setActiveTab('device')}
              >
                <Smartphone size={13} />
                <span>TARGET DEVICE</span>
              </button>
              <button
                type="button"
                className={`studio-tab-nav-btn ${activeTab === 'processes' ? 'active' : ''}`}
                onClick={() => setActiveTab('processes')}
              >
                <Cpu size={13} />
                <span>PROCESSES</span>
              </button>
              <button
                type="button"
                className={`studio-tab-nav-btn ${activeTab === 'telemetry' ? 'active' : ''}`}
                onClick={() => setActiveTab('telemetry')}
              >
                <Activity size={13} />
                <span>TELEMETRY & LOGS</span>
              </button>
            </div>

            <div className="studio-tab-content-container">
              {/* TAB 1: KIOSK LOCKDOWN */}
              {activeTab === 'kiosk' && (
                <div className="studio-tab-pane">
                  {/* Status Banner */}
                  <div className="kiosk-status-card" style={{ borderColor: isLocked ? '#00ff9d' : '#30363d' }}>
                    <div className="kiosk-status-row">
                      <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                        <div className="kiosk-lock-indicator" style={{ background: lockBadge.bg, color: lockBadge.color }}>
                          {isLocked ? <Lock size={16} /> : <Unlock size={16} />}
                        </div>
                        <div>
                          <div className="kiosk-status-pill" style={{ background: lockBadge.bg, color: lockBadge.color }}>
                            <span className="dot" style={{ background: lockBadge.color }} />
                            {lockBadge.label}
                          </div>
                          <div className="kiosk-status-meta">
                            Target Display: <strong>#{selectedDisplayId}</strong> • App: <strong>{kioskTelemetry?.locked_package || targetPackage}</strong>
                          </div>
                        </div>
                      </div>
                      {lastActionLatencyMs !== null && (
                        <div className="kiosk-latency-badge" title="RPC roundtrip latency">
                          <Zap size={11} color="#e3b341" />
                          <span>{lastActionLatencyMs}ms</span>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Connected Displays */}
                  <div className="kiosk-section-card">
                    <div className="kiosk-section-header">
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <Monitor size={15} color="#58a6ff" />
                        <h4>CONNECTED DISPLAYS ({displays.length})</h4>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <button
                          type="button"
                          className="btn btn-sm btn-outline"
                          style={{
                            background: 'rgba(88, 166, 255, 0.15)',
                            color: '#58a6ff',
                            border: '1px solid rgba(88, 166, 255, 0.3)',
                            padding: '3px 8px',
                            fontSize: '11px',
                            borderRadius: '4px',
                            display: 'flex',
                            alignItems: 'center',
                            gap: '5px',
                            cursor: 'pointer',
                            fontWeight: 600
                          }}
                          onClick={handleAutoRefreshViewport}
                          disabled={isRefreshingViewport}
                          title="Fix shrunk WebView viewport on external desktop display"
                        >
                          <RefreshCw size={11} className={isRefreshingViewport ? 'spin' : ''} />
                          <span>AUTO-FIX VIEWPORT</span>
                        </button>
                        <span className="kiosk-section-tag">MULTI-DISPLAY PIPELINE</span>
                      </div>
                    </div>
                    <div className="kiosk-displays-list">
                      {displays.length > 0 ? displays.map((disp) => {
                        const isSelected = selectedDisplayId === disp.displayId;
                        return (
                          <div
                            key={disp.displayId}
                            className={`kiosk-display-item ${isSelected ? 'selected' : ''} ${disp.isExternal ? 'external' : 'internal'}`}
                            onClick={() => setSelectedDisplayId(disp.displayId)}
                          >
                            <div className="kiosk-disp-icon">
                              {disp.isExternal ? <Monitor size={18} /> : <Smartphone size={18} />}
                            </div>
                            <div className="kiosk-disp-info">
                              <div className="kiosk-disp-title">
                                <span className="kiosk-disp-name">{disp.name}</span>
                                <span className="kiosk-disp-badge">Display #{disp.displayId}</span>
                                {disp.isExternal && <span className="kiosk-disp-tag-ext">EXTERNAL DESKTOP</span>}
                              </div>
                              <div className="kiosk-disp-specs">
                                {disp.width} × {disp.height} @ {disp.refreshRate}Hz • {disp.category}
                              </div>
                            </div>
                            <div className="kiosk-disp-select-radio">
                              {isSelected && <Check size={14} color="#00ff9d" />}
                            </div>
                          </div>
                        );
                      }) : (
                        <div className="kiosk-empty-state">
                          <Loader2 size={16} className="spin" />
                          <span>Scanning connected monitors...</span>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Kiosk Mode Selector */}
                  <div className="kiosk-section-card">
                    <div className="kiosk-section-header">
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <Sliders size={15} color="#bc8cff" />
                        <h4>KIOSK MODE SELECTOR</h4>
                      </div>
                    </div>
                    <div className="kiosk-mode-grid">
                      {[
                        ['freeform', Laptop, 'Standard Freeform', 'Standard windowed desktop environment with resizable windows and full taskbar.'],
                        ['mirrored', Eye, 'Fullscreen Mirrored', 'Mirrors the phone screen to external monitor in fullscreen mode.'],
                        ['kiosk', ShieldCheck, 'Exclusive Kiosk', 'Locks target app onto external display. Intercepts Alt+Tab, Meta, and boundary clicks.'],
                      ].map(([m, Icon, title, desc]) => (
                        <button
                          key={m as string}
                          type="button"
                          className={`kiosk-mode-tile ${kioskMode === m ? 'active' : ''}`}
                          onClick={() => setKioskMode(m as any)}
                        >
                          <div className="mode-tile-header">
                            <Icon size={15} />
                            <span>{title as string}</span>
                          </div>
                          <p>{desc as string}</p>
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Target Application Package */}
                  <div className="kiosk-section-card">
                    <div className="kiosk-section-header">
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <Cpu size={15} color="#58a6ff" />
                        <h4>TARGET APPLICATION PACKAGE</h4>
                      </div>
                    </div>
                    <div className="kiosk-package-input-group">
                      <input
                        type="text"
                        className="kiosk-text-input"
                        placeholder="e.g. com.microsoft.teams"
                        value={targetPackage}
                        onChange={(e) => setTargetPackage(e.target.value)}
                      />
                      <div className="kiosk-package-pills">
                        {['com.microsoft.teams', 'com.matrixcapture.app'].map(pkg => (
                          <button
                            key={pkg}
                            type="button"
                            className={`kiosk-pkg-pill ${targetPackage === pkg ? 'active' : ''}`}
                            onClick={() => setTargetPackage(pkg)}
                          >
                            {pkg === 'com.microsoft.teams' ? 'Microsoft Teams' : 'MatrixCapture Kiosk'}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>

                  {/* Target Window & Activity Distinction */}
                  <div className="kiosk-section-card">
                    <div className="kiosk-section-header">
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <Layout size={15} color="#38bdf8" />
                        <h4>TARGET WINDOW & ACTIVITY</h4>
                      </div>
                      {kioskTelemetry?.locked_target_type && kioskTelemetry.locked_target_type !== 'none' && (
                        <span className="kiosk-section-tag" style={{ color: '#00ff9d', borderColor: 'rgba(0,255,157,0.3)' }}>
                          LOCKED: {kioskTelemetry.locked_target_type === 'markdown_viewer' ? 'MARKDOWN VIEWER' : kioskTelemetry.locked_target_type.toUpperCase()}
                        </span>
                      )}
                    </div>
                    <div className="kiosk-mode-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}>
                      {[
                        ['markdown_viewer', FileText, 'Markdown Viewer', `FilePreviewActivity ${kioskTelemetry?.markdown_viewer_task_id ? `(Task #${kioskTelemetry.markdown_viewer_task_id})` : ''} • Locks document editor & preview in place.`],
                        ['teams_app', Smartphone, 'Teams Main App', `PersonalFilesActivity ${kioskTelemetry?.teams_app_task_id ? `(Task #${kioskTelemetry.teams_app_task_id})` : ''} • Locks files list and channels window.`],
                        ['auto', Sliders, 'Auto-Detect', 'Prefers Markdown Viewer if open, otherwise locks the top Teams activity.']
                      ].map(([t, Icon, title, desc]) => (
                        <button
                          key={t as string}
                          type="button"
                          className={`kiosk-mode-tile ${targetType === t ? 'active' : ''}`}
                          onClick={() => setTargetType(t as any)}
                        >
                          <div className="mode-tile-header">
                            <Icon size={14} />
                            <span>{title as string}</span>
                          </div>
                          <p style={{ fontSize: '11px', marginTop: '4px', opacity: 0.85 }}>{desc as string}</p>
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Peripheral Restrictions */}
                  <div className="kiosk-section-card">
                    <div className="kiosk-section-header">
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <Key size={15} color="#f0883e" />
                        <h4>PERIPHERAL RESTRICTIONS</h4>
                      </div>
                    </div>
                    <div className="kiosk-restrictions-list">
                      {[
                        [suppressHotkeys, setSuppressHotkeys, 'Suppress Global OS Hotkeys', 'Swallow Alt+Tab, Meta / Super, Esc, and App Switch keys'],
                        [disableStatusBar, setDisableStatusBar, 'Disable Status Bar & Taskbar', 'Hide Android desktop taskbar and system navigation bars'],
                        [preventSleep, setPreventSleep, 'Prevent Sleep While Docked', 'Enforce FLAG_KEEP_SCREEN_ON during DisplayPort docking'],
                      ].map(([val, setVal, title, desc]: any) => (
                        <label key={title} className="kiosk-checkbox-label">
                          <input type="checkbox" checked={val} onChange={(e) => setVal(e.target.checked)} />
                          <div className="kiosk-checkbox-text">
                            <span className="kiosk-cb-title">{title}</span>
                            <span className="kiosk-cb-desc">{desc}</span>
                          </div>
                        </label>
                      ))}
                    </div>
                  </div>

                  {/* Security Context & DPC */}
                  <div className="kiosk-section-card">
                    <div className="kiosk-section-header">
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <ShieldAlert size={15} color="#e3b341" />
                        <h4>SECURITY CONTEXT & DPC</h4>
                      </div>
                    </div>
                    <div className="kiosk-security-details">
                      <div className="kiosk-sec-row">
                        <span>Active Device Admin:</span>
                        <span className={kioskTelemetry?.active_admin_active ? 'sec-status-good' : 'sec-status-warn'}>
                          {kioskTelemetry?.active_admin_active ? 'ENABLED (KioskAdminReceiver)' : 'NOT CONFIGURED'}
                        </span>
                      </div>
                      <div className="kiosk-sec-row">
                        <span>Device Owner (COSU):</span>
                        <span className={kioskTelemetry?.device_owner_active ? 'sec-status-good' : 'sec-status-info'}>
                          {kioskTelemetry?.device_owner_active ? 'ENABLED (Zero-Leakage DPC)' : 'Standard Pinned Lock Task Mode'}
                        </span>
                      </div>
                      {!kioskTelemetry?.active_admin_active && (
                        <button
                          type="button"
                          className="btn btn-outline"
                          style={{ width: '100%', marginTop: '8px', fontSize: '11px', height: '30px' }}
                          onClick={handleProvisionAdmin}
                          disabled={isProvisioning}
                        >
                          {isProvisioning ? <Loader2 size={12} className="spin" /> : 'Provision Active Admin via ADB'}
                        </button>
                      )}
                      {provisionMessage && <div className="kiosk-provision-msg">{provisionMessage}</div>}
                    </div>
                  </div>

                  {/* Primary CTA */}
                  <div className="kiosk-cta-container">
                    {!isLocked ? (
                      <button
                        type="button"
                        className="btn btn-primary kiosk-primary-btn"
                        onClick={() => setShowConfirmLockModal(true)}
                        disabled={isLocking}
                      >
                        {isLocking ? <Loader2 size={14} className="spin" /> : <Lock size={14} />}
                        <span>LOCK TO EXTERNAL DISPLAY #{selectedDisplayId}</span>
                      </button>
                    ) : (
                      <div style={{ display: 'flex', gap: '10px', width: '100%' }}>
                        <button
                          type="button"
                          className="btn btn-primary"
                          style={{ flex: 1, height: '40px', background: '#238636', borderColor: '#2ea043' }}
                          onClick={() => setShowConfirmLockModal(true)}
                          disabled={isLocking}
                        >
                          <RefreshCw size={13} />
                          <span>RE-SYNC LOCK</span>
                        </button>
                        <button
                          type="button"
                          className="btn btn-danger kiosk-emergency-btn"
                          onClick={() => setShowEmergencyModal(true)}
                          disabled={isReleasing}
                        >
                          {isReleasing ? <Loader2 size={14} className="spin" /> : <Unlock size={14} />}
                          <span>RELEASE LOCK</span>
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* TAB 2: TARGET DEVICE & WIRELESS ADB */}
              {activeTab === 'device' && (() => {
                const isFallbackDisabled = disableDeviceFallback ?? deviceInfo?.disable_device_fallback ?? true;
                const effectiveDisabledList = disabledDevices ?? deviceInfo?.disabled_devices ?? [];
                const isP8Disabled = effectiveDisabledList.includes('pixel_8');
                const isP10Disabled = effectiveDisabledList.includes('pixel_10');

                const handleFallbackToggle = async () => {
                  const nextVal = !isFallbackDisabled;
                  if (onToggleDisableFallback) {
                    onToggleDisableFallback(nextVal);
                    return;
                  }
                  try {
                    await fetch(`${apiBase}/api/device/fallback-policy`, {
                      method: 'POST',
                      headers: { 'Content-Type': 'application/json' },
                      body: JSON.stringify({ disable_device_fallback: nextVal }),
                    });
                  } catch {}
                };

                const handleDeviceDisableToggle = async (targetModel: 'pixel_8' | 'pixel_10', currentlyDisabled: boolean) => {
                  const nextDisabled = !currentlyDisabled;
                  if (onToggleDisableDeviceModel) {
                    onToggleDisableDeviceModel(targetModel, nextDisabled);
                    return;
                  }
                  try {
                    await fetch(`${apiBase}/api/device/fallback-policy`, {
                      method: 'POST',
                      headers: { 'Content-Type': 'application/json' },
                      body: JSON.stringify({ toggle_device_disabled: targetModel, disabled: nextDisabled }),
                    });
                  } catch {}
                };

                return (
                <div className="studio-tab-pane">
                  {/* Dedicated Device / Auto-Fallback Control Banner */}
                  <div style={{
                    background: isFallbackDisabled ? 'rgba(16, 185, 129, 0.1)' : 'rgba(245, 158, 11, 0.12)',
                    border: `1px solid ${isFallbackDisabled ? 'rgba(16, 185, 129, 0.4)' : 'rgba(245, 158, 11, 0.45)'}`,
                    borderRadius: '8px',
                    padding: '8px 10px',
                    marginBottom: '8px',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '6px'
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                        {isFallbackDisabled ? <Lock size={13} color="#00ff9d" /> : <Unlock size={13} color="#fbbf24" />}
                        <span style={{ fontSize: '11px', fontWeight: 800, color: isFallbackDisabled ? '#00ff9d' : '#fbbf24' }}>
                          {isFallbackDisabled ? 'DEDICATED DEVICE MODE (No Auto-Fallback)' : 'AUTO-FALLBACK ENABLED'}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={handleFallbackToggle}
                        style={{
                          padding: '3px 9px',
                          borderRadius: '5px',
                          fontSize: '10px',
                          fontWeight: 700,
                          cursor: 'pointer',
                          background: isFallbackDisabled ? '#059669' : '#1f2937',
                          border: `1px solid ${isFallbackDisabled ? '#10b981' : '#4b5563'}`,
                          color: '#fff'
                        }}
                        title="When enabled, Small-Fling is strictly dedicated to the selected device and will never switch to the fallback device"
                      >
                        {isFallbackDisabled ? 'Fallback: DISABLED ✔' : 'Disable Auto-Fallback'}
                      </button>
                    </div>
                    <div style={{ fontSize: '10px', color: '#94a3b8', lineHeight: 1.35 }}>
                      {isFallbackDisabled
                        ? `Small-Fling is strictly locked to ${deviceModel === 'pixel_8' ? 'Pixel 8' : 'Pixel 10'} and will never switch to ${deviceModel === 'pixel_8' ? 'Pixel 10' : 'Pixel 8'} while you develop another app on this laptop.`
                        : 'Small-Fling may fall back to another connected ADB device if the primary device disconnects.'}
                    </div>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0 2px' }}>
                    <div className="dropdown-section-title" style={{ padding: 0 }}>TARGET DEVICE</div>
                    <span style={{ fontSize: '9.5px', color: 'var(--text-muted)' }}>Click card to select & dedicate</span>
                  </div>

                  <div className="device-cards-grid">
                    {/* Pixel 8 Selection Card */}
                    {(() => {
                      const liveP8Connect = mdnsInfo?.pixel_8_connect_address || deviceInfo?.pixel_8_address || pixel8Ip;
                      const liveP8Pair = mdnsInfo?.pixel_8_pairing_address || deviceInfo?.pixel_8_pairing_address || null;
                      const displayP8Ip = (liveP8Connect && !liveP8Connect.endsWith(':5555')) ? liveP8Connect : (pixel8Ip || 'No IP configured');
                      const isPairSuccess = Boolean(pairStatusMsg && pairStatusMsg.trim().startsWith('✔'));
                      const isPairWarn = Boolean(pairStatusMsg && pairStatusMsg.trim().startsWith('⚠'));
                      const isConnectSuccess = Boolean(connectStatusMsg && connectStatusMsg.trim().startsWith('✔'));
                      const isUsingConnectPortForPair = Boolean(
                        pairIpInput &&
                        liveP8Connect &&
                        pairIpInput.trim() === liveP8Connect.trim() &&
                        (!liveP8Pair || liveP8Pair !== liveP8Connect)
                      );

                      return (
                        <div
                          className={`device-card ${deviceModel === 'pixel_8' ? 'selected' : ''} ${isP8Available && !isP8Disabled ? 'available' : 'unavailable'}`}
                          style={isP8Disabled ? { opacity: 0.62, borderStyle: 'dashed' } : undefined}
                          onClick={() => { if (!isP8Disabled) onSelectDevice('pixel_8'); }}
                        >
                          <div className="device-card-header" style={{ gap: '8px', alignItems: 'flex-start' }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0, flex: 1 }}>
                              <Smartphone size={15} style={{ flexShrink: 0 }} color={isP8Disabled ? '#64748b' : (isP8Available ? '#22c55e' : '#ef4444')} />
                              <div style={{ minWidth: 0, flex: 1 }}>
                                <div style={{ fontWeight: 700, fontSize: '12px', display: 'flex', alignItems: 'center', gap: '5px', flexWrap: 'wrap' }}>
                                  <span style={{ whiteSpace: 'nowrap' }}>PIXEL 8</span>
                                  <span style={{ fontSize: '10px', opacity: 0.8, whiteSpace: 'nowrap' }}>(49L)</span>
                                  {deviceModel === 'pixel_8' && isFallbackDisabled && (
                                    <span style={{ fontSize: '9px', background: 'rgba(0,255,157,0.16)', border: '1px solid rgba(0,255,157,0.45)', color: '#00ff9d', padding: '0px 5px', borderRadius: '3px', fontWeight: 800, whiteSpace: 'nowrap' }}>
                                      DEDICATED
                                    </span>
                                  )}
                                </div>
                                <div style={{ fontSize: '10.5px', opacity: 0.9, fontFamily: 'var(--font-mono)', display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap', marginTop: '2px' }}>
                                  <span>{displayP8Ip}</span>
                                  {liveP8Pair && (
                                    <span style={{ fontSize: '9px', padding: '0px 5px', borderRadius: '3px', background: 'rgba(163, 113, 247, 0.2)', border: '1px solid rgba(163, 113, 247, 0.45)', color: '#d2a8ff', whiteSpace: 'nowrap' }}>
                                      Pair Port: {liveP8Pair.split(':')[1]}
                                    </span>
                                  )}
                                </div>
                              </div>
                            </div>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexShrink: 0 }}>
                              {isP8Disabled ? (
                                <span className="device-status-badge unavailable" style={{ background: 'rgba(239, 68, 68, 0.16)', color: '#f87171', border: '1px solid rgba(239, 68, 68, 0.4)', whiteSpace: 'nowrap' }}>
                                  DISABLED
                                </span>
                              ) : (
                                <span className={`device-status-badge ${isP8Available ? 'available' : 'unavailable'}`} style={{ whiteSpace: 'nowrap' }}>
                                  <span className="status-dot-mini" />
                                  {isP8Available ? 'ONLINE' : 'NOT AVAILABLE'}
                                </span>
                              )}
                              <div
                                className={`device-select-checkbox ${deviceModel === 'pixel_8' && !isP8Disabled ? 'checked' : ''}`}
                                style={{ flexShrink: 0 }}
                                title={isP8Disabled ? 'Pixel 8 is disabled in Small-Fling' : (deviceModel === 'pixel_8' ? 'Selected / Dedicated Device' : 'Click to select Pixel 8')}
                              >
                                {deviceModel === 'pixel_8' && !isP8Disabled && <Check size={12} strokeWidth={3} />}
                              </div>
                            </div>
                          </div>

                          <div className="device-card-actions" onClick={e => e.stopPropagation()} style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                            {!isP8Disabled && !isP8Available && displayP8Ip && (
                              <button
                                type="button"
                                className="btn btn-sm"
                                style={{ padding: '2px 8px', fontSize: '10px', background: '#238636', borderColor: '#2ea043', color: '#fff', display: 'inline-flex', alignItems: 'center', gap: '4px' }}
                                onClick={() => onConnectAdbIp(displayP8Ip, 'pixel_8')}
                                disabled={isConnectingIp}
                              >
                                {isConnectingIp ? <Loader2 size={10} className="spin" /> : <Zap size={10} />}
                                <span>{isConnectingIp ? 'Connecting...' : 'Connect'}</span>
                              </button>
                            )}
                            <button
                              type="button"
                              className="btn btn-sm btn-outline"
                              style={{ padding: '2px 8px', fontSize: '10px' }}
                              onClick={() => {
                                const next = activeConfigureDevice === 'pixel_8' ? null : 'pixel_8';
                                setActiveConfigureDevice(next);
                                setConnectIpInput(displayP8Ip);
                                setPairIpInput(liveP8Pair || displayP8Ip);
                                if (next === 'pixel_8') {
                                  refreshMdnsPorts('pixel_8');
                                }
                              }}
                            >
                              {activeConfigureDevice === 'pixel_8' ? 'Close' : 'Configure IP'}
                            </button>
                            <button
                              type="button"
                              className="btn btn-sm"
                              style={{
                                padding: '2px 8px',
                                fontSize: '10px',
                                marginLeft: 'auto',
                                background: isP8Disabled ? 'rgba(16, 185, 129, 0.16)' : 'rgba(239, 68, 68, 0.14)',
                                border: `1px solid ${isP8Disabled ? 'rgba(16, 185, 129, 0.45)' : 'rgba(239, 68, 68, 0.4)'}`,
                                color: isP8Disabled ? '#00ff9d' : '#fca5a5',
                                cursor: 'pointer',
                                whiteSpace: 'nowrap'
                              }}
                              onClick={() => handleDeviceDisableToggle('pixel_8', isP8Disabled)}
                              title={isP8Disabled ? 'Re-enable Pixel 8 in Small-Fling' : 'Disable Pixel 8 in Small-Fling so it is never used as a fallback'}
                            >
                              {isP8Disabled ? '✔ Enable Pixel 8' : '🚫 Disable in App'}
                            </button>
                          </div>

                          {activeConfigureDevice === 'pixel_8' && (
                            <div className="device-configure-inline" onClick={e => e.stopPropagation()} style={{ display: 'flex', flexDirection: 'column', gap: '8px', padding: '10px' }}>
                              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px' }}>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                                  <span style={{ fontSize: '10px', fontWeight: 800, letterSpacing: '0.04em', color: 'var(--text-muted)' }}>PIXEL 8 WIRELESS ADB</span>
                                  <button
                                    type="button"
                                    className="btn btn-sm btn-outline"
                                    style={{ padding: '1px 6px', fontSize: '9px', height: '19px', display: 'inline-flex', alignItems: 'center', gap: '3px' }}
                                    onClick={() => refreshMdnsPorts('pixel_8')}
                                    disabled={isScanningMdns}
                                    title="Query mDNS for live phone Connect & Pairing ports"
                                  >
                                    <RefreshCw size={9} className={isScanningMdns ? 'spin' : ''} />
                                    <span>{isScanningMdns ? 'Scanning...' : 'Auto-Detect Port'}</span>
                                  </button>
                                </div>
                                <div className="adb-mode-tabs">
                                  <button
                                    type="button"
                                    className={`adb-tab-btn ${deviceConfigTab === 'connect' ? 'active' : ''}`}
                                    onClick={() => {
                                      setDeviceConfigTab('connect');
                                      refreshMdnsPorts('pixel_8');
                                    }}
                                  >
                                    Connect
                                  </button>
                                  <button
                                    type="button"
                                    className={`adb-tab-btn pair-tab ${deviceConfigTab === 'pair' ? 'active' : ''}`}
                                    onClick={() => {
                                      setDeviceConfigTab('pair');
                                      refreshMdnsPorts('pixel_8');
                                    }}
                                  >
                                    Pair New
                                  </button>
                                </div>
                              </div>

                              {deviceConfigTab === 'connect' ? (
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '9.5px', color: 'var(--text-muted)' }}>
                                    <span style={{ fontWeight: 700 }}>WIRELESS DEBUGGING IP : PORT</span>
                                    {liveP8Connect && (
                                      <span style={{ color: '#00ff9d', fontFamily: 'var(--font-mono)' }}>
                                        mDNS Live: {liveP8Connect}
                                      </span>
                                    )}
                                  </div>
                                  <div className="connect-ip-row">
                                    <input
                                      type="text"
                                      className="connect-ip-input"
                                      placeholder="192.168.86.85:40575"
                                      value={connectIpInput}
                                      onChange={e => { setConnectIpInput(e.target.value); setPixel8Ip(e.target.value); }}
                                      onKeyDown={e => e.key === 'Enter' && onConnectAdbIp(connectIpInput, 'pixel_8')}
                                    />
                                    <button
                                      type="button"
                                      className="btn btn-primary"
                                      style={{ padding: '2px 10px', height: '26px', fontSize: '10.5px', fontWeight: 700 }}
                                      onClick={() => onConnectAdbIp(connectIpInput, 'pixel_8')}
                                      disabled={isConnectingIp || !connectIpInput.trim()}
                                    >
                                      {isConnectingIp ? <Loader2 size={11} className="spin" /> : 'Connect'}
                                    </button>
                                  </div>

                                  {connectStatusMsg && (
                                    <div
                                      style={{
                                        marginTop: '2px',
                                        padding: '7px 9px',
                                        borderRadius: '6px',
                                        background: isConnectSuccess ? 'rgba(16, 185, 129, 0.14)' : 'rgba(248, 81, 73, 0.15)',
                                        border: `1px solid ${isConnectSuccess ? 'rgba(16, 185, 129, 0.5)' : 'rgba(248, 81, 73, 0.55)'}`,
                                        display: 'flex',
                                        alignItems: 'flex-start',
                                        gap: '7px'
                                      }}
                                    >
                                      {isConnectSuccess ? (
                                        <CheckCircle2 size={13} color="#00ff9d" style={{ flexShrink: 0, marginTop: '1px' }} />
                                      ) : (
                                        <AlertTriangle size={13} color="#ff7b72" style={{ flexShrink: 0, marginTop: '1px' }} />
                                      )}
                                      <div style={{ flex: 1, minWidth: 0 }}>
                                        <div style={{ fontSize: '10px', fontWeight: 800, color: isConnectSuccess ? '#00ff9d' : '#ff7b72', letterSpacing: '0.02em' }}>
                                          {isConnectSuccess ? 'CONNECTED & VERIFIED ONLINE' : 'CONNECTION FAILED — DEVICE NOT ONLINE'}
                                        </div>
                                        <div style={{ fontSize: '10px', color: isConnectSuccess ? '#d1fae5' : '#ffdcd7', marginTop: '2px', lineHeight: 1.35, wordBreak: 'break-word' }}>
                                          {connectStatusMsg.replace(/^[✔✕⚠]\s*/, '')}
                                        </div>
                                      </div>
                                    </div>
                                  )}
                                </div>
                              ) : (
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '7px' }}>
                                  {/* Live Phone Pairing Dialog Detector Strip */}
                                  <div
                                    style={{
                                      padding: '6px 8px',
                                      borderRadius: '5px',
                                      background: liveP8Pair ? 'rgba(163, 113, 247, 0.14)' : 'rgba(210, 153, 34, 0.12)',
                                      border: `1px solid ${liveP8Pair ? 'rgba(163, 113, 247, 0.45)' : 'rgba(210, 153, 34, 0.4)'}`,
                                      display: 'flex',
                                      alignItems: 'center',
                                      justifyContent: 'space-between',
                                      gap: '6px',
                                      fontSize: '9.5px'
                                    }}
                                  >
                                    {liveP8Pair ? (
                                      <>
                                        <span style={{ color: '#e2c5ff', fontWeight: 600 }}>
                                          🟢 Phone Pairing Popup Detected: <strong style={{ fontFamily: 'var(--font-mono)', color: '#fff' }}>{liveP8Pair}</strong>
                                        </span>
                                        {pairIpInput !== liveP8Pair && (
                                          <button
                                            type="button"
                                            className="btn btn-sm"
                                            style={{ padding: '1px 6px', fontSize: '9px', background: '#8957e5', color: '#fff', border: 'none' }}
                                            onClick={() => setPairIpInput(liveP8Pair)}
                                          >
                                            Use {liveP8Pair.split(':')[1]}
                                          </button>
                                        )}
                                      </>
                                    ) : (
                                      <span style={{ color: '#e3b341', lineHeight: 1.3 }}>
                                        ⚠️ On Pixel 8, open <strong>Wireless debugging → Pair device with pairing code</strong> so its temporary pairing port appears on Wi-Fi.
                                      </span>
                                    )}
                                  </div>

                                  {isUsingConnectPortForPair && (
                                    <div style={{ fontSize: '9.5px', color: '#ff7b72', background: 'rgba(248,81,73,0.12)', border: '1px solid rgba(248,81,73,0.35)', borderRadius: '4px', padding: '4px 7px' }}>
                                      ⚠️ <strong>{pairIpInput}</strong> is the main Connect port, not the temporary Pairing popup port. Check the port shown inside the phone's pairing popup.
                                    </div>
                                  )}

                                  <div style={{ display: 'flex', flexDirection: 'column', gap: '3px' }}>
                                    <label style={{ fontSize: '9px', fontWeight: 700, color: 'var(--text-muted)', letterSpacing: '0.03em' }}>
                                      1. PAIRING IP : PORT (FROM PHONE POPUP)
                                    </label>
                                    <div className="connect-ip-row">
                                      <input
                                        type="text"
                                        className="connect-ip-input"
                                        placeholder="192.168.86.85:41143"
                                        value={pairIpInput}
                                        onChange={e => setPairIpInput(e.target.value)}
                                      />
                                    </div>
                                  </div>

                                  <div style={{ display: 'flex', flexDirection: 'column', gap: '3px' }}>
                                    <label style={{ fontSize: '9px', fontWeight: 700, color: 'var(--text-muted)', letterSpacing: '0.03em' }}>
                                      2. 6-DIGIT WI-FI PAIRING CODE
                                    </label>
                                    <div className="connect-ip-row">
                                      <input
                                        type="text"
                                        className="connect-ip-input"
                                        style={{ letterSpacing: '0.12em', fontWeight: 700 }}
                                        placeholder="608440"
                                        maxLength={10}
                                        value={pairCodeInput}
                                        onChange={e => setPairCodeInput(e.target.value.replace(/\s+/g, ''))}
                                        onKeyDown={e => e.key === 'Enter' && onPairAdb?.(pairIpInput, pairCodeInput, 'pixel_8')}
                                      />
                                      <button
                                        type="button"
                                        className="btn btn-primary"
                                        style={{ padding: '2px 10px', height: '26px', fontSize: '10.5px', fontWeight: 700, background: '#a371f7', borderColor: '#8957e5', whiteSpace: 'nowrap' }}
                                        onClick={() => onPairAdb?.(pairIpInput, pairCodeInput, 'pixel_8')}
                                        disabled={isPairing || !pairIpInput.trim() || !pairCodeInput.trim()}
                                      >
                                        {isPairing ? <Loader2 size={11} className="spin" /> : 'Pair Device'}
                                      </button>
                                    </div>
                                  </div>

                                  {pairStatusMsg && (
                                    <div
                                      style={{
                                        marginTop: '2px',
                                        padding: '8px 10px',
                                        borderRadius: '6px',
                                        background: isPairSuccess
                                          ? 'rgba(16, 185, 129, 0.14)'
                                          : isPairWarn
                                          ? 'rgba(210, 153, 34, 0.15)'
                                          : 'rgba(248, 81, 73, 0.16)',
                                        border: `1px solid ${
                                          isPairSuccess
                                            ? 'rgba(16, 185, 129, 0.5)'
                                            : isPairWarn
                                            ? 'rgba(210, 153, 34, 0.5)'
                                            : 'rgba(248, 81, 73, 0.6)'
                                        }`,
                                        display: 'flex',
                                        alignItems: 'flex-start',
                                        gap: '8px'
                                      }}
                                    >
                                      {isPairSuccess ? (
                                        <CheckCircle2 size={14} color="#00ff9d" style={{ flexShrink: 0, marginTop: '1px' }} />
                                      ) : (
                                        <AlertTriangle size={14} color={isPairWarn ? '#e3b341' : '#ff7b72'} style={{ flexShrink: 0, marginTop: '1px' }} />
                                      )}
                                      <div style={{ flex: 1, minWidth: 0 }}>
                                        <div
                                          style={{
                                            fontSize: '10px',
                                            fontWeight: 800,
                                            letterSpacing: '0.03em',
                                            color: isPairSuccess ? '#00ff9d' : isPairWarn ? '#e3b341' : '#ff7b72'
                                          }}
                                        >
                                          {isPairSuccess
                                            ? 'PAIRED & VERIFIED ONLINE'
                                            : isPairWarn
                                            ? 'PAIRED — CONNECT VERIFICATION NEEDED'
                                            : 'PAIRING FAILED — DEVICE NOT PAIRED'}
                                        </div>
                                        <div
                                          style={{
                                            fontSize: '10px',
                                            color: isPairSuccess ? '#d1fae5' : isPairWarn ? '#fde68a' : '#ffdcd7',
                                            marginTop: '2px',
                                            lineHeight: 1.38,
                                            wordBreak: 'break-word'
                                          }}
                                        >
                                          {pairStatusMsg.replace(/^[✔✕⚠]\s*/, '')}
                                        </div>
                                      </div>
                                    </div>
                                  )}
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      );
                    })()}

                    {/* Pixel 10 Selection Card */}
                    {(() => {
                      const liveP10Connect = mdnsInfo?.pixel_10_connect_address || deviceInfo?.pixel_10_address || pixel10Ip;
                      const liveP10Pair = mdnsInfo?.pixel_10_pairing_address || deviceInfo?.pixel_10_pairing_address || null;
                      const displayP10Ip = (liveP10Connect && !liveP10Connect.endsWith(':5555')) ? liveP10Connect : (pixel10Ip || 'No IP configured');
                      const isPairSuccess = Boolean(pairStatusMsg && pairStatusMsg.trim().startsWith('✔'));
                      const isPairWarn = Boolean(pairStatusMsg && pairStatusMsg.trim().startsWith('⚠'));
                      const isConnectSuccess = Boolean(connectStatusMsg && connectStatusMsg.trim().startsWith('✔'));

                      return (
                        <div
                          className={`device-card ${deviceModel === 'pixel_10' ? 'selected' : ''} ${isP10Available && !isP10Disabled ? 'available' : 'unavailable'}`}
                          style={isP10Disabled ? { opacity: 0.72, borderStyle: 'dashed', borderColor: 'rgba(248, 81, 73, 0.45)', background: 'rgba(248, 81, 73, 0.04)' } : undefined}
                          onClick={() => {
                            if (isP10Disabled) return;
                            onSelectDevice('pixel_10');
                          }}
                        >
                          <div className="device-card-header" style={{ gap: '8px', alignItems: 'flex-start' }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0, flex: 1 }}>
                              <Smartphone size={15} style={{ flexShrink: 0 }} color={isP10Disabled ? '#f85149' : (isP10Available ? '#22c55e' : '#ef4444')} />
                              <div style={{ minWidth: 0, flex: 1 }}>
                                <div style={{ fontWeight: 700, fontSize: '12px', display: 'flex', alignItems: 'center', gap: '5px', flexWrap: 'wrap' }}>
                                  <span style={{ whiteSpace: 'nowrap', ...(isP10Disabled ? { textDecoration: 'line-through', color: '#8b949e' } : {}) }}>PIXEL 10</span>
                                  <span style={{ fontSize: '10px', opacity: 0.8, whiteSpace: 'nowrap' }}>(49L)</span>
                                  {isP10Disabled && (
                                    <span style={{ fontSize: '9px', padding: '0px 5px', borderRadius: '3px', background: 'rgba(248, 81, 73, 0.18)', color: '#ff7b72', border: '1px solid rgba(248, 81, 73, 0.4)', fontWeight: 700, whiteSpace: 'nowrap' }}>
                                      RESERVED
                                    </span>
                                  )}
                                  {!isP10Disabled && deviceModel === 'pixel_10' && disableDeviceFallback && (
                                    <span style={{ fontSize: '9px', padding: '0px 5px', borderRadius: '3px', background: 'rgba(63, 185, 80, 0.2)', color: '#3fb950', border: '1px solid rgba(63, 185, 80, 0.4)', fontWeight: 800, whiteSpace: 'nowrap' }}>
                                      DEDICATED
                                    </span>
                                  )}
                                </div>
                                <div style={{ fontSize: '10.5px', opacity: 0.9, fontFamily: 'var(--font-mono)', marginTop: '2px' }}>
                                  {displayP10Ip}
                                </div>
                              </div>
                            </div>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexShrink: 0 }}>
                              <span className={`device-status-badge ${isP10Available && !isP10Disabled ? 'available' : 'unavailable'}`} style={{ whiteSpace: 'nowrap' }}>
                                <span className="status-dot-mini" />
                                {isP10Disabled ? 'DISABLED' : (isP10Available ? 'ONLINE' : 'NOT AVAILABLE')}
                              </span>
                              <div
                                className={`device-select-checkbox ${deviceModel === 'pixel_10' && !isP10Disabled ? 'checked' : ''}`}
                                style={{ flexShrink: 0, ...(isP10Disabled ? { opacity: 0.35, cursor: 'not-allowed' } : {}) }}
                                title={isP10Disabled ? 'Enable Pixel 10 first to select it' : (deviceModel === 'pixel_10' ? 'Selected / Active Device' : 'Click to select Pixel 10')}
                              >
                                {deviceModel === 'pixel_10' && !isP10Disabled && <Check size={12} strokeWidth={3} />}
                              </div>
                            </div>
                          </div>

                          <div className="device-card-actions" onClick={e => e.stopPropagation()} style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                            {!isP10Disabled && !isP10Available && displayP10Ip && (
                              <button
                                type="button"
                                className="btn btn-sm"
                                style={{ padding: '2px 8px', fontSize: '10px', background: '#238636', borderColor: '#2ea043', color: '#fff', display: 'inline-flex', alignItems: 'center', gap: '4px' }}
                                onClick={() => onConnectAdbIp(displayP10Ip, 'pixel_10')}
                                disabled={isConnectingIp}
                              >
                                {isConnectingIp ? <Loader2 size={10} className="spin" /> : <Zap size={10} />}
                                <span>{isConnectingIp ? 'Connecting...' : 'Connect'}</span>
                              </button>
                            )}
                            <button
                              type="button"
                              className="btn btn-sm btn-outline"
                              style={{ padding: '2px 8px', fontSize: '10px' }}
                              onClick={() => {
                                const next = activeConfigureDevice === 'pixel_10' ? null : 'pixel_10';
                                setActiveConfigureDevice(next);
                                setConnectIpInput(displayP10Ip);
                                setPairIpInput(liveP10Pair || displayP10Ip);
                                if (next === 'pixel_10') {
                                  refreshMdnsPorts('pixel_10');
                                }
                              }}
                            >
                              {activeConfigureDevice === 'pixel_10' ? 'Close' : 'Configure IP'}
                            </button>
                            {onToggleDisableDeviceModel && (
                              <button
                                type="button"
                                className="btn btn-sm"
                                style={{
                                  padding: '2px 8px',
                                  fontSize: '10px',
                                  marginLeft: 'auto',
                                  background: isP10Disabled ? 'rgba(63, 185, 80, 0.16)' : 'rgba(248, 81, 73, 0.15)',
                                  border: `1px solid ${isP10Disabled ? 'rgba(63, 185, 80, 0.45)' : 'rgba(248, 81, 73, 0.4)'}`,
                                  color: isP10Disabled ? '#3fb950' : '#ff7b72',
                                  fontWeight: 700,
                                  whiteSpace: 'nowrap'
                                }}
                                onClick={() => onToggleDisableDeviceModel('pixel_10', !isP10Disabled)}
                                title={isP10Disabled ? 'Re-enable Pixel 10 for Small-Fling' : 'Disable Pixel 10 in Small-Fling so another app on this laptop can use it exclusively without auto-switching'}
                              >
                                {isP10Disabled ? '✔ Enable Pixel 10' : '🚫 Disable in App'}
                              </button>
                            )}
                          </div>

                          {activeConfigureDevice === 'pixel_10' && (
                            <div className="device-configure-inline" onClick={e => e.stopPropagation()} style={{ display: 'flex', flexDirection: 'column', gap: '8px', padding: '10px' }}>
                              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px' }}>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                                  <span style={{ fontSize: '10px', fontWeight: 800, letterSpacing: '0.04em', color: 'var(--text-muted)' }}>PIXEL 10 WIRELESS ADB</span>
                                  <button
                                    type="button"
                                    className="btn btn-sm btn-outline"
                                    style={{ padding: '1px 6px', fontSize: '9px', height: '19px', display: 'inline-flex', alignItems: 'center', gap: '3px' }}
                                    onClick={() => refreshMdnsPorts('pixel_10')}
                                    disabled={isScanningMdns}
                                  >
                                    <RefreshCw size={9} className={isScanningMdns ? 'spin' : ''} />
                                    <span>{isScanningMdns ? 'Scanning...' : 'Auto-Detect Port'}</span>
                                  </button>
                                </div>
                                <div className="adb-mode-tabs">
                                  <button
                                    type="button"
                                    className={`adb-tab-btn ${deviceConfigTab === 'connect' ? 'active' : ''}`}
                                    onClick={() => {
                                      setDeviceConfigTab('connect');
                                      refreshMdnsPorts('pixel_10');
                                    }}
                                  >
                                    Connect
                                  </button>
                                  <button
                                    type="button"
                                    className={`adb-tab-btn pair-tab ${deviceConfigTab === 'pair' ? 'active' : ''}`}
                                    onClick={() => {
                                      setDeviceConfigTab('pair');
                                      refreshMdnsPorts('pixel_10');
                                    }}
                                  >
                                    Pair New
                                  </button>
                                </div>
                              </div>

                              {deviceConfigTab === 'connect' ? (
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                                  <div className="connect-ip-row">
                                    <input
                                      type="text"
                                      className="connect-ip-input"
                                      placeholder="192.168.86.81:44587"
                                      value={connectIpInput}
                                      onChange={e => { setConnectIpInput(e.target.value); setPixel10Ip(e.target.value); }}
                                      onKeyDown={e => e.key === 'Enter' && onConnectAdbIp(connectIpInput, 'pixel_10')}
                                    />
                                    <button
                                      type="button"
                                      className="btn btn-primary"
                                      style={{ padding: '2px 10px', height: '26px', fontSize: '10.5px', fontWeight: 700 }}
                                      onClick={() => onConnectAdbIp(connectIpInput, 'pixel_10')}
                                      disabled={isConnectingIp || !connectIpInput.trim()}
                                    >
                                      {isConnectingIp ? <Loader2 size={11} className="spin" /> : 'Connect'}
                                    </button>
                                  </div>
                                  {connectStatusMsg && (
                                    <div
                                      style={{
                                        marginTop: '2px',
                                        padding: '7px 9px',
                                        borderRadius: '6px',
                                        background: isConnectSuccess ? 'rgba(16, 185, 129, 0.14)' : 'rgba(248, 81, 73, 0.15)',
                                        border: `1px solid ${isConnectSuccess ? 'rgba(16, 185, 129, 0.5)' : 'rgba(248, 81, 73, 0.55)'}`,
                                        display: 'flex',
                                        alignItems: 'flex-start',
                                        gap: '7px'
                                      }}
                                    >
                                      {isConnectSuccess ? (
                                        <CheckCircle2 size={13} color="#00ff9d" style={{ flexShrink: 0, marginTop: '1px' }} />
                                      ) : (
                                        <AlertTriangle size={13} color="#ff7b72" style={{ flexShrink: 0, marginTop: '1px' }} />
                                      )}
                                      <div style={{ flex: 1, minWidth: 0 }}>
                                        <div style={{ fontSize: '10px', fontWeight: 800, color: isConnectSuccess ? '#00ff9d' : '#ff7b72' }}>
                                          {isConnectSuccess ? 'CONNECTED & VERIFIED ONLINE' : 'CONNECTION FAILED — DEVICE NOT ONLINE'}
                                        </div>
                                        <div style={{ fontSize: '10px', color: isConnectSuccess ? '#d1fae5' : '#ffdcd7', marginTop: '2px', lineHeight: 1.35 }}>
                                          {connectStatusMsg.replace(/^[✔✕⚠]\s*/, '')}
                                        </div>
                                      </div>
                                    </div>
                                  )}
                                </div>
                              ) : (
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '7px' }}>
                                  <div style={{ display: 'flex', flexDirection: 'column', gap: '3px' }}>
                                    <label style={{ fontSize: '9px', fontWeight: 700, color: 'var(--text-muted)', letterSpacing: '0.03em' }}>
                                      1. PAIRING IP : PORT (FROM PHONE POPUP)
                                    </label>
                                    <div className="connect-ip-row">
                                      <input
                                        type="text"
                                        className="connect-ip-input"
                                        placeholder="192.168.86.81:44587"
                                        value={pairIpInput}
                                        onChange={e => setPairIpInput(e.target.value)}
                                      />
                                    </div>
                                  </div>
                                  <div style={{ display: 'flex', flexDirection: 'column', gap: '3px' }}>
                                    <label style={{ fontSize: '9px', fontWeight: 700, color: 'var(--text-muted)', letterSpacing: '0.03em' }}>
                                      2. 6-DIGIT WI-FI PAIRING CODE
                                    </label>
                                    <div className="connect-ip-row">
                                      <input
                                        type="text"
                                        className="connect-ip-input"
                                        style={{ letterSpacing: '0.12em', fontWeight: 700 }}
                                        placeholder="6-digit Pairing Code"
                                        maxLength={10}
                                        value={pairCodeInput}
                                        onChange={e => setPairCodeInput(e.target.value.replace(/\s+/g, ''))}
                                        onKeyDown={e => e.key === 'Enter' && onPairAdb?.(pairIpInput, pairCodeInput, 'pixel_10')}
                                      />
                                      <button
                                        type="button"
                                        className="btn btn-primary"
                                        style={{ padding: '2px 10px', height: '26px', fontSize: '10.5px', fontWeight: 700, background: '#a371f7', borderColor: '#8957e5', whiteSpace: 'nowrap' }}
                                        onClick={() => onPairAdb?.(pairIpInput, pairCodeInput, 'pixel_10')}
                                        disabled={isPairing || !pairIpInput.trim() || !pairCodeInput.trim()}
                                      >
                                        {isPairing ? <Loader2 size={11} className="spin" /> : 'Pair Device'}
                                      </button>
                                    </div>
                                  </div>
                                  {pairStatusMsg && (
                                    <div
                                      style={{
                                        marginTop: '2px',
                                        padding: '8px 10px',
                                        borderRadius: '6px',
                                        background: isPairSuccess
                                          ? 'rgba(16, 185, 129, 0.14)'
                                          : isPairWarn
                                          ? 'rgba(210, 153, 34, 0.15)'
                                          : 'rgba(248, 81, 73, 0.16)',
                                        border: `1px solid ${
                                          isPairSuccess
                                            ? 'rgba(16, 185, 129, 0.5)'
                                            : isPairWarn
                                            ? 'rgba(210, 153, 34, 0.5)'
                                            : 'rgba(248, 81, 73, 0.6)'
                                        }`,
                                        display: 'flex',
                                        alignItems: 'flex-start',
                                        gap: '8px'
                                      }}
                                    >
                                      {isPairSuccess ? (
                                        <CheckCircle2 size={14} color="#00ff9d" style={{ flexShrink: 0, marginTop: '1px' }} />
                                      ) : (
                                        <AlertTriangle size={14} color={isPairWarn ? '#e3b341' : '#ff7b72'} style={{ flexShrink: 0, marginTop: '1px' }} />
                                      )}
                                      <div style={{ flex: 1, minWidth: 0 }}>
                                        <div
                                          style={{
                                            fontSize: '10px',
                                            fontWeight: 800,
                                            letterSpacing: '0.03em',
                                            color: isPairSuccess ? '#00ff9d' : isPairWarn ? '#e3b341' : '#ff7b72'
                                          }}
                                        >
                                          {isPairSuccess
                                            ? 'PAIRED & VERIFIED ONLINE'
                                            : isPairWarn
                                            ? 'PAIRED — CONNECT VERIFICATION NEEDED'
                                            : 'PAIRING FAILED — DEVICE NOT PAIRED'}
                                        </div>
                                        <div
                                          style={{
                                            fontSize: '10px',
                                            color: isPairSuccess ? '#d1fae5' : isPairWarn ? '#fde68a' : '#ffdcd7',
                                            marginTop: '2px',
                                            lineHeight: 1.38,
                                            wordBreak: 'break-word'
                                          }}
                                        >
                                          {pairStatusMsg.replace(/^[✔✕⚠]\s*/, '')}
                                        </div>
                                      </div>
                                    </div>
                                  )}
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      );
                    })()}
                  </div>

                  {/* Connected ADB Devices Selector (if multiple) */}
                  {deviceInfo?.devices && deviceInfo.devices.length > 0 && (
                    <div className="kiosk-section-card" style={{ marginTop: '12px' }}>
                      <div className="kiosk-section-header">
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                          <Smartphone size={15} color="#58a6ff" />
                          <h4>DETECTED ADB HARDWARE ({deviceInfo.devices.length})</h4>
                        </div>
                      </div>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                        {deviceInfo.devices.map(dev => {
                          const active = deviceInfo.active_serial === dev.serial;
                          const isDevP8 = dev.displayName === 'Pixel 8' || dev.model.toLowerCase().includes('pixel_8') || (pixel8Ip && dev.serial === pixel8Ip);
                          const isDevP10 = dev.displayName === 'Pixel 10' || dev.model.toLowerCase().includes('pixel_10') || (pixel10Ip && dev.serial === pixel10Ip);
                          const isDevDisabled = Boolean((isDevP8 && isP8Disabled) || (isDevP10 && isP10Disabled));
                          return (
                            <div
                              key={dev.serial}
                              className={`kiosk-display-item ${active && !isDevDisabled ? 'selected' : ''}`}
                              onClick={() => {
                                if (isDevDisabled) return;
                                onSelectSerial?.(dev.serial);
                              }}
                              style={{
                                padding: '8px 12px',
                                opacity: isDevDisabled ? 0.6 : 1,
                                cursor: isDevDisabled ? 'not-allowed' : 'pointer',
                                borderColor: isDevDisabled ? 'rgba(248, 81, 73, 0.35)' : undefined
                              }}
                            >
                              <Smartphone size={16} color={isDevDisabled ? '#f85149' : (active ? '#00ff9d' : '#8b949e')} />
                              <div style={{ flex: 1 }}>
                                <div style={{ fontSize: '12px', fontWeight: 600, color: isDevDisabled ? '#ff7b72' : (active ? '#00ff9d' : 'var(--text-main)'), display: 'flex', alignItems: 'center', gap: '6px' }}>
                                  <span>{dev.displayName || dev.model.replace(/_/g, ' ')}</span>
                                  {isDevDisabled && (
                                    <span style={{ fontSize: '9px', padding: '1px 5px', borderRadius: '4px', background: 'rgba(248, 81, 73, 0.18)', color: '#ff7b72', border: '1px solid rgba(248, 81, 73, 0.35)' }}>
                                      DISABLED / RESERVED FOR OTHER APP
                                    </span>
                                  )}
                                </div>
                                <div style={{ fontSize: '10px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                                  Serial: {dev.serial} • {dev.status}
                                </div>
                              </div>
                              {active && !isDevDisabled && <Check size={14} color="#00ff9d" />}
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {/* Display Hardware & Mouse Routing */}
                  {/* Display Hardware & Mouse Routing */}
                  <div className="dropdown-section-title" style={{ marginTop: '14px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                    <span>DISPLAY HARDWARE & DP ALT MODE</span>
                    {onVerifyDesktopMode && (
                      <button
                        type="button"
                        onClick={onVerifyDesktopMode}
                        style={{
                          background: 'rgba(56, 139, 253, 0.15)',
                          border: '1px solid rgba(56, 139, 253, 0.35)',
                          color: '#58a6ff',
                          borderRadius: '4px',
                          padding: '1px 5px',
                          fontSize: '8.5px',
                          fontWeight: 700,
                          cursor: 'pointer'
                        }}
                      >
                        Re-verify
                      </button>
                    )}
                  </div>
                  <div style={{ display: 'flex', gap: '8px' }}>
                    <button
                      type="button"
                      className={`capability-card ${desktopModeEnabled ? 'ready' : 'na'}`}
                      style={{
                        flex: 1,
                        cursor: 'pointer',
                        border: desktopModeEnabled
                          ? (desktopVerification?.hardware_connected ? '1px solid #3fb950' : '1px solid #388bfd')
                          : '1px solid rgba(255,255,255,0.1)',
                        background: desktopModeEnabled
                          ? (desktopVerification?.hardware_connected ? 'rgba(63, 185, 80, 0.12)' : 'rgba(56, 139, 253, 0.12)')
                          : 'transparent'
                      }}
                      onClick={() => onToggleDesktopMode?.(true)}
                      title="Desktop Mode: Mouse routed to external monitor. Click to activate."
                    >
                      <Monitor size={14} color={desktopModeEnabled ? (desktopVerification?.hardware_connected ? '#3fb950' : '#58a6ff') : undefined} />
                      <span>
                        Desktop:{' '}
                        {desktopVerification?.hardware_connected
                          ? `ACTIVE (DISP #${desktopVerification.external_display_id || 11})`
                          : desktopModeEnabled
                          ? 'ARMED (READY TO PLUG IN)'
                          : 'STANDBY'}
                      </span>
                    </button>
                    <button
                      type="button"
                      className={`capability-card phone ${!desktopModeEnabled ? 'ready' : 'na'}`}
                      style={{
                        flex: 1,
                        cursor: 'pointer',
                        border: !desktopModeEnabled ? '1px solid #a371f7' : '1px solid rgba(255,255,255,0.1)',
                        background: !desktopModeEnabled ? 'rgba(163, 113, 247, 0.12)' : 'transparent'
                      }}
                      onClick={() => onToggleDesktopMode?.(false)}
                      title="Phone Screen Mode: Mouse routed to phone (Display 0), kiosk unlocked, keyboard enabled for auth. Click to activate."
                    >
                      <Smartphone size={14} color={!desktopModeEnabled ? '#d2a8ff' : undefined} />
                      <span>Phone Mode: {!desktopModeEnabled ? 'ACTIVE (MOUSE)' : 'STANDBY'}</span>
                    </button>
                  </div>

                  {/* DP Alt Mode Hardware Status Diagnostics Bar */}
                  <div style={{
                    marginTop: '8px',
                    padding: '8px 10px',
                    borderRadius: '6px',
                    background: 'rgba(255, 255, 255, 0.03)',
                    border: '1px solid rgba(255, 255, 255, 0.08)',
                    fontSize: '10px'
                  }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px' }}>
                      <span style={{ color: '#8b949e' }}>Pixel 8 OS Developer Flags:</span>
                      <span style={{ color: desktopVerification?.os_desktop_mode_ready ? '#3fb950' : '#8b949e', fontWeight: 700 }}>
                        {desktopVerification?.os_desktop_mode_ready ? 'ARMED (4/4 Ready)' : 'Standby'}
                      </span>
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px' }}>
                      <span style={{ color: '#8b949e' }}>USB-C Hub:</span>
                      <span style={{ color: desktopVerification?.usb_connected ? '#3fb950' : '#8b949e', fontWeight: 700 }}>
                        {desktopVerification?.usb_connected ? 'Connected (Host)' : 'Disconnected'}
                      </span>
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span style={{ color: '#8b949e' }}>Monitor DP Signal (HPD):</span>
                      <span style={{
                        color: desktopVerification?.hot_plug_detect ? '#3fb950' : (desktopVerification?.usb_connected ? '#e3b341' : '#8b949e'),
                        fontWeight: 700
                      }}>
                        {desktopVerification?.hot_plug_detect
                          ? `Active (${desktopVerification.resolution || 'DP Alt Mode'})`
                          : (desktopVerification?.usb_connected ? 'Waiting for Monitor' : 'Standby')}
                      </span>
                    </div>

                    {desktopModeEnabled && !desktopVerification?.hardware_connected && (
                      <div style={{
                        marginTop: '6px',
                        padding: '6px 8px',
                        borderRadius: '4px',
                        background: 'rgba(210, 153, 34, 0.12)',
                        border: '1px solid rgba(210, 153, 34, 0.3)',
                        color: '#f0b72f',
                        lineHeight: '1.4'
                      }}>
                        💡 {desktopVerification?.diagnostic_advice || 'Plug in USB-C DP Alt Mode cable. Verify monitor power, input source, and hub PD charger.'}
                      </div>
                    )}
                  </div>

                  {/* Input Method & Soft Keyboard Suppression */}
                  <div className="dropdown-section-title" style={{ marginTop: '14px' }}>INPUT METHOD & IME</div>
                  <div className="ime-control-card" style={{ flexDirection: 'column', alignItems: 'stretch', gap: '8px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <Keyboard size={15} color={desktopKeyboardProhibited ? '#00ff9d' : '#e3b341'} />
                        <div>
                          <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--text-main)' }}>
                            {desktopKeyboardProhibited ? 'Soft Keyboard PROHIBITED (Disabled)' : 'Soft Keyboard ALLOWED'}
                          </div>
                          <div style={{ fontSize: '10px', color: 'var(--text-muted)' }}>
                            {desktopKeyboardProhibited
                              ? 'Soft keyboard disabled at OS level so clicking or running nodes will NEVER pop open the keyboard.'
                              : 'Virtual keyboard is currently allowed to appear when text fields gain focus.'}
                          </div>
                        </div>
                      </div>
                      {onToggleProhibitKeyboard && (
                        <button
                          type="button"
                          className="btn btn-sm btn-outline"
                          style={{
                            padding: '4px 10px', height: '26px', fontSize: '11px', fontWeight: 700,
                            borderColor: desktopKeyboardProhibited ? 'rgba(63, 185, 80, 0.6)' : 'rgba(210, 153, 34, 0.6)',
                            color: desktopKeyboardProhibited ? '#3fb950' : '#e3b341',
                            background: desktopKeyboardProhibited ? 'rgba(63, 185, 80, 0.15)' : 'rgba(210, 153, 34, 0.15)'
                          }}
                          onClick={() => onToggleProhibitKeyboard(!desktopKeyboardProhibited)}
                          title={desktopKeyboardProhibited ? 'Click to allow soft keyboard' : 'Click to completely prohibit soft keyboard on desktop screen'}
                        >
                          {desktopKeyboardProhibited ? 'PROHIBITED ✔' : 'PROHIBIT KEYBOARD'}
                        </button>
                      )}
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', paddingTop: '6px', borderTop: '1px solid rgba(255,255,255,0.06)' }}>
                      <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>Force dismiss virtual keyboard:</span>
                      <button
                        type="button"
                        className="btn btn-sm btn-outline"
                        style={{ padding: '2px 8px', height: '22px', fontSize: '10px' }}
                        onClick={onCloseKeyboard}
                        disabled={isClosingKeyboard}
                        title="Force dismiss on-screen virtual keyboard"
                      >
                        {isClosingKeyboard ? <Loader2 size={11} className="spin" /> : 'Close IME'}
                      </button>
                    </div>
                  </div>
                </div>
                );
              })()}

              {/* TAB 3: PROCESS TELEMETRY & ATTRIBUTES */}
              {activeTab === 'processes' && (
                <div className="studio-tab-pane">
                  <div className="live-meta-section">
                    <div className="live-meta-section-header">
                      <Cpu size={13} color="#bc8cff" />
                      <span>ATTRIBUTES OF RUNNING PROCESSES</span>
                    </div>

                    {focusedApp && (
                      <div className="live-meta-focus-banner">
                        <Activity size={12} color="#00ff9d" />
                        <span className="focus-label">FOCUSED WINDOW:</span>
                        <span className="focus-app" title={focusedApp}>
                          {focusedApp.replace('mFocusedApp=ActivityRecord{', '').replace('}', '')}
                        </span>
                      </div>
                    )}

                    <div className="live-meta-procs-table-wrapper" style={{ maxHeight: '340px' }}>
                      <table className="live-meta-procs-table">
                        <thead>
                          <tr>
                            <th>Process / Service</th>
                            <th>PID</th>
                            <th>UID</th>
                            <th>RSS Memory</th>
                            <th>Activity / Component</th>
                            <th>Focus</th>
                          </tr>
                        </thead>
                        <tbody>
                          {procs.length > 0 ? procs.map((p) => (
                            <tr key={p.name} className={p.is_focused ? 'focused-row' : ''}>
                              <td className="proc-name-cell">
                                <div className="proc-title">{p.label || p.name}</div>
                                <div className="proc-pkg">{p.name}</div>
                              </td>
                              <td className="proc-mono">{p.pid}</td>
                              <td className="proc-mono">{p.user}</td>
                              <td className="proc-mono">{p.rss_mb ? `${p.rss_mb} MB` : `${p.rss_kb || 0} KB`}</td>
                              <td className="proc-activity"><code>{p.activity || '—'}</code></td>
                              <td>
                                <span className={`proc-focus-badge ${p.is_focused ? 'focused' : 'background'}`}>
                                  {p.is_focused ? 'FOCUSED' : 'BACKGROUND'}
                                </span>
                              </td>
                            </tr>
                          )) : (
                            <tr>
                              <td colSpan={6} style={{ textAlign: 'center', color: '#8b949e', padding: '16px' }}>
                                No process attributes detected via ADB.
                              </td>
                            </tr>
                          )}
                        </tbody>
                      </table>
                    </div>

                    <div className="live-meta-ime-strip" style={{ marginTop: '12px' }}>
                      <ShieldCheck size={13} color="#00ff9d" />
                      <span>HARD KEYBOARD SUPPRESSION:</span>
                      <span className="ime-badge active">ACTIVE (Soft Keyboard suppressed on desktop display)</span>
                    </div>
                  </div>
                </div>
              )}

              {/* TAB 4: CAPTURE TELEMETRY & EVENT LOGS */}
              {activeTab === 'telemetry' && (
                <div className="studio-tab-pane">
                  {/* Active Project Initialization Progress Banner (from modal if active) */}
                  {projectInitProgress && projectInitProgress.active && (
                    <div className="kiosk-section-card" style={{ borderColor: projectInitProgress.status === 'error' ? '#ff7b72' : '#00ff9d', background: 'rgba(0, 255, 157, 0.04)' }}>
                      <div className="kiosk-section-header">
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                          <Cpu size={15} color={projectInitProgress.status === 'error' ? '#ff7b72' : '#00ff9d'} />
                          <h4>PROJECT INITIALIZATION PROGRESS</h4>
                        </div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                          <span style={{ fontSize: '14px', fontWeight: 800, color: '#00ff9d' }}>
                            {projectInitProgress.percent}%
                          </span>
                          {onDismissInitProgress && (
                            <button
                              type="button"
                              className="btn btn-sm btn-outline"
                              style={{ padding: '2px 6px', fontSize: '10px' }}
                              onClick={onDismissInitProgress}
                              title="Dismiss progress card"
                            >
                              <X size={11} />
                            </button>
                          )}
                        </div>
                      </div>

                      <div style={{ width: '100%', height: '8px', background: '#161b22', border: '1px solid #30363d', borderRadius: '4px', overflow: 'hidden', margin: '6px 0 10px 0' }}>
                        <div
                          style={{
                            height: '100%',
                            width: `${projectInitProgress.percent}%`,
                            background: projectInitProgress.status === 'completed' ? 'linear-gradient(90deg, #238636, #00ff9d)' : 'linear-gradient(90deg, #1f6feb, #a371f7, #00ff9d)',
                            transition: 'width 0.4s ease-out'
                          }}
                        />
                      </div>

                      <div style={{ fontSize: '11px', color: '#e6edf3', marginBottom: '8px' }}>
                        {projectInitProgress.stage}
                      </div>

                      <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '10px', color: '#8b949e' }}>
                        <div style={{ color: projectInitProgress.percent >= 10 ? '#00ff9d' : '#8b949e' }}>✔ 1. Database entry & active workspace configured</div>
                        <div style={{ color: projectInitProgress.percent >= 25 ? '#00ff9d' : '#8b949e' }}>✔ 2. External display verified & editor cursor focused</div>
                        <div style={{ color: projectInitProgress.percent >= 50 ? '#00ff9d' : '#8b949e' }}>{projectInitProgress.percent >= 50 ? '✔' : '○'} 3. Dispatched HID Ctrl+End & calibrated total lines</div>
                        <div style={{ color: projectInitProgress.percent >= 100 ? '#00ff9d' : '#8b949e' }}>{projectInitProgress.percent >= 100 ? '✔' : '○'} 4. Dispatched HID Ctrl+Home & verified Line 1 in gutter</div>
                      </div>
                    </div>
                  )}

                  {/* Document Progress Summary */}
                  <div className="kiosk-section-card">
                    <div className="kiosk-section-header">
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <Activity size={15} color="#58a6ff" />
                        <h4>DOCUMENT CAPTURE PROGRESS</h4>
                      </div>
                      <span className="kiosk-section-tag" style={{ color: '#00ff9d' }}>
                        {telemetry.phase || 'STANDBY'}
                      </span>
                    </div>

                    <div style={{ width: '100%', height: '8px', background: '#161b22', border: '1px solid #30363d', borderRadius: '4px', overflow: 'hidden', margin: '4px 0 10px 0' }}>
                      <div
                        style={{
                          height: '100%',
                          width: `${captureProgressPercent}%`,
                          background: 'linear-gradient(90deg, #1f6feb, #00ff9d)',
                          transition: 'width 0.3s ease-out'
                        }}
                      />
                    </div>

                    <div className="live-meta-grid" style={{ gridTemplateColumns: 'repeat(3, 1fr)', gap: '8px' }}>
                      <div className="live-meta-stat-item">
                        <span className="stat-label">LINES EXTRACTED</span>
                        <span className="stat-value">{documentSummary.total_lines} / {targetLines || 'EOF'}</span>
                      </div>
                      <div className="live-meta-stat-item">
                        <span className="stat-label">TOTAL FRAMES</span>
                        <span className="stat-value">{documentSummary.total_frames}</span>
                      </div>
                      <div className="live-meta-stat-item">
                        <span className="stat-label">ESTIMATED SPEND</span>
                        <span className="stat-value highlight-green">${(tokenStats.estimated_cost_usd || 0).toFixed(4)}</span>
                      </div>
                      <div className="live-meta-stat-item">
                        <span className="stat-label">NETWORK & WS</span>
                        <span className="stat-value" style={{ color: wsConnected ? '#00ff9d' : '#ff7b72' }}>
                          {wsConnected ? '● WS Online' : '○ WS Offline'} ({latencyMs}ms)
                        </span>
                      </div>
                      <div className="live-meta-stat-item">
                        <span className="stat-label">VERIFIED OVERLAPS</span>
                        <span className="stat-value">{documentSummary.verified_overlap_lines}</span>
                      </div>
                      <div className="live-meta-stat-item">
                        <span className="stat-label">TOTAL TOKENS</span>
                        <span className="stat-value">{totalTokens.toLocaleString()}</span>
                      </div>
                    </div>
                  </div>

                  {/* Live Event Log */}
                  <div className="kiosk-section-card" style={{ marginTop: '12px' }}>
                    <div className="kiosk-section-header">
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <Clock size={15} color="#e3b341" />
                        <h4>EVENT LOGS ({eventsLog.length})</h4>
                      </div>
                      <div style={{ display: 'flex', gap: '6px' }}>
                        <button
                          type="button"
                          className="btn btn-sm btn-outline"
                          style={{ padding: '2px 8px', fontSize: '10px' }}
                          onClick={handleCopySnapshot}
                          title="Copy full telemetry JSON snapshot to clipboard"
                        >
                          <Copy size={10} />
                          <span>{copiedSnapshot ? 'Copied!' : 'Copy'}</span>
                        </button>
                        <button
                          type="button"
                          className="btn btn-sm btn-outline"
                          style={{ padding: '2px 8px', fontSize: '10px' }}
                          onClick={onClearEvents}
                          title="Clear events log"
                        >
                          <Trash2 size={10} />
                          <span>Clear</span>
                        </button>
                      </div>
                    </div>

                    <div
                      className="studio-events-log-container"
                      ref={studioLogContainerRef}
                      onScroll={handleStudioLogScroll}
                      style={{ position: 'relative' }}
                    >
                      {eventsLog.length > 0 ? (() => {
                        const seen = new Set<string>();
                        return eventsLog.slice(-35).filter((evt, idx) => {
                          const k = evt.id || `evt-${idx}`;
                          if (seen.has(k)) return false;
                          seen.add(k);
                          return true;
                        }).map((evt, idx) => (
                          <StructuredLogEntry key={evt.id || `studio-evt-${idx}`} ev={evt} compact />
                        ));
                      })() : (
                        <div style={{ padding: '16px', color: '#8b949e', fontSize: '11px', textAlign: 'center' }}>
                          No recent telemetry events logged.
                        </div>
                      )}
                      <div ref={logEndRef} />

                      {isStudioUserScrolledUp && (
                        <button
                          type="button"
                          className="events-scroll-latest-pill"
                          onClick={scrollToStudioLatest}
                          title="Jump to latest telemetry events"
                        >
                          <ArrowDownCircle size={12} />
                          <span>Scroll to latest ({eventsLog.length})</span>
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Confirmation & Authorization Modals */}
      {showConfirmLockModal && (
        <div className="kiosk-modal-backdrop">
          <div className="kiosk-modal-content">
            <div className="kiosk-modal-header">
              <div className="kiosk-modal-icon-warn"><AlertTriangle size={20} color="#f0883e" /></div>
              <div><h4>ENGAGE SECURE EXTERNAL KIOSK</h4><p>Hardware Input & Boundary Lockdown Warning</p></div>
            </div>
            <div className="kiosk-modal-body">
              <p>Engaging Kiosk Mode will lock <strong>{targetPackage}</strong> onto external Display <strong>#{selectedDisplayId}</strong>:</p>
              <ul className="kiosk-modal-bullets">
                <li>Escape hotkeys (<code>Alt+Tab</code>, <code>Meta/Super</code>, <code>Esc</code>) will be intercepted.</li>
                <li>The desktop taskbar and window decorations will be hidden/restricted.</li>
                <li>DisplayPort Alt Mode unplug/replug events will automatically re-bind the sandbox.</li>
                <li>Lock mode can only be released via this Web UI Remote Control or Emergency PIN.</li>
              </ul>
            </div>
            <div className="kiosk-modal-actions">
              <button type="button" className="btn btn-outline" onClick={() => setShowConfirmLockModal(false)}>Cancel</button>
              <button type="button" className="btn btn-primary" onClick={handleExecuteLock} disabled={isLocking}>
                {isLocking ? <Loader2 size={13} className="spin" /> : <Lock size={13} />}
                <span>Confirm & Lock Display</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {showEmergencyModal && (
        <div className="kiosk-modal-backdrop">
          <div className="kiosk-modal-content">
            <div className="kiosk-modal-header">
              <div className="kiosk-modal-icon-danger"><ShieldAlert size={20} color="#f85149" /></div>
              <div><h4>EMERGENCY LOCK RELEASE</h4><p>Admin Override to Restore Desktop Freeform Windowing</p></div>
            </div>
            <div className="kiosk-modal-body">
              <p>This will terminate Lock Task Mode on Display #{selectedDisplayId}, restore standard freeform desktop window controls, and re-enable global hotkeys.</p>
              <div style={{ marginTop: '12px' }}>
                <label style={{ fontSize: '11px', color: 'var(--text-muted)', display: 'block', marginBottom: '4px' }}>Admin Authorization PIN / Confirmation:</label>
                <input
                  type="password"
                  className="kiosk-text-input"
                  placeholder="Enter PIN (Default: admin)"
                  value={adminPin}
                  onChange={(e) => setAdminPin(e.target.value)}
                  onKeyDown={(e) => { if (e.key === 'Enter') handleExecuteRelease(); }}
                  autoFocus
                />
              </div>
            </div>
            <div className="kiosk-modal-actions">
              <button type="button" className="btn btn-outline" onClick={() => setShowEmergencyModal(false)}>Cancel</button>
              <button type="button" className="btn btn-danger" onClick={handleExecuteRelease} disabled={isReleasing}>
                {isReleasing ? <Loader2 size={13} className="spin" /> : <Unlock size={13} />}
                <span>Authorize & Release Lock</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};
