import React from 'react';
import { RefreshCw, Loader2, CheckCircle2, AlertTriangle } from 'lucide-react';

export interface WirelessAdbPanelProps {
  variant?: 'full' | 'compact';
  deviceLabel?: string;
  mode?: 'connect' | 'pair';
  onModeChange?: (mode: 'connect' | 'pair') => void;
  connectIp: string;
  onConnectIpChange: (value: string) => void;
  connectPlaceholder?: string;
  onConnect: () => void;
  isConnecting?: boolean;
  connectStatusMsg?: string;
  liveConnectAddress?: string | null;
  livePairAddress?: string | null;
  showMdnsConnectLabel?: boolean;
  showPairingDetectorStrip?: boolean;
  isUsingConnectPortForPair?: boolean;
  pairIp?: string;
  onPairIpChange?: (value: string) => void;
  pairIpPlaceholder?: string;
  pairCode?: string;
  onPairCodeChange?: (value: string) => void;
  pairCodePlaceholder?: string;
  onPair?: () => void;
  isPairing?: boolean;
  pairStatusMsg?: string;
  onRefreshMdns?: () => void;
  isScanningMdns?: boolean;
  refreshMdnsTitle?: string;
}

export const WirelessAdbPanel: React.FC<WirelessAdbPanelProps> = ({
  variant = 'full',
  deviceLabel = 'PIXEL 8',
  mode = 'connect',
  onModeChange,
  connectIp,
  onConnectIpChange,
  connectPlaceholder = '192.168.86.xx:5555',
  onConnect,
  isConnecting = false,
  connectStatusMsg = '',
  liveConnectAddress = null,
  livePairAddress = null,
  showMdnsConnectLabel = false,
  showPairingDetectorStrip = false,
  isUsingConnectPortForPair = false,
  pairIp = '',
  onPairIpChange,
  pairIpPlaceholder = '192.168.86.85:41143',
  pairCode = '',
  onPairCodeChange,
  pairCodePlaceholder = '6-digit Pairing Code',
  onPair,
  isPairing = false,
  pairStatusMsg = '',
  onRefreshMdns,
  isScanningMdns = false,
  refreshMdnsTitle,
}) => {
  if (variant === 'compact') {
    return (
      <>
        <div className="connect-ip-row">
          <input
            type="text"
            className="connect-ip-input"
            placeholder={connectPlaceholder}
            value={connectIp}
            onChange={(e) => onConnectIpChange(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') onConnect();
            }}
          />
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={onConnect}
            disabled={isConnecting || !connectIp.trim()}
          >
            {isConnecting ? <Loader2 size={10} className="spin" /> : 'Connect'}
          </button>
        </div>
        {connectStatusMsg && (
          <div
            style={{
              fontSize: '10px',
              color: connectStatusMsg.includes('✔') ? 'var(--color-primary)' : 'var(--color-danger)',
              marginTop: '2px',
            }}
          >
            {connectStatusMsg}
          </div>
        )}
      </>
    );
  }

  const isConnectSuccess = Boolean(connectStatusMsg && connectStatusMsg.trim().startsWith('✔'));
  const isPairSuccess = Boolean(pairStatusMsg && pairStatusMsg.trim().startsWith('✔'));
  const isPairWarn = Boolean(pairStatusMsg && pairStatusMsg.trim().startsWith('⚠'));

  return (
    <div
      className="device-configure-inline"
      onClick={(e) => e.stopPropagation()}
      style={{ display: 'flex', flexDirection: 'column', gap: '8px', padding: '10px' }}
    >
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
          <span style={{ fontSize: '10px', fontWeight: 800, letterSpacing: '0.04em', color: 'var(--text-muted)' }}>
            {deviceLabel.toUpperCase()} WIRELESS ADB
          </span>
          {onRefreshMdns && (
            <button
              type="button"
              className="btn btn-sm btn-outline"
              style={{
                padding: '1px 6px',
                fontSize: '9px',
                height: '19px',
                display: 'inline-flex',
                alignItems: 'center',
                gap: '3px',
              }}
              onClick={onRefreshMdns}
              disabled={isScanningMdns}
              title={refreshMdnsTitle}
            >
              <RefreshCw size={9} className={isScanningMdns ? 'spin' : ''} />
              <span>{isScanningMdns ? 'Scanning...' : 'Auto-Detect Port'}</span>
            </button>
          )}
        </div>
        {onModeChange && (
          <div className="adb-mode-tabs">
            <button
              type="button"
              className={`adb-tab-btn ${mode === 'connect' ? 'active' : ''}`}
              onClick={() => onModeChange('connect')}
            >
              Connect
            </button>
            <button
              type="button"
              className={`adb-tab-btn pair-tab ${mode === 'pair' ? 'active' : ''}`}
              onClick={() => onModeChange('pair')}
            >
              Pair New
            </button>
          </div>
        )}
      </div>

      {mode === 'connect' ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
          {showMdnsConnectLabel && (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '9.5px', color: 'var(--text-muted)' }}>
              <span style={{ fontWeight: 700 }}>WIRELESS DEBUGGING IP : PORT</span>
              {liveConnectAddress && (
                <span style={{ color: '#00ff9d', fontFamily: 'var(--font-mono)' }}>
                  mDNS Live: {liveConnectAddress}
                </span>
              )}
            </div>
          )}
          <div className="connect-ip-row">
            <input
              type="text"
              className="connect-ip-input"
              placeholder={connectPlaceholder}
              value={connectIp}
              onChange={(e) => onConnectIpChange(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') onConnect();
              }}
            />
            <button
              type="button"
              className="btn btn-primary"
              style={{ padding: '2px 10px', height: '26px', fontSize: '10.5px', fontWeight: 700 }}
              onClick={onConnect}
              disabled={isConnecting || !connectIp.trim()}
            >
              {isConnecting ? <Loader2 size={11} className="spin" /> : 'Connect'}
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
                gap: '7px',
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
          {showPairingDetectorStrip && (
            <div
              style={{
                padding: '6px 8px',
                borderRadius: '5px',
                background: livePairAddress ? 'rgba(163, 113, 247, 0.14)' : 'rgba(210, 153, 34, 0.12)',
                border: `1px solid ${livePairAddress ? 'rgba(163, 113, 247, 0.45)' : 'rgba(210, 153, 34, 0.4)'}`,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '6px',
                fontSize: '9.5px',
              }}
            >
              {livePairAddress ? (
                <>
                  <span style={{ color: '#e2c5ff', fontWeight: 600 }}>
                    🟢 Phone Pairing Popup Detected:{' '}
                    <strong style={{ fontFamily: 'var(--font-mono)', color: '#fff' }}>{livePairAddress}</strong>
                  </span>
                  {pairIp !== livePairAddress && onPairIpChange && (
                    <button
                      type="button"
                      className="btn btn-sm"
                      style={{ padding: '1px 6px', fontSize: '9px', background: '#8957e5', color: '#fff', border: 'none' }}
                      onClick={() => onPairIpChange(livePairAddress)}
                    >
                      Use {livePairAddress.split(':')[1]}
                    </button>
                  )}
                </>
              ) : (
                <span style={{ color: '#e3b341', lineHeight: 1.3 }}>
                  ⚠️ On {deviceLabel}, open <strong>Wireless debugging → Pair device with pairing code</strong> so its temporary pairing port appears on Wi-Fi.
                </span>
              )}
            </div>
          )}

          {isUsingConnectPortForPair && (
            <div
              style={{
                fontSize: '9.5px',
                color: '#ff7b72',
                background: 'rgba(248,81,73,0.12)',
                border: '1px solid rgba(248,81,73,0.35)',
                borderRadius: '4px',
                padding: '4px 7px',
              }}
            >
              ⚠️ <strong>{pairIp}</strong> is the main Connect port, not the temporary Pairing popup port. Check the port shown inside the phone&apos;s pairing popup.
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
                placeholder={pairIpPlaceholder}
                value={pairIp}
                onChange={(e) => onPairIpChange?.(e.target.value)}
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
                placeholder={pairCodePlaceholder}
                maxLength={10}
                value={pairCode}
                onChange={(e) => onPairCodeChange?.(e.target.value.replace(/\s+/g, ''))}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') onPair?.();
                }}
              />
              <button
                type="button"
                className="btn btn-primary"
                style={{
                  padding: '2px 10px',
                  height: '26px',
                  fontSize: '10.5px',
                  fontWeight: 700,
                  background: '#a371f7',
                  borderColor: '#8957e5',
                  whiteSpace: 'nowrap',
                }}
                onClick={onPair}
                disabled={isPairing || !pairIp.trim() || !pairCode.trim()}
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
                gap: '8px',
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
                    color: isPairSuccess ? '#00ff9d' : isPairWarn ? '#e3b341' : '#ff7b72',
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
                    wordBreak: 'break-word',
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
  );
};
