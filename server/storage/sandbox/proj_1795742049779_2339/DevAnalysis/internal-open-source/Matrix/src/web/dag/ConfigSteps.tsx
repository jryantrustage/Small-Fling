import React, { useEffect, useState } from 'react';

/** Numbered, collapsible step used by guided node configuration forms. */
export const ConfigStep: React.FC<{ index: number; title: string; status?: React.ReactNode; tone?: 'ok' | 'warn' | 'muted'; defaultOpen?: boolean; children: React.ReactNode }> = ({ index, title, status, tone = 'ok', defaultOpen = true, children }) => (
  <details className={`config-step config-step-${tone}`} open={defaultOpen}>
    <summary>
      <span className="config-step-index">{index}</span>
      <span className="config-step-title">{title}</span>
      {status !== undefined && <span className="config-step-status">{status}</span>}
    </summary>
    <div className="config-step-body">{children}</div>
  </details>
);

/** Connected inputs with freshness so users know which upstream data a form is built from. */
export const ConnectedSources: React.FC<{ inputs: Array<{ label: string; stale: boolean; preview?: boolean; detail?: string }>; warnings?: string[] }> = ({ inputs, warnings = [] }) => (
  <div className="connected-sources">
    {inputs.length === 0 ? <div className="modal-empty">Nothing is connected to this node's input yet. Connect an upstream node on the canvas.</div> : inputs.map((input) => (
      <div key={input.label} className="connected-source">
        <span className={`connected-source-badge ${input.stale ? 'is-stale' : input.preview ? 'is-preview' : 'is-fresh'}`}>{input.stale ? 'Stale' : input.preview ? 'Live preview' : 'Saved output'}</span>
        <strong>{input.label}</strong>
        {input.detail && <span className="connected-source-detail">{input.detail}</span>}
      </div>
    ))}
    {warnings.map((warning) => <div key={warning} role="alert" className="modal-warning">{warning}</div>)}
  </div>
);

export function useElapsed(active: boolean): number {
  const [started, setStarted] = useState<number | null>(null);
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    if (!active) { setStarted(null); return; }
    setStarted(Date.now());
    setNow(Date.now());
    const interval = setInterval(() => setNow(Date.now()), 200);
    return () => clearInterval(interval);
  }, [active]);
  return started === null ? 0 : Math.max(0, now - started);
}

/** Determinate bar when total is known, otherwise an animated indeterminate bar with elapsed time. */
export const ProgressBar: React.FC<{ label: string; done?: number; total?: number; detail?: string; elapsedMs?: number; tone?: 'active' | 'done' | 'error' }> = ({ label, done, total, detail, elapsedMs, tone = 'active' }) => {
  const determinate = typeof done === 'number' && typeof total === 'number' && total > 0;
  const percent = determinate ? Math.min(100, Math.round((done! / total!) * 100)) : tone === 'done' ? 100 : 0;
  return (
    <div className={`load-progress load-progress-${tone}`} role="progressbar" aria-label={label} aria-valuenow={determinate ? percent : undefined} aria-valuemin={0} aria-valuemax={100}>
      <div className="load-progress-summary">
        <span>{label}</span>
        <span className="load-progress-meta">
          {determinate && `${done!.toLocaleString()} / ${total!.toLocaleString()} · ${percent}%`}
          {elapsedMs !== undefined && elapsedMs > 0 && ` ${(elapsedMs / 1000).toFixed(1)}s`}
        </span>
      </div>
      <div className={`load-progress-track ${!determinate && tone === 'active' ? 'is-indeterminate' : ''}`}><div className="load-progress-fill" style={{ width: `${determinate || tone !== 'active' ? percent : 35}%` }} /></div>
      {detail && <div className="load-progress-detail">{detail}</div>}
    </div>
  );
};
