import React, { useEffect, useState } from 'react';
import {
  FileCheck2,
  Keyboard,
  Layers,
  Maximize2,
  Minimize2,
  Smartphone,
  X,
} from 'lucide-react';

export type SideSheetKind = 'device_studio' | 'file_audit' | 'frame_trace' | 'bundle_map';

export interface ContextualSideSheetProps {
  isOpen: boolean;
  kind: SideSheetKind | null;
  title: string;
  subtitle?: string;
  accentColor?: string;
  badgeText?: string;
  defaultWidth?: number;
  onClose: () => void;
  onSelectKind?: (kind: SideSheetKind) => void;
  availableKinds?: Array<{ kind: SideSheetKind; label: string; available?: boolean }>;
  headerActions?: React.ReactNode;
  children: React.ReactNode;
}

const KIND_ICON: Record<SideSheetKind, React.ReactNode> = {
  device_studio: <Smartphone size={14} />,
  file_audit: <FileCheck2 size={14} />,
  frame_trace: <Keyboard size={14} />,
  bundle_map: <Layers size={14} />,
};

export const ContextualSideSheet: React.FC<ContextualSideSheetProps> = ({
  isOpen,
  kind,
  title,
  subtitle,
  accentColor = '#38bdf8',
  badgeText,
  defaultWidth = 520,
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

  const sheetWidth = isWide ? Math.min(920, Math.round(window.innerWidth * 0.72)) : defaultWidth;

  return (
    <div
      className="contextual-side-sheet-layer"
      data-testid="contextual-side-sheet-layer"
      role="dialog"
      aria-modal="false"
      aria-label={title}
    >
      <div
        className="contextual-side-sheet-scrim"
        data-testid="contextual-side-sheet-scrim"
        onClick={onClose}
      />
      <aside
        className={`contextual-side-sheet ${isWide ? 'wide' : ''}`}
        data-testid="contextual-side-sheet"
        data-sheet-kind={kind}
        style={{ width: `${sheetWidth}px`, ['--sheet-accent' as any]: accentColor }}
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
              title={isWide ? 'Compact side sheet width' : 'Expand side sheet width'}
              aria-label={isWide ? 'Compact side sheet width' : 'Expand side sheet width'}
              style={{ height: '24px', width: '24px', padding: 0, justifyContent: 'center' }}
            >
              {isWide ? <Minimize2 size={12} /> : <Maximize2 size={12} />}
            </button>
            <button
              type="button"
              className="ui-icon-btn"
              data-testid="contextual-side-sheet-close"
              onClick={onClose}
              title="Close contextual drawer (Esc)"
              aria-label="Close contextual drawer"
              style={{ height: '24px', width: '24px', padding: 0, justifyContent: 'center' }}
            >
              <X size={13} />
            </button>
          </div>
        </div>

        {availableKinds && availableKinds.length > 1 && onSelectKind && (
          <div className="contextual-side-sheet-tabs" role="tablist" aria-label="Side Sheet Views">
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
