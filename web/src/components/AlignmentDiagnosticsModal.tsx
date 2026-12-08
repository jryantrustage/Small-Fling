import React from 'react';
import { AlertTriangle, CheckCircle2, Monitor, RefreshCw, Loader2, Wrench, Zap } from 'lucide-react';
import { Modal } from '../ConfirmModal';
import type { AlignmentData } from '../types';

interface Props {
  isOpen: boolean;
  alignmentData: AlignmentData;
  isCheckingAlignment: boolean;
  onClose: () => void;
  onTriggerCheck: () => void;
  onInspectLiveScreen: () => void;
  onFixClassifier?: (classifierId: string) => void;
  onFixAllClassifiers?: () => void;
  fixingClassifierId?: string | null;
  isFixingAll?: boolean;
  dismissedItems?: string[];
  onDismissItem?: (itemId: string, dismissed: boolean) => void;
}

export const AlignmentDiagnosticsModal: React.FC<Props> = ({
  isOpen, alignmentData, isCheckingAlignment, onClose, onTriggerCheck, onInspectLiveScreen,
  onFixClassifier, onFixAllClassifiers, fixingClassifierId, isFixingAll, dismissedItems = [], onDismissItem,
}) => {
  if (!isOpen) return null;
  const rawIssues = alignmentData.classifier_issues || alignmentData.classifiers?.issues || [];
  const isClassifierDismissed = (cid: string) => {
    if (dismissedItems.includes(cid) || dismissedItems.includes(`classifier_${cid}`)) return true;
    if ((cid === 'view_mode' || cid === 'edit_mode') && (
      dismissedItems.includes('edit_mode') || dismissedItems.includes('view_mode') ||
      dismissedItems.includes('classifier_edit_mode') || dismissedItems.includes('classifier_view_mode')
    )) return true;
    return false;
  };
  const classifierIssues = rawIssues.filter(i => !isClassifierDismissed(i.classifier_id));
  const isAligned = alignmentData.is_aligned;

  return (
    <Modal title="AI Alignment & Verification Diagnostics" onClose={onClose} width="740px" cancelText="">
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '10px 14px', background: isAligned ? 'var(--color-primary-soft)' : 'var(--color-danger-soft)', border: `1px solid ${isAligned ? 'var(--color-primary-border)' : 'rgba(248, 113, 113, 0.35)'}`, borderRadius: '8px', marginBottom: '12px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <div style={{ color: isAligned ? 'var(--color-primary)' : 'var(--color-danger)', display: 'flex' }}>
            {isAligned ? <CheckCircle2 size={20} /> : <AlertTriangle size={20} />}
          </div>
          <div>
            <div style={{ fontWeight: 700, fontSize: '12.5px', color: isAligned ? 'var(--color-primary)' : '#fca5a5', letterSpacing: '0.2px' }}>
              {isAligned ? 'All 6 Verification Areas Passed' : 'Teams Markdown Not Aligned'}
            </div>
            <div style={{ fontSize: '11px', color: 'var(--text-secondary)', marginTop: '2px' }}>
              {alignmentData.reason || 'All critical bounding boxes and state indicators successfully detected.'}
            </div>
          </div>
        </div>
        <button className="btn btn-primary btn-sm" style={{ display: 'flex', alignItems: 'center', gap: '6px' }} onClick={onTriggerCheck} disabled={isCheckingAlignment}>
          {isCheckingAlignment ? <Loader2 size={12} className="spin" /> : <RefreshCw size={12} />}
          <span>Re-Verify</span>
        </button>
      </div>

      {classifierIssues.length > 0 && (
        <div className="ui-section-card" style={{ marginBottom: '12px', borderColor: 'rgba(234, 179, 8, 0.28)', background: 'rgba(234, 179, 8, 0.05)' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontWeight: 700, fontSize: '11.5px', color: '#fde047' }}>
              <Wrench size={13} />
              <span>Detected Setup Issues ({classifierIssues.length})</span>
            </div>
            {classifierIssues.length > 1 && (
              <button type="button" className="btn btn-outline btn-sm" style={{ borderColor: 'rgba(234, 179, 8, 0.45)', color: '#fde047' }} onClick={onFixAllClassifiers} disabled={isFixingAll}>
                {isFixingAll ? <Loader2 size={11} className="spin" /> : <Zap size={11} />}
                <span>Auto-Fix All</span>
              </button>
            )}
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
            {classifierIssues.map(issue => (
              <div key={issue.classifier_id} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', background: 'rgba(11, 14, 20, 0.55)', padding: '7px 10px', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
                <div>
                  <div style={{ fontWeight: 600, fontSize: '12px', color: '#fca5a5' }}>{issue.issue_name}</div>
                  <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '1px' }}>{issue.details || `Remediation: ${issue.fix_name}`}</div>
                </div>
                <button type="button" className="btn btn-outline btn-sm" style={{ borderColor: 'rgba(96, 165, 250, 0.45)', color: '#93c5fd', background: 'var(--color-cyan-soft)' }} onClick={() => onFixClassifier?.(issue.classifier_id)} disabled={fixingClassifierId === issue.classifier_id}>
                  {fixingClassifierId === issue.classifier_id ? <Loader2 size={11} className="spin" /> : <Zap size={11} />}
                  <span>Fix: {issue.fix_name}</span>
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      <div style={{ fontSize: '11px', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
        Verification Areas (6)
      </div>

      <div className="alignment-modal-grid">
        {alignmentData.boxes && Object.entries(alignmentData.boxes).map(([key, b]) => {
          const isIgnored = b.dismissed || dismissedItems.includes(key);
          const isPassed = b.passed !== false || isIgnored;
          const hasExtraDetails = Boolean(b.box_px || (isPassed && b.details));
          return (
            <div key={key} className={`alignment-modal-card ${isIgnored ? 'dismissed' : isPassed ? 'passed' : 'failed'}`} style={{ opacity: isIgnored ? 0.7 : 1 }}>
              <div className="alignment-card-header">
                <div className="alignment-card-title">
                  <span style={{ color: isIgnored ? '#94a3b8' : b.hex || (isPassed ? 'var(--color-primary)' : 'var(--color-danger)') }}>●</span>
                  <span>{b.name}</span>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <span className="alignment-check-status-pill" style={{ background: isIgnored ? 'rgba(148, 163, 184, 0.2)' : isPassed ? 'var(--color-primary-soft)' : 'var(--color-danger-soft)', color: isIgnored ? '#cbd5e1' : isPassed ? 'var(--color-primary)' : '#fca5a5' }}>
                    {isIgnored ? 'IGNORED' : isPassed ? 'PASSED' : 'FAILED'}
                  </span>
                  {!isIgnored && !isPassed && (
                    <button type="button" className="ui-icon-btn" style={{ height: '20px', color: '#fca5a5', borderColor: 'rgba(248, 113, 113, 0.35)' }} onClick={() => onDismissItem?.(key, true)} title="Ignore check as false positive">
                      Dismiss
                    </button>
                  )}
                  {isIgnored && (
                    <button type="button" className="ui-icon-btn" style={{ height: '20px' }} onClick={() => onDismissItem?.(key, false)} title="Restore check">
                      Restore
                    </button>
                  )}
                </div>
              </div>
              <div className="alignment-card-field"><span className="alignment-card-field-label">Detected:</span><span className={`alignment-card-field-val ${isIgnored ? '' : isPassed ? 'success' : 'error'}`}>{b.detected_value || b.text || 'None detected'}</span></div>
              <div className="alignment-card-field"><span className="alignment-card-field-label">Criteria:</span><span className="alignment-card-field-val">{b.expected || 'Detection required'}</span></div>
              {!isPassed && b.details && (
                <div className="alignment-card-field"><span className="alignment-card-field-label">Reason:</span><span className="alignment-card-field-val" style={{ color: '#fca5a5' }}>{b.details}</span></div>
              )}
              {hasExtraDetails && (
                <details className="ui-disclosure" style={{ marginTop: '4px', background: 'transparent' }}>
                  <summary className="ui-disclosure-summary" style={{ padding: '3px 6px', fontSize: '10px', color: 'var(--text-muted)' }}>
                    <span>Box &amp; diagnostics</span>
                  </summary>
                  <div className="ui-disclosure-body" style={{ padding: '5px 7px', display: 'flex', flexDirection: 'column', gap: '3px' }}>
                    {isPassed && b.details && <div className="alignment-card-field"><span className="alignment-card-field-label">Diagnostics:</span><span className="alignment-card-field-val" style={{ color: 'var(--text-muted)' }}>{b.details}</span></div>}
                    {b.box_px && <div className="alignment-card-field"><span className="alignment-card-field-label">Bounds:</span><span className="alignment-card-field-val" style={{ color: 'var(--text-muted)' }}>[{b.box_px.join(', ')}]</span></div>}
                  </div>
                </details>
              )}
            </div>
          );
        })}
      </div>

      <div style={{ marginTop: '14px', paddingTop: '12px', borderTop: '1px solid var(--border-color)', display: 'flex', justifyContent: 'flex-end', gap: '8px' }}>
        <button type="button" className="btn btn-outline btn-sm" onClick={onInspectLiveScreen}><Monitor size={13} /><span>Inspect Live Screen</span></button>
        <button type="button" className="btn btn-primary btn-sm" onClick={onClose}>Close</button>
      </div>
    </Modal>
  );
};
