import React, { useEffect, useRef, useState } from 'react';
import {
  Activity,
  Code2,
  FileCheck2,
  Keyboard,
  Layers,
  Maximize2,
  Minimize2,
  Monitor,
  ScanLine,
  SlidersHorizontal,
  Terminal,
  X,
} from 'lucide-react';

export type LeftDrawerKind = 'file_audit' | 'bundle_map' | 'hierarchy_progress';

export type RightDrawerKind =
  | 'ocr_inspector'
  | 'analyzer_sandbox'
  | 'live_viewport'
  | 'verified_lines'
  | 'lower_views'
  | 'frame_trace';

export type SideSheetKind = LeftDrawerKind | RightDrawerKind;

export interface ContextualSideSheetProps {
  isOpen: boolean;
  kind: SideSheetKind | null;
  side?: 'left' | 'right';
  /** Width in px of the sidebar this drawer slides out from underneath. */
  anchorOffsetPx?: number;
  /** Width in px of the opposite sidebar so the drawer clipping track stays cleanly between the two sidebars. */
  oppositeOffsetPx?: number;
  title: string;
  subtitle?: string;
  accentColor?: string;
  badgeText?: string;
  defaultWidth?: number;
  /** Controlled full-screen maximized state (optional; falls back to internal state if omitted). */
  isMaximized?: boolean;
  onToggleMaximize?: () => void;
  onSetMaximized?: (maximized: boolean) => void;
  testId?: string;
  onClose: () => void;
  onSelectKind?: (kind: SideSheetKind) => void;
  availableKinds?: Array<{ kind: SideSheetKind; label: string; available?: boolean }>;
  headerActions?: React.ReactNode;
  children: React.ReactNode;
}

const KIND_ICON: Record<SideSheetKind, React.ReactNode> = {
  file_audit: <FileCheck2 size={14} />,
  bundle_map: <Layers size={14} />,
  hierarchy_progress: <Activity size={14} />,
  ocr_inspector: <ScanLine size={14} />,
  analyzer_sandbox: <Code2 size={14} />,
  frame_trace: <Keyboard size={14} />,
  lower_views: <SlidersHorizontal size={14} />,
  live_viewport: <Monitor size={14} />,
  verified_lines: <Terminal size={14} />,
};

export const ContextualSideSheet: React.FC<ContextualSideSheetProps> = ({
  isOpen,
  kind,
  side = 'right',
  anchorOffsetPx = 0,
  oppositeOffsetPx = 0,
  title,
  subtitle,
  accentColor = '#38bdf8',
  badgeText,
  defaultWidth = 520,
  isMaximized: controlledMaximized,
  onToggleMaximize,
  onSetMaximized,
  testId,
  onClose,
  onSelectKind,
  availableKinds,
  headerActions,
  children,
}) => {
  const [internalMaximized, setInternalMaximized] = useState(false);
  const [customWidth, setCustomWidth] = useState<number | null>(null);
  const [isResizing, setIsResizing] = useState(false);
  const prevKindRef = useRef<SideSheetKind | null>(kind);

  const isMaximized = controlledMaximized !== undefined ? controlledMaximized : internalMaximized;

  const handleToggleMaximize = () => {
    if (onToggleMaximize) onToggleMaximize();
    else setInternalMaximized((m) => !m);
  };

  // Reset custom dragged width when switching to a differently-sized drawer kind
  useEffect(() => {
    if (prevKindRef.current !== kind) {
      prevKindRef.current = kind;
      setCustomWidth(null);
    }
  }, [kind]);

  // Escape key: when full-screen maximized, first minimize cleanly back to pull-out drawer;
  // when already in pull-out drawer mode, close the drawer back under the sidebar.
  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      if (isMaximized) {
        e.preventDefault();
        if (onSetMaximized) onSetMaximized(false);
        else if (controlledMaximized !== undefined && onToggleMaximize) onToggleMaximize();
        else setInternalMaximized(false);
      } else {
        onClose();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, isMaximized, onClose, onSetMaximized, onToggleMaximize, controlledMaximized]);

  if (!isOpen || !kind) return null;

  const isLeft = side === 'left';
  const availSpan = Math.max(360, window.innerWidth - anchorOffsetPx - oppositeOffsetPx - 16);
  const resolvedWidth = Math.min(availSpan, Math.max(340, customWidth ?? defaultWidth));

  // Track sits strictly between Left & Right sidebars (z-index below both sidebars) so the drawer
  // visibly emerges from underneath the sidebar edge; in full-screen mode it elevates to cover 100vw x 100vh.
  const trackStyle: React.CSSProperties = isMaximized
    ? {}
    : isLeft
      ? { left: `${anchorOffsetPx}px`, right: `${oppositeOffsetPx}px` }
      : { left: `${oppositeOffsetPx}px`, right: `${anchorOffsetPx}px` };

  const panelStyle: React.CSSProperties = isMaximized
    ? { ['--sheet-accent' as any]: accentColor }
    : {
        width: `${resolvedWidth}px`,
        ['--sheet-accent' as any]: accentColor,
      };

  const handleStartResize = (e: React.MouseEvent) => {
    if (isMaximized) return;
    e.preventDefault();
    e.stopPropagation();
    const startX = e.clientX;
    const startW = resolvedWidth;
    setIsResizing(true);
    const onMove = (ev: MouseEvent) => {
      const delta = isLeft ? ev.clientX - startX : startX - ev.clientX;
      const clamped = Math.max(340, Math.min(availSpan, startW + delta));
      setCustomWidth(clamped);
    };
    const onUp = () => {
      setIsResizing(false);
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
    };
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
  };

  const baseTestId = testId || `pullout-drawer-${side}`;

  return (
    <div
      className={`contextual-side-sheet-layer pullout-drawer-track side-${side} ${isMaximized ? 'fullscreen-maximized' : ''} ${isResizing ? 'resizing' : ''}`}
      data-testid={`${baseTestId}-layer`}
      data-maximized={isMaximized ? 'true' : 'false'}
      style={trackStyle}
      role="dialog"
      aria-modal={isMaximized}
      aria-label={title}
    >
      {!isMaximized && (
        <div
          className="contextual-side-sheet-scrim"
          data-testid={`${baseTestId}-scrim`}
          onClick={onClose}
        />
      )}

      <aside
        className={`contextual-side-sheet pullout-drawer-panel side-${side} ${isMaximized ? 'fullscreen-maximized' : ''}`}
        data-testid={baseTestId}
        data-sheet-kind={kind}
        data-sheet-side={side}
        data-maximized={isMaximized ? 'true' : 'false'}
        style={panelStyle}
      >
        {/* Outer-edge drag resize handle (drawer mode only) */}
        {!isMaximized && (
          <div
            className={`pullout-drawer-resizer side-${side}`}
            data-testid={`${baseTestId}-resizer`}
            onMouseDown={handleStartResize}
            onDoubleClick={() => setCustomWidth(null)}
            title="Drag to resize drawer · Double-click to reset width"
          />
        )}

        <div
          className="contextual-side-sheet-header"
          onDoubleClick={handleToggleMaximize}
          title="Double-click header to toggle Full Screen / Pull-Out Drawer"
        >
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
                {isMaximized && (
                  <span className="pullout-fullscreen-chip" data-testid={`${baseTestId}-fullscreen-chip`}>
                    FULL SCREEN
                  </span>
                )}
              </div>
              {subtitle && <div className="contextual-side-sheet-subtitle" title={subtitle}>{subtitle}</div>}
            </div>
          </div>

          <div className="contextual-side-sheet-actions" onDoubleClick={(e) => e.stopPropagation()}>
            {headerActions}
            <button
              type="button"
              className={`pullout-maxmin-btn ${isMaximized ? 'is-maximized' : ''}`}
              data-testid={`${baseTestId}-maximize-btn`}
              onClick={handleToggleMaximize}
              title={isMaximized ? 'Minimize back down to Pull-Out Drawer (Esc)' : 'Maximize drawer to Full Screen'}
              aria-label={isMaximized ? 'Minimize to Pull-Out Drawer' : 'Maximize to Full Screen'}
            >
              {isMaximized ? <Minimize2 size={12} /> : <Maximize2 size={12} />}
              <span>{isMaximized ? 'Drawer' : 'Full Screen'}</span>
            </button>
            <button
              type="button"
              className="ui-icon-btn pullout-close-btn"
              data-testid={`${baseTestId}-close`}
              onClick={onClose}
              title="Close pull-out drawer (Esc)"
              aria-label="Close pull-out drawer"
              style={{ height: '26px', width: '26px', padding: 0, justifyContent: 'center' }}
            >
              <X size={13} />
            </button>
          </div>
        </div>

        {availableKinds && availableKinds.length > 1 && onSelectKind && (
          <div className="contextual-side-sheet-tabs" role="tablist" aria-label="Pull-out Drawer Views">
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

        <div className={`contextual-side-sheet-body ${kind === 'ocr_inspector' || kind === 'analyzer_sandbox' || kind === 'bundle_map' ? 'fill-workspace' : ''}`}>
          {children}
        </div>
      </aside>
    </div>
  );
};
