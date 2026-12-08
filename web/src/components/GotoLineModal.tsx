import React, { useState, useRef, useEffect } from 'react';
import { Smartphone, ChevronDown, Check, Loader2, Monitor, Keyboard, ArrowRight, Expand, Shrink, Eye, EyeOff } from 'lucide-react';
import { Modal } from '../ConfirmModal';
import type { DeviceInfoData, AlignmentData } from '../types';
import { LiveResponsiveViewport } from './LiveResponsiveViewport';

interface Props {
  isOpen: boolean;
  onClose: () => void;
  deviceInfo: DeviceInfoData | null;
  deviceModel: 'pixel_8' | 'pixel_10';
  alignmentData: AlignmentData;
  showBoundingBoxes: boolean;
  onToggleBoundingBoxes: () => void;
  onSelectSerial: (serial: string) => void;
  onSelectDevice: (model: 'pixel_8' | 'pixel_10') => void;
  onConnectAdbIp: (ip: string) => Promise<void>;
  isConnectingIp: boolean;
  connectStatusMsg: string;
  onCloseKeyboard: () => void;
  isClosingKeyboard: boolean;
  gotoTargetLine: number | string;
  setGotoTargetLine: (val: number | string) => void;
  onGotoLine: () => void;
  isNavigating: boolean;
  navStatus: string;
  onSendControlHome: () => void;
  onSendControlEnd: () => void;
  apiBase: string;
  streamKey: number;
}

export const GotoLineModal: React.FC<Props> = ({
  isOpen, onClose, deviceInfo, deviceModel, alignmentData, showBoundingBoxes, onToggleBoundingBoxes,
  onSelectSerial, onSelectDevice, onConnectAdbIp, isConnectingIp, connectStatusMsg, onCloseKeyboard,
  isClosingKeyboard, gotoTargetLine, setGotoTargetLine, onGotoLine, isNavigating, navStatus,
  onSendControlHome, onSendControlEnd, apiBase, streamKey,
}) => {
  const [showMenu, setShowMenu] = useState(false);
  const [showPreview, setShowPreview] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [mode, setMode] = useState<'desktop' | 'phone'>('desktop');
  const [ipInput, setIpInput] = useState('');
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onOut = (e: MouseEvent) => { if (menuRef.current && !menuRef.current.contains(e.target as Node)) setShowMenu(false); };
    if (showMenu) document.addEventListener('mousedown', onOut);
    return () => document.removeEventListener('mousedown', onOut);
  }, [showMenu]);

  if (!isOpen) return null;

  return (
    <Modal title="Go To Line (Ctrl+G)" onClose={onClose} width={showPreview && expanded ? '880px' : showPreview ? '620px' : '480px'}>
      <div className="ui-section-card" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '8px 10px', marginBottom: '12px', gap: '8px', flexWrap: 'wrap' }}>
        <div className="drawer-device-selector-wrapper" ref={menuRef}>
          <button type="button" className="drawer-device-btn" onClick={() => setShowMenu(p => !p)} style={{ padding: '4px 9px', fontSize: '11.5px' }}>
            <div className={`device-status-dot ${deviceInfo?.connected ? 'online' : 'offline'}`} />
            <Smartphone size={12} color="var(--color-primary)" />
            <span style={{ fontWeight: 700, fontFamily: 'var(--font-mono)' }}>{deviceInfo?.active_model?.toUpperCase() || (deviceModel === 'pixel_8' ? 'PIXEL 8' : 'PIXEL 10')}</span>
            <span style={{ fontSize: '10px', color: 'var(--text-muted)' }}>({deviceInfo?.profile?.lines_per_page || 49}L)</span>
            <ChevronDown size={12} style={{ transform: showMenu ? 'rotate(180deg)' : 'none', transition: 'transform 0.15s ease' }} />
          </button>

          {showMenu && (
            <div className="drawer-device-dropdown" style={{ minWidth: '280px', top: 'calc(100% + 4px)' }}>
              <div className="dropdown-section-title">SWITCH TARGET DEVICE</div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '3px' }}>
                {deviceInfo?.devices && deviceInfo.devices.length > 0 ? (
                  deviceInfo.devices.map((dev) => {
                    const active = deviceInfo.active_serial === dev.serial || (!deviceInfo.active_serial && dev.model.toLowerCase().includes('pixel_8'));
                    return (
                      <div key={dev.serial} className={`device-list-item ${active ? 'active' : ''}`} onClick={() => { onSelectSerial(dev.serial); setShowMenu(false); }} style={{ padding: '6px 8px' }}>
                        <div className="device-item-left">
                          <Smartphone size={13} color={active ? 'var(--color-primary)' : 'var(--text-muted)'} />
                          <div>
                            <div className="device-item-title" style={{ fontSize: '11px', color: active ? 'var(--color-primary)' : 'var(--text-main)' }}>{dev.displayName || dev.model.replace(/_/g, ' ') || 'Android Device'}</div>
                            <div className="device-item-sub" style={{ fontSize: '9px' }}>{dev.serial}</div>
                          </div>
                        </div>
                        {active && <Check size={12} color="var(--color-primary)" />}
                      </div>
                    );
                  })
                ) : <div style={{ padding: '6px', fontSize: '10px', color: 'var(--text-muted)' }}>No ADB devices connected</div>}
              </div>

              <div className="dropdown-section-title" style={{ marginTop: '6px' }}>CONNECT ADB BY IP</div>
              <div className="connect-ip-row">
                <input type="text" className="connect-ip-input" placeholder="192.168.86.xx:5555" value={ipInput} onChange={(e) => setIpInput(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') onConnectAdbIp(ipInput); }} />
                <button type="button" className="btn btn-primary btn-sm" onClick={() => onConnectAdbIp(ipInput)} disabled={isConnectingIp || !ipInput.trim()}>
                  {isConnectingIp ? <Loader2 size={10} className="spin" /> : 'Connect'}
                </button>
              </div>
              {connectStatusMsg && <div style={{ fontSize: '10px', color: connectStatusMsg.includes('✔') ? 'var(--color-primary)' : 'var(--color-danger)', marginTop: '2px' }}>{connectStatusMsg}</div>}

              <div className="dropdown-section-title" style={{ marginTop: '6px' }}>PROFILE CALIBRATION</div>
              <div className="profile-pills-row">
                <button type="button" className={`profile-pill-btn ${deviceModel === 'pixel_8' ? 'active pixel-8' : ''}`} onClick={() => { onSelectDevice('pixel_8'); setShowMenu(false); }}><Smartphone size={10} /><span>PIXEL 8 (49L)</span></button>
                <button type="button" className={`profile-pill-btn ${deviceModel === 'pixel_10' ? 'active pixel-10' : ''}`} onClick={() => { onSelectDevice('pixel_10'); setShowMenu(false); }}><Smartphone size={10} /><span>PIXEL 10 (49L)</span></button>
              </div>

              <div className="dropdown-section-title" style={{ marginTop: '6px' }}>INPUT METHOD &amp; IME</div>
              <div className="ime-control-card">
                <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}><Keyboard size={12} /><span style={{ fontSize: '10px' }}>HID Active</span></div>
                <button type="button" className="btn btn-sm btn-outline" style={{ padding: '2px 6px', height: '20px', fontSize: '9px' }} onClick={onCloseKeyboard} disabled={isClosingKeyboard}>{isClosingKeyboard ? <Loader2 size={10} className="spin" /> : 'Close IME'}</button>
              </div>
            </div>
          )}
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
          <button
            type="button"
            className={`ui-icon-btn ${showPreview ? 'active' : ''}`}
            onClick={() => setShowPreview(p => !p)}
            style={showPreview ? { color: 'var(--color-cyan)', borderColor: 'rgba(96, 165, 250, 0.4)', background: 'var(--color-cyan-soft)' } : undefined}
          >
            <Monitor size={11} />
            <span>{showPreview ? 'Hide Preview' : 'Live Preview'}</span>
          </button>

          {showPreview && (
            <>
              <div className="ui-segmented">
                <button type="button" className={`ui-segmented-btn ${mode === 'desktop' ? 'active' : ''}`} onClick={() => setMode('desktop')} style={{ fontSize: '10px', padding: '2px 7px' }}><Monitor size={10} /><span>Desktop</span></button>
                <button type="button" className={`ui-segmented-btn ${mode === 'phone' ? 'active' : ''}`} onClick={() => setMode('phone')} style={{ fontSize: '10px', padding: '2px 7px' }}><Smartphone size={10} /><span>Phone</span></button>
              </div>
              {mode === 'desktop' && (
                <button type="button" className={`ui-icon-btn ${showBoundingBoxes ? 'active' : ''}`} onClick={onToggleBoundingBoxes} title="Toggle Content Framing">
                  {showBoundingBoxes ? <Eye size={11} /> : <EyeOff size={11} />}
                </button>
              )}
              <button type="button" className="ui-icon-btn" onClick={() => setExpanded(p => !p)} title={expanded ? 'Compact preview' : 'Expand preview'}>
                {expanded ? <Shrink size={11} /> : <Expand size={11} />}
              </button>
            </>
          )}
        </div>
      </div>

      {showPreview && (
        <div className={`live-screen-viewport ${mode === 'phone' ? 'phone-mode' : ''}`} style={{ borderRadius: '8px', border: '1px solid var(--border-color)', marginBottom: '14px', minHeight: expanded ? (mode === 'phone' ? '500px' : '400px') : '220px', maxHeight: expanded ? (mode === 'phone' ? '620px' : '500px') : '300px', transition: 'all 0.2s ease', overflow: 'hidden' }}>
          <LiveResponsiveViewport
            streamUrl={`${apiBase}/api/device/stream?mode=${mode}&t=${streamKey}`}
            fallbackUrl={`${apiBase}/api/device/screen?mode=${mode}&t=${streamKey}`}
            liveMode={mode}
            onSwitchLiveMode={setMode}
            alignmentData={alignmentData}
            showBoundingBoxes={showBoundingBoxes}
            deviceInfo={deviceInfo}
            metaResolution={alignmentData?.resolution}
          />
        </div>
      )}

      <div className="modal-form-group">
        <label style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-secondary)', display: 'block', marginBottom: '6px' }}>TARGET LINE NUMBER (FIRST LINE OF LEFT SIDE GUTTER) *</label>
        <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
          <input type="number" min="1" placeholder="e.g. 8761" className="modal-input" style={{ flex: 1, height: '38px', fontSize: '14px', fontFamily: 'var(--font-mono)' }} value={gotoTargetLine} onChange={(e) => setGotoTargetLine(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); onGotoLine(); } }} autoFocus />
          <button className="btn btn-primary" onClick={onGotoLine} disabled={isNavigating || !gotoTargetLine} style={{ height: '38px', padding: '0 18px', display: 'flex', alignItems: 'center', gap: '6px' }}>
            {isNavigating ? <Loader2 size={14} className="spin" /> : <ArrowRight size={14} />}<span>Go</span>
          </button>
        </div>
        <p style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '6px', lineHeight: 1.4 }}>
          Clicking <strong>Go</strong> will send arrow down keypresses to <strong>{deviceInfo?.active_model || 'the device'}</strong> until the top gutter matches this line.
        </p>
      </div>

      <div style={{ marginTop: '16px', paddingTop: '14px', borderTop: '1px solid var(--border-color)' }}>
        <label style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-secondary)', display: 'block', marginBottom: '8px' }}>HARDWARE KEYBOARD SHORTCUTS ({deviceInfo?.active_model?.toUpperCase() || 'DEVICE'})</label>
        <div style={{ display: 'flex', gap: '10px' }}>
          <button type="button" className="btn btn-outline" style={{ flex: 1, height: '36px', fontSize: '12px', fontFamily: 'var(--font-mono)' }} onClick={onSendControlHome} disabled={isNavigating}>control+home</button>
          <button type="button" className="btn btn-outline" style={{ flex: 1, height: '36px', fontSize: '12px', fontFamily: 'var(--font-mono)' }} onClick={onSendControlEnd} disabled={isNavigating}>control+end</button>
        </div>
      </div>

      {navStatus && (
        <div style={{ marginTop: '14px', padding: '10px 14px', background: 'rgba(255, 255, 255, 0.04)', border: '1px solid var(--border-color)', borderRadius: '6px', fontSize: '12px', color: navStatus.toLowerCase().includes('error') ? '#ff7b72' : 'var(--color-primary)', display: 'flex', alignItems: 'center', gap: '8px' }}>
          {isNavigating && <Loader2 size={13} className="spin" />}<span>{navStatus}</span>
        </div>
      )}
    </Modal>
  );
};
