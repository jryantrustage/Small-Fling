import React, { useMemo, useState, useEffect } from 'react';
import { X, Copy, Check, Keyboard, Filter, ChevronRight, ChevronDown, ArrowDown, AlertTriangle, Timer } from 'lucide-react';
import type { TelemetryEvent } from '../TelemetryToaster';
import type { FrameData } from '../types';

type DagFilter = 'all' | 'initialize' | 'capture_entire_markdown' | 'position_navigation' | 'verify_assemble' | 'system';
type CatKey = 'KEY' | 'FRAME' | 'OCR' | 'PACER' | 'SYSTEM' | 'ERROR' | 'WS';

const CATS: CatKey[] = ['KEY', 'FRAME', 'OCR', 'PACER', 'SYSTEM', 'ERROR', 'WS'];
const DAG_OPTIONS: Array<{ id: DagFilter; label: string }> = [
  { id: 'all', label: 'All' },
  { id: 'initialize', label: 'DAG 1' },
  { id: 'capture_entire_markdown', label: 'DAG 2' },
  { id: 'position_navigation', label: 'DAG 3' },
  { id: 'verify_assemble', label: 'DAG 4' },
  { id: 'system', label: 'System' },
];

const catOf = (ev: TelemetryEvent): CatKey => (ev.data?.key_event ? 'KEY' : (ev.category as CatKey));

const catColor: Record<CatKey, string> = {
  KEY: '#a78bfa', FRAME: '#34d399', OCR: '#60a5fa', PACER: '#eab308', SYSTEM: '#8b949e', ERROR: '#f87171', WS: '#93c5fd',
};

interface Props {
  frame: FrameData;
  eventsLog: TelemetryEvent[];
  onClose: () => void;
  embedded?: boolean;
}

/** Events that occurred between the previous captured frame and this one (log order). */
const getFrameTraceWindow = (frameId: string, eventsLog: TelemetryEvent[]): TelemetryEvent[] => {
  let idx = -1;
  for (let i = eventsLog.length - 1; i >= 0; i--) {
    const e = eventsLog[i];
    if (e.category === 'FRAME' && e.data?.frame_id === frameId) { idx = i; break; }
  }
  if (idx < 0) return [];
  let prev = -1;
  for (let i = idx - 1; i >= 0; i--) {
    const e = eventsLog[i];
    if (e.category === 'FRAME' && e.data?.frame_id && e.data.frame_id !== frameId) { prev = i; break; }
  }
  return eventsLog.slice(prev + 1, idx + 1);
};

export const FrameTracePanel: React.FC<Props> = ({ frame, eventsLog, onClose, embedded = false }) => {
  const [dagFilter, setDagFilter] = useState<DagFilter>('all');
  const [cats, setCats] = useState<Set<CatKey>>(new Set(CATS));
  const [query, setQuery] = useState('');
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  const windowEvents = useMemo(() => getFrameTraceWindow(frame.frame_id, eventsLog), [frame.frame_id, eventsLog]);

  const stats = useMemo(() => {
    let downs = 0, pageDowns = 0, keyDispatches = 0, keyMs = 0, navAway = 0, errors = 0;
    for (const ev of windowEvents) {
      const k = ev.data?.key_event;
      if (k) {
        keyDispatches++;
        keyMs += Number(k.duration_ms) || 0;
        const codes: number[] = Array.isArray(k.keycodes) ? k.keycodes : [];
        downs += codes.filter(c => c === 20).length;
        pageDowns += codes.filter(c => c === 93).length;
        if (k.navigated_away) navAway++;
      }
      if (ev.category === 'ERROR' || ev.level === 'error') errors++;
    }
    if (downs === 0 && (frame.arrow_count || 0) > 0) {
      downs = frame.arrow_count || 0;
    }
    const first = windowEvents[0]?.ts, last = windowEvents[windowEvents.length - 1]?.ts;
    const spanMs = first && last ? last - first : 0;
    return { downs, pageDowns, keyDispatches, keyMs, navAway, errors, spanMs };
  }, [windowEvents, frame.arrow_count]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return windowEvents.filter(ev => {
      if (dagFilter !== 'all') {
        const d = ev.dag || 'system';
        if (d !== 'all' && d !== dagFilter) return false;
      }
      if (!cats.has(catOf(ev))) return false;
      if (q && !`${ev.message} ${JSON.stringify(ev.data || '')}`.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [windowEvents, dagFilter, cats, query]);

  const toggleCat = (c: CatKey) => setCats(prev => {
    const n = new Set(prev);
    if (n.has(c)) n.delete(c); else n.add(c);
    return n;
  });
  const toggleExpand = (id: string) => setExpanded(prev => {
    const n = new Set(prev);
    if (n.has(id)) n.delete(id); else n.add(id);
    return n;
  });

  const filterSummary = [
    `DAG: ${DAG_OPTIONS.find(o => o.id === dagFilter)?.label}`,
    cats.size === CATS.length ? 'Categories: all' : `Categories: ${CATS.filter(c => cats.has(c)).join(', ') || 'none'}`,
    query.trim() ? `Search: "${query.trim()}"` : null,
  ].filter(Boolean).join(' \u2022 ');

  const handleCopy = async () => {
    const lines = [
      `# Frame trace ${frame.frame_id.slice(0, 8)} (Pg ${frame.page_index}, Ln ${frame.top_line}\u2192${frame.bottom_line})`,
      `Filters: ${filterSummary}`,
      `Events: ${filtered.length}/${windowEvents.length} \u2022 Down-arrow presses before capture: ${stats.downs} \u2022 PageDown: ${stats.pageDowns}`,
      '',
      ...filtered.map(ev => {
        const k = ev.data?.key_event;
        const extra = k ? `\n    cmd: ${k.shell_command}\n    keycodes: [${(k.keycodes || []).join(', ')}]\n    pre: ${k.pre_activity || '-'}\n    post: ${k.post_activity || '-'}` : '';
        return `- ${ev.timestamp} [${ev.dag || 'system'}] [${catOf(ev)}] ${ev.message}${extra}`;
      }),
    ];
    try { await navigator.clipboard.writeText(lines.join('\n')); setCopied(true); setTimeout(() => setCopied(false), 1800); } catch {}
  };

  const chip = (active: boolean, color = '#60a5fa'): React.CSSProperties => ({
    padding: '2px 8px', fontSize: '10px', fontWeight: 600, borderRadius: '4px', cursor: 'pointer',
    border: `1px solid ${active ? `${color}88` : 'var(--border-color)'}`, background: active ? `${color}1e` : 'transparent',
    color: active ? color : 'var(--text-muted)', transition: 'all .14s',
  });

  const innerContent = (
    <div className={embedded ? 'frame-trace-embedded' : 'frame-trace-dialog'} onClick={e => e.stopPropagation()}>
      <div className="modal-header" style={{ padding: '10px 14px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flex: 1, minWidth: 0 }}>
          <Keyboard size={15} color="var(--color-primary)" />
          <div style={{ minWidth: 0 }}>
            <div style={{ fontSize: '13px', fontWeight: 700, color: 'var(--text-main)' }}>Capture Trace &mdash; Frame {frame.frame_id.slice(0, 8)}</div>
            <div style={{ fontSize: '10.5px', color: 'var(--text-muted)' }}>Pg {frame.page_index} &middot; Ln {frame.top_line} &rarr; {frame.bottom_line} &middot; events since previous frame</div>
          </div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
          <button type="button" className="ui-icon-btn" onClick={handleCopy}>
            {copied ? <Check size={11} color="var(--color-primary)" /> : <Copy size={11} />}<span>{copied ? 'Copied' : 'Copy trace'}</span>
          </button>
          {!embedded && (
            <button type="button" className="modal-close-btn" onClick={onClose} title="Close" aria-label="Close"><X size={15} /></button>
          )}
        </div>
      </div>

        <div style={{ padding: '8px 14px 4px' }}>
          <div className="ui-kpi-strip">
            <div className="ui-kpi-item"><ArrowDown size={10} color="var(--text-muted)" /><span className="ui-kpi-label">Down Keys</span><span className="ui-kpi-val accent-primary">{stats.downs}</span></div>
            <div className="ui-kpi-item"><Keyboard size={10} color="var(--text-muted)" /><span className="ui-kpi-label">Dispatches</span><span className="ui-kpi-val">{stats.keyDispatches}{stats.pageDowns ? ` (+${stats.pageDowns} PgDn)` : ''}</span></div>
            <div className="ui-kpi-item"><Timer size={10} color="var(--text-muted)" /><span className="ui-kpi-label">Key Time</span><span className="ui-kpi-val">{Math.round(stats.keyMs)}ms</span></div>
            <div className="ui-kpi-item"><Timer size={10} color="var(--text-muted)" /><span className="ui-kpi-label">Span</span><span className="ui-kpi-val">{(stats.spanMs / 1000).toFixed(1)}s</span></div>
            <div className="ui-kpi-item"><AlertTriangle size={10} color="var(--text-muted)" /><span className="ui-kpi-label">Err / Nav-Away</span><span className={`ui-kpi-val ${stats.errors + stats.navAway > 0 ? 'accent-danger' : ''}`}>{stats.errors} / {stats.navAway}</span></div>
          </div>
        </div>

        <div style={{ padding: '6px 14px 8px', display: 'flex', flexDirection: 'column', gap: '6px', borderBottom: '1px solid var(--border-color)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
            <Filter size={11} color="var(--text-muted)" />
            <div className="ui-segmented">
              {DAG_OPTIONS.map(o => (
                <button key={o.id} id={`trace-dag-${o.id}`} type="button" className={`ui-segmented-btn ${dagFilter === o.id ? 'active' : ''}`} style={{ padding: '2px 7px', fontSize: '10px' }} onClick={() => setDagFilter(o.id)}>{o.label}</button>
              ))}
            </div>
            <input
              id="trace-search"
              value={query}
              onChange={e => setQuery(e.target.value)}
              placeholder="Search trace..."
              className="search-input"
              style={{ marginLeft: 'auto', flex: '0 1 180px', padding: '4px 8px' }}
            />
          </div>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '8px', flexWrap: 'wrap' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '4px', flexWrap: 'wrap' }}>
              {CATS.map(c => (
                <button key={c} type="button" style={chip(cats.has(c), catColor[c])} onClick={() => toggleCat(c)}>{c}</button>
              ))}
            </div>
            <div id="trace-filter-summary" style={{ fontSize: '10px', color: 'var(--text-muted)' }}>
              Showing <strong style={{ color: 'var(--text-main)' }}>{filtered.length}</strong> of {windowEvents.length} &middot; {filterSummary}
            </div>
          </div>
        </div>

        <div style={{ flex: 1, overflowY: 'auto', padding: '4px 14px 14px', fontFamily: 'var(--font-mono, monospace)', fontSize: '11px' }}>
          {windowEvents.length === 0 ? (
            <div style={{ padding: '24px', textAlign: 'center', color: '#8b949e' }}>
              No trace recorded for this frame. Traces are collected live this session, so frames captured before the page was opened (or older than the last 500 events) have none.
            </div>
          ) : filtered.length === 0 ? (
            <div style={{ padding: '24px', textAlign: 'center', color: '#8b949e' }}>No events match the current filters.</div>
          ) : (() => {
            const seen = new Set<string>();
            return filtered.filter((ev, idx) => {
              const k = ev.id || `trace-${idx}`;
              if (seen.has(k)) return false;
              seen.add(k);
              return true;
            }).map((ev, idx) => {
              const k = ev.data?.key_event;
              const cat = catOf(ev);
              const isOpen = expanded.has(ev.id);
              const hasDetail = !!ev.data;
              return (
                <div key={ev.id || `trace-ev-${idx}`} style={{ borderLeft: `2px solid ${catColor[cat] || '#30363d'}`, margin: '3px 0', padding: '3px 8px', background: cat === 'ERROR' ? 'rgba(248,81,73,.1)' : 'rgba(255,255,255,.02)', borderRadius: '4px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px', cursor: hasDetail ? 'pointer' : 'default' }} onClick={() => hasDetail && toggleExpand(ev.id)}>
                  {hasDetail ? (isOpen ? <ChevronDown size={11} color="#8b949e" /> : <ChevronRight size={11} color="#8b949e" />) : <span style={{ width: 11 }} />}
                  <span style={{ color: '#8b949e', fontSize: '9px' }}>{ev.timestamp}</span>
                  <span style={{ fontSize: '8.5px', fontWeight: 800, padding: '1px 5px', borderRadius: '3px', color: ev.dag === 'initialize' ? '#58a6ff' : (ev.dag === 'capture_entire_markdown' ? '#00ff9d' : (ev.dag === 'position_navigation' ? '#ffa657' : (ev.dag === 'verify_assemble' ? '#bc8cff' : '#8b949e'))), border: '1px solid #30363d' }}>
                    {ev.dag === 'initialize' ? 'DAG 1' : ev.dag === 'capture_entire_markdown' ? 'DAG 2' : (ev.dag === 'position_navigation' ? 'DAG 3' : (ev.dag === 'verify_assemble' ? 'DAG 4' : 'SYS'))}
                  </span>
                  <span style={{ fontSize: '8.5px', fontWeight: 800, color: catColor[cat] }}>{cat}</span>
                  <span style={{ flex: 1, minWidth: 0, wordBreak: 'break-word', color: cat === 'ERROR' ? '#ff7b72' : '#c9d1d9' }}>{ev.message}</span>
                </div>
                {isOpen && (
                  <pre style={{ margin: '6px 0 2px 17px', padding: '6px 8px', background: '#010409', border: '1px solid #21262d', borderRadius: '6px', color: '#8b949e', fontSize: '10px', whiteSpace: 'pre-wrap', wordBreak: 'break-all' }}>
                    {k
                      ? `command:   ${k.shell_command}\nkeycodes:  [${(k.keycodes || []).join(', ')}]\nduration:  ${k.duration_ms}ms\ndisplay:   #${k.display_id ?? '?'}\ncaller:    ${k.caller_node || 'system'}\nloop:      ${k.loop_id ?? '-'}${k.loop_index !== undefined ? ` (#${k.loop_index})` : ''}\npre:       ${k.pre_activity || '-'}\npost:      ${k.post_activity || '-'}\ndetails:   ${JSON.stringify(k.details || {})}`
                      : JSON.stringify(ev.data, null, 2)}
                  </pre>
                )}
              </div>
            );
          });
        })()}
        </div>
    </div>
  );

  if (embedded) return innerContent;

  return (
    <div
      id="frame-trace-overlay"
      className="frame-trace-overlay"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label={`Capture Trace for Frame ${frame.frame_id.slice(0, 8)}`}
    >
      {innerContent}
    </div>
  );
};
