import React, { useEffect, useMemo, useRef, useState } from 'react';
import type { WorkItemCacheStatus, WorkItemMatchRow } from './types.js';
import type { WorkItemMatch } from '../../types.js';
import { WorkItemMatchesGrid } from './WorkItemMatchesGrid.js';
import { ConfigStep, ConnectedSources, ProgressBar, useElapsed } from './ConfigSteps.js';

interface SearchStoredWorkItemsPanelProps {
  nodeId: string;
  selectedMatchKeys?: string[];
  onChange: (selectedMatchKeys: string[]) => void;
}

interface SavedMatches { matches: WorkItemMatch[]; savedAt: string | null; phraseCount: number; phraseSource: string | null; stale: boolean; warnings: string[] }
interface SearchProgress { stage: 'phrases' | 'search'; done: number; total: number; matches?: number; workItems?: number; phrases?: number }

const toRow = (match: WorkItemMatch): WorkItemMatchRow => ({
  work_item_id: match.id,
  title: match.title,
  work_item_type: match.workItemType,
  state: match.state,
  url: match.url,
  worksheet_name: match.matchedPhrase.worksheetName,
  source_row: match.matchedPhrase.sourceRow,
  source_address: match.matchedPhrase.sourceAddress,
  source_text: match.matchedPhrase.sourceText,
  matched_phrase: match.matchedPhrase.phrase,
  assigned_to: match.assignedTo,
  updated_by: match.updatedBy,
  matched_field: match.matchedField,
  matched_term: match.matchedTerm,
  matched_value: match.matchedValue,
});

/** Guided search over the local work item cache: no Azure DevOps call is needed to preview or select matches. */
export const SearchStoredWorkItemsPanel: React.FC<SearchStoredWorkItemsPanelProps> = ({ nodeId, selectedMatchKeys, onChange }) => {
  const [saved, setSaved] = useState<SavedMatches | null>(null);
  const [cache, setCache] = useState<WorkItemCacheStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [preview, setPreview] = useState<{ matches: WorkItemMatch[]; ms: number; phraseCount: number } | null>(null);
  const [progress, setProgress] = useState<SearchProgress | null>(null);
  const [searching, setSearching] = useState(false);
  const abort = useRef<AbortController | null>(null);
  const loadElapsed = useElapsed(loading);
  const searchElapsed = useElapsed(searching);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetch(`/api/nodes/${encodeURIComponent(nodeId)}/matches`).then(async (response) => { const body = await response.json(); if (!response.ok) throw new Error(body.error ?? 'Unable to load matches.'); return body as SavedMatches; }),
      fetch('/api/work-items/cache').then((response) => response.ok ? response.json() as Promise<WorkItemCacheStatus> : null).catch(() => null),
    ])
      .then(([matches, status]) => { if (!cancelled) { setSaved(matches); setCache(status); } })
      .catch((error) => { if (!cancelled) setError(error instanceof Error ? error.message : String(error)); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; abort.current?.abort(); };
  }, [nodeId]);

  const runPreview = async () => {
    abort.current?.abort();
    const controller = new AbortController();
    abort.current = controller;
    setSearching(true);
    setError(null);
    setProgress({ stage: 'phrases', done: 0, total: 1 });
    try {
      const response = await fetch(`/api/nodes/${encodeURIComponent(nodeId)}/search-preview`, { signal: controller.signal });
      if (!response.ok || !response.body) { const body = await response.json().catch(() => ({})); throw new Error(body.error ?? `Preview failed (${response.status})`); }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let newline: number;
        while ((newline = buffer.indexOf('\n')) >= 0) {
          const line = buffer.slice(0, newline).trim();
          buffer = buffer.slice(newline + 1);
          if (!line) continue;
          const message = JSON.parse(line);
          if (message.type === 'progress') setProgress(message);
          else if (message.type === 'error') throw new Error(message.error);
          else if (message.type === 'result') setPreview({ matches: message.matches, ms: message.ms, phraseCount: message.phraseCount });
        }
      }
    } catch (err) {
      if (!controller.signal.aborted) setError(err instanceof Error ? err.message : String(err));
    } finally {
      if (abort.current === controller) { setSearching(false); setProgress(null); }
    }
  };

  const active = preview?.matches ?? saved?.matches ?? [];
  const rows = useMemo(() => active.map(toRow), [active]);
  const distinctItems = useMemo(() => new Set(active.map((match) => match.id)).size, [active]);
  const selectedCount = selectedMatchKeys === undefined ? rows.length : selectedMatchKeys.length;

  if (loading) return <ProgressBar label="Loading saved matches and cache status..." elapsedMs={loadElapsed} />;

  return (
    <div className="search-stored-work-items-panel">
      {error && <div role="alert" className="modal-error">{error}</div>}
      <ConfigStep index={1} title="Confirm phrases and cached work items" tone={saved?.stale || saved?.warnings.length ? 'warn' : 'ok'}
        status={`${(saved?.phraseCount ?? 0).toLocaleString()} phrase(s) × ${(cache?.workItemCount ?? 0).toLocaleString()} cached work item(s)`}>
        <ConnectedSources inputs={saved?.phraseSource ? [{ label: saved.phraseSource, stale: saved.stale, detail: `${saved.phraseCount.toLocaleString()} phrase(s)` }] : []} warnings={saved?.warnings} />
        {cache && (
          <div className="cache-stat-grid">
            <div className="run-stat"><span>{cache.workItemCount.toLocaleString()}</span><label>Cached work items</label></div>
            <div className="run-stat"><span>{cache.workItemsByType.length}</span><label>Types</label></div>
            <div className="run-stat"><span>{cache.newestChangedDate ? new Date(cache.newestChangedDate).toLocaleDateString() : '—'}</span><label>Newest change</label></div>
          </div>
        )}
        <div className="form-field-help">Searches run against the local cache filled by Persist Stored Work Items, so you can iterate without waiting on Azure DevOps.</div>
      </ConfigStep>

      <ConfigStep index={2} title="Search the cache" status={preview ? `Preview: ${preview.matches.length.toLocaleString()} match(es) in ${(preview.ms / 1000).toFixed(1)}s` : saved?.savedAt ? `Showing last run (${new Date(saved.savedAt).toLocaleString()})` : 'Not run yet'}>
        <div className="wiql-test-row">
          <button type="button" className="btn-primary" onClick={() => void runPreview()} disabled={searching || !saved?.phraseCount || !cache?.workItemCount} data-tour-id='SearchStoredWorkItemsPanel:SearchStoredWorkItemsPanel:button:searching'>{searching ? 'Searching…' : preview ? 'Search again' : 'Preview search now'}</button>
          {searching && <button type="button" className="btn-secondary" onClick={() => abort.current?.abort()} data-tour-id='SearchStoredWorkItemsPanel:SearchStoredWorkItemsPanel:button:stop'>Stop</button>}
          {preview && !searching && <button type="button" className="btn-secondary" onClick={() => setPreview(null)} data-tour-id='SearchStoredWorkItemsPanel:SearchStoredWorkItemsPanel:button:show-last-run-instead'>Show last run instead</button>}
        </div>
        {searching && progress && (
          progress.stage === 'phrases'
            ? <ProgressBar label="Step 1 of 2: Resolving connected phrases" elapsedMs={searchElapsed} />
            : <ProgressBar label="Step 2 of 2: Matching phrases against cached work items" done={progress.done} total={progress.total} elapsedMs={searchElapsed}
              detail={`${(progress.matches ?? 0).toLocaleString()} match(es) so far across ${(progress.workItems ?? 0).toLocaleString()} work item(s)`} />
        )}
        {!searching && saved?.stale && !preview && <div className="modal-warning">The saved matches were produced from different phrases or settings. Preview the search to see current results; run the workflow to persist them downstream.</div>}
      </ConfigStep>

      <ConfigStep index={3} title="Choose matches passed downstream" status={`${selectedCount.toLocaleString()} of ${rows.length.toLocaleString()} selected · ${distinctItems.toLocaleString()} work item(s)`}>
        {rows.length === 0 ? <div className="modal-empty">No matches yet. Preview the search above or run the workflow.</div> : (
          <>
            <div className="form-field-help">Filters and groups change the visible rows. Select all applies only to those filtered rows; save and rerun to repopulate downstream nodes from the checked set.</div>
            <WorkItemMatchesGrid matches={rows} selectedKeys={selectedMatchKeys} onSelectedKeysChange={onChange} />
          </>
        )}
      </ConfigStep>
    </div>
  );
};
