import { useState, useEffect, useRef } from 'react';
import type { Dispatch, SetStateAction } from 'react';
import type { AlignmentData, DesktopVerificationInfo, DeviceInfoData } from '../types';
import type { TelemetryEvent } from '../TelemetryToaster';
import { api, apiJson } from '../utils/apiClient';

export interface UseDeviceActionsParams {
  deviceInfo: DeviceInfoData | null;
  setDeviceInfo: Dispatch<SetStateAction<DeviceInfoData | null>>;
  deviceModel: 'pixel_10' | 'pixel_8';
  setDeviceModel: Dispatch<SetStateAction<'pixel_10' | 'pixel_8'>>;
  disableDeviceFallback: boolean;
  setDisableDeviceFallback: Dispatch<SetStateAction<boolean>>;
  disabledDevices: string[];
  setDisabledDevices: Dispatch<SetStateAction<string[]>>;
  pixel8Ip: string;
  setPixel8Ip: Dispatch<SetStateAction<string>>;
  pixel10Ip: string;
  setPixel10Ip: Dispatch<SetStateAction<string>>;
  desktopKeyboardProhibited: boolean;
  setDesktopKeyboardProhibited: Dispatch<SetStateAction<boolean>>;
  setDesktopModeEnabled: Dispatch<SetStateAction<boolean>>;
  setDesktopVerification: Dispatch<SetStateAction<DesktopVerificationInfo | null>>;
  setLiveMode: Dispatch<SetStateAction<'desktop' | 'phone'>>;
  setAlignmentData: Dispatch<SetStateAction<AlignmentData>>;
  setStreamKey: Dispatch<SetStateAction<number>>;
  addTelemetryEvent: (category: TelemetryEvent['category'], message: string, data?: any, dag?: TelemetryEvent['dag']) => void;
  fetchData: () => Promise<void>;
  showAlert: (opts: { title: string; message: string; variant?: 'info' | 'warning' | 'danger' }) => Promise<unknown>;
}

export function useDeviceActions(p: UseDeviceActionsParams) {
  const [isConnectingIp, setIsConnectingIp] = useState(false);
  const [connectStatusMsg, setConnectStatusMsg] = useState('');
  const [pairCodeInput, setPairCodeInput] = useState('');
  const [isPairing, setIsPairing] = useState(false);
  const [pairStatusMsg, setPairStatusMsg] = useState('');
  const [isClosingKeyboard, setIsClosingKeyboard] = useState(false);

  // Security / PIN state (strictly separates Teams Passcode vs Phone Unlock PIN on Display #0)
  const [autoEnterPin, setAutoEnterPin] = useState(false);
  const [savedDevicePin, setSavedDevicePin] = useState('2992');
  const [devicePinInput, setDevicePinInput] = useState('2992');
  const isPinDirtyRef = useRef<boolean>(false);
  const [savedPhoneUnlockPin, setSavedPhoneUnlockPin] = useState('1213');
  const [phoneUnlockPinInput, setPhoneUnlockPinInput] = useState('1213');
  const isPhonePinDirtyRef = useRef<boolean>(false);
  const [showPinPassword, setShowPinPassword] = useState(false);
  const [isSavingPin, setIsSavingPin] = useState(false);
  const [isSavingPhonePin, setIsSavingPhonePin] = useState(false);
  const [isCheckingPinPrompt, setIsCheckingPinPrompt] = useState(false);
  const [pinPromptStatus, setPinPromptStatus] = useState<{
    active: boolean;
    details?: string;
    checkedAt?: number;
    screenState?: string;
    screenStateLabel?: string;
    desktopTeamsPinNeededWhite?: boolean;
    phoneFingerprintPromptDetected?: boolean;
    desktopAllWhitePinPromptDetected?: boolean;
    desktopIncorrectPinDetected?: boolean;
    pinErrorDetected?: boolean;
    errorText?: string | null;
    guard?: {
      locked?: boolean;
      attempts_this_incident?: number;
      max_auto_attempts?: number;
      failure_reason?: string | null;
      error_text_detected?: string | null;
      last_outcome?: string;
      last_screen_state?: string;
    };
  } | null>(null);
  const [isEnteringPinManually, setIsEnteringPinManually] = useState(false);
  const [isResettingPinGuard, setIsResettingPinGuard] = useState(false);
  const [manualPinFeedback, setManualPinFeedback] = useState<{ success: boolean; message: string; timestamp: number } | null>(null);

  // Goto Line & Alignment diagnostic state
  const [gotoTargetLine, setGotoTargetLine] = useState<number | string>('');
  const [isNavigating, setIsNavigating] = useState(false);
  const [navStatus, setNavStatus] = useState('');
  const [isCheckingAlignment, setIsCheckingAlignment] = useState(false);
  const [dismissedItems, setDismissedItems] = useState<string[]>(() => {
    try { return JSON.parse(localStorage.getItem('mc_dismissed_alignment_items') || '[]'); } catch { return []; }
  });
  const [fixingClassifierId, setFixingClassifierId] = useState<string | null>(null);
  const [isFixingAll, setIsFixingAll] = useState(false);

  const { setPixel8Ip, setPixel10Ip } = p;
  useEffect(() => {
    if (p.deviceInfo?.pixel_8_address) {
      setPixel8Ip(p.deviceInfo.pixel_8_address);
      localStorage.setItem('mc_pixel_8_address', p.deviceInfo.pixel_8_address);
    }
    if (p.deviceInfo?.pixel_10_address) {
      setPixel10Ip(p.deviceInfo.pixel_10_address);
      localStorage.setItem('mc_pixel_10_address', p.deviceInfo.pixel_10_address);
    }
  }, [p.deviceInfo, setPixel8Ip, setPixel10Ip]);

  const persistModelIp = (targetModel: 'pixel_8' | 'pixel_10', addr: string) => {
    if (!addr || addr.endsWith(':5555')) return;
    if (targetModel === 'pixel_8') {
      p.setPixel8Ip(addr);
      localStorage.setItem('mc_pixel_8_address', addr);
    } else {
      p.setPixel10Ip(addr);
      localStorage.setItem('mc_pixel_10_address', addr);
    }
  };

  const handleSelectSerial = async (serial: string) => {
    try {
      const res = await api('/api/device/select', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ serial }) });
      if (res.ok) {
        const d = await res.json();
        const info = d.device_info || d;
        p.setDeviceInfo(info);
        if (typeof info?.disable_device_fallback === 'boolean') p.setDisableDeviceFallback(info.disable_device_fallback);
        if (Array.isArray(info?.disabled_devices)) p.setDisabledDevices(info.disabled_devices);
        if (info?.active_model) {
          const targetMod = info.active_model.toLowerCase().includes('pixel_8') ? 'pixel_8' : 'pixel_10';
          const disList: string[] = Array.isArray(info.disabled_devices) ? info.disabled_devices : p.disabledDevices;
          if (!disList.includes(targetMod)) {
            p.setDeviceModel(targetMod);
            try { localStorage.setItem('mc_target_device_model', targetMod); } catch {}
          }
        }
        p.setStreamKey(Date.now());
      }
    } catch {}
  };

  const handleToggleDisableFallback = async (disable: boolean) => {
    p.setDisableDeviceFallback(disable);
    try {
      const res = await api('/api/device/fallback-policy', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ disable_device_fallback: disable }),
      });
      if (res.ok) {
        const data = await res.json();
        if (data.device_info) p.setDeviceInfo(data.device_info);
        p.addTelemetryEvent(
          'SYSTEM',
          disable
            ? `Dedicated Device Mode ENABLED: Locked to ${p.deviceModel === 'pixel_8' ? 'Pixel 8' : 'Pixel 10'} (Auto-Fallback Disabled)`
            : 'Auto-Fallback Mode ENABLED between connected devices'
        );
      }
    } catch (err: any) {
      p.addTelemetryEvent('ERROR', `Failed to update fallback policy: ${err.message}`);
    }
  };

  const handleToggleDisableDeviceModel = async (model: 'pixel_8' | 'pixel_10', disabled?: boolean) => {
    const nextDisabled = disabled !== undefined ? disabled : !p.disabledDevices.includes(model);
    p.setDisabledDevices((prev) => {
      const s = new Set(prev);
      if (nextDisabled) s.add(model);
      else s.delete(model);
      return Array.from(s);
    });
    try {
      const res = await api('/api/device/fallback-policy', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ toggle_device_disabled: model, disabled: nextDisabled }),
      });
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data.disabled_devices)) p.setDisabledDevices(data.disabled_devices);
        if (data.device_info) {
          p.setDeviceInfo(data.device_info);
          if (data.device_info.active_model) {
            const nextMod = data.device_info.active_model.toLowerCase().includes('pixel_8') ? 'pixel_8' : 'pixel_10';
            p.setDeviceModel(nextMod);
            try { localStorage.setItem('mc_target_device_model', nextMod); } catch {}
          }
        }
        const devLabel = model === 'pixel_8' ? 'Pixel 8' : 'Pixel 10';
        p.addTelemetryEvent(
          'SYSTEM',
          nextDisabled ? `${devLabel} DISABLED in Small-Fling (Reserved for other app — will never auto-connect or fallback)` : `${devLabel} ENABLED in Small-Fling`
        );
      }
    } catch (err: any) {
      p.addTelemetryEvent('ERROR', `Failed to toggle device availability: ${err.message}`);
    }
  };

  const handleCloseKeyboard = async () => {
    setIsClosingKeyboard(true);
    try {
      const res = await api('/api/device/keyboard/close', { method: 'POST' });
      if (res.ok) p.addTelemetryEvent('SYSTEM', 'IME virtual keyboard dismissed via ADB');
    } finally { setIsClosingKeyboard(false); }
  };

  const handleToggleProhibitKeyboard = async (prohibit?: boolean) => {
    const nextVal = prohibit !== undefined ? prohibit : !p.desktopKeyboardProhibited;
    try {
      const res = await api('/api/device/kiosk/keyboard-prohibit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prohibit: nextVal, serial: p.deviceInfo?.active_serial }),
      });
      if (res.ok) {
        const data = await res.json();
        const effectiveVal = typeof data.desktop_keyboard_prohibited === 'boolean' ? data.desktop_keyboard_prohibited : nextVal;
        p.setDesktopKeyboardProhibited(effectiveVal);
        p.addTelemetryEvent('SYSTEM', effectiveVal ? 'Desktop soft keyboard PROHIBITED at OS level (will never appear when clicking nodes)' : 'Desktop soft keyboard ALLOWED');
      }
    } catch (err: any) {
      p.addTelemetryEvent('ERROR', `Failed to toggle keyboard prohibition: ${err.message}`);
    }
  };

  const handleVerifyDesktopMode = async () => {
    try {
      const res = await api('/api/device/kiosk/desktop-mode/verify');
      if (res.ok) {
        const data = await res.json();
        p.setDesktopVerification(data);
        if (typeof data.desktop_mode_enabled === 'boolean') p.setDesktopModeEnabled(data.desktop_mode_enabled);
        p.addTelemetryEvent('SYSTEM', `Desktop Verification: ${data.message || 'Hardware checked'}`);
      }
    } catch (e: any) {
      p.addTelemetryEvent('ERROR', `Desktop verification error: ${e.message}`);
    }
  };

  const handleToggleDesktopMode = async (enable: boolean) => {
    try {
      const res = await api('/api/device/kiosk/desktop-mode', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enable, enabled: enable, serial: p.deviceInfo?.active_serial }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        const effectiveVal = typeof data.desktop_mode_enabled === 'boolean' ? data.desktop_mode_enabled : enable;
        p.setDesktopModeEnabled(effectiveVal);
        p.setDesktopVerification(data);
        if (effectiveVal) {
          if (data.hardware_connected) {
            p.setLiveMode('desktop');
            p.addTelemetryEvent('SYSTEM', `Desktop Mode ENABLED & CONNECTED: Display #${data.external_display_id || 11} (${data.resolution || 'DP Alt Mode'}). Mouse routed to monitor.`);
          } else {
            p.addTelemetryEvent('SYSTEM', 'Desktop Mode ARMED on Pixel 8: Developer options verified. Ready to plug in USB-C DP Alt Mode cable!');
          }
        } else {
          p.setLiveMode('phone');
          p.addTelemetryEvent('SYSTEM', 'Phone Screen Mode ENABLED: Mouse routed to phone (Display 0), kiosk unlocked, keyboard enabled for authentication.');
        }
        p.setStreamKey(Date.now());
        await p.fetchData();
      } else {
        p.addTelemetryEvent('ERROR', `Failed to toggle desktop mode: ${data.detail || res.statusText || 'Server error'}`);
      }
    } catch (err: any) {
      p.addTelemetryEvent('ERROR', `Failed to toggle desktop mode: ${err.message}`);
    }
  };

  const handleSelectDevice = async (dev: 'pixel_10' | 'pixel_8') => {
    if (p.disabledDevices.includes(dev)) {
      p.addTelemetryEvent('ERROR', `${dev === 'pixel_8' ? 'Pixel 8' : 'Pixel 10'} is currently disabled in Small-Fling. Enable it first in the Device drawer if you wish to select it.`);
      return;
    }
    p.setDeviceModel(dev);
    try {
      localStorage.setItem('mc_target_device_model', dev);
      const matchedDevice = p.deviceInfo?.devices?.find((d) =>
        dev === 'pixel_8'
          ? (d.displayName === 'Pixel 8' || d.model.toLowerCase().includes('pixel_8') || d.raw?.toLowerCase().includes('husky') || (p.pixel8Ip && d.serial === p.pixel8Ip))
          : (d.displayName === 'Pixel 10' || d.model.toLowerCase().includes('pixel_10') || d.raw?.toLowerCase().includes('mustang') || (p.pixel10Ip && d.serial === p.pixel10Ip))
      );
      const targetSerial = matchedDevice?.serial || (dev === 'pixel_8' ? p.pixel8Ip : p.pixel10Ip);
      if (targetSerial && targetSerial.includes(':')) persistModelIp(dev, targetSerial);
      await api('/api/device/select', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ device_model: dev, serial: targetSerial || undefined, disable_device_fallback: p.disableDeviceFallback, disabled_devices: p.disabledDevices }),
      });
      const info = await apiJson<DeviceInfoData>('/api/device/info');
      if (info) {
        p.setDeviceInfo(info);
        if (typeof info.disable_device_fallback === 'boolean') p.setDisableDeviceFallback(info.disable_device_fallback);
        if (Array.isArray(info.disabled_devices)) p.setDisabledDevices(info.disabled_devices);
      }
      p.setStreamKey(Date.now());
    } catch {}
  };

  const handleConnectAdbIp = async (ipTarget?: string, model?: 'pixel_8' | 'pixel_10') => {
    const targetModel = model || p.deviceModel;
    const target = (ipTarget || (targetModel === 'pixel_8' ? p.pixel8Ip : p.pixel10Ip)).trim();
    if (!target) return;
    setIsConnectingIp(true);
    const devLabel = targetModel === 'pixel_8' ? 'Pixel 8' : 'Pixel 10';
    setConnectStatusMsg(`⏳ Connecting to ${devLabel} (${target})...`);
    try {
      const res = await api('/api/device/connect-ip', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ip: target, device_model: targetModel }),
      });
      const d = await res.json().catch(() => ({}));
      const isOk = res.ok && d.status === 'ok' && d.connected !== false;
      persistModelIp(targetModel, d.address || d.detected_connect_address || target);
      if (isOk) {
        setConnectStatusMsg(`✔ Connected to ${devLabel} (${d.address || target})`);
        const info = d.device_info || (await apiJson<DeviceInfoData>('/api/device/info'));
        if (info) p.setDeviceInfo(info);
        p.addTelemetryEvent('SYSTEM', `Connected to ${devLabel} at ${d.address || target} ✔`);
      } else {
        const rawNote = d.output && !String(d.detail || '').includes(d.output) ? ` [ADB: ${d.output}]` : '';
        setConnectStatusMsg(`✕ ${d.detail || d.output || 'Connection failed'}${rawNote}`);
      }
    } catch (e: any) {
      setConnectStatusMsg(`✕ Connect failed: ${e.message}`);
    } finally { setIsConnectingIp(false); }
  };

  const handlePairAdb = async (ipToPair?: string, codeToPair?: string, model?: 'pixel_8' | 'pixel_10') => {
    const targetModel = model || p.deviceModel;
    const target = (ipToPair || (targetModel === 'pixel_8' ? (p.deviceInfo?.pixel_8_pairing_address || p.pixel8Ip) : (p.deviceInfo?.pixel_10_pairing_address || p.pixel10Ip))).trim();
    const code = (codeToPair || pairCodeInput).trim();
    if (!code) { setPairStatusMsg('✕ Please enter the 6-digit pairing code shown on the phone.'); return; }
    setIsPairing(true);
    const devLabel = targetModel === 'pixel_8' ? 'Pixel 8' : 'Pixel 10';
    setPairStatusMsg(`⏳ Pairing ${devLabel} at ${target || 'auto-detected port'}...`);
    try {
      const res = await api('/api/device/pair-ip', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ip: target, code, device_model: targetModel }),
      });
      const d = await res.json().catch(() => ({}));
      persistModelIp(targetModel, d.connect_address || d.detected_connect_address || '');
      if (res.ok && d.status === 'ok' && d.paired === true) {
        setPairCodeInput('');
        const info = d.device_info || (await apiJson<DeviceInfoData>('/api/device/info'));
        if (info) p.setDeviceInfo(info);
        if (d.connected) {
          setPairStatusMsg(`✔ Paired (${d.pair_address || target}) & Connected to ${devLabel} (${d.connect_address})!`);
          setConnectStatusMsg(`✔ Connected to ${devLabel} (${d.connect_address})`);
          p.addTelemetryEvent('SYSTEM', `Paired & connected ${devLabel} at ${d.connect_address} ✔`);
        } else {
          setPairStatusMsg(`⚠ Paired ${devLabel} (${d.pair_address || target}), but connect to ${d.connect_address || 'device'} needs retry: ${d.connect_output || 'Tap Connect'}`);
        }
      } else {
        const rawNote = d.output && !String(d.detail || '').includes(d.output) ? ` [ADB: ${d.output}]` : '';
        setPairStatusMsg(`✕ ${d.detail || d.output || 'Pairing failed — check the 6-digit code and port on the phone'}${rawNote}`);
        p.addTelemetryEvent('ERROR', `${devLabel} pairing failed: ${d.detail || d.output || 'Unknown error'}`);
      }
    } catch (e: any) {
      setPairStatusMsg(`✕ Network error during pairing: ${e.message}`);
    } finally { setIsPairing(false); }
  };

  const handleToggleAutoEnterPin = async (enabled: boolean) => {
    try {
      const res = await api('/api/config', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ auto_enter_pin: enabled }) });
      if (res.ok) {
        setAutoEnterPin(enabled);
        p.addTelemetryEvent('SYSTEM', enabled ? 'Auto Enter PIN ENABLED (Sensitive mode active)' : 'Auto Enter PIN DISABLED (Safe Mode: Corporate lockout prevention active)', undefined, 'system');
      } else {
        const err = await res.json().catch(() => ({}));
        await p.showAlert({ title: 'Config Error', message: err.detail || 'Failed to update PIN setting', variant: 'danger' });
      }
    } catch (e: any) {
      await p.showAlert({ title: 'Network Error', message: e.message, variant: 'danger' });
    }
  };

  const handleSaveDevicePin = async () => {
    setIsSavingPin(true);
    try {
      const pin = devicePinInput.trim();
      const res = await api('/api/config', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ device_pin: pin, teams_pin: pin }) });
      if (res.ok) {
        const saved = await res.json().catch(() => ({}));
        const nextPin = String(saved.teams_pin || saved.device_pin || pin).trim();
        isPinDirtyRef.current = false;
        setSavedDevicePin(nextPin);
        setDevicePinInput(nextPin);
        p.addTelemetryEvent('SYSTEM', `Teams PIN updated to ${nextPin} in secure configuration ✔`, undefined, 'system');
        setManualPinFeedback({ success: true, message: `Teams PIN (${nextPin}) saved to server config & .env (lockout guard reset)`, timestamp: Date.now() });
      } else {
        const err = await res.json().catch(() => ({}));
        await p.showAlert({ title: 'Save Failed', message: err.detail || 'Failed to save PIN', variant: 'danger' });
      }
    } catch (e: any) {
      await p.showAlert({ title: 'Error', message: e.message, variant: 'danger' });
    } finally { setIsSavingPin(false); }
  };

  const handleSavePhoneUnlockPin = async () => {
    setIsSavingPhonePin(true);
    try {
      const pin = phoneUnlockPinInput.trim();
      const res = await api('/api/config', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ phone_unlock_pin: pin }) });
      if (res.ok) {
        const saved = await res.json().catch(() => ({}));
        const nextPin = String(saved.phone_unlock_pin || pin).trim();
        isPhonePinDirtyRef.current = false;
        setSavedPhoneUnlockPin(nextPin);
        setPhoneUnlockPinInput(nextPin);
        p.addTelemetryEvent('SYSTEM', `Phone OS Unlock PIN (Display #0) updated to ${nextPin} ✔`, undefined, 'system');
        setManualPinFeedback({ success: true, message: `Phone Unlock PIN (${nextPin}) saved separately for Display #0 OS Lockscreen`, timestamp: Date.now() });
      } else {
        const err = await res.json().catch(() => ({}));
        await p.showAlert({ title: 'Save Failed', message: err.detail || 'Failed to save Phone Unlock PIN', variant: 'danger' });
      }
    } catch (e: any) {
      await p.showAlert({ title: 'Error', message: e.message, variant: 'danger' });
    } finally { setIsSavingPhonePin(false); }
  };

  const handleCheckPinPromptStatus = async () => {
    setIsCheckingPinPrompt(true);
    try {
      const activeSer = p.deviceInfo?.active_serial || p.deviceInfo?.target_serial;
      const res = await api(activeSer ? `/api/security/pin-status?serial=${encodeURIComponent(activeSer)}` : '/api/security/pin-status');
      if (res.ok) {
        const d = await res.json();
        setPinPromptStatus({
          active: Boolean(d.pin_prompt_active),
          details: d.details || (d.pin_prompt_active ? 'PIN authentication requested' : 'No PIN prompt active'),
          checkedAt: Date.now(),
          screenState: d.screen_state || 'clear',
          screenStateLabel: d.screen_state_label || undefined,
          desktopTeamsPinNeededWhite: Boolean(d.desktop_teams_pin_needed_white),
          phoneFingerprintPromptDetected: Boolean(d.phone_fingerprint_prompt_detected),
          desktopAllWhitePinPromptDetected: Boolean(d.desktop_all_white_pin_prompt_detected),
          desktopIncorrectPinDetected: Boolean(d.desktop_incorrect_pin_detected || d.pin_error_detected),
          pinErrorDetected: Boolean(d.pin_error_detected),
          errorText: d.error_text || null,
          guard: d.teams_pin_guard || undefined,
        });
      }
    } catch {} finally { setIsCheckingPinPrompt(false); }
  };

  const handleResetTeamsPinGuard = async () => {
    setIsResettingPinGuard(true);
    try {
      const res = await api('/api/device/teams-pin-guard/reset', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reason: 'Manual reset from Studio Settings → PIN & Security' }),
      });
      if (res.ok) {
        setManualPinFeedback({ success: true, message: 'Single-try PIN lockout guard reset — ready for next verified attempt.', timestamp: Date.now() });
        p.addTelemetryEvent('SYSTEM', 'Teams PIN single-try lockout guard reset from Settings ✔', undefined, 'system');
        await handleCheckPinPromptStatus();
      }
    } catch (e: any) {
      setManualPinFeedback({ success: false, message: `Failed to reset PIN guard: ${e.message}`, timestamp: Date.now() });
    } finally { setIsResettingPinGuard(false); }
  };

  const handleManualEnterPin = async () => {
    setIsEnteringPinManually(true);
    setManualPinFeedback(null);
    try {
      const activeSer = p.deviceInfo?.active_serial || p.deviceInfo?.target_serial;
      const res = await api('/api/security/enter-pin', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ serial: activeSer, pin: devicePinInput.trim() || undefined, reset_lockout_guard: true }),
      });
      const d = await res.json();
      setManualPinFeedback({ success: Boolean(d.success), message: d.message || (d.success ? 'PIN submitted successfully' : 'PIN entry failed'), timestamp: Date.now() });
      p.addTelemetryEvent('SYSTEM', d.success ? `One-shot PIN entered: ${d.message}` : `PIN entry attempt: ${d.message}`, undefined, 'system');
      setTimeout(handleCheckPinPromptStatus, 1500);
    } catch (e: any) {
      setManualPinFeedback({ success: false, message: `Failed to dispatch PIN: ${e.message}`, timestamp: Date.now() });
    } finally { setIsEnteringPinManually(false); }
  };

  const handleAutoFixViewport = async () => {
    try {
      const res = await api('/api/device/autofix-viewport', { method: 'POST' });
      const d = await res.json();
      if (res.ok) {
        p.setStreamKey(Date.now());
        p.addTelemetryEvent('SYSTEM', 'Viewport auto-fixed & keyboard closed successfully ✔');
      } else {
        p.addTelemetryEvent('SYSTEM', d.detail || 'Failed to auto-fix viewport', undefined, 'system');
      }
    } catch (e: any) {
      p.addTelemetryEvent('SYSTEM', `Error auto-fixing viewport: ${e.message}`, undefined, 'system');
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
        p.setStreamKey(Date.now());
      } else setNavStatus(`Error: ${d.detail || 'Navigation failed'}`);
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
        p.setStreamKey(Date.now());
      } else setNavStatus(`Error: ${d.detail}`);
    } catch (e: any) { setNavStatus(`Error: ${e.message}`); }
    finally { setIsNavigating(false); }
  };

  const handleDismissItem = async (itemId: string, dismissed: boolean) => {
    setDismissedItems((prev) => {
      const next = dismissed ? Array.from(new Set([...prev, itemId])) : prev.filter((x) => x !== itemId);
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
      if (res.ok) p.setAlignmentData(await res.json());
    } finally { setIsCheckingAlignment(false); }
  };

  const applyClassifierResult = (resData: any, label: string) => {
    if (resData.alignment) p.setAlignmentData(resData.alignment);
    p.setStreamKey(Date.now());
    p.addTelemetryEvent('SYSTEM', `Fixed ${resData.fixes_applied?.length ?? 1} ${label} issue(s) ✔`);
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

  const handleDevicePinInputChange = (val: string) => {
    isPinDirtyRef.current = val.trim() !== savedDevicePin;
    setDevicePinInput(val);
  };

  const handlePhoneUnlockPinInputChange = (val: string) => {
    isPhonePinDirtyRef.current = val.trim() !== savedPhoneUnlockPin;
    setPhoneUnlockPinInput(val);
  };

  const resetDevicePinDraft = () => {
    isPinDirtyRef.current = false;
    setDevicePinInput(savedDevicePin);
    isPhonePinDirtyRef.current = false;
    setPhoneUnlockPinInput(savedPhoneUnlockPin);
  };

  return {
    isConnectingIp, connectStatusMsg, isPairing, pairStatusMsg, isClosingKeyboard,
    autoEnterPin, setAutoEnterPin, savedDevicePin, setSavedDevicePin, devicePinInput, setDevicePinInput,
    savedPhoneUnlockPin, setSavedPhoneUnlockPin, phoneUnlockPinInput, setPhoneUnlockPinInput,
    isPinDirtyRef, isPhonePinDirtyRef, handleDevicePinInputChange, handlePhoneUnlockPinInputChange, resetDevicePinDraft,
    showPinPassword, setShowPinPassword, isSavingPin, isSavingPhonePin, isCheckingPinPrompt,
    pinPromptStatus, isEnteringPinManually, isResettingPinGuard, manualPinFeedback, setManualPinFeedback,
    gotoTargetLine, setGotoTargetLine, isNavigating, navStatus, setNavStatus,
    isCheckingAlignment, dismissedItems, fixingClassifierId, isFixingAll,
    handleSelectSerial, handleToggleDisableFallback, handleToggleDisableDeviceModel,
    handleCloseKeyboard, handleToggleProhibitKeyboard, handleVerifyDesktopMode,
    handleToggleDesktopMode, handleSelectDevice, handleConnectAdbIp, handlePairAdb,
    handleToggleAutoEnterPin, handleSaveDevicePin, handleSavePhoneUnlockPin, handleCheckPinPromptStatus, handleManualEnterPin, handleResetTeamsPinGuard,
    handleAutoFixViewport, handleGotoLine, handleSendControlKey,
    handleDismissItem, handleTriggerAlignmentCheck, handleFixClassifier, handleFixAllClassifiers,
  };
}
