import React from 'react';

export interface SurfaceFlowConnectorProps {
  /** Visual density and placement variant across the three surfaces */
  variant?: 'phase-bridge' | 'navbar-surface' | 'surface-jump';
  compact?: boolean;
  fromLabel: string;
  toLabel: string;
  isConnected?: boolean;
  isActive?: boolean;
  isToggling?: boolean;
  accentColor?: string;
  statusText?: string;
  badgeText?: string;
  title?: string;
  onClick?: (e: React.MouseEvent<HTMLButtonElement>) => void;
  secondaryActionLabel?: string;
  secondaryActionTitle?: string;
  onSecondaryAction?: (e: React.MouseEvent<HTMLButtonElement>) => void;
  testId?: string;
}

/**
 * Unified interactive connector shared across:
 *   1. Capture & DAG Flow (Phase 0 -> I -> II -> III bridges)
 *   2. Top Workspace Surface Bar (Capture/DAG <-> OCR Line Inspector <-> Analyzer Sandbox)
 *   3. Cross-Surface Line/Gutter Jump Links (Source Image Gutter <-> VFS File & OCR Diff)
 *
 * Mirrors the InteractiveDagConnector visual grammar (`FROM ➔ TO`, `⚡ LINKED / ✂️ SEVERED`,
 * glowing border, and animated directional SVG flow arrow).
 */
export const SurfaceFlowConnector: React.FC<SurfaceFlowConnectorProps> = ({
  variant = 'phase-bridge',
  compact = false,
  fromLabel,
  toLabel,
  isConnected = true,
  isActive = false,
  isToggling = false,
  accentColor = '#38bdf8',
  statusText,
  badgeText,
  title,
  onClick,
  secondaryActionLabel,
  secondaryActionTitle,
  onSecondaryAction,
  testId,
}) => {
  const effectiveStroke = !isConnected
    ? '#f87171'
    : isActive
    ? accentColor
    : '#34d399';

  const statusGlyph = isConnected ? '●' : '×';

  if (variant === 'navbar-surface') {
    return (
      <button
        type="button"
        onClick={onClick}
        title={title || `${fromLabel} ➔ ${toLabel}`}
        data-testid={testId}
        className={`surface-nav-connector ${isConnected ? 'linked' : 'severed'} ${isActive ? 'flowing' : ''}`}
        style={
          {
            '--sfc-accent': accentColor,
          } as React.CSSProperties
        }
      >
        <span className="surface-nav-connector-icon" style={{ color: effectiveStroke, fontSize: '8px' }}>
          {statusGlyph}
        </span>
        <svg width="22" height="10" viewBox="0 0 22 10" style={{ overflow: 'visible', flexShrink: 0 }}>
          <path
            d="M 1 5 L 15 5"
            fill="none"
            stroke={effectiveStroke}
            strokeWidth={isActive ? 1.8 : 1.4}
            strokeOpacity={isActive ? 0.95 : 0.65}
            strokeDasharray={isConnected ? (isActive ? '4 2' : 'none') : '3 2'}
            className={isActive && isConnected ? 'dag-wire-active' : ''}
          />
          <polygon points="15,2 21,5 15,8" fill={effectiveStroke} fillOpacity={isActive ? 0.95 : 0.72} />
        </svg>
        {badgeText && <span className="surface-nav-connector-badge">{badgeText}</span>}
      </button>
    );
  }

  if (variant === 'surface-jump') {
    return (
      <button
        type="button"
        onClick={onClick}
        disabled={isToggling}
        title={title || `Correlated link: ${fromLabel} ➔ ${toLabel}`}
        data-testid={testId}
        className={`surface-jump-connector ${isConnected ? 'linked' : 'severed'} ${isActive ? 'flowing' : ''}`}
        style={
          {
            '--sfc-accent': accentColor,
          } as React.CSSProperties
        }
      >
        <span className="surface-jump-icon" style={{ color: effectiveStroke, fontSize: '8px' }}>
          {statusGlyph}
        </span>
        <span className="surface-jump-from">{fromLabel}</span>
        <svg width="16" height="8" viewBox="0 0 16 8" style={{ overflow: 'visible', flexShrink: 0 }}>
          <path
            d="M 1 4 L 11 4"
            fill="none"
            stroke={effectiveStroke}
            strokeWidth="1.4"
            strokeOpacity={isActive ? 0.95 : 0.68}
            strokeDasharray={isActive ? '3 2' : 'none'}
            className={isActive ? 'dag-wire-active' : ''}
          />
          <polygon points="11,1.5 15.5,4 11,6.5" fill={effectiveStroke} fillOpacity={isActive ? 0.95 : 0.72} />
        </svg>
        <span className="surface-jump-to">{toLabel}</span>
        {badgeText && <span className="surface-jump-badge">{badgeText}</span>}
      </button>
    );
  }

  // Default: 'phase-bridge' (used in FlowDag between Phase 0 -> I -> II -> III & Troubleshooting detour)
  if (compact) {
    return (
      <div
        className={`dag-phase-bridge compact ${isConnected ? 'linked' : 'severed'} ${isActive ? 'flowing' : ''}`}
        data-testid={testId}
        style={{ '--sfc-accent': accentColor } as React.CSSProperties}
      >
        <button
          type="button"
          onClick={onClick}
          disabled={isToggling}
          title={
            title ||
            (isConnected
              ? `Connector [${fromLabel} ➔ ${toLabel}] LINKED. Click to pause/sever handoff.`
              : `Connector [${fromLabel} ➔ ${toLabel}] SEVERED. Click to reconnect flow.`)
          }
          className="dag-phase-bridge-btn compact"
        >
          <span className="dag-phase-bridge-glyph" style={{ color: effectiveStroke, fontSize: '7px' }}>
            {statusGlyph}
          </span>
          <span className="dag-phase-bridge-compact-lbl">{fromLabel}→{toLabel}</span>
        </button>
        {secondaryActionLabel && onSecondaryAction && (
          <button
            type="button"
            className="dag-phase-bridge-cta compact"
            onClick={onSecondaryAction}
            title={secondaryActionTitle || secondaryActionLabel}
          >
            {secondaryActionLabel}
          </button>
        )}
      </div>
    );
  }

  return (
    <div
      className={`dag-phase-bridge ${isConnected ? 'linked' : 'severed'} ${isActive ? 'flowing' : ''}`}
      data-testid={testId}
      style={
        {
          '--sfc-accent': accentColor,
        } as React.CSSProperties
      }
    >
      {/* Top Route Tag */}
      <div className="dag-phase-bridge-route">
        <span>{fromLabel}</span>
        <span className="dag-phase-bridge-arrow-char">→</span>
        <span>{toLabel}</span>
      </div>

      {/* Main Interactive Socket Pill */}
      <button
        type="button"
        onClick={onClick}
        disabled={isToggling}
        title={
          title ||
          (isConnected
            ? `Connector [${fromLabel} ➔ ${toLabel}] LINKED. Click to pause/sever handoff.`
            : `Connector [${fromLabel} ➔ ${toLabel}] SEVERED. Click to reconnect flow.`)
        }
        className="dag-phase-bridge-btn"
      >
        <div className="dag-phase-bridge-state-row">
          <span className="dag-phase-bridge-glyph" style={{ color: effectiveStroke, fontSize: '8px' }}>
            {statusGlyph}
          </span>
          <span className="dag-phase-bridge-state-text">
            {isConnected ? 'LINKED' : 'SEVERED'}
          </span>
        </div>
        <span className="dag-phase-bridge-sublabel">
          {statusText || (isConnected ? (isActive ? 'FLOWING' : 'READY') : 'PAUSED')}
        </span>
      </button>

      {/* Directional SVG Flow Wire */}
      <div className="dag-phase-bridge-wire">
        <svg width="36" height="10" viewBox="0 0 36 10" style={{ overflow: 'visible' }}>
          <path
            d="M 2 5 L 28 5"
            fill="none"
            stroke={effectiveStroke}
            strokeWidth={isConnected ? (isActive ? 2 : 1.5) : 1.4}
            strokeOpacity={isActive ? 0.95 : 0.65}
            strokeDasharray={isConnected ? (isActive ? '5 3' : 'none') : '3 2'}
            className={isActive && isConnected ? 'dag-wire-active' : ''}
          />
          <polygon points="28,2 34.5,5 28,8" fill={effectiveStroke} fillOpacity={isActive ? 0.95 : 0.72} />
        </svg>
      </div>

      {/* Optional Quick Jump Pill (e.g., Phase II -> III Diff/Scores shortcut) */}
      {secondaryActionLabel && onSecondaryAction && (
        <button
          type="button"
          className="dag-phase-bridge-cta"
          onClick={onSecondaryAction}
          title={secondaryActionTitle || secondaryActionLabel}
        >
          {secondaryActionLabel}
        </button>
      )}
    </div>
  );
};

export default SurfaceFlowConnector;
