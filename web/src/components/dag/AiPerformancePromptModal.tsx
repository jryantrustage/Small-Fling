import React, { useState } from 'react';
import { Sparkles, Check, Copy, Download, ExternalLink } from 'lucide-react';
import { Modal } from '../../ConfirmModal';
import type { NodeMeta, PerformanceDiagnosis } from '../../types/dag';
import { copyToClipboard } from '../../utils/dagDiagnostics';

export interface AiPerformancePromptModalProps {
  isOpen: boolean;
  onClose: () => void;
  nodeMeta: NodeMeta;
  diagnosis: PerformanceDiagnosis;
}

export const AiPerformancePromptModal: React.FC<AiPerformancePromptModalProps> = ({
  isOpen,
  onClose,
  nodeMeta,
  diagnosis
}) => {
  const [activeTab, setActiveTab] = useState<'formatted' | 'positioning' | 'steering' | 'raw'>('formatted');
  const [copiedPrompt, setCopiedPrompt] = useState(false);

  const severityColor = diagnosis.severity === 'critical' ? 'var(--color-danger)' : (diagnosis.severity === 'warning' ? 'var(--color-warning)' : 'var(--color-primary)');

  const getActivePromptText = () => {
    if (activeTab === 'positioning' && diagnosis.dagPositioningPrompt) return diagnosis.dagPositioningPrompt;
    if (activeTab === 'steering' && diagnosis.telemetrySteeringPrompt) return diagnosis.telemetrySteeringPrompt;
    return diagnosis.markdown_prompt;
  };

  const handleCopy = async () => {
    const ok = await copyToClipboard(getActivePromptText());
    if (ok) {
      setCopiedPrompt(true);
      setTimeout(() => setCopiedPrompt(false), 2000);
    }
  };

  const handleDownload = () => {
    const blob = new Blob([getActivePromptText()], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `ai-performance-resolution-prompt-${nodeMeta.id}-${activeTab}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <Sparkles size={18} color="#ffa657" />
          <span>AI Prompt: System Performance Resolution (Node {nodeMeta.step} — {nodeMeta.fullName})</span>
        </div>
      }
      subtitle="Take this markdown prompt and feed it directly into an AI (Claude, ChatGPT, Gemini, Copilot) to resolve performance degradation"
      maxWidth="850px"
      cancelText="Close"
      confirmText={copiedPrompt ? 'Copied Prompt!' : 'Copy Prompt for AI'}
      confirmIcon={copiedPrompt ? Check : Copy}
      onConfirm={handleCopy}
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
        {/* Toolbar & Segmented Tabs */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid var(--border-color)', paddingBottom: '8px', gap: '8px', flexWrap: 'wrap' }}>
          <div className="ui-segmented">
            <button
              type="button"
              className={`ui-segmented-btn ${activeTab === 'formatted' ? 'active' : ''}`}
              onClick={() => setActiveTab('formatted')}
            >
              Formatted
            </button>
            <button
              type="button"
              className={`ui-segmented-btn ${activeTab === 'positioning' ? 'active' : ''}`}
              onClick={() => setActiveTab('positioning')}
              title="Prompt 1: DAG File Positioning & Optimal Character-Level OCR Acquisition"
            >
              Positioning &amp; OCR
            </button>
            <button
              type="button"
              className={`ui-segmented-btn ${activeTab === 'steering' ? 'active' : ''}`}
              onClick={() => setActiveTab('steering')}
              title="Prompt 2: Single & Multi-Part Telemetry, Frame Correlation, & Steering Guide Re-Scan"
            >
              Telemetry &amp; Steering
            </button>
            <button
              type="button"
              className={`ui-segmented-btn ${activeTab === 'raw' ? 'active' : ''}`}
              onClick={() => setActiveTab('raw')}
            >
              Raw MD
            </button>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
            <span className={`ui-pill ${diagnosis.severity === 'critical' ? 'ui-pill-danger' : diagnosis.severity === 'warning' ? 'ui-pill-warning' : 'ui-pill-primary'}`}>
              {diagnosis.category.replace(/_/g, ' ')} · {diagnosis.severity.toUpperCase()}
            </span>

            <button
              type="button"
              className="btn btn-sm btn-outline"
              onClick={handleDownload}
              style={{ padding: '4px 8px', fontSize: '10.5px' }}
              title="Download .md prompt file"
            >
              <Download size={12} />
              <span>Download .md</span>
            </button>

            <a
              href={diagnosis.promptDataUri}
              target="_blank"
              rel="noopener noreferrer"
              download={`ai-performance-resolution-prompt-${nodeMeta.id}.md`}
              className="ui-icon-btn"
              title="Open raw markdown prompt in a new tab"
              aria-label="Open raw markdown prompt link"
            >
              <ExternalLink size={12} />
            </a>
          </div>
        </div>

        {/* Tab 1: Formatted View */}
        {activeTab === 'formatted' ? (
          <div style={{
            maxHeight: '420px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '10px',
            background: 'var(--bg-main)', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-md)', padding: '12px', fontSize: '11px', color: 'var(--text-main)'
          }}>
            {/* Executive Summary */}
            <div style={{ background: 'var(--bg-card)', border: '1px solid var(--border-color)', borderLeft: `3px solid ${severityColor}`, padding: '8px 12px', borderRadius: 'var(--radius-sm)' }}>
              <div style={{ fontWeight: 700, fontSize: '12px', color: severityColor }}>{diagnosis.title}</div>
              <div style={{ marginTop: '4px', color: 'var(--text-secondary)' }}>{diagnosis.summary}</div>
            </div>

            {/* Timing Table */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
              <div style={{ fontWeight: 700, color: 'var(--text-secondary)', fontSize: '10.5px', textTransform: 'uppercase', letterSpacing: '0.4px' }}>Latency &amp; Phase Breakdown</div>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '10.5px', background: 'var(--bg-card)', borderRadius: 'var(--radius-sm)', overflow: 'hidden', border: '1px solid var(--border-color)' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border-color)', color: 'var(--text-muted)', textAlign: 'left' }}>
                    <th style={{ padding: '6px 8px' }}>Phase</th>
                    <th style={{ padding: '6px 8px' }}>Duration</th>
                    <th style={{ padding: '6px 8px' }}>Percentage</th>
                    <th style={{ padding: '6px 8px' }}>Baseline</th>
                    <th style={{ padding: '6px 8px' }}>Status</th>
                  </tr>
                </thead>
                <tbody>
                  <tr style={{ borderBottom: '1px solid var(--border-color)' }}>
                    <td style={{ padding: '6px 8px', fontWeight: 600 }}>Total Duration</td>
                    <td style={{ padding: '6px 8px', color: 'var(--color-cyan)', fontFamily: 'var(--font-mono)' }}>{diagnosis.metrics.duration_ms}ms</td>
                    <td style={{ padding: '6px 8px', fontFamily: 'var(--font-mono)' }}>100%</td>
                    <td style={{ padding: '6px 8px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>&lt; 1,500ms</td>
                    <td style={{ padding: '6px 8px', color: diagnosis.metrics.duration_ms > 1500 ? 'var(--color-warning)' : 'var(--color-primary)' }}>{diagnosis.metrics.duration_ms > 1500 ? 'Degraded' : 'Normal'}</td>
                  </tr>
                  <tr style={{ borderBottom: '1px solid var(--border-color)' }}>
                    <td style={{ padding: '6px 8px' }}>Environment Precheck</td>
                    <td style={{ padding: '6px 8px', color: 'var(--color-purple)', fontFamily: 'var(--font-mono)' }}>{diagnosis.metrics.precheck_ms}ms</td>
                    <td style={{ padding: '6px 8px', fontFamily: 'var(--font-mono)' }}>{diagnosis.metrics.precheck_pct}%</td>
                    <td style={{ padding: '6px 8px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>&lt; 200ms</td>
                    <td style={{ padding: '6px 8px', color: diagnosis.metrics.precheck_ms > 800 ? 'var(--color-warning)' : 'var(--color-primary)' }}>{diagnosis.metrics.precheck_ms > 800 ? 'High' : 'Normal'}</td>
                  </tr>
                  <tr style={{ borderBottom: '1px solid var(--border-color)' }}>
                    <td style={{ padding: '6px 8px', fontWeight: 600 }}>Primary Node Action</td>
                    <td style={{ padding: '6px 8px', color: 'var(--color-primary)', fontFamily: 'var(--font-mono)' }}>{diagnosis.metrics.action_ms}ms</td>
                    <td style={{ padding: '6px 8px', fontFamily: 'var(--font-mono)' }}>{diagnosis.metrics.action_pct}%</td>
                    <td style={{ padding: '6px 8px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>&lt; 800ms</td>
                    <td style={{ padding: '6px 8px', color: diagnosis.metrics.action_ms > 1200 ? 'var(--color-warning)' : 'var(--color-primary)' }}>{diagnosis.metrics.action_ms > 1200 ? 'High' : 'Normal'}</td>
                  </tr>
                  <tr style={{ borderBottom: '1px solid var(--border-color)' }}>
                    <td style={{ padding: '6px 8px' }}>Auto-Healing Recovery</td>
                    <td style={{ padding: '6px 8px', color: diagnosis.metrics.healing_ms > 0 ? 'var(--color-warning)' : 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>{diagnosis.metrics.healing_ms}ms</td>
                    <td style={{ padding: '6px 8px', fontFamily: 'var(--font-mono)' }}>{diagnosis.metrics.healing_pct}%</td>
                    <td style={{ padding: '6px 8px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>0ms</td>
                    <td style={{ padding: '6px 8px', color: diagnosis.metrics.healing_ms > 2000 ? 'var(--color-danger)' : (diagnosis.metrics.healing_ms > 0 ? 'var(--color-warning)' : 'var(--color-primary)') }}>{diagnosis.metrics.healing_ms > 2000 ? 'Excessive' : (diagnosis.metrics.healing_ms > 0 ? 'Present' : 'None')}</td>
                  </tr>
                  <tr>
                    <td style={{ padding: '6px 8px' }}>OCR Inference Latency</td>
                    <td style={{ padding: '6px 8px', color: 'var(--color-warning)', fontFamily: 'var(--font-mono)' }}>{diagnosis.metrics.ocr_latency_ms}ms</td>
                    <td style={{ padding: '6px 8px' }}>—</td>
                    <td style={{ padding: '6px 8px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>&lt; 350ms</td>
                    <td style={{ padding: '6px 8px', color: diagnosis.metrics.ocr_latency_ms > 1000 ? 'var(--color-warning)' : 'var(--color-primary)' }}>{diagnosis.metrics.ocr_latency_ms > 1000 ? 'Sluggish' : 'Normal'}</td>
                  </tr>
                </tbody>
              </table>
            </div>

            {/* Diagnostic Evidence */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
              <div style={{ fontWeight: 700, color: 'var(--text-secondary)', fontSize: '10.5px', textTransform: 'uppercase', letterSpacing: '0.4px' }}>Root Cause Diagnostic Evidence</div>
              <div className="ui-section-card" style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                {diagnosis.evidence.map((ev, i) => (
                  <div key={i} style={{ display: 'flex', alignItems: 'flex-start', gap: '6px' }}>
                    <span style={{ color: severityColor }}>•</span>
                    <span>{ev}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Remediation Plan */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
              <div style={{ fontWeight: 700, color: 'var(--text-secondary)', fontSize: '10.5px', textTransform: 'uppercase', letterSpacing: '0.4px' }}>Recommended Action Plan for AI</div>
              <div className="ui-section-card" style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                {diagnosis.remediations.map((rem, i) => (
                  <div key={i} style={{ display: 'flex', alignItems: 'flex-start', gap: '6px' }}>
                    <span style={{ color: 'var(--color-primary)', fontWeight: 700 }}>{i + 1}.</span>
                    <span>{rem}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Relevant Source Files (Collapsible) */}
            <details className="ui-disclosure">
              <summary>
                <span>Relevant Source Code Files</span>
                <span style={{ fontSize: '10px', color: 'var(--text-muted)' }}>5 files</span>
              </summary>
              <div className="ui-disclosure-body" style={{ fontSize: '10.5px', fontFamily: 'var(--font-mono)', color: 'var(--color-cyan)', display: 'flex', flexDirection: 'column', gap: '3px' }}>
                <div>• server/routers/orchestration.py</div>
                <div>• server/services/adb_service.py</div>
                <div>• server/classifiers/editor_classifiers.py</div>
                <div>• server/services/ocr_service.py</div>
                <div>• web/src/FlowDag.tsx</div>
              </div>
            </details>
          </div>
        ) : (
          /* Raw / Prompt Markdown View */
          <pre style={{
            background: 'var(--bg-main)',
            border: '1px solid var(--border-color)',
            borderRadius: 'var(--radius-md)',
            padding: '12px',
            maxHeight: '420px',
            overflowY: 'auto',
            fontFamily: 'var(--font-mono)',
            fontSize: '11px',
            color: 'var(--text-main)',
            lineHeight: 1.5,
            whiteSpace: 'pre-wrap',
            margin: 0,
            userSelect: 'text'
          }}>
            {getActivePromptText()}
          </pre>
        )}
      </div>
    </Modal>
  );
};
