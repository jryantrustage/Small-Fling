import React from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Cpu,
  Download,
  Eye,
  FileCode2,
  Map as MapIcon,
  RefreshCw,
  Server,
  ShieldAlert,
  ShieldCheck,
  WifiOff,
} from 'lucide-react';
import { Modal } from '../../ConfirmModal';

export type UnloadTriggerKind =
  | 'keyboard_reload'
  | 'back_navigation'
  | 'vite_reload'
  | 'browser_unload'
  | 'manual_reload';

export interface UnloadPromptRequest {
  trigger: UnloadTriggerKind;
  detail?: string;
  openedAt: number;
}

export interface UnloadActivityItem {
  id: string;
  kind: 'capture' | 'map' | 'dag' | 'ocr' | 'export' | 'analysis' | 'failover' | 'idle';
  badge: string;
  title: string;
  detail: string;
  progressLabel?: string;
  percent?: number;
}

export interface UnloadImpactItem {
  text: string;
  severity: 'warn' | 'danger' | 'info';
}

export interface UnloadActivityContext {
  isActiveWork: boolean;
  severity: 'active' | 'warning' | 'idle';
  headline: string;
  projectLabel: string;
  partLabel: string;
  lineProgressLabel: string;
  percent: number;
  runningGroupCodes: string[];
  activeNodeLabel: string;
  activities: UnloadActivityItem[];
  safeItems: string[];
  impactItems: UnloadImpactItem[];
}

export interface UnloadProtectionModalProps {
  prompt: UnloadPromptRequest | null;
  context: UnloadActivityContext;
  onStay: () => void;
  onConfirmUnload: () => void;
}

function getTriggerCopy(trigger: UnloadTriggerKind, isActiveWork: boolean, detail?: string): {
  title: string;
  subtitle: string;
  confirmText: string;
  cancelText: string;
} {
  switch (trigger) {
    case 'back_navigation':
      return {
        title: isActiveWork ? 'Leave Active Rehydrate Session?' : 'Navigate Away from Rehydrate?',
        subtitle: 'Browser back navigation was intercepted to protect live monitoring & state',
        confirmText: 'Leave Page Anyway',
        cancelText: 'Stay in Rehydrate',
      };
    case 'vite_reload':
      return {
        title: 'Dev Server Update Ready — Reload?',
        subtitle: detail || 'Vite detected a configuration or module reload while your workspace is open',
        confirmText: 'Reload Workspace Now',
        cancelText: 'Stay & Defer Reload',
      };
    case 'browser_unload':
      return {
        title: isActiveWork ? 'Active Pipeline Context — Reload Safely?' : 'Reload Rehydrate Workspace?',
        subtitle: 'Browser unload was intercepted — review live activity & impact before reloading',
        confirmText: 'Reload Workspace Now',
        cancelText: 'Stay in Rehydrate',
      };
    case 'manual_reload':
      return {
        title: 'Reload Rehydrate Workspace?',
        subtitle: detail || 'Review live pipeline activity & unload impact before refreshing',
        confirmText: 'Reload Workspace Now',
        cancelText: 'Stay in Rehydrate',
      };
    case 'keyboard_reload':
    default:
      return {
        title: isActiveWork ? 'Pipeline Active — Reload Workspace?' : 'Reload Rehydrate Workspace?',
        subtitle: detail || 'Keyboard reload shortcut intercepted (Ctrl+R / F5)',
        confirmText: 'Reload Workspace Now',
        cancelText: 'Stay in Rehydrate',
      };
  }
}

function renderActivityIcon(kind: UnloadActivityItem['kind']) {
  switch (kind) {
    case 'capture':
      return <Activity size={13} />;
    case 'map':
      return <MapIcon size={13} />;
    case 'dag':
      return <Cpu size={13} />;
    case 'ocr':
      return <FileCode2 size={13} />;
    case 'export':
      return <Download size={13} />;
    case 'analysis':
      return <Eye size={13} />;
    case 'failover':
      return <WifiOff size={13} />;
    case 'idle':
    default:
      return <ShieldCheck size={13} />;
  }
}

export const UnloadProtectionModal: React.FC<UnloadProtectionModalProps> = ({
  prompt,
  context,
  onStay,
  onConfirmUnload,
}) => {
  if (!prompt) return null;

  const copy = getTriggerCopy(prompt.trigger, context.isActiveWork, prompt.detail);
  const modalVariant =
    context.severity === 'warning'
      ? 'warning'
      : context.isActiveWork
      ? 'warning'
      : 'info';

  const confirmIcon = prompt.trigger === 'back_navigation' ? ArrowLeft : RefreshCw;

  return (
    <Modal
      isOpen={true}
      variant={modalVariant}
      icon={context.isActiveWork || context.severity === 'warning' ? <ShieldAlert size={18} /> : <ShieldCheck size={18} />}
      width="620px"
      title={copy.title}
      subtitle={copy.subtitle}
      confirmText={copy.confirmText}
      cancelText={copy.cancelText}
      confirmIcon={confirmIcon}
      autoFocus={context.isActiveWork || context.severity === 'warning' ? 'cancel' : 'confirm'}
      onClose={onStay}
      onConfirm={onConfirmUnload}
    >
      <div className="unload-guard-body" data-testid="unload-protection-modal" data-trigger={prompt.trigger}>
        {/* Hero Live Context Card */}
        <div
          className={`unload-guard-hero severity-${context.severity}`}
          data-testid="unload-hero-summary"
        >
          <div className="unload-guard-hero-top">
            <div className="unload-guard-hero-status">
              <span className={`unload-guard-live-dot severity-${context.severity}`} />
              <span className="unload-guard-headline">{context.headline}</span>
            </div>
            {context.runningGroupCodes.length > 0 && (
              <div className="unload-guard-group-pills">
                {context.runningGroupCodes.map((code) => (
                  <span key={code} className="unload-guard-group-pill">
                    {code}
                  </span>
                ))}
              </div>
            )}
          </div>

          <div className="unload-guard-hero-meta">
            <span className="unload-guard-meta-primary" title={context.projectLabel}>
              {context.projectLabel}
            </span>
            {context.partLabel && (
              <>
                <span className="unload-guard-meta-sep">·</span>
                <span className="unload-guard-meta-chip">{context.partLabel}</span>
              </>
            )}
            {context.activeNodeLabel && (
              <>
                <span className="unload-guard-meta-sep">·</span>
                <span className="unload-guard-meta-node">{context.activeNodeLabel}</span>
              </>
            )}
            {context.lineProgressLabel && (
              <>
                <span className="unload-guard-meta-sep">·</span>
                <span className="unload-guard-meta-lines">{context.lineProgressLabel}</span>
              </>
            )}
          </div>

          {context.percent > 0 && (
            <div className="unload-guard-progress-wrap">
              <div className="unload-guard-progress-track">
                <div
                  className={`unload-guard-progress-fill severity-${context.severity}`}
                  style={{ width: `${Math.max(2, Math.min(100, context.percent))}%` }}
                />
              </div>
              <span className="unload-guard-progress-pct">{context.percent}%</span>
            </div>
          )}
        </div>

        {/* Exact Activity Breakdown */}
        <div className="unload-guard-section">
          <div className="unload-guard-section-label">
            <Server size={11} />
            <span>
              {context.isActiveWork ? 'Precise Activity Underway' : 'Current Workspace Activity'}
            </span>
          </div>
          <div className="unload-guard-activity-list" data-testid="unload-activity-list">
            {context.activities.map((act) => (
              <div
                key={act.id}
                className={`unload-guard-activity-row kind-${act.kind}`}
                data-testid={`unload-activity-${act.kind}`}
              >
                <div className={`unload-guard-activity-icon kind-${act.kind}`}>
                  {renderActivityIcon(act.kind)}
                </div>
                <div className="unload-guard-activity-copy">
                  <div className="unload-guard-activity-header">
                    <span className={`unload-guard-activity-badge kind-${act.kind}`}>
                      {act.badge}
                    </span>
                    <span className="unload-guard-activity-title">{act.title}</span>
                    {act.progressLabel && (
                      <span className="unload-guard-activity-prog">{act.progressLabel}</span>
                    )}
                  </div>
                  <div className="unload-guard-activity-detail">{act.detail}</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Two-Column Unload Impact Matrix */}
        <div className="unload-guard-impact-grid">
          <div className="unload-guard-impact-col safe" data-testid="unload-impact-safe">
            <div className="unload-guard-impact-header safe">
              <CheckCircle2 size={13} />
              <span>Continues Safely on Backend</span>
            </div>
            <ul className="unload-guard-impact-list">
              {context.safeItems.map((item, idx) => (
                <li key={`safe_${idx}`}>{item}</li>
              ))}
            </ul>
          </div>

          <div className="unload-guard-impact-col affected" data-testid="unload-impact-affected">
            <div className="unload-guard-impact-header affected">
              <AlertTriangle size={13} />
              <span>How Unload Affects This Session</span>
            </div>
            <ul className="unload-guard-impact-list">
              {context.impactItems.map((item, idx) => (
                <li key={`imp_${idx}`} className={`impact-${item.severity}`}>
                  {item.text}
                </li>
              ))}
            </ul>
          </div>
        </div>

        {prompt.trigger === 'browser_unload' && (
          <div className="unload-guard-browser-note">
            Browser toolbar reloads always show the browser&apos;s generic sheet first for security.
            Use <strong>Ctrl+R / F5</strong> or click <strong>{copy.confirmText}</strong> below to
            reload directly with no extra browser prompt.
          </div>
        )}
      </div>
    </Modal>
  );
};

export default UnloadProtectionModal;
