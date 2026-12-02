import React, { useEffect, useState } from 'react';
import { TourStep } from './types';
import { DomExecutor, VirtualCursorState } from './domExecutor';
import './CopilotOverlay.css';

interface CopilotOverlayProps {
  isVisible: boolean;
  currentStep: TourStep | null;
  highlightElement: HTMLElement | null;
  dropTargetElement?: HTMLElement | null;
  isExecutingStep?: boolean;
  isStepCompletedManually?: boolean;
  stepIndex?: number;
  totalSteps?: number;
  workflowName?: string;
  isAutoPlayingAll?: boolean;
  onToggleAutoPlayAll?: () => void;
  onPrevClick?: () => void;
  onNextClick: (autoComplete: boolean) => void;
  onClose: () => void;
}

function renderMarkdownFormatted(text: string): React.ReactNode {
  const lines = text.trim().split('\n');
  const elements: React.ReactNode[] = [];

  const formatInline = (line: string, keyPrefix: string): React.ReactNode[] => {
    const tokens = line.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
    return tokens.map((token, idx) => {
      if (token.startsWith('**') && token.endsWith('**') && token.length > 4) {
        return <strong key={`${keyPrefix}-b-${idx}`} className="copilot-md-strong">{token.slice(2, -2)}</strong>;
      }
      if (token.startsWith('`') && token.endsWith('`') && token.length > 2) {
        return <code key={`${keyPrefix}-c-${idx}`} className="copilot-md-code">{token.slice(1, -1)}</code>;
      }
      return token;
    });
  };

  lines.forEach((rawLine, index) => {
    const line = rawLine.trim();
    if (!line) return;
    if (line.startsWith('# ')) {
      elements.push(
        <div key={`h1-${index}`} className="copilot-md-heading">
          {formatInline(line.slice(2), `h1-${index}`)}
        </div>
      );
    } else if (line.startsWith('## ') || line.startsWith('### ')) {
      const clean = line.replace(/^#{2,3}\s+/, '');
      elements.push(
        <div key={`h2-${index}`} className="copilot-md-subheading">
          {formatInline(clean, `h2-${index}`)}
        </div>
      );
    } else if (line.startsWith('• ') || line.startsWith('- ')) {
      elements.push(
        <div key={`li-${index}`} className="copilot-md-bullet">
          <span className="copilot-md-bullet-dot">•</span>
          <span>{formatInline(line.slice(2), `li-${index}`)}</span>
        </div>
      );
    } else if (/^\d+\.\s+/.test(line)) {
      const match = line.match(/^(\d+\.)\s+(.*)$/)!;
      elements.push(
        <div key={`oli-${index}`} className="copilot-md-bullet">
          <span className="copilot-md-bullet-num">{match[1]}</span>
          <span>{formatInline(match[2], `oli-${index}`)}</span>
        </div>
      );
    } else {
      elements.push(
        <p key={`p-${index}`} className="copilot-md-p">
          {formatInline(line, `p-${index}`)}
        </p>
      );
    }
  });

  return elements;
}

interface Bounds {
  x: number;
  y: number;
  width: number;
  height: number;
}

export const CopilotOverlay: React.FC<CopilotOverlayProps> = ({
  isVisible,
  currentStep,
  highlightElement,
  dropTargetElement,
  isExecutingStep = false,
  isStepCompletedManually = false,
  stepIndex = 0,
  totalSteps = 1,
  workflowName,
  isAutoPlayingAll = false,
  onToggleAutoPlayAll,
  onPrevClick,
  onNextClick,
  onClose,
}) => {
  const [elementBounds, setElementBounds] = useState<Bounds | null>(null);
  const [dropBounds, setDropBounds] = useState<Bounds | null>(null);
  const [viewport, setViewport] = useState({ width: window.innerWidth, height: window.innerHeight });
  const [cursor, setCursor] = useState<VirtualCursorState>({
    visible: false,
    x: window.innerWidth / 2,
    y: window.innerHeight / 2,
    clicking: false,
    label: '',
  });

  useEffect(() => {
    return DomExecutor.subscribeCursor(setCursor);
  }, []);

  useEffect(() => {
    if (!isVisible) return;
    const measure = () => {
      setViewport({ width: window.innerWidth, height: window.innerHeight });
      if (highlightElement && document.body.contains(highlightElement)) {
        const rect = highlightElement.getBoundingClientRect();
        if (rect.width > 0 || rect.height > 0) {
          setElementBounds({ x: rect.x, y: rect.y, width: rect.width, height: rect.height });
        } else {
          setElementBounds(null);
        }
      } else {
        setElementBounds(null);
      }

      if (dropTargetElement && document.body.contains(dropTargetElement)) {
        const dRect = dropTargetElement.getBoundingClientRect();
        if (dRect.width > 0 || dRect.height > 0) {
          setDropBounds({
            x: dRect.left + Math.min(250, dRect.width * 0.35),
            y: dRect.top + Math.min(180, dRect.height * 0.38),
            width: 170,
            height: 44,
          });
        } else {
          setDropBounds(null);
        }
      } else {
        setDropBounds(null);
      }
    };
    measure();
    const interval = setInterval(measure, 180);
    window.addEventListener('resize', measure);
    window.addEventListener('scroll', measure, true);
    return () => {
      clearInterval(interval);
      window.removeEventListener('resize', measure);
      window.removeEventListener('scroll', measure, true);
    };
  }, [isVisible, highlightElement, dropTargetElement, currentStep]);

  if (!isVisible || !currentStep) {
    return null;
  }

  const padding = 8;
  const rx = elementBounds ? Math.max(0, elementBounds.x - padding) : 0;
  const ry = elementBounds ? Math.max(0, elementBounds.y - padding) : 0;
  const rw = elementBounds ? elementBounds.width + padding * 2 : 0;
  const rh = elementBounds ? elementBounds.height + padding * 2 : 0;

  const isNearBottomRight =
    elementBounds &&
    elementBounds.x + elementBounds.width > viewport.width - 450 &&
    elementBounds.y + elementBounds.height > viewport.height - 340;

  const hudAnchorX = isNearBottomRight ? 230 : Math.max(200, viewport.width - 220);
  const hudAnchorY = Math.max(200, viewport.height - 200);
  const targetCenterX = elementBounds ? rx + rw / 2 : hudAnchorX;
  const targetCenterY = elementBounds ? ry + rh / 2 : hudAnchorY;

  return (
    <>
      <svg
        className="copilot-spotlight-svg"
        viewBox={`0 0 ${viewport.width} ${viewport.height}`}
        style={{ pointerEvents: 'none' }}
      >
        <defs>
          <mask id="copilot-mask">
            <rect width="100%" height="100%" fill="white" />
            {elementBounds && (
              <rect x={rx} y={ry} width={rw} height={rh} fill="black" rx="6" />
            )}
            {dropBounds && (
              <rect
                x={dropBounds.x - 6}
                y={dropBounds.y - 6}
                width={dropBounds.width + 12}
                height={dropBounds.height + 12}
                fill="black"
                rx="8"
              />
            )}
          </mask>
          <marker
            id="copilot-drag-arrow"
            viewBox="0 0 10 10"
            refX="8"
            refY="5"
            markerWidth="7"
            markerHeight="7"
            orient="auto-start-reverse"
          >
            <path d="M 0 0 L 10 5 L 0 10 z" fill="#f87171" />
          </marker>
        </defs>
        <rect
          width="100%"
          height="100%"
          fill="rgba(2, 6, 23, 0.52)"
          mask="url(#copilot-mask)"
        />
        {elementBounds && (
          <g>
            <rect
              x={rx}
              y={ry}
              width={rw}
              height={rh}
              rx="6"
              fill="none"
              stroke={dropBounds ? '#f87171' : '#22d3ee'}
              strokeWidth="2"
            />
            <rect
              x={rx - 3}
              y={ry - 3}
              width={rw + 6}
              height={rh + 6}
              rx="8"
              fill="none"
              stroke="rgba(59, 130, 246, 0.65)"
              strokeWidth="1"
              strokeDasharray="5 4"
            />
            <path
              d={`M ${hudAnchorX} ${hudAnchorY} Q ${(hudAnchorX + targetCenterX) / 2} ${hudAnchorY}, ${targetCenterX} ${targetCenterY}`}
              fill="none"
              stroke="rgba(34, 211, 238, 0.55)"
              strokeWidth="1.5"
              strokeDasharray="6 4"
            />
            <circle cx={targetCenterX} cy={targetCenterY} r="3.5" fill="#22d3ee" />
          </g>
        )}
        {elementBounds && dropBounds && (
          <g>
            <rect
              x={dropBounds.x}
              y={dropBounds.y}
              width={dropBounds.width}
              height={dropBounds.height}
              rx="6"
              fill="rgba(19, 31, 55, 0.72)"
              stroke="rgba(248, 113, 113, 0.75)"
              strokeWidth="1.5"
              strokeDasharray="5 3"
            />
            <text
              x={dropBounds.x + dropBounds.width / 2}
              y={dropBounds.y + dropBounds.height / 2 + 4}
              textAnchor="middle"
              fill="#f8fafc"
              fontSize="11"
              fontWeight="600"
            >
              {currentStep.autoExecute.nodeTypeId || 'Drop on Canvas'}
            </text>
            <line
              x1={rx}
              y1={targetCenterY}
              x2={dropBounds.x + dropBounds.width + 10}
              y2={dropBounds.y + dropBounds.height / 2}
              stroke="#f87171"
              strokeWidth="2.5"
              markerEnd="url(#copilot-drag-arrow)"
            />
          </g>
        )}
      </svg>

      {cursor.visible && (
        <div
          className={`copilot-virtual-cursor ${cursor.clicking ? 'is-clicking' : ''}`}
          style={{ transform: `translate3d(${cursor.x}px, ${cursor.y}px, 0)` }}
        >
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
            <path
              d="M4 3L11.5 20L14.2 13.5L20.5 11L4 3Z"
              fill="#22d3ee"
              stroke="#0b1329"
              strokeWidth="2"
              strokeLinejoin="round"
            />
          </svg>
          {cursor.dragGhostLabel ? (
            <div className="copilot-drag-ghost-card">
              <span>{cursor.dragGhostLabel}</span>
              <span className="copilot-drag-ghost-plus">+</span>
            </div>
          ) : (
            cursor.label && <span className="copilot-virtual-cursor-label">{cursor.label}</span>
          )}
        </div>
      )}

      <div
        className={`copilot-hud ${isNearBottomRight ? 'copilot-hud-left' : ''}`}
        role="dialog"
        aria-label="Interactive Guide HUD"
      >
        <div className="copilot-hud-card">
          <div className="copilot-hud-header">
            <div className="copilot-hud-header-titles">
              <div className="copilot-hud-step-badge">
                <span>INTERACTIVE GUIDE</span>
                <span className="copilot-hud-step-counter">
                  STEP {stepIndex + 1} OF {totalSteps}
                </span>
              </div>
              {workflowName && <div className="copilot-hud-workflow-name">{workflowName}</div>}
              <h3>{currentStep.title}</h3>
            </div>
            <button
              className="copilot-hud-close"
              onClick={onClose}
              aria-label="Close help"
            >
              ✕
            </button>
          </div>

          <div className="copilot-hud-progress-strip">
            <div
              className="copilot-hud-progress-fill"
              style={{ width: `${Math.min(100, Math.round(((stepIndex + 1) / Math.max(1, totalSteps)) * 100))}%` }}
            />
          </div>

          <div className="copilot-hud-content">
            <div className="copilot-hud-target-chip">
              <code>{currentStep.targetId}</code>
              <span className={isStepCompletedManually ? 'target-live' : elementBounds ? 'target-live' : 'target-pending'}>
                {isExecutingStep
                  ? '⚡ Automating UI action…'
                  : isStepCompletedManually
                  ? '✓ Completed manually'
                  : elementBounds
                  ? '● Ready — perform action or click Continue'
                  : '○ Click Continue to auto-complete'}
              </span>
            </div>

            <div className="copilot-hud-markdown">
              {renderMarkdownFormatted(currentStep.helpMarkdown)}
            </div>

            {currentStep.disabledHint && (
              <div className="copilot-hud-disabled-hint">
                ⚠️ {currentStep.disabledHint}
              </div>
            )}
          </div>

          <div className="copilot-hud-footer">
            <button
              className="copilot-hud-button copilot-hud-button-secondary"
              onClick={onClose}
              disabled={isExecutingStep}
            >
              Close
            </button>
            {onPrevClick && stepIndex > 0 && (
              <button
                className="copilot-hud-button copilot-hud-button-secondary"
                onClick={onPrevClick}
                disabled={isExecutingStep}
              >
                ‹ Prev
              </button>
            )}
            <button
              className="copilot-hud-button copilot-hud-button-secondary"
              onClick={() => onNextClick(false)}
              disabled={isExecutingStep}
              title="Skip automation and advance to the next step"
            >
              Skip Step
            </button>
            <button
              className="copilot-hud-button copilot-hud-button-accent"
              id="copilot-auto-complete-next-btn"
              onClick={() => onNextClick(true)}
              disabled={isExecutingStep}
              title="If you haven't performed this step yet, Continue automatically executes it in the live UI and advances"
            >
              {isExecutingStep ? 'Running Step…' : 'Continue ▶'}
            </button>
            {onToggleAutoPlayAll && (
              <button
                className="copilot-hud-button copilot-hud-button-secondary"
                onClick={onToggleAutoPlayAll}
                title="Automatically execute all remaining steps in sequence"
              >
                {isAutoPlayingAll ? 'Pause ⏸' : 'Auto-Run'}
              </button>
            )}
          </div>
        </div>
      </div>
    </>
  );
};
