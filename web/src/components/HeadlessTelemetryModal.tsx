import React, { useState, useEffect } from 'react';
import {
  Cpu, Activity, CheckCircle2, Clock, Zap, FileText, Download,
  Layers, ShieldCheck, X,
  TrendingUp, BarChart2, Edit3, Check, Play, Sparkles, AlertTriangle
} from 'lucide-react';

export interface HeadlessTelemetryData {
  session_id?: string;
  is_active?: boolean;
  start_time?: number;
  end_time?: number | null;
  elapsed_seconds?: number;
  status?: string; // "RUNNING" | "COMPLETED" | "STOPPED" | "ERROR" | "IDLE"
  operation_type?: string;
  project_id?: string;
  project_name?: string;
  start_line?: number;
  current_top_line?: number;
  current_bottom_line?: number;
  target_total_lines?: number;
  total_lines_reached?: boolean;
  total_lines_captured?: number;
  completion_percent?: number;
  frames_processed?: number;
  total_frames_target?: number;
  avg_ocr_latency_ms?: number;
  lines_per_second?: number;
  issues_detected?: number;
  gaps_detected?: number;
  engine?: string;
  finish_status_message?: string;
  recent_events?: string[];
  reconstructed_markdown_path?: string | null;
  reconstructed_markdown_size?: number;
  bundle_progress?: Record<string, any>;
  part_progress?: Record<string, any>;
  active_codescan_file?: Record<string, any> | null;
  process_accuracy?: Record<string, any>;
}

interface HeadlessTelemetryModalProps {
  isOpen: boolean;
  onClose: () => void;
  telemetry: HeadlessTelemetryData | null;
  apiBase: string;
  onInspectLines?: (targetLine?: number) => void;
  onOpenOcrReport?: () => void;
}

export const HeadlessTelemetryModal: React.FC<HeadlessTelemetryModalProps> = ({
  isOpen,
  onClose,
  telemetry,
  apiBase,
  onInspectLines,
  onOpenOcrReport
}) => {
  const [localTelemetry, setLocalTelemetry] = useState<HeadlessTelemetryData | null>(telemetry);
  const [isEditingTarget, setIsEditingTarget] = useState(false);
  const [customTarget, setCustomTarget] = useState<string>('');
  const [isUpdatingTarget, setIsUpdatingTarget] = useState(false);
  const [isDownloading, setIsDownloading] = useState(false);
  const [isResuming, setIsResuming] = useState(false);

  const handleResumeLoop = async (healFirst = false) => {
    setIsResuming(true);
    try {
      if (healFirst) {
        await fetch(`${apiBase}/api/device/autofix-viewport`, { method: 'POST' }).catch(() => {});
      }
      const res = await fetch(`${apiBase}/api/dag/loop/resume`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ project_id: (localTelemetry || telemetry)?.project_id }),
      });
      if (res.ok) {
        const tRes = await fetch(`${apiBase}/api/dag/headless/telemetry`);
        if (tRes.ok) {
          const d = await tRes.json();
          if (d?.telemetry) setLocalTelemetry(d.telemetry);
        }
      }
    } catch (e) {
      console.error('Failed to resume capture loop', e);
    } finally {
      setIsResuming(false);
    }
  };

  useEffect(() => {
    if (telemetry) {
      setLocalTelemetry(telemetry);
      if (telemetry.target_total_lines) {
        setCustomTarget(String(telemetry.target_total_lines));
      }
    }
  }, [telemetry]);

  // Poll for latest telemetry when modal is open and operation is running
  useEffect(() => {
    if (!isOpen) return;

    const fetchLatest = async () => {
      try {
        const res = await fetch(`${apiBase}/api/dag/headless/telemetry`);
        if (res.ok) {
          const data = await res.json();
          if (data && data.telemetry) {
            setLocalTelemetry(data.telemetry);
          }
        }
      } catch (e) {
        console.error('Failed to poll headless telemetry', e);
      }
    };

    fetchLatest();
    const interval = setInterval(fetchLatest, 1200);
    return () => clearInterval(interval);
  }, [isOpen, apiBase]);

  useEffect(() => {
    if (!isOpen) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const data = localTelemetry || telemetry || {};
  const isRunning = Boolean(data.is_active || data.status === 'RUNNING');
  const isComplete = Boolean(data.total_lines_reached || data.status === 'COMPLETED' || (data.completion_percent && data.completion_percent >= 100));
  const isStopped = !isRunning && !isComplete && data.status === 'STOPPED';

  const formatDuration = (sec?: number) => {
    if (!sec || sec < 0) return '0s';
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    if (m > 0) return `${m}m ${s}s`;
    return `${s}s`;
  };

  const handleSaveTarget = async () => {
    const val = parseInt(customTarget, 10);
    if (isNaN(val) || val <= 0) return;
    setIsUpdatingTarget(true);
    try {
      const res = await fetch(`${apiBase}/api/dag/headless/target-lines`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ target_total_lines: val })
      });
      if (res.ok) {
        const d = await res.json();
        if (d.telemetry) setLocalTelemetry(d.telemetry);
        setIsEditingTarget(false);
      }
    } catch (e) {
      console.error('Failed to update target lines', e);
    } finally {
      setIsUpdatingTarget(false);
    }
  };

  const handleDownloadMarkdown = async () => {
    setIsDownloading(true);
    try {
      const res = await fetch(`${apiBase}/api/document/export-markdown`);
      if (res.ok) {
        const blob = await res.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `reproduced_Matrix_main_${Date.now()}.md`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(url);
      }
    } catch (e) {
      console.error('Failed to download markdown', e);
    } finally {
      setIsDownloading(false);
    }
  };

  const targetLines = data.target_total_lines || 0;
  const currentBottom = data.current_bottom_line || data.total_lines_captured || 0;
  const linesCaptured = data.total_lines_captured || 0;
  const pct = data.completion_percent !== undefined
    ? data.completion_percent
    : (targetLines > 0 ? Math.min(100, Math.round((currentBottom / targetLines) * 1000) / 10) : 0);

  const linesRemaining = Math.max(0, targetLines - currentBottom);
  const etaSeconds = (data.lines_per_second && data.lines_per_second > 0 && linesRemaining > 0)
    ? Math.round(linesRemaining / data.lines_per_second)
    : 0;

  return (
    <div
      className="headless-telemetry-overlay"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Headless Operation Telemetry"
    >
      <div className="headless-telemetry-dialog" onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className="modal-header" style={{ padding: '14px 18px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div className={`modal-header-icon-badge ${isComplete ? 'modal-badge-success' : isRunning ? 'modal-badge-info' : 'modal-badge-default'}`}>
              {isComplete ? (
                <CheckCircle2 size={16} />
              ) : isRunning ? (
                <Cpu size={16} className="spin-slow" />
              ) : (
                <Activity size={16} />
              )}
            </div>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <h3 style={{ margin: 0, fontSize: '14.5px', fontWeight: 700, color: 'var(--text-main)' }}>
                  {isComplete
                    ? 'Headless Operation Complete'
                    : (isRunning ? 'Headless Live Telemetry' : 'Headless Telemetry Snapshot')}
                </h3>
                <span className={`ui-pill ${isComplete ? 'ui-pill-primary' : isRunning ? 'ui-pill-info' : 'ui-pill-warning'}`}>
                  {isComplete ? '100% Complete' : (isRunning ? 'Running' : (isStopped ? 'Stopped' : data.status || 'Ready'))}
                </span>
              </div>
              <div style={{ fontSize: '11.5px', color: 'var(--text-muted)', marginTop: '2px' }}>
                {data.operation_type === 'batch_sequential_rescan'
                  ? 'Sequential Batch Rescan of Captured Frames'
                  : 'Continuous Capture Loop (RapidOCR Headless Engine)'}
              </div>
            </div>
          </div>

          <button type="button" className="modal-close-btn" onClick={onClose} title="Close modal" aria-label="Close modal">
            <X size={16} />
          </button>
        </div>

        {/* Modal Body */}
        <div style={{ padding: '16px 18px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '14px' }}>

          {/* Status Banner */}
          {data.finish_status_message && (
            <div
              style={{
                padding: '10px 14px',
                borderRadius: '8px',
                background: isComplete ? 'var(--color-primary-soft)' : isStopped ? 'var(--color-danger-soft)' : 'var(--color-cyan-soft)',
                border: `1px solid ${isComplete ? 'var(--color-primary-border)' : isStopped ? 'rgba(248, 113, 113, 0.35)' : 'rgba(96, 165, 250, 0.28)'}`,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '12px',
                flexWrap: 'wrap'
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flex: 1, minWidth: '240px' }}>
                {isComplete ? (
                  <CheckCircle2 size={16} color="var(--color-primary)" style={{ flexShrink: 0 }} />
                ) : isStopped ? (
                  <AlertTriangle size={16} color="var(--color-danger)" style={{ flexShrink: 0 }} />
                ) : (
                  <Zap size={16} color="var(--color-cyan)" style={{ flexShrink: 0 }} />
                )}
                <div style={{ fontSize: '12.5px', color: 'var(--text-main)', lineHeight: 1.4 }}>
                  <strong>{isComplete ? 'Complete: ' : (isStopped ? 'Halted: ' : 'Status: ')}</strong>
                  {data.finish_status_message}
                </div>
              </div>
              {!isRunning && !isComplete && (
                <button
                  type="button"
                  className="btn btn-sm btn-outline"
                  onClick={() => handleResumeLoop(true)}
                  disabled={isResuming}
                  title="Dismiss any notification/call banners, heal viewport, and resume"
                >
                  <Sparkles size={12} />
                  <span>Heal &amp; Resume</span>
                </button>
              )}
            </div>
          )}

          {/* Master Progress Bar & Lines Target Section */}
          <div className="ui-section-card">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
              <div>
                <span style={{ fontSize: '10.5px', color: 'var(--text-muted)', textTransform: 'uppercase', fontWeight: 600, letterSpacing: '0.5px' }}>
                  Document Coverage Progress
                </span>
                <div style={{ fontSize: '18px', fontWeight: 700, color: isComplete ? 'var(--color-primary)' : 'var(--text-main)', marginTop: '2px' }}>
                  {pct}% Completed
                </div>
              </div>

              <div style={{ textAlign: 'right' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px', justifyContent: 'flex-end' }}>
                  <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>Target Lines:</span>
                  {isEditingTarget ? (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                      <input
                        type="number"
                        value={customTarget}
                        onChange={(e) => setCustomTarget(e.target.value)}
                        className="modal-input"
                        style={{ width: '80px', padding: '2px 6px', fontSize: '12px' }}
                      />
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={handleSaveTarget}
                        disabled={isUpdatingTarget}
                        style={{ padding: '3px 6px' }}
                      >
                        <Check size={12} />
                      </button>
                    </div>
                  ) : (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                      <strong style={{ fontSize: '14px', color: 'var(--color-cyan)' }}>
                        {targetLines > 0 ? targetLines.toLocaleString() : 'Calibrating...'}
                      </strong>
                      <button
                        type="button"
                        onClick={() => setIsEditingTarget(true)}
                        className="ui-icon-btn"
                        style={{ border: 'none', padding: '0 4px', height: '20px' }}
                        title="Edit Target Total Lines"
                      >
                        <Edit3 size={12} />
                      </button>
                    </div>
                  )}
                </div>
                <div style={{ fontSize: '11.5px', color: 'var(--text-muted)', marginTop: '2px' }}>
                  Verified: <strong style={{ color: 'var(--color-primary)' }}>{linesCaptured.toLocaleString()}</strong> lines
                  {linesRemaining > 0 && ` · Remaining: ${linesRemaining.toLocaleString()}`}
                </div>
              </div>
            </div>

            <div className="telemetry-progress-bar-bg" style={{ height: '8px' }}>
              <div
                className="telemetry-progress-bar-fill"
                style={{ width: `${Math.min(100, pct)}%` }}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '11px', color: 'var(--text-muted)', marginTop: '6px' }}>
              <span>Line 1</span>
              <span>
                Window: <strong>Ln {data.current_top_line || 1}</strong> &rarr; <strong>Ln {data.current_bottom_line || 1}</strong>
              </span>
              <span>Line {targetLines > 0 ? targetLines.toLocaleString() : '?'}</span>
            </div>
          </div>

          {/* 6-Card Telemetry Grid */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '10px' }}>
            <div className="ui-section-card" style={{ padding: '10px 12px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px', color: 'var(--text-muted)', fontSize: '10.5px', fontWeight: 600, textTransform: 'uppercase' }}>
                <TrendingUp size={13} color="var(--color-cyan)" /> Throughput
              </div>
              <div style={{ fontSize: '17px', fontWeight: 700, color: 'var(--text-main)', marginTop: '5px', fontFamily: 'var(--font-mono)' }}>
                {data.lines_per_second || 0} <span style={{ fontSize: '11px', fontWeight: 400, color: 'var(--text-muted)' }}>ln/s</span>
              </div>
              <div style={{ fontSize: '10.5px', color: 'var(--text-muted)', marginTop: '2px' }}>
                {(data.lines_per_second ? Math.round(data.lines_per_second * 60) : 0).toLocaleString()} lines/min
              </div>
            </div>

            <div className="ui-section-card" style={{ padding: '10px 12px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px', color: 'var(--text-muted)', fontSize: '10.5px', fontWeight: 600, textTransform: 'uppercase' }}>
                <Clock size={13} color="var(--color-warning)" /> Runtime &amp; ETA
              </div>
              <div style={{ fontSize: '17px', fontWeight: 700, color: 'var(--text-main)', marginTop: '5px', fontFamily: 'var(--font-mono)' }}>
                {formatDuration(data.elapsed_seconds)}
              </div>
              <div style={{ fontSize: '10.5px', color: 'var(--text-muted)', marginTop: '2px' }}>
                {isComplete ? 'Finished' : (etaSeconds > 0 ? `ETA ~${etaSeconds}s` : 'Calculating...')}
              </div>
            </div>

            <div className="ui-section-card" style={{ padding: '10px 12px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px', color: 'var(--text-muted)', fontSize: '10.5px', fontWeight: 600, textTransform: 'uppercase' }}>
                <Zap size={13} color="var(--color-purple)" /> Engine Latency
              </div>
              <div style={{ fontSize: '17px', fontWeight: 700, color: 'var(--text-main)', marginTop: '5px', fontFamily: 'var(--font-mono)' }}>
                {data.avg_ocr_latency_ms || 0} <span style={{ fontSize: '11px', fontWeight: 400, color: 'var(--text-muted)' }}>ms/frame</span>
              </div>
              <div style={{ fontSize: '10.5px', color: 'var(--text-muted)', marginTop: '2px' }}>RapidOCR (Local)</div>
            </div>

            <div className="ui-section-card" style={{ padding: '10px 12px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px', color: 'var(--text-muted)', fontSize: '10.5px', fontWeight: 600, textTransform: 'uppercase' }}>
                <Layers size={13} color="var(--color-primary)" /> Frames Processed
              </div>
              <div style={{ fontSize: '17px', fontWeight: 700, color: 'var(--text-main)', marginTop: '5px', fontFamily: 'var(--font-mono)' }}>
                {data.frames_processed || 0}
                {data.total_frames_target ? <span style={{ fontSize: '11px', fontWeight: 400, color: 'var(--text-muted)' }}> / {data.total_frames_target}</span> : ''}
              </div>
              <div style={{ fontSize: '10.5px', color: 'var(--text-muted)', marginTop: '2px' }}>Sequential alignment</div>
            </div>

            <div className="ui-section-card" style={{ padding: '10px 12px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px', color: 'var(--text-muted)', fontSize: '10.5px', fontWeight: 600, textTransform: 'uppercase' }}>
                <ShieldCheck size={13} color="var(--color-primary)" /> Continuity
              </div>
              <div style={{ fontSize: '17px', fontWeight: 700, color: (data.gaps_detected || 0) > 0 ? 'var(--color-warning)' : 'var(--color-primary)', marginTop: '5px', fontFamily: 'var(--font-mono)' }}>
                {data.gaps_detected || 0} <span style={{ fontSize: '11px', fontWeight: 400, color: 'var(--text-muted)' }}>gaps</span>
              </div>
              <div style={{ fontSize: '10.5px', color: 'var(--text-muted)', marginTop: '2px' }}>Sequential verification</div>
            </div>

            <div className="ui-section-card" style={{ padding: '10px 12px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px', color: 'var(--text-muted)', fontSize: '10.5px', fontWeight: 600, textTransform: 'uppercase' }}>
                <Cpu size={13} color="var(--color-purple)" /> Compute Cost
              </div>
              <div style={{ fontSize: '17px', fontWeight: 700, color: 'var(--text-main)', marginTop: '5px', fontFamily: 'var(--font-mono)' }}>
                $0.00 <span style={{ fontSize: '11px', fontWeight: 400, color: 'var(--text-muted)' }}>(0 tok)</span>
              </div>
              <div style={{ fontSize: '10.5px', color: 'var(--text-muted)', marginTop: '2px' }}>Local on-device OCR</div>
            </div>
          </div>

          {/* Collapsible Bundle/CODESCAN Metadata */}
          {(() => {
            const bp = data.bundle_progress || {};
            const pp = data.part_progress || {};
            const af = data.active_codescan_file;
            const pa = data.process_accuracy || {};
            const hasMeta = Boolean(
              bp.total_project_files || pp.files_declared || pp.size_kb_declared || pp.chars_declared || af?.path || pa.overall_accuracy_pct !== undefined
            );
            if (!hasMeta) return null;
            return (
              <details className="ui-disclosure">
                <summary className="ui-disclosure-summary">
                  <span>{bp.is_multipart ? `Bundle Part ${pp.number || 1}/${pp.total_parts || bp.total_parts || 1} & Accuracy Metrics` : 'Part Driver & Accuracy Metrics'}</span>
                  {pa.overall_accuracy_pct !== undefined && (
                    <span className="ui-pill ui-pill-primary">Accuracy {pa.overall_accuracy_pct}%</span>
                  )}
                </summary>
                <div className="ui-disclosure-body" style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontSize: '11px', fontFamily: 'var(--font-mono)' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap', color: 'var(--text-secondary)' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                      {Boolean(pp.files_declared || bp.total_project_files) && (
                        <span>Files: <strong>{pp.files_captured ?? 0}/{pp.files_declared ?? 0}</strong>{bp.total_project_files ? ` (${bp.total_project_files} total)` : ''}</span>
                      )}
                      {Boolean(pp.size_kb_declared || bp.total_bundle_size_kb) && (
                        <span>Size: <strong>{pp.size_kb_captured ?? 0}/{pp.size_kb_declared ?? 0} KB</strong></span>
                      )}
                      {Boolean(pp.chars_declared || bp.total_bundle_chars) && (
                        <span>Chars: <strong>{(pp.chars_captured ?? 0).toLocaleString()}/{(pp.chars_declared ?? 0).toLocaleString()}</strong></span>
                      )}
                    </div>
                    {pa.overall_accuracy_pct !== undefined && (
                      <span style={{ color: 'var(--color-primary)' }}>
                        Cap:{pa.capture_accuracy_pct ?? 100}% · OCR:{pa.ocr_accuracy_pct ?? 100}% · Pos:{pa.position_accuracy_pct ?? 100}% · Asm:{pa.assembly_accuracy_pct ?? 100}%
                      </span>
                    )}
                  </div>
                  {af && af.path && (
                    <div style={{ color: 'var(--color-cyan)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={af.path}>
                      CODESCAN_START [{af.type || 'file'}] <code>{af.path}</code> · {af.actual_size ?? af.size ?? 0}/{af.expected_size ?? af.size ?? 0}B · {af.actual_lines ?? 0}/{af.expected_lines ?? af.lines ?? 0} ln
                    </div>
                  )}
                </div>
              </details>
            );
          })()}

          {/* Collapsible Telemetry Event Stream */}
          <details className="ui-disclosure">
            <summary className="ui-disclosure-summary">
              <span>Headless Event Stream</span>
              <span className="ui-pill">{data.recent_events?.length || 0} events</span>
            </summary>
            <div className="ui-disclosure-body" style={{ maxHeight: '140px', overflowY: 'auto', fontFamily: 'var(--font-mono)', fontSize: '10.5px', lineHeight: '1.5', color: 'var(--text-secondary)' }}>
              {data.recent_events && data.recent_events.length > 0 ? (
                data.recent_events.slice().reverse().map((ev, i) => (
                  <div key={i} style={{ padding: '2px 0', borderBottom: '1px solid var(--border-color)' }}>{ev}</div>
                ))
              ) : (
                <div style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>No events recorded yet.</div>
              )}
            </div>
          </details>

        </div>

        {/* Footer Actions */}
        <div className="modal-footer" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
          <div style={{ fontSize: '11.5px', color: 'var(--text-muted)' }}>
            {data.reconstructed_markdown_path ? (
              <span>Saved: <code style={{ color: 'var(--color-cyan)' }}>storage/reproduced_Matrix_main.md</code></span>
            ) : (
              <span>Session: <code>{data.session_id || 'active'}</code></span>
            )}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
            <button type="button" className="btn btn-sm btn-outline" onClick={handleDownloadMarkdown} disabled={isDownloading} title="Download reconstructed markdown file">
              <Download size={12} />
              <span>{isDownloading ? 'Downloading...' : 'Download .md'}</span>
            </button>

            {onOpenOcrReport && (
              <button type="button" className="btn btn-sm btn-outline" onClick={() => { onClose(); onOpenOcrReport(); }}>
                <BarChart2 size={12} />
                <span>OCR Report</span>
              </button>
            )}

            {onInspectLines && (
              <button type="button" className="btn btn-sm btn-outline" onClick={() => { onClose(); onInspectLines(1); }}>
                <FileText size={12} />
                <span>Inspect Lines</span>
              </button>
            )}

            {!isRunning && !isComplete && (
              <button type="button" className="btn btn-sm btn-primary" onClick={() => handleResumeLoop(false)} disabled={isResuming}>
                <Play size={12} />
                <span>{isResuming ? 'Resuming...' : 'Resume Capture Loop'}</span>
              </button>
            )}

            <button type="button" className="btn btn-sm btn-outline" onClick={onClose}>
              Close
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
