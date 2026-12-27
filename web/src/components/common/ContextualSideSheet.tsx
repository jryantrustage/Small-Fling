import React, { useEffect, useState } from 'react';
import {
  FileCheck2,
  Keyboard,
  Layers,
  Maximize2,
  Minimize2,
  Monitor,
  SlidersHorizontal,
  Terminal,
  X,
} from 'lucide-react';

export type SideSheetKind =
  | 'file_audit'
  | 'frame_trace'
  | 'bundle_map'
  | 'lower_views'
  | 'live_viewport'
  | 'verified_lines';

export interface ContextualSideSheetProps {
  isOpen: boolean;
  kind: SideSheetKind | null;
  side?: 'left' | 'right';
  /** Offset in px from the viewport edge (e.g. Left Sidebar width or Right Rail width) so the fly-out extends seamlessly from the sidebar edge. */
  anchorOffsetPx?: number;
  title: string;
  subtitle?: string;
  accentColor?: string;
  badgeText?: string;
  defaultWidth?: number;
  testId?: string;
  onClose: () => void;
  onSelectKind?: (kind: SideSheetKind) => void;
  availableKinds?: Array<{ kind: SideSheetKind; label: string; available?: boolean }>;
  headerActions?: React.ReactNode;
  children: React.ReactNode;
}

const KIND_ICON: Record<SideSheetKind, React.ReactNode> = {
  file_audit: <FileCheck2 size={14} />,
  frame_trace: <Keyboard size={14} />,
  bundle_map: <Layers size={14} />,
  lower_views: <SlidersHorizontal size={14} />,
  live_viewport: <Monitor size={14} />,
  verified_lines: <Terminal size={14} />,
};

export const ContextualSideSheet: React.FC<ContextualSideSheetProps> = ({
  isOpen,
  kind,
  side = 'right',
  anchorOffsetPx = 0,
  title,
  subtitle,
  accentColor = '#38bdf8',
  badgeText,
  defaultWidth = 500,
  testId,
  onClose,
  onSelectKind,
  availableKinds,
  headerActions,
  children,
}) => {
  const [isWide, setIsWide] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen || !kind) return null;

  const maxAvail = Math.max(320, window.innerWidth - anchorOffsetPx - 24);
  const sheetWidth = Math.min(maxAvail, isWide ? Math.min(860, Math.round(window.innerWidth * 0.65)) : defaultWidth);
  const isLeft = side === 'left';
  const scrimStyle: React.CSSProperties = isLeft
    ? { left: `${anchorOffsetPx}px`, right: 0 }
    : { left: 0, right: `${anchorOffsetPx}px` };
  const panelStyle: React.CSSProperties = {
    width: `${sheetWidth}px`,
    ['--sheet-accent' as any]: accentColor,
    ...(isLeft ? { marginLeft: `${anchorOffsetPx}px` } : { marginRight: `${anchorOffsetPx}px` }),
  };

  return (
    <div
      className={`contextual-side-sheet-layer side-${side}`}
      data-testid={testId ? `${testId}-layer` : `contextual-side-sheet-layer-${side}`}
      role="dialog"
      aria-modal="false"
      aria-label={title}
    >
      <div
        className="contextual-side-sheet-scrim"
        data-testid={testId ? `${testId}-scrim` : `contextual-side-sheet-scrim-${side}`}
        style={scrimStyle}
        onClick={onClose}
      />
      <aside
        className={`contextual-side-sheet side-${side} ${isWide ? 'wide' : ''}`}
        data-testid={testId || 'contextual-side-sheet'}
        data-sheet-kind={kind}
        data-sheet-side={side}
        style={panelStyle}
      >
        <div className="contextual-side-sheet-header">
          <div className="contextual-side-sheet-title-group">
            <span
              className="contextual-side-sheet-icon"
              style={{ color: accentColor, borderColor: `${accentColor}44`, background: `${accentColor}16` }}
            >
              {KIND_ICON[kind]}
            </span>
            <div style={{ minWidth: 0 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '7px' }}>
                <h3 className="contextual-side-sheet-title" title={title}>{title}</h3>
                {badgeText && (
                  <span
                    className="contextual-side-sheet-badge"
                    style={{ color: accentColor, borderColor: `${accentColor}44`, background: `${accentColor}14` }}
                  >
                    {badgeText}
                  </span>
                )}
              </div>
              {subtitle && <div className="contextual-side-sheet-subtitle" title={subtitle}>{subtitle}</div>}
            </div>
          </div>

          <div className="contextual-side-sheet-actions">
            {headerActions}
            <button
              type="button"
              className="ui-icon-btn"
              onClick={() => setIsWide((w) => !w)}
              title={isWide ? 'Compact drawer width' : 'Expand drawer width'}
              aria-label={isWide ? 'Compact drawer width' : 'Expand drawer width'}
              style={{ height: '24px', width: '24px', padding: 0, justifyContent: 'center' }}
            >
              {isWide ? <Minimize2 size={12} /> : <Maximize2 size={12} />}
            </button>
            <button
              type="button"
              className="ui-icon-btn"
              data-testid={testId ? `${testId}-close` : 'contextual-side-sheet-close'}
              onClick={onClose}
              title="Close fly-out drawer (Esc)"
              aria-label="Close fly-out drawer"
              style={{ height: '24px', width: '24px', padding: 0, justifyContent: 'center' }}
            >
              <X size={13} />
            </button>
          </div>
        </div>

        {availableKinds && availableKinds.length > 1 && onSelectKind && (
          <div className="contextual-side-sheet-tabs" role="tablist" aria-label="Fly-out Drawer Views">
            {availableKinds.map((item) => {
              const active = item.kind === kind;
              const disabled = item.available === false;
              return (
                <button
                  key={item.kind}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  disabled={disabled}
                  className={`contextual-side-sheet-tab ${active ? 'active' : ''}`}
                  data-testid={`side-sheet-tab-${item.kind}`}
                  onClick={() => onSelectKind(item.kind)}
                >
                  {KIND_ICON[item.kind]}
                  <span>{item.label}</span>
                </button>
              );
            })}
          </div>
        )}

        <div className="contextual-side-sheet-body">
          {children}
        </div>
      </aside>
    </div>
  );
};
