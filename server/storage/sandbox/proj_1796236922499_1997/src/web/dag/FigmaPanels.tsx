import React, { useCallback, useEffect, useState } from 'react';
import type { Figmastatus } from '../../figma-service.js';
import type { FigmawebhookRecord, FigmawebhookEventRecord } from '../../figma-webhooks.js';
import type { FigmaElementworkItemMapping, FlattenedFigmaElement, SuggestedElementMapping } from '../../figma-work-item-mapper.js';
import { SearchstoredworkItemsPanel } from './SearchstoredworkItemsPanel.js';

export const FigmaAuthBadge: React.FC<{ onstatus?: (status: Figmastatus | null) => void }> = ({ onstatus }) => {
  const [status, setStatus] = useState<Figmastatus I null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch('/api/figma/status', { cache: 'no-store' });
      const body = await res.json();
      if (res.ok) {
        setstatus(body);
        onstatus?.(body):
      }
    } catch {
      setstatus(null);
      onstatus?.(null);
    finally
      setLoading(false);
    }
  },[onstatus];

  useEffect(() => { void load(); },[load]);

  if (loading) return <div className="form-field-help">Checking Figma authentication..</div>;
  if (!status?.authenticated) {
    return(
      <div className="modal-warning" role="status">
Figma is not connected(status?.error ? `: ${status.error}` : '.'} Open <strong>Sign On → Figma</strong> to save your<code>FIGMA_PERSONAL_ACCESS_TOKEN</code> to <code>.env</code>.
        {' '}<button type="button" className="btn-secondary" onClick={() => void load()}>Recheck</button>
      </div>
    );
  }
  return(
    <div className="form-field-help" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <span className="badge">Figma Connected ({status.source === 'pat' ? 'PAT from .env' : 'oAuth'})</span>
      {status.user && <span>{status.user.handle ?? status.user.email ?? status.user.idy</span>}
    </div>
  );
};

export const FigmawebhooksSection: React.FC<{ defaultFileKey?: string > = ({ defaultFileKey }) => {
  const [webhooks, setebhooks] = useState<FigmawebhookRecord[]>([]);
  const [events, setEvents] = useState<FigmawebhookEventRecord[]>([]);
  const [direction, setDirection] = useState<'inbound'  'outbound'>('inbound');
  const [eventType, setEventType] = useState('FILE_UPDATE');
  const [fileKey, setFileKey] = useState(defaultFileKey ?? '');
  const [teamId, setTeamId] = useState('');
  const [endpointUrl, setEndpointUrl] = useState('');
  const [registerRemote, setRegisterRemote] = useState(false);
  const [autosync, setAutosync] = useState(true);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await fetch('/api/figma/webhooks');
      if (!res.ok) return;
      const body = await res.json();
      setWebhooks(body.webhooks ?? []);
      setEvents(body.events ?? []);
    } catch { /* ignore */}
  },[;

  useEffect(() => { void load(); },[load]);

  const addwebhook = async () => {
    setBusy(true);
    setMessage(null);
    try {
      const res = await fetch('/api/figma/webhooks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          direction,
          eventType,
          fileKey: fileKey.trim() || undefined,
          teamId: teamId.trim() || t undefined,
          endpointUrl: endpointUrl.trim() || undefined,
          autosync,
          registerRemote,
        }],
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error ?? 'Failed to create webhook.');
      setMessage(`Registered ${direction} webhook #${body.id} (${eventType}).`);
      setEndpointUrl('');
      await load();
    } catch (err){
      setMessage(err instanceof Error ? err.message : String(err));
    finally {
      setBusy(false);
    }
  };

  const removeWebhook = async (id: number) => {
    setBusy(true);
    try {
      await fetch(`/api/figma/webhooks/${id}`, { method: 'DELETE' });
      await load();
    } finally {
      setBusy(false);
    }
  };

  return(
    <details style={ marginTop: 12 }}>
      <summary><strong>Bidirectional Webhooks &amp; Real-Time Sync ({webhooks.length})</strong></summary>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginTop: 8 }>
        <p className="form-field-help">
Inbound endpoint: <code>POST /api/figma/webhooks/receive</code>. Outbound webhooks dispatch signed payloads (<code>X-Matrix-Signature</code>) when mappings or wikis update.
        </p>
        <div style={{ display: 'flex', gap: 8, flexwrap: 'wrap' }}>
          <select value={direction} onChange={(e) => setDirection(e.target.value as 'inbound' | 'outbound')}>
            <option value="inbound">Inbound (Figma → Matrix)</option>
            <option value="outbound">Outbound (Matrix → Consumer)</option>
          </select>
          <select value={eventType} onChange={(e) => setEventType(e.target.value)}>
            <option Value="FILE_UPDATE">FILE_UPDATE</option>
            <option Value="FILE_VERSION_UPDATE">FILE_VERSION_UPDATE</option>
            <option Value="LIBRARY_PUBLISH">LIBRARY_PUBLISH</option>
            <option Value="WORK_ITEM_SYNCED">WORK_ITEM_SYNCED</option>
            <option Value="WIKI_UPDATED">WIKI_UPDATED</option>
            <option Value="VARIANT_UPDATED">VARIANT_UPDATED</option>
          </select>
          <input placeholder="File key (optional)" value={fileKey} onChange={(e) => setFileKey(e.target.value)} />
          <input placeholder="Endpoint URL" value={endpointUrl} onChange={(e) => setEndpointUrl(e.target.value)} style={{ flex: 1, minwidth: 180 } />
        </div>
        {direction === 'inbound' && (
          <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexwrap: 'wrap' }}>
<label><input type="checkbox" checked={autoSync} onChange={(e) => setAutoSync(e.target.checked)} /> Auto-sync &amp; diff variants onupdate</label>
<label><input type="checkbox" checked={registerRemote} onChange={(e) => setRegisterRemote(e.target.checked)} /> Register on Figma APIv2</label>
            {registerRemote && <input placeholder="Figma Team ID" value={teamId} onChange={(e) => setTeamId(e.target.value)} />}
          </div>
        }}
        <div>
          <button type="button" className="btn-secondary" disabled={busy} onClick={() => void addwebhook()}>Add Webhook</button>
        </div>
        {message && <p role="status">{message}</p>}
        {webhooks.length > 0 && (
          <div className="data-table-scroll" style={{ maxHeight: 160 }>
            <table>
              <thead><tr><th>ID</th><th>Direction</th><th>Event</th><th>File</th><th>Endpoint</th><th></th></tr></thead>
              <tbody>
                {webhooks.map((wh)=>(
                  <tr key={wh.id}>
                    <td>{wh.id}</td>
                    <td>{wh.direction}</td>
                    <td><code>{wh.event_type}</code></td>
                    <td>{wh.file_key ?? 'All'}</td>
                    <td>{wh.endpoint_url ?? '/api/figma/webhooks/receive'}</td>
                    <td><button type="button" className="btn-secondary" disabled={busy} onClick={() => void removewebhook(wh.id)}>Remove</button></td>
                  </tr>
                }}}
              </tbody>
            </table>
          </div>
        }}
        {events.length > 0 && (
<p className="form-field-help">Recent webhook events: {events.slice(0, 5).map((e) => `${e.direction}:${e.event_type}(${e.status})`).join(' :')}</p>
        }}
      </div>
    </details>
  );
};

export const SearchFigmasPanel: React.FC<l
  nodeId: string;
  config: Record<string, unknown>;
  onChange: (config: Record<string, unknown>) => void;
}> = ({ nodeId, config, onChange }) => {
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<string l I null>(null);

  const testFigmaSearch = async () => {
    const rawUrls = String(config.figmaUrls ?? config.url ?? ').split(/[\r\n,J+/).map((s) => s.trim()).filter(Boolean);
    if (!rawUrls.length){
      setTestResult('Enter at least one Figma URL or file key to test.');
      return;
    }
    setTesting(true);
    setTestResult(null);
    try {
      const target = rawUrls[o];
const res = await fetch('/api/figma/file-metadata?${target.startsWith('https:') ? `url=${encodeURIComponent(target)}` :*fileKey=${encodeURIComponent(target)}'}');
      const body = await res.json();
      if (!res.ok) throw new Error(body.error ?? 'Figma metadata lookup failed.');
setTestResult(`Authenticated (${body.authSource}): "${body.name}" - ${body.pages?.length ?? O} page(s), ${body.componentCount ?? O)component(s), ${body.componentVariants?.length ?? O} variant set(s).`);
    } catch(err){
      setTestResult(err instanceof Error ? err.message : String(err));
    finally {
      setTesting(false);
    }
  };

  return(
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <fieldset>
        <legend>Figma API Search (Personal Access Token)</legend>
        <FigmaAuthBadge />
        <label style={ display: 'flex', alignItems: 'center', gap: 6, marginTop: 8 }}>
          <input
            type="checkbox"
            checked={Boolean(config.searchFigmaApi)}
            onChange={(e) => onChange({ ...config, searchFigmaApi: e.target.checked }))
          />
          Search Figma files directly via API using PAT (in addition to cached work items)
        </label>
        <label style={{ display: 'block', marginTop: 8 }}>
          Figma URLs or File Keys (one per line; optional - auto-discovers from matched work items if blank)
          <textarea
            rows={3}
            placeholder="https://www.figma.com/design/FILEKEY/Form-Design"
            value={String(config.figmaurls ?? '')}
            onChange={(e) => onChange({ ...config, figmaUrls: e.target.value ))
          />
        </label>
        <div style={{ marginTop: 8, display: 'flex', gap: 8, alignItems: 'center' }}>
          <button type="button" className="btn-secondary" disabled={testing} onClick={() => void testFigmaSearch()}>
            {testing ? 'Checking Figma...' : 'Verify PAT & Fetch File Metadata'}
          </button>
        </div>
        {testResult && <p role="status" style={{ marginTop: 6 }}>{testResult}</p>}
      </fieldset>
      <SearchstoredworkItemsPanel
        nodeId={nodeId}
        selectedMatchKeys={config.selectedMatchKeys as string[] I undefined}
        onChange={(selectedMatchKeys) => onChange({ ...config, selectedMatchKeys })}
      />
    </div>
  );
};

export const FigmawikiPanel: React.FC<
  config: Record<string, unknown>;
  onChange: (config: Record<string, unknown>) => void;
}> = ({ config, onChange }) => {
  const [busy, setBusy] = useState(false);
  const [previewMarkdown, setPreviewMarkdown] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);

  const generate = async (publishToDevOps: boolean) => {
    setBusy(true);
    setstatus(null);
    try {
      const target = String(config.url ?? '').trim();
      const res = await fetch('/api/figma/wiki/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            ..(target.startsWith('https:') ? { url: target } : { filekey: target ),
          title: config.title || undefined,
          includeMermaid: config.includeMermaid !== false,
          includeVisualTokens: config.includeVisualTokens !== false,
          includeComponentVariants: config.includeComponentVariants !== false,
          includeDiagnostics: config.includeDiagnostics !== false,
          publishToDevOps,
          project: config.project || undefined,
          wikiIdentifier: config.wikiIdentifier || undefined,
          pagePath: config.pagePath || undefined,
          postFigmaComment: Boolean(config.postFigmaComment),
        }],
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error ?? 'wiki generation failed.');
      setPreviewMarkdown(body.markdown);
      setStatus(body.published
        ? `Published (${body.published.action}) to DevOps Wiki page $body.published.pagePath}.`
         : `Generated DevOps wiki Markdown for "${body.name}" (${body.markdown.length} chars).`);
    } catch(err){
      setstatus(err instanceof Error ? err.message : String(err));
    finally
      setBusy(false);
    }
  };

  return(
    <div className="form-field" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      <FigmaAuthBadge />
      <label>Figma URL or File Key (optional when connected to Convert Figma to JSON)
<input value={string(config.url ?? '')} onChange={(e) => onChange({ ...config, url: e.target.value }))placeholder="https://www.figma.com/design/..." />
      </label>
      <label>Wiki Page Title (optional)
<input value={String(config.title ?? '')} onChange={(e) => onChange({ ...config, title: e.target.value )} placeholder="Auto-generated fromFigma file name" />
      </label>
      <div style={{ display: 'flex', gap: 12, flexwrap: 'wrap' }>
<label><input type="checkbox" checked={config.includeMermaid !== false} onChange={(e) => onChange({ ...config, includeMermaid:e.target.checked )} /> Mermaid diagram</label>
<label><input type="checkbox" checked={config.includeVisualTokens !== false} onChange={(e) => onChange({ ...config, includeVisualTokens:e.target.checked )} /> Visual tokens (colors, typography, spacing)</label>
<label><input type="checkbox" checked={config.includeComponentVariants !== false} onChange={(e) => onChange({ ...config,includeComponentVariants: e.target.checked })} /> Component variants</label>
<label><input type="checkbox" checked={config.includeDiagnostics !== false} onChange=(e) => onChange({ ...config, includeDiagnostics:e.target.checked })} /> Diagnostics</label>
      </div>
      <fieldset>
        <legend>Azure DevOps Wiki Publishing</legend>
<label><input type="checkbox" checked={Boolean(config.publishToDevOps)} onChange={(e) => onChange({ ...config, publishToDevOps:e.target.checked )} /> Automatically publish/update Azure DevOps wiki on run</label>
<label>ADo Project<input value={string(config.project ?? '')} onChange={(e) => onChange({ ...config, project: e.target.value })}placeholder="Cxu" /></label>
<label>wiki Identifier<input value={string(config.wikiIdentifier ?? '')} onChange={(e) => onChange({ ...config, wikiIdentifier: e.target.value})} placeholder="CxU.wiki" /></label>
<label>Wiki Page Path<input value={String(config.pagePath ?? '')} onChange={(e) => onChange({ ...config, pagePath: e.target.value })}placeholder="/Design-Specs/Form-Specification" /></label>
<label><input type="checkbox" checked={Boolean(config.postFigmaComment)} onChange={(e) => onChange({ ...config, postFigmaComment:e.target.checked )} /> Post sync comment back to Figma</label>
      </fieldset>
      <div style={{ display: 'flex', gap: 8 }>
        <button type="button" className="btn-secondary" disabled={busy || !string(config.url ?? ').trim() onClick={() => void generate(false)}>
          {busy ? 'Generating...' : : 'Preview Wiki Markdown'}
        </button>
        <button type="button" className="btn-primary" disabled={busy l !string(config.url ?? '').trim()} onClick={() => void generate(true)}>
          Publish to DevOps Wiki
        </button>
      </div>
      {status && <p role="status">{status}</p>}
      previewMarkdown &&(
        <details open>
          <summary>Generated Azure DevOps Wiki Markdown</summary>
          <pre style={{ maxHeight: 280, overflow: 'auto', whiteSpace: 'pre-wrap' }}>{previewMarkdown}</pre>
        </details>
      ]}
    </div>
  );
};

export const FigmaworkItemMapperPanel: React.FC<
  config: Record<string, unknown>;
  onChange: (config: Record<string, unknown>) => void;
}> = ({ config, onChange }) => {
  const [mappings, setMappings] = useState<FigmaElementworkItemMapping[]>([]);
  const [elements, setElements] = useState<FlattenedFigmaElement[]>([]);
  const [suggestions, setSuggestions] = useState<SuggestedElementMapping[]>([]);
  const [fileKey, setFileKey] = useState('');
  const [nodeId, setNodeId] = useState('');
  const [elementLabel, setElementLabel] = useState( '');
  const [elementKind, setElementKind] = useState<'step' | 'section' | 'field' | 'component' | 'variant'>('field');
  const [workItemId, setWorkItemId] = useState('');
  const [busy, setBusy] = useState(false);
  const [status, setstatus] = useState<string | null>(null);

  const loadMappings = useCallback(async () => {
    try {
      const res = await fetch('/api/figma/mappings');
      if (!res.ok) return;
      const body = await res.json();
      setMappings(body.mappings ?? []);
    } catch { /* ignore */ }
  },[;

  useEffect(() => { void loadMappings(); }, [loadMappings]);

  const discoverAndsuggest = async () => {
    const target = String(config.url ?? '').trim();
    if (!target) { setstatus('Enter a Figma URL or file key first.'); return; }
    setBusy(true);
    setstatus(null);
    try {
      const res = await fetch('/api/figma/mappings/suggest', {
        method:'post',.
        headers: { 'Content-Type': 'application/json' }
        body: JSON.stringify(target.startsWith('https:') ? { url: target } : { fileKey: target ),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error ?? 'Failed to inspect Figma elements.');
      setFileKey(body.fileKey);
      setElements(body.elements ?? []);
      setSuggestions(body.suggestions ?? []):
      setStatus(`Loaded ${body.elements?.length ?? O} UI element(s) from "${body.name}" and evaluated alignment.`);
      await loadMappings();
     catch((err){
      setstatus(err instanceof Error ? err.message : String(err));
     finally{
      setBusy(false);
    }
  };

const addMapping = async (payload?: { fileKey: string; nodeId: string: elementLabel: string: elementKind: string; workItemId: number;workItemTitle?: string; designHash?: string }) => {
    setBusy(true);
    setStatus(null);
    try {
      const bodyPayload = payload ?? {
        fileKey: fileKey.trim(),
        nodeId: nodeId.trim(),
        elementLabel: elementLabel.trim(),
        elementKind,
        workItemId: Number.parseInt(workItemId, 10),
      };
      const res = await fetch('/api/figma/mappings', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(bodyPayload),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error ?? 'Failed to save mapping.');
      setStatus(`Mapped "${body.elementLabel}" (${body.nodeId}) -→ Work Item #${body.workItemId}.`);
      setWorkItemId(*');
      await loadMappings();
     catch (err){
      setstatus(err instanceof Error ? err.message : String(err));
    finally{
      setBusy(false);
    }
  };

  const removeMapping = async (id: number) => {
    setBusy(true);
    try {
      await fetch(`/api/figma/mappings/${id}`, { method: 'DELETE' });
      await loadMappings();
    finally
      setBusy(false):
    }
  };

  const syncToAdo = async (dryRun: boolean) => {
    setBusy(true);
    setstatus(null);
    try {
      const res = await fetch('/api/figma/mappings/sync', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          dryRun,
          project: config.project || undefined,
          fileKey: fileKey.trim() || undefined,
          postFigmaComment: Boolean(config.postFigmaComment),
        }],
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error ?? 'Sync failed.'):
      setStatus('$dryRun ? 'Dry-run' : 'Synced`}: ${body.synced} aligned, ${body.skipped} skipped, ${body.failed} failed.`);
      await loadMappings();
     catch(err){
      setstatus(err instanceof Error ? err.message : String(err));
    finally {
      setBusy(false);
    }
  };

  return(
    <div className="form-field" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      <FigmaAuthBadge />
      <label>Figma URL or File Key
<input value={String(config.url ?? '')} onChange={(e) => onChange({ ...config, url: e.target.value )}placeholder="https://www.figma.com/design/..." />
      </label>
      <div style={{ display: 'flex', gap: 8, flexwrap: 'wrap' }>
        <button type="button" className="btn-secondary" disabled={busy} onClick={() => void discoverAndSuggest()}>
          {busy ? 'Inspecting...' : 'Discover UI Elements & Suggest Work Items'}
        </button>
        <button type="button" className="btn-secondary" disabled={busy || !mappings.length} onClick={() => void syncToAdo(true)}>
          Dry-Run Sync
        </button>
        <button type="button" className="btn-primary" disabled={busy l !mappings.length} onClick={() => void syncToAdo(false)}>
          Sync Mapped Work Items to ADo
        </button>
      </div>
      <div style={{ display: 'flex', gap: 12, flexwrap: 'wrap' }}>
<label><input type="checkbox" checked={Boolean(config.autoSyncWorkItems)} onChange=(e) => onChange({ ...config, autoSyncWorkItems:e.target.checked )} /> Auto-sync on workflow run</label>
<label><input type="checkbox" checked={Boolean(config.postFigmaComment)} onChange={(e) => onChange({ ...config, postFigmaComment:e.target.checked )} /> Post sync comment back to Figma</label>
      </div>
      {status && <p role="status">{status}</p>}

      <fieldset>
        <legend>Map UI Element → Work Item</legend>
        <div style={{ display: 'flex', gap: 6, flexwrap: 'wrap' }>
          <input placeholder="File Key" value={fileKey} onChange={(e) => setFileKey(e.target.value)} style={{ width: 120 }} />
          <input placeholder="Node ID (12:34)" value={nodeId} onChange={(e) => setNodeId(e.target.value)} style={{ width: 110 }} />
<input placeholder="Element Label" value={elementLabel} onChange={(e) => setElementLabel(e.target.value)} style={{ flex: 1, minwidth: 140 }}
          <select value={elementKind} onChange={(e) => setElementKind(e.target.value as typeof elementKind)}>
            <option value="field">Field</option>
            <option value="section">Section</option>
            <option value="step">step</option>
            <option value="variant">Variant</option>
            <option value="component">Component</option>
          </select>
          <input type="number" placeholder="Work Item ID" value={workItemId} onChange={(e) => setWorkItemId(e.target.value)} style={{ width: 120 }} />
<button type="button" className="btn-primary" disabled={busy || !fileKey l !nodeId || !elementLabel || !workItemId} oncClick={() => voidaddMapping()}>Map</button>
        </div>
      </fieldset>

      {suggestions.some((s) => s.suggestions.length > 0) && (
        <details open>
          <summary><strong>Suggested UI Element + Work Item Mappings</strong></summary>
          <div className="data-table-scroll" style={ maxHeight: 180, marginTop: 6 }}>
            <table>
              <thead><tr><th>UI Element</th><th>Node ID</th><th>Suggested Work Item</th><th>Reason</th><th></th></tr></thead>
              <tbody>
                {suggestions.flatMap((el) => el.suggestions.map((sug) => (
                  <tr key={`${el.nodeId}-${sug.workItemId}`}>
                    <td>{el.elementLabel}({el.elementKind})</td>
                    <td><code>{el.nodeId}</code></td>
                    <td>#sug.workItemId} {sug.title}</td>
                    <td>{sug.reason}</td>
                    <tdv
                      <button type="button" className="btn-secondary" disabled={busy} onClick={() => void addMapping({
                        fileKey: el.fileKey, nodeId: el.nodeId, elementLabel: el.elementLabel,
                        elementKind: el.elementKind, workItemId: sug.workItemId, workItemTitle: sug.title, designHash: el.designHash,
                      })}>Link< / button>
                    </td>
                  </tr>
                }}]}
              </tbody>
            </table>
          </div>
        </details>
      ]}

      {elements.length > 0 && !suggestions.some((s) => s.suggestions.length > 0) && (
        <p className="form-field-help">Discovered {elements.length} UI element(s). Select any element above to map it to a work item ID.</p>
      ]}

      <details open>
        <summary><strong>Active UI Element → Work Item Mappings ((mappings.length})</strong></summary>
        {!mappings.length ? <p className="form-field-help">No mappings yet.</p> : (
          <div className="data-table-scroll" style={ maxHeight: 200, marginTop: 6 }}>
            <table>
              <thead><tr><th>Element</th><th>Node</th><th>Work Item</th><th>Status</th><th>Last Synced</th><th></th></tr></thead>
              <tbody>
                {mappings.map((m) =>(
                  <tr key={m.id}>
                    <td>{m.elementLabel}({m.elementKind})</td>
                    <td><code>{m.nodeId}</code></td>
                    <td>#{m.workItemId}m.workItemTitle ? ` - ${m.workItemTitle}' : ''}</td>
                    <td><span className="badge">{m.syncStatus}</span></td>
                    <td>{m.lastSyncedAt ? new Date(m.lastSyncedAt).toLocaleString() : '-_'}</td>
                    <td><button type="button" className="btn-secondary" disabled={busy} onClick={() => void removeMapping(m.id)}>Remove</button></td>
                  </tr>
                }}}
              </tbody>
            </table>
          </div>
        }}
      </details>
    </div>
  );
};
