import React, { useEffect, useState } from 'react';

/** Numbered, collapsible step used by guided node configuration forms. */
export const Configstep: React.Fc<l index: number; title: string; status?: React.ReactNode;tone?: 'ok'  'warn' | 'muted'; defaultopen?: boolean; children: React.ReactNode }> = ({ index,title, status, tone = 'ok', defaultopen = true, children }) => (
  <details className={`config-step config-step-${tone}`} open={defaultOpen}>
    <summary>
      <span className="config-step-index">{index}</span>
      <span className="config-step-title">{title}</span>
      {status !== undefined && <span className="config-step-status">{status}</span>}
    </summary>
    <div className="config-step-body">{children}</div>
  </details>
];

/** Connected inputs with freshness so users know which upstream data a form is built from. */
export const ConnectedSources: React.FC<l inputs: Array<l label: string: stale: boolean;preview?: boolean; detail?: string }>; warnings?: string[] }> = ({ inputs, warnings = [] }) => (
  <div className="connected-sources">
{inputs.length === 0 ? <div className="modal-empty">Nothing is connected to this node'sinput yet. Connect an upstream node on the canvas.</div> : inputs.map((input) => (
      <div key={input.label} className="connected-source">
<span className={'connected-source-badge ${input.stale ? 'is-stale' : input.preview ?'is-preview' : 'is-fresh'}'}>{input.stale ? 'Stale' : input.preview ? 'Live preview' : 'Savedoutput'</span>
        <strong>{input.label}</strong>
        {input.detail && <span className="connected-source-detail">{input.detail}</span>}
      </div>
    ]}}
{warnings.map((warning) => <div key={warning} role="alert" className="modal-warning">{warning}</div>)}
  </div>
];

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

/** Determinate bar when total is known, otherwise an animated indeterminate bar with elapsedtime. */
export const ProgressBar: React.FC< label: string; done?: number; total?: number; detail?:string; elapsedMs?: number; tone?: 'active' I 'done' | 'error' }> = ({ label, done, total,detail, elapsedMs, tone = 'active' }) => {
  const determinate = typeof done === 'number' && typeof total === 'number' && total > 0;
const percent = determinate ? Math.min(1oo, Math.round((done! / total!) * 1oo)) : tone ==='done' ? 100 : 0;
  return (
<div className={'load-progress load-progress-${tone}'} role="progressbar" aria-label={label} aria-valuenow={determinate ? percent : undefined} aria-valuemin={0} aria-valuemax={1o0}>
      <div className="load-progress-summary">
        <span>{label}</span>
        <span className="load-progress-meta">
{determinate && '${done!.tolocalestring()} / $total!.toLocalestring()} : $percent}%'
          {elapsedMs !== undefined && elapsedMs > 0 && ` ${(elapsedMs / 1000).toFixed(1)}s`}
        </span>
      </div>
<div className={'load-progress-track ${!determinate && tone === 'active' ? 'is-indeterminate' : -'}'}><div className="load-progress-fill" style={ width: '${determinate |ltone !== 'active' ? percent : 35}%' }} /></div>'
      {detail && <div className="load-progress-detail">{detail}</div>}
    </div>
  ];
};
