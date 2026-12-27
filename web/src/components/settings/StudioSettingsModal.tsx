import React from 'react';
import {
  Activity, AlertTriangle, Check, Cloud, Coins, Cpu, Eye, EyeOff, Key, Lock,
  Monitor, Plus, RefreshCw, ShieldAlert, ShieldCheck, Sliders, Smartphone,
  ToggleLeft, ToggleRight, Zap,
} from 'lucide-react';
import { Modal } from '../../ConfirmModal';
import type { DeviceInfoData, ProjectData, TokenStats } from '../../types';
import type { DeviceHidSettingsController } from '../../hooks/useDeviceHidSettings';

export type StudioSettingsTab = 'pipeline' | 'secrets' | 'security' | 'device' | 'adb_studio';

export interface StudioSettingsModalProps {
  isOpen: boolean;
  settingsTab: StudioSettingsTab;
  onChangeTab: (tab: StudioSettingsTab) => void;
  onClose: () => void;
  activeProject: ProjectData | null;
  deviceInfo: DeviceInfoData | null;
  deviceModel?: 'pixel_10' | 'pixel_8';
  isCurrentDeviceConnected?: boolean;
  adbStudioContent?: React.ReactNode;
  pipelineMode: 'cloud' | 'local';
  isSwitchingPipeline: boolean;
  onTogglePipelineMode: (mode: 'cloud' | 'local') => void;
  tokenStats: TokenStats;
  apiKeyInput: string;
  onApiKeyInputChange: (val: string) => void;
  apiKeyConfigured: boolean;
  onSaveApiKey: () => void;
  autoEnterPin: boolean;
  onToggleAutoEnterPin: (enabled: boolean) => void;
  savedDevicePin: string;
  devicePinInput: string;
  onDevicePinInputChange: (val: string) => void;
  savedPhoneUnlockPin?: string;
  phoneUnlockPinInput?: string;
  onPhoneUnlockPinInputChange?: (val: string) => void;
  isSavingPhonePin?: boolean;
  onSavePhoneUnlockPin?: () => void;
  showPinPassword: boolean;
  onToggleShowPinPassword: () => void;
  isSavingPin: boolean;
  onSaveDevicePin: () => void;
  isCheckingPinPrompt: boolean;
  pinPromptStatus: {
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
  } | null;
  onCheckPinPromptStatus: () => void;
  isEnteringPinManually: boolean;
  onManualEnterPin: () => void;
  isResettingPinGuard?: boolean;
  onResetTeamsPinGuard?: () => void;
  manualPinFeedback: { success: boolean; message: string; timestamp: number } | null;
  hid: DeviceHidSettingsController;
}

const cardStyle: React.CSSProperties = {
  background: 'var(--bg-main)',
  border: '1px solid var(--border-color)',
  borderRadius: '8px',
  padding: '12px 14px',
};

export const StudioSettingsModal: React.FC<StudioSettingsModalProps> = ({
  isOpen, settingsTab, onChangeTab, onClose, activeProject, deviceInfo,
  deviceModel = 'pixel_8', isCurrentDeviceConnected = false, adbStudioContent,
  pipelineMode, isSwitchingPipeline, onTogglePipelineMode, tokenStats,
  apiKeyInput, onApiKeyInputChange, apiKeyConfigured, onSaveApiKey,
  autoEnterPin, onToggleAutoEnterPin, savedDevicePin, devicePinInput, onDevicePinInputChange,
  savedPhoneUnlockPin = '1213', phoneUnlockPinInput = '1213', onPhoneUnlockPinInputChange,
  isSavingPhonePin = false, onSavePhoneUnlockPin,
  showPinPassword, onToggleShowPinPassword, isSavingPin, onSaveDevicePin,
  isCheckingPinPrompt, pinPromptStatus, onCheckPinPromptStatus,
  isEnteringPinManually, onManualEnterPin, isResettingPinGuard = false, onResetTeamsPinGuard,
  manualPinFeedback, hid,
}) => {
  if (!isOpen) return null;

  const displaySpecFields: Array<{ label: string; type?: 'text' | 'number'; value: string | number; onChange: (raw: string) => void }> = [
    {
      label: 'Target DPI',
      value: hid.targetDpiInput,
      onChange: (raw) => {
        const val = Number(raw);
        hid.setTargetDpiInput(val);
        if (val > 0 && hid.displayHeightInput > 0) {
          hid.updateLinesAndPadding(Math.max(10, Math.floor((hid.displayHeightInput / (val / 160.0)) / 16.0)), hid.scrollPaddingLinesInput);
        }
      },
    },
    { label: 'Display Width', value: hid.displayWidthInput, onChange: (raw) => hid.setDisplayWidthInput(Number(raw)) },
    {
      label: 'Display Height',
      value: hid.displayHeightInput,
      onChange: (raw) => {
        const h = Number(raw);
        hid.setDisplayHeightInput(h);
        if (h > 0 && hid.targetDpiInput > 0) {
          hid.updateLinesAndPadding(Math.max(10, Math.floor((h / (hid.targetDpiInput / 160.0)) / 16.0)), hid.scrollPaddingLinesInput);
        }
      },
    },
    { label: 'Display ID', value: hid.displayIdInput, onChange: (raw) => hid.setDisplayIdInput(Number(raw)) },
    { label: 'Lines / Page', value: hid.linesPerPageInput, onChange: (raw) => hid.updateLinesAndPadding(Number(raw), hid.scrollPaddingLinesInput) },
    { label: 'Scroll Padding', value: hid.scrollPaddingLinesInput, onChange: (raw) => hid.updateLinesAndPadding(hid.linesPerPageInput, Number(raw)) },
    { label: 'Init Arrows (Ln 1)', value: hid.arrowCountInitInput, onChange: (raw) => hid.setArrowCountInitInput(Number(raw)) },
    { label: 'Step Arrows', value: hid.arrowCountStepInput, onChange: (raw) => hid.setArrowCountStepInput(Number(raw)) },
    { label: 'Step Size', value: hid.stepSizeInput, onChange: (raw) => hid.setStepSizeInput(Number(raw)) },
    { label: 'Settle Delay (ms)', value: hid.settleDelayInput, onChange: (raw) => hid.setSettleDelayInput(Number(raw)) },
    { label: 'Device Model', type: 'text', value: hid.deviceModelInput, onChange: hid.setDeviceModelInput },
  ];

  const hidKeyFields: Array<{ label: string; value: number; setter: (n: number) => void }> = [
    { label: 'Ctrl Keycode', value: hid.hidCtrlKey, setter: hid.setHidCtrlKey },
    { label: 'Home Keycode', value: hid.hidHomeKey, setter: hid.setHidHomeKey },
    { label: 'End Keycode', value: hid.hidEndKey, setter: hid.setHidEndKey },
    { label: 'Down Keycode', value: hid.hidDownKey, setter: hid.setHidDownKey },
    { label: 'Repeat Delay (ms)', value: hid.hidRepeatDelay, setter: hid.setHidRepeatDelay },
    { label: 'Action Settle (ms)', value: hid.hidActionSettle, setter: hid.setHidActionSettle },
  ];

  return (
    <Modal
      title="Studio Settings"
      width={settingsTab === 'adb_studio' ? '960px' : settingsTab === 'device' ? '720px' : '560px'}
      maxWidth="94vw"
      bodyStyle={settingsTab === 'adb_studio' ? { padding: '12px 16px', maxHeight: '76vh', display: 'flex', flexDirection: 'column', overflow: 'hidden' } : undefined}
      onClose={onClose}
      onConfirm={settingsTab === 'secrets' ? onSaveApiKey : undefined}
      confirmText={settingsTab === 'secrets' ? 'Save Key' : undefined}
    >
      <div className="modal-tabs" data-testid="settings-modal-tabs">
        <button className={`modal-tab ${settingsTab === 'adb_studio' ? 'active' : ''}`} data-testid="settings-tab-adb-studio" onClick={() => onChangeTab('adb_studio')} type="button">
          <span
            style={{
              width: '7px',
              height: '7px',
              borderRadius: '50%',
              background: isCurrentDeviceConnected ? 'var(--color-primary)' : 'var(--color-danger)',
              flexShrink: 0,
            }}
          />
          <Monitor size={14} />
          <span>{deviceModel === 'pixel_10' ? 'Pixel 10' : 'Pixel 8'} &amp; ADB Studio</span>
        </button>
        <button className={`modal-tab ${settingsTab === 'device' ? 'active' : ''}`} data-testid="settings-tab-device" onClick={() => { onChangeTab('device'); hid.handleExtractDeviceHardwareSpecs(); }} type="button">
          <Smartphone size={14} /><span>Device &amp; HID</span>
        </button>
        <button className={`modal-tab ${settingsTab === 'pipeline' ? 'active' : ''}`} data-testid="settings-tab-pipeline" onClick={() => onChangeTab('pipeline')} type="button">
          <Cpu size={14} /><span>Pipeline Engine</span>
        </button>
        <button className={`modal-tab ${settingsTab === 'secrets' ? 'active' : ''}`} data-testid="settings-tab-secrets" onClick={() => onChangeTab('secrets')} type="button">
          <Key size={14} /><span>Secrets</span>
        </button>
        <button className={`modal-tab ${settingsTab === 'security' ? 'active' : ''}`} data-testid="settings-tab-security" onClick={() => { onChangeTab('security'); onCheckPinPromptStatus(); }} type="button">
          <Lock size={14} /><span>PIN &amp; Security</span>
        </button>
      </div>

      {settingsTab === 'adb_studio' ? (
        <div className="settings-adb-studio-host" data-testid="settings-adb-studio-content">
          {adbStudioContent}
        </div>
      ) : settingsTab === 'device' ? (
        <div className="settings-tab-content" style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          <div style={{ ...cardStyle, display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '10px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0 }}>
              <div style={{ width: '8px', height: '8px', borderRadius: '50%', background: deviceInfo?.connected ? '#00ff9d' : '#ff7b72', boxShadow: deviceInfo?.connected ? '0 0 8px rgba(0,255,157,0.5)' : 'none', flexShrink: 0 }} />
              <div style={{ minWidth: 0 }}>
                <div style={{ fontSize: '12px', fontWeight: 700, color: '#f0f6fc', display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <span>{deviceInfo?.connected ? (deviceInfo.active_model || 'Android Device').toUpperCase() : 'NO DEVICE CONNECTED'}</span>
                  {deviceInfo?.active_serial && <span style={{ fontSize: '10px', color: '#8b949e', fontFamily: 'var(--font-mono)' }}>({deviceInfo.active_serial})</span>}
                </div>
                <div style={{ fontSize: '10px', color: '#8b949e', marginTop: '1px' }}>
                  {hid.extractedSpecs
                    ? `Physical: ${hid.extractedSpecs.physical_resolution} @ ${hid.extractedSpecs.physical_dpi} DPI • Display ID: ${hid.extractedSpecs.display_id}`
                    : 'Extract live hardware specs directly over ADB with zero hardcoded values'}
                </div>
              </div>
            </div>
            <button
              type="button"
              onClick={hid.handleExtractDeviceHardwareSpecs}
              disabled={hid.isLoadingSpecs}
              style={{ display: 'flex', alignItems: 'center', gap: '6px', padding: '6px 12px', borderRadius: '6px', background: '#21262d', border: '1px solid #30363d', color: '#58a6ff', fontSize: '11px', fontFamily: 'var(--font-mono)', fontWeight: 700, cursor: hid.isLoadingSpecs ? 'wait' : 'pointer', whiteSpace: 'nowrap' }}
            >
              <RefreshCw size={12} className={hid.isLoadingSpecs ? 'spin' : ''} />
              <span>{hid.isLoadingSpecs ? 'Extracting Specs...' : 'Extract Live Specs'}</span>
            </button>
          </div>

          <div style={{ ...cardStyle, padding: '10px 12px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '10px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flex: 1 }}>
              <label style={{ fontSize: '10px', fontFamily: 'var(--font-mono)', color: 'var(--text-muted)', fontWeight: 700, whiteSpace: 'nowrap' }}>PROFILE PRESET:</label>
              <select className="modal-input" style={{ flex: 1, fontFamily: 'var(--font-mono)', fontSize: '11px', padding: '4px 8px' }} value={hid.selectedProfileId} onChange={(e) => hid.handleSelectProfilePreset(e.target.value)}>
                <option value="custom">⚙ Custom / Current Extraction</option>
                {hid.deviceProfiles.map((pr) => (
                  <option key={pr.id} value={pr.id}>{pr.display_name || pr.name} ({pr.target_dpi} DPI • {pr.display_width}x{pr.display_height})</option>
                ))}
              </select>
            </div>
            <button
              type="button"
              onClick={hid.handleSaveNewProfile}
              disabled={hid.isSavingDeviceProfile}
              style={{ display: 'flex', alignItems: 'center', gap: '4px', padding: '4px 10px', borderRadius: '5px', background: '#21262d', border: '1px solid #30363d', color: '#00ff9d', fontSize: '10px', fontFamily: 'var(--font-mono)', fontWeight: 700, cursor: 'pointer', whiteSpace: 'nowrap' }}
            >
              <Plus size={11} /><span>Save as New Profile</span>
            </button>
          </div>

          <div style={{ ...cardStyle, display: 'flex', flexDirection: 'column', gap: '10px' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <Monitor size={14} color="#58a6ff" />
                <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#f0f6fc' }}>DISPLAY &amp; RESOLUTION CHARACTERISTICS</span>
              </div>
              <span style={{ fontSize: '10px', fontFamily: 'var(--font-mono)', color: '#8b949e' }}>
                DPI Scale Factor: <strong style={{ color: '#58a6ff' }}>{(hid.targetDpiInput / 160).toFixed(3)}x</strong>
              </span>
            </div>

            <div style={{ background: 'rgba(88, 166, 255, 0.08)', border: '1px solid rgba(88, 166, 255, 0.25)', borderRadius: '6px', padding: '8px 12px', display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '11px', fontFamily: 'var(--font-mono)' }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', color: '#58a6ff', fontWeight: 700 }}>
                <span>📐 VIEWPORT SCROLL &amp; ARROW DOWN CALIBRATION</span>
                <span style={{ color: '#00ff9d' }}>Page 1 → 2: {hid.arrowCountInitInput} keys | Page N: {hid.arrowCountStepInput} keys</span>
              </div>
              <div style={{ color: '#8b949e', fontSize: '10px', lineHeight: 1.45 }}>
                <strong>Formula:</strong> Frame 1 (Ln 1..{hid.linesPerPageInput}): ({hid.linesPerPageInput} visible + {hid.scrollPaddingLinesInput} pad) + ({hid.linesPerPageInput} scroll + {hid.scrollPaddingLinesInput} pad) = <span style={{ color: '#00ff9d', fontWeight: 700 }}>{hid.arrowCountInitInput} down arrows</span> → Frame 2 displays Ln {hid.linesPerPageInput + 1}..{hid.linesPerPageInput * 2 + 1}. Subsequent frames: {hid.linesPerPageInput} + {hid.scrollPaddingLinesInput} = <span style={{ color: '#58a6ff', fontWeight: 700 }}>{hid.arrowCountStepInput} down arrows</span>.
              </div>
            </div>

            <div className="device-settings-grid">
              {displaySpecFields.map((f) => (
                <div key={f.label} className="device-spec-card">
                  <span className="device-spec-label">{f.label}</span>
                  <input type={f.type || 'number'} className="device-spec-input" value={f.value} onChange={(e) => f.onChange(e.target.value)} />
                </div>
              ))}
            </div>
          </div>

          <div style={{ ...cardStyle, display: 'flex', flexDirection: 'column', gap: '10px' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <Sliders size={14} color="#00ff9d" />
                <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#f0f6fc' }}>HID CONTROLLER &amp; KEYCODES</span>
              </div>
              <span style={{ fontSize: '10px', fontFamily: 'var(--font-mono)', color: '#8b949e' }}>Android Linux Input Keycodes</span>
            </div>

            <div className="device-settings-grid">
              {hidKeyFields.map((f) => (
                <div key={f.label} className="device-spec-card">
                  <span className="device-spec-label">{f.label}</span>
                  <input type="number" className="device-spec-input" value={f.value} onChange={(e) => f.setter(Number(e.target.value))} />
                </div>
              ))}
              <div className="device-spec-card">
                <span className="device-spec-label">Dispatch Method</span>
                <select className="device-spec-input" style={{ height: '28px', padding: '0 4px', fontSize: '11px', fontFamily: 'var(--font-mono)' }} value={hid.hidDispatchMethod} onChange={(e) => hid.setHidDispatchMethod(e.target.value)}>
                  <option value="accelerated_batch">⚡ Accelerated Batch</option>
                  <option value="single">Sequential Single</option>
                  <option value="piped">Piped Shell</option>
                </select>
              </div>
            </div>
          </div>

          <div style={{ ...cardStyle, background: hid.lockDeviceInput ? 'rgba(210, 153, 34, 0.08)' : 'var(--bg-main)', borderColor: hid.lockDeviceInput ? 'rgba(210, 153, 34, 0.35)' : 'var(--border-color)', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px' }}>
            <div style={{ flex: 1 }}>
              <div style={{ fontSize: '12px', fontWeight: 700, color: hid.lockDeviceInput ? '#e3b341' : '#f0f6fc', display: 'flex', alignItems: 'center', gap: '6px' }}>
                <Lock size={14} color={hid.lockDeviceInput ? '#e3b341' : '#8b949e'} />
                <span>Lock Active Project ({activeProject?.name || 'Selected'}) to this Device</span>
              </div>
              <div style={{ fontSize: '10px', color: '#8b949e', marginTop: '3px', lineHeight: 1.45 }}>
                {hid.lockDeviceInput
                  ? `Project strictly locked to ${hid.deviceNameInput || hid.deviceModelInput} (${hid.targetDpiInput} DPI). DAG runs will block execution if a different device model is connected to avoid mismatched page scaling.`
                  : 'Project is unlocked. DAG runs will dynamically extract characteristics and adapt settings to whichever device is plugged in.'}
              </div>
            </div>
            <button
              type="button"
              onClick={hid.handleToggleProjectLock}
              style={{ display: 'flex', alignItems: 'center', gap: '6px', padding: '6px 12px', borderRadius: '6px', border: `1px solid ${hid.lockDeviceInput ? '#d29922' : '#30363d'}`, background: hid.lockDeviceInput ? 'rgba(210, 153, 34, 0.25)' : '#21262d', color: hid.lockDeviceInput ? '#e3b341' : '#8b949e', fontSize: '11px', fontFamily: 'var(--font-mono)', fontWeight: 700, cursor: 'pointer', whiteSpace: 'nowrap' }}
            >
              {hid.lockDeviceInput ? <ToggleRight size={16} /> : <ToggleLeft size={16} />}
              <span>{hid.lockDeviceInput ? 'LOCKED' : 'UNLOCKED'}</span>
            </button>
          </div>

          {hid.deviceConfigFeedback && (
            <div style={{ padding: '8px 12px', borderRadius: '6px', background: hid.deviceConfigFeedback.success ? 'rgba(0, 255, 157, 0.12)' : 'rgba(248, 81, 73, 0.15)', border: `1px solid ${hid.deviceConfigFeedback.success ? 'rgba(0, 255, 157, 0.3)' : 'rgba(248, 81, 73, 0.35)'}`, fontSize: '11px', color: hid.deviceConfigFeedback.success ? '#00ff9d' : '#ff7b72', display: 'flex', alignItems: 'center', gap: '6px' }}>
              {hid.deviceConfigFeedback.success ? <Check size={14} /> : <AlertTriangle size={14} />}
              <span>{hid.deviceConfigFeedback.message}</span>
            </div>
          )}

          <div className="device-action-btn-row">
            <button
              type="button"
              onClick={hid.handleApplyCharacteristicsToDevice}
              disabled={hid.isApplyingCharacteristics}
              style={{ display: 'flex', alignItems: 'center', gap: '6px', padding: '8px 14px', borderRadius: '6px', background: 'rgba(56, 139, 253, 0.2)', border: '1px solid #388bfd', color: '#58a6ff', fontSize: '11px', fontFamily: 'var(--font-mono)', fontWeight: 700, cursor: hid.isApplyingCharacteristics ? 'wait' : 'pointer' }}
            >
              <Monitor size={13} />
              <span>{hid.isApplyingCharacteristics ? 'Applying to Device...' : 'Apply to Device Hardware'}</span>
            </button>
            <button
              type="button"
              onClick={hid.handleSaveProjectDeviceSettings}
              disabled={!activeProject}
              style={{ display: 'flex', alignItems: 'center', gap: '6px', padding: '8px 16px', borderRadius: '6px', background: 'var(--color-primary)', border: 'none', color: '#000', fontSize: '11px', fontFamily: 'var(--font-mono)', fontWeight: 800, cursor: activeProject ? 'pointer' : 'not-allowed', opacity: activeProject ? 1 : 0.5, boxShadow: '0 0 12px var(--color-primary-glow)' }}
            >
              <Check size={13} /><span>Save to Active Project</span>
            </button>
          </div>
        </div>
      ) : settingsTab === 'pipeline' ? (
        <div className="settings-tab-content">
          <div className="pipeline-choices">
            <div className={`pipeline-choice-card ${pipelineMode === 'cloud' ? 'active cloud-active' : ''}`} onClick={() => !isSwitchingPipeline && onTogglePipelineMode('cloud')} role="button" tabIndex={0} style={!apiKeyConfigured ? { opacity: 0.75 } : undefined}>
              <div className="pipeline-choice-icon" style={{ color: '#58a6ff' }}><Cloud size={18} /></div>
              <div className="pipeline-choice-info">
                <div className="pipeline-choice-title">
                  <span>Cloud Pipeline (Gemini 2.5 Flash)</span>
                  {pipelineMode === 'cloud' && <span className="badge-active-pill" style={{ background: 'rgba(88, 166, 255, 0.15)', color: '#58a6ff', borderColor: 'rgba(88, 166, 255, 0.3)' }}>ACTIVE</span>}
                  {!apiKeyConfigured && <span className="badge-active-pill" style={{ background: 'rgba(255, 123, 114, 0.15)', color: '#ff7b72', borderColor: 'rgba(255, 123, 114, 0.3)', marginLeft: '6px' }}>NO KEY</span>}
                </div>
                <p className="pipeline-choice-desc">Fast, high-fidelity cloud vision model. Processes settled frames with zero local GPU load.{!apiKeyConfigured && ' (Requires API key in Secrets)'}</p>
              </div>
            </div>
            <div className={`pipeline-choice-card ${pipelineMode === 'local' ? 'active' : ''}`} onClick={() => !isSwitchingPipeline && onTogglePipelineMode('local')} role="button" tabIndex={0}>
              <div className="pipeline-choice-icon" style={{ color: 'var(--color-primary)' }}><Zap size={18} /></div>
              <div className="pipeline-choice-info">
                <div className="pipeline-choice-title">
                  <span>Local Pipeline (MiniCPM-V 2.6)</span>
                  {pipelineMode === 'local' && <span className="badge-active-pill">ACTIVE</span>}
                  {!apiKeyConfigured && <span className="badge-active-pill" style={{ background: 'rgba(56, 139, 253, 0.15)', color: '#58a6ff', borderColor: 'rgba(56, 139, 253, 0.3)', marginLeft: '6px' }}>DEFAULT</span>}
                </div>
                <p className="pipeline-choice-desc">100% offline vision-language model execution via local engine. Zero network calls.</p>
              </div>
            </div>
          </div>
          <div className="token-metrics-box">
            <div className="token-metrics-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}><Coins size={13} color="var(--color-primary)" /><span>TOKEN USAGE</span></div>
              <span style={{ color: 'var(--color-primary)', fontWeight: 700 }}>${tokenStats.estimated_cost_usd.toFixed(4)} USD</span>
            </div>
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
            <span style={{ fontSize: '10px', fontFamily: 'var(--font-mono)', fontWeight: 700, padding: '2px 8px', borderRadius: '12px', background: apiKeyConfigured ? 'rgba(0, 255, 157, 0.12)' : 'rgba(255, 123, 114, 0.12)', color: apiKeyConfigured ? 'var(--color-primary)' : '#ff7b72' }}>
              {apiKeyConfigured ? '● ACTIVE' : '○ NOT CONFIGURED'}
            </span>
          </div>
          <input type="password" placeholder={apiKeyConfigured ? '••••••••••••••••' : 'AIzaSy...'} className="modal-input" style={{ width: '100%', fontFamily: 'var(--font-mono)', fontSize: '12px' }} value={apiKeyInput} onChange={(e) => onApiKeyInputChange(e.target.value)} autoFocus />
        </div>
      ) : (
        <div className="settings-tab-content" style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          <div style={{ background: autoEnterPin ? 'rgba(210, 153, 34, 0.1)' : 'rgba(35, 134, 54, 0.1)', border: `1px solid ${autoEnterPin ? 'rgba(210, 153, 34, 0.35)' : 'rgba(35, 134, 54, 0.35)'}`, borderRadius: '8px', padding: '12px 14px' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '6px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                {autoEnterPin ? <ShieldAlert size={16} color="#d29922" /> : <ShieldCheck size={16} color="#00ff9d" />}
                <span style={{ fontSize: '12px', fontWeight: 700, color: autoEnterPin ? '#e3b341' : '#00ff9d' }}>
                  {autoEnterPin ? 'AUTONOMOUS PIN ENTRY ACTIVE' : 'CORPORATE LOCKOUT PREVENTION ACTIVE (SAFE)'}
                </span>
              </div>
              <span style={{ fontSize: '9px', fontFamily: 'var(--font-mono)', fontWeight: 800, padding: '2px 8px', borderRadius: '10px', background: autoEnterPin ? 'rgba(210, 153, 34, 0.2)' : 'rgba(0, 255, 157, 0.15)', color: autoEnterPin ? '#e3b341' : '#00ff9d' }}>
                {autoEnterPin ? 'AUTO SUBMIT' : 'SAFE MODE'}
              </span>
            </div>
            <p style={{ fontSize: '11px', color: '#c9d1d9', margin: 0, lineHeight: 1.45 }}>
              {autoEnterPin
                ? `Single-try dual-display flow active (Teams PIN: ${savedDevicePin || devicePinInput || '2992'}). Detects all-white Teams Desktop + Phone Fingerprint prompt → sends HID ESC → verifies Phone fingerprint dismissed & Desktop white PIN prompt → enters Teams PIN + HID Enter once. On "Incorrect PIN", automated input stops immediately & sends a HIGH-PRIORITY alert to Small Fling Monitor.`
                : 'Safe Mode active: automated PIN entry is disabled. Small-Fling will send HID ESC only to clear biometric overlays and wait for your manual confirmation below.'}
            </p>
          </div>

          {pinPromptStatus?.guard?.locked && (
            <div style={{ background: 'rgba(248, 81, 73, 0.14)', border: '1px solid #f85149', borderRadius: '8px', padding: '10px 12px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '10px' }}>
              <div style={{ display: 'flex', alignItems: 'flex-start', gap: '8px', flex: 1 }}>
                <AlertTriangle size={16} color="#ff7b72" style={{ flexShrink: 0, marginTop: '1px' }} />
                <div>
                  <div style={{ fontSize: '11px', fontWeight: 800, color: '#ff7b72', fontFamily: 'var(--font-mono)' }}>
                    AUTOMATED INPUT STOPPED · SINGLE-TRY LOCKOUT GUARD TRIPPED
                  </div>
                  <div style={{ fontSize: '11px', color: '#f0f6fc', marginTop: '2px', lineHeight: 1.35 }}>
                    {pinPromptStatus.guard.failure_reason || 'Teams rejected PIN ("Incorrect PIN") — high-priority stall alert sent to Small Fling Monitor.'}
                  </div>
                </div>
              </div>
              {onResetTeamsPinGuard && (
                <button
                  type="button"
                  id="reset-teams-pin-guard-btn"
                  disabled={isResettingPinGuard}
                  onClick={onResetTeamsPinGuard}
                  style={{ padding: '6px 10px', borderRadius: '6px', background: '#da3633', color: '#fff', border: 'none', fontSize: '10px', fontFamily: 'var(--font-mono)', fontWeight: 700, cursor: isResettingPinGuard ? 'wait' : 'pointer', whiteSpace: 'nowrap' }}
                >
                  {isResettingPinGuard ? 'Resetting...' : 'Reset Guard'}
                </button>
              )}
            </div>
          )}

          <div style={{ ...cardStyle, display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px' }}>
            <div style={{ flex: 1 }}>
              <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-main)', marginBottom: '3px' }}>Auto Enter Teams PIN (Single Try)</div>
              <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>Automatically send HID ESC + Teams Passcode ({savedDevicePin || devicePinInput || '2992'}) + HID Enter once; stops on "Incorrect PIN"</div>
            </div>
            <button
              type="button"
              id="toggle-auto-enter-pin-btn"
              onClick={() => onToggleAutoEnterPin(!autoEnterPin)}
              style={{ display: 'flex', alignItems: 'center', gap: '6px', padding: '6px 12px', borderRadius: '6px', border: `1px solid ${autoEnterPin ? '#2ea043' : '#30363d'}`, background: autoEnterPin ? '#238636' : '#21262d', color: '#fff', fontSize: '11px', fontWeight: 700, cursor: 'pointer', transition: 'all 0.15s ease' }}
            >
              {autoEnterPin ? <><ToggleRight size={16} /><span>ENABLED</span></> : <><ToggleLeft size={16} /><span>DISABLED (SAFE)</span></>}
            </button>
          </div>

          <div style={cardStyle}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
              <label style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: 'var(--text-muted)', fontWeight: 600 }}>TEAMS / INTUNE PASSCODE (.ENV: TEAMS_PIN)</label>
              <span style={{ fontSize: '10px', color: '#8b949e', fontFamily: 'var(--font-mono)' }}>Desktop Display · Single-Try HID</span>
            </div>
            <div style={{ display: 'flex', gap: '8px' }}>
              <div style={{ position: 'relative', flex: 1 }}>
                <input
                  id="device-pin-input"
                  type={showPinPassword ? 'text' : 'password'}
                  placeholder="2992"
                  className="modal-input"
                  style={{ width: '100%', fontFamily: 'var(--font-mono)', fontSize: '13px', letterSpacing: '2px', paddingRight: '36px' }}
                  value={devicePinInput}
                  onChange={(e) => onDevicePinInputChange(e.target.value)}
                  onKeyDown={(e) => { if (e.key === 'Enter' && devicePinInput.trim() && !isSavingPin) { e.preventDefault(); onSaveDevicePin(); } }}
                />
                <button
                  type="button"
                  onClick={onToggleShowPinPassword}
                  style={{ position: 'absolute', right: '8px', top: '50%', transform: 'translateY(-50%)', background: 'none', border: 'none', color: '#8b949e', cursor: 'pointer', display: 'flex', padding: '2px' }}
                  title={showPinPassword ? 'Hide PIN' : 'Show PIN'}
                >
                  {showPinPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                </button>
              </div>
              <button
                type="button"
                id="save-device-pin-btn"
                disabled={isSavingPin || !devicePinInput.trim()}
                onClick={onSaveDevicePin}
                style={{ padding: '0 14px', background: '#21262d', border: '1px solid #30363d', borderRadius: '6px', color: '#58a6ff', fontSize: '11px', fontFamily: 'var(--font-mono)', fontWeight: 700, cursor: isSavingPin ? 'wait' : 'pointer' }}
              >
                {isSavingPin ? 'Saving...' : 'Save Teams PIN'}
              </button>
            </div>
            {onPhoneUnlockPinInputChange && onSavePhoneUnlockPin && (
              <div style={{ marginTop: '10px', paddingTop: '10px', borderTop: '1px solid #21262d' }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '6px' }}>
                  <label style={{ fontSize: '10px', fontFamily: 'var(--font-mono)', color: '#8b949e', fontWeight: 600 }}>PHONE OS LOCKSCREEN PIN (.ENV: PHONE_UNLOCK_PIN)</label>
                  <span style={{ fontSize: '10px', color: '#8b949e', fontFamily: 'var(--font-mono)' }}>Display #0 Keyguard Only ({savedPhoneUnlockPin})</span>
                </div>
                <div style={{ display: 'flex', gap: '8px' }}>
                  <input
                    id="phone-unlock-pin-input"
                    type={showPinPassword ? 'text' : 'password'}
                    placeholder="1213"
                    className="modal-input"
                    style={{ flex: 1, fontFamily: 'var(--font-mono)', fontSize: '12px', letterSpacing: '2px' }}
                    value={phoneUnlockPinInput}
                    onChange={(e) => onPhoneUnlockPinInputChange(e.target.value)}
                    onKeyDown={(e) => { if (e.key === 'Enter' && phoneUnlockPinInput.trim() && !isSavingPhonePin) { e.preventDefault(); onSavePhoneUnlockPin(); } }}
                  />
                  <button
                    type="button"
                    id="save-phone-pin-btn"
                    disabled={isSavingPhonePin || !phoneUnlockPinInput.trim()}
                    onClick={onSavePhoneUnlockPin}
                    style={{ padding: '0 12px', background: '#21262d', border: '1px solid #30363d', borderRadius: '6px', color: '#8b949e', fontSize: '11px', fontFamily: 'var(--font-mono)', fontWeight: 700, cursor: isSavingPhonePin ? 'wait' : 'pointer' }}
                  >
                    {isSavingPhonePin ? 'Saving...' : 'Save Phone PIN'}
                  </button>
                </div>
              </div>
            )}
          </div>

          <div style={cardStyle}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <Activity size={14} color="#58a6ff" />
                <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#f0f6fc' }}>DUAL-DISPLAY DETECTOR &amp; MANUAL CONTROL</span>
              </div>
              <button type="button" id="check-pin-screen-btn" onClick={onCheckPinPromptStatus} disabled={isCheckingPinPrompt} style={{ display: 'flex', alignItems: 'center', gap: '4px', background: 'none', border: 'none', color: '#58a6ff', fontSize: '10px', fontFamily: 'var(--font-mono)', cursor: isCheckingPinPrompt ? 'wait' : 'pointer', padding: '2px 4px' }}>
                <RefreshCw size={11} className={isCheckingPinPrompt ? 'spin' : ''} />
                <span>{isCheckingPinPrompt ? 'Checking...' : 'Check Both Screens'}</span>
              </button>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '8px 10px', background: '#0a0d12', borderRadius: '6px', marginBottom: '8px', border: '1px solid #21262d' }}>
              <div style={{ fontSize: '11px', color: '#8b949e' }}>PIN Prompt Detector:</div>
              <div>
                {pinPromptStatus ? (
                  <span style={{ fontSize: '10px', fontFamily: 'var(--font-mono)', fontWeight: 700, padding: '2px 8px', borderRadius: '4px', background: pinPromptStatus.desktopIncorrectPinDetected ? 'rgba(248, 81, 73, 0.28)' : pinPromptStatus.active ? 'rgba(210, 153, 34, 0.22)' : 'rgba(35, 134, 54, 0.2)', color: pinPromptStatus.desktopIncorrectPinDetected ? '#ff7b72' : pinPromptStatus.active ? '#e3b341' : '#00ff9d', border: `1px solid ${pinPromptStatus.desktopIncorrectPinDetected ? '#f85149' : pinPromptStatus.active ? '#d29922' : '#238636'}` }}>
                    {pinPromptStatus.desktopIncorrectPinDetected
                      ? '⛔ INCORRECT PIN (STOPPED)'
                      : pinPromptStatus.active
                        ? `● ${(pinPromptStatus.screenStateLabel || 'PIN PROMPT DETECTED').toUpperCase()}`
                        : '○ NO PROMPT (READY)'}
                  </span>
                ) : (
                  <span style={{ fontSize: '10px', color: '#8b949e', fontFamily: 'var(--font-mono)' }}>Ready to verify</span>
                )}
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '6px', marginBottom: '10px' }}>
              {[
                { label: '1. Desktop All-White (PIN Needed)', active: Boolean(pinPromptStatus?.desktopTeamsPinNeededWhite), danger: false },
                { label: '2. Phone Fingerprint Prompt', active: Boolean(pinPromptStatus?.phoneFingerprintPromptDetected), danger: false },
                { label: '3. All-White Teams PIN Prompt', active: Boolean(pinPromptStatus?.desktopAllWhitePinPromptDetected), danger: false },
                { label: '4. All-White "Incorrect PIN"', active: Boolean(pinPromptStatus?.desktopIncorrectPinDetected), danger: true },
              ].map((st) => (
                <div key={st.label} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '5px 8px', borderRadius: '5px', background: st.active ? (st.danger ? 'rgba(248, 81, 73, 0.18)' : 'rgba(210, 153, 34, 0.16)') : '#0a0d12', border: `1px solid ${st.active ? (st.danger ? '#f85149' : '#d29922') : '#21262d'}`, fontSize: '10px', fontFamily: 'var(--font-mono)' }}>
                  <span style={{ color: st.active ? '#f0f6fc' : '#8b949e' }}>{st.label}</span>
                  <span style={{ fontWeight: 700, color: st.active ? (st.danger ? '#ff7b72' : '#e3b341') : '#484f58' }}>{st.active ? 'ON' : '—'}</span>
                </div>
              ))}
            </div>

            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '10px' }}>
              <p style={{ fontSize: '11px', color: '#8b949e', margin: 0, lineHeight: 1.4 }}>
                Observes Desktop &amp; Phone simultaneously: sends HID ESC if fingerprint is active, verifies white PIN prompt, then enters Teams PIN {devicePinInput || '2992'} + HID Enter once.
              </p>
              <button
                type="button"
                id="enter-pin-now-btn"
                onClick={onManualEnterPin}
                disabled={isEnteringPinManually}
                style={{ display: 'flex', alignItems: 'center', gap: '6px', padding: '8px 14px', borderRadius: '6px', background: isEnteringPinManually ? '#21262d' : '#1f6feb', color: '#fff', fontSize: '11px', fontFamily: 'var(--font-mono)', fontWeight: 800, border: 'none', cursor: isEnteringPinManually ? 'wait' : 'pointer', whiteSpace: 'nowrap', boxShadow: '0 0 10px rgba(31, 111, 235, 0.3)' }}
              >
                {isEnteringPinManually ? <><RefreshCw size={13} className="spin" /><span>Entering...</span></> : <><Lock size={13} /><span>Enter PIN Now</span></>}
              </button>
            </div>

            {manualPinFeedback && (
              <div style={{ marginTop: '10px', padding: '8px 10px', borderRadius: '6px', background: manualPinFeedback.success ? 'rgba(35, 134, 54, 0.15)' : 'rgba(248, 81, 73, 0.15)', border: `1px solid ${manualPinFeedback.success ? '#238636' : '#f85149'}`, fontSize: '11px', color: manualPinFeedback.success ? '#7ee787' : '#ff7b72', display: 'flex', alignItems: 'center', gap: '6px' }}>
                {manualPinFeedback.success ? <Check size={14} /> : <AlertTriangle size={14} />}
                <span>{manualPinFeedback.message}</span>
              </div>
            )}
          </div>
        </div>
      )}
    </Modal>
  );
};
