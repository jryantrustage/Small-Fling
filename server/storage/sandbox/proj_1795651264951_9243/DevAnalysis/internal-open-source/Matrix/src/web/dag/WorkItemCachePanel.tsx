import React, { useEffect, useState } from 'react';
import type { WorkItemCacheStatus } from './types.js';
import { ProgressBar, useElapsed } from './ConfigSteps.js';

interface WorkItemCachePanelProps {
  nodeId: string;
  typeId: string;
  config: Record<string, unknown>;
}

/** Local cache status shared by Fetch Work Items and Persist Stored Work Items so users can decide whether a refresh is needed. */
export const WorkItemCachePanel: React.FC<WorkItemCachePanelProps> = ({ nodeId, typeId, config }) => {
  const [cache, setCache] = useState<WorkItemCacheStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [resetting, setResetting] = useState(false);
  const elapsed = useElapsed(loading);

  const load = () => fetch('/api/work-items/cache')
    .then(async (response) => { const body = await response.json(); if (!response.ok) throw new Error(body.error ?? 'Unable to load the work item cache.'); setCache(body); setError(null); })
    .catch((err) => setError(err instanceof Error ? err.message : String(err)))
    .finally(() => setLoading(false));
  useEffect(() => { void load(); }, []);

  const resetWatermark = async () => {
    if (!window.confirm('Reset the incremental watermark? The next run will fetch the full query scope again.')) return;
    setResetting(true);
    try {
      const response = await fetch(`/api/nodes/${encodeURIComponent(nodeId)}/sync-state`, { method: 'DELETE' });
      if (!response.ok) { const body = await response.json().catch(() => ({})); throw new Error(body.error ?? `Reset failed with status ${response.status}`); }
      await load();
    } catch (err) { setError(err instanceof Error ? err.message : String(err)); }
    finally { setResetting(false); }
  };

  if (loading) return <ProgressBar label="Reading the local work item cache..." elapsedMs={elapsed} />;
  const watermark = cache?.watermarks[nodeId];
  const tested = cache?.testQueries?.[nodeId];
  const max = Math.max(1, ...(cache?.workItemsByType ?? []).map((row) => row.count));
  const fetching = typeId !== 'fetch-work-items' || Boolean(config.enabled);
  return (
    <div className="work-item-cache-panel">
      {error && <div role="alert" className="modal-error">{error}</div>}
      {typeId === 'fetch-work-items' && (
        <div className={`cache-mode-banner ${fetching ? 'is-live' : 'is-cache'}`}>
          {fetching
            ? <><strong>Next run refreshes from Azure DevOps.</strong> {config.incrementalUpdates === false ? 'Full scope is fetched every run.' : watermark ? `Only items changed after ${new Date(watermark).toLocaleString()} are fetched.` : 'No watermark yet - the first run fetches the full scope.'}</>
            : <><strong>Cached only.</strong> The next run skips Azure DevOps; Persist Stored Work Items and the searches use the {cache?.workItemCount.toLocaleString() ?? 0} cached work item(s).</>}
        </div>
      )}
      {cache && (
        <>
          <div className="cache-stat-grid">
            <div className="run-stat"><span>{cache.workItemCount.toLocaleString()}</span><label>Cached work items</label></div>
            <div className="run-stat"><span>{cache.mediaAssetCount.toLocaleString()}</span><label>Images</label></div>
            <div className="run-stat"><span>{cache.newestChangedDate ? new Date(cache.newestChangedDate).toLocaleDateString() : '—'}</span><label>Newest change</label></div>
            {typeId === 'fetch-work-items' && <div className="run-stat"><span>{tested ? tested.count.toLocaleString() : '—'}</span><label>{tested ? `In scope (tested ${new Date(tested.at).toLocaleString()})` : 'Scope not tested'}</label></div>}
          </div>
          {cache.workItemsByType.length > 0 && (
            <div className="cache-type-bars" aria-label="Cached work items by type">
              {cache.workItemsByType.slice(0, 6).map((row) => (
                <div key={row.name} className="cache-type-bar">
                  <span className="cache-type-name">{row.name}</span>
                  <span className="load-step-track"><span style={{ width: `${(row.count / max) * 100}%` }} /></span>
                  <span className="load-step-count">{row.count.toLocaleString()}</span>
                </div>
              ))}
            </div>
          )}
          {typeId === 'fetch-work-items' && watermark && (
            <div className="wiql-test-row">
              <span className="form-field-help">Incremental watermark: {new Date(watermark).toLocaleString()}</span>
              <button type="button" className="btn-secondary" onClick={() => void resetWatermark()} disabled={resetting} data-tour-id='WorkItemCachePanel:WorkItemCachePanel:button:resetting'>{resetting ? 'Resetting...' : 'Reset watermark'}</button>
            </div>
          )}
        </>
      )}
    </div>
  );
};
