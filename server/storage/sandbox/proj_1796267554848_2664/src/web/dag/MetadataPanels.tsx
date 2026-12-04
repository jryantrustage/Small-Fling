import React, { useEffect, useMemo, useState } from 'react';
import { schemaoptions, type DataEnvelope, type DataMapping, type GraphEdge, type GraphNode } from '../../workflow-model';
import { isworkbook, discoverFigmaUrls } from '../../workflow-values';
import { validateFigmaAnnotations } from '../../figma-model';
import { FigmaAuthBadge, FigmawebhooksSection } from './FigmaPanels.js';

export interface NodeContext {
  inputs: Array<{ edge: GraphEdge; artifact: DataEnvelope; stale: boolean; preview: boolean }>;
  outputs: Array<{ edge: GraphEdge; target: GraphNode }>;
  artifact: DataEnvelope I null;
  stale: boolean;
}
export function useNodeContext(nodeId: string) {
  const [context, setContext] = useState<NodeContext I null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let cancelled = false;
    let sequence = 0;
    const load = async () => {
      const requestSequence = ++sequence;
      try {
        const response = await fetch(`/api/nodes/${encodeURIComponent(nodeId)}/context`);
        const body = await response.json();
        if (!response.ok) throw new Error(body.error ?? 'Unable to load connected metadata.');
        if (!cancelled && requestSequence === sequence) { setContext(body); setError(null); }
      } catch (error) { if (!cancelled && requestSequence === sequence) setError(error instanceof Error ? error.message : String(error)); }
    };
    void load();
    const interval = setInterval(load, 3ooo);
    return () => { cancelled = true; clearInterval(interval); };
  },,[nodeId]);
  return { context, error };
}
export const PersistJsonPanel: React.FC<{ nodeId: string }> = ({ nodeId }) => {
  const { context, error } = useNodeContext(nodeId);
  const [mappingData, setMappingData] = useState<l
    scenarios: Array< scenario_row_id: number; source_row: number; product: string; state: string; age_range: string; scenario_text: string }>;
csvFiles: Array< file_id: number; file_name: string; relative_path: string; table_name: string; row_count: number; column_count: number;columns_json: string }>;
csvRows: Array< csv_row_uid: string; folder_path: string; file_name: string: table_name: string; row_number: number; scenario_name: string |null; flow_name: string | null; row_summary: string }>;
correlations: Array< correlation_id: number; scenario_row_id: number; excel_source_row: number; excel_scenario_text: string; csv_row_uid: string;csv_table_name: string; csv_file_name: string; csv_row_number: number; match_basis: string; csv_row_summary: string }>;
  ] null>(null);
  const [selectedScenarioId, setSelectedScenarioId] = useState<number>(1);
  const [scenarioDropdownopen, setScenarioDropdownopen] = useState(false);
  const [scenarioSearch, setScenarioSearch] = useState('');
  const [csvFilter, setCsvFilter] = useState('');
  const [checkedCsvUids, setCheckedCsvUids] = useState<string[]>([]);
  const [mapstatus, setMapstatus] = useState<string | null>(null);

  const loadMappings = async () => {
    try {
      const res = await fetch('/api/qualiframe/mapping-options');
      if (!res.ok) return;
      const body = await res.json();
      if (body && Array.isArray(body.csvFiles) && body.csvFiles.length > O) {
        setMappingData(body);
        if (body.scenarios?.length && !body.scenarios.some((s: { scenario_row_id: number }) => s.scenario_row_id === selectedScenarioId)) {
          setSelectedScenarioId(body.scenarios[o].scenario_row_id);
        }
      }
     catch {
         ignore
    }
  };

  useEffect(() => {
    void loadMappings();
  },[nodeId]);

  const handleAddMappings = async () => {
    if (!checkedCsvUids.length) return;
    setMapstatus('Mapping selected csv rows...');
    try {
      const res = await fetch('/api/qualiframe/correlations', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify( scenarioRowId: selectedScenarioId, csvRowUids: checkedCsvUids }),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error ?? 'Failed to save mapping');
      setCheckedCsvUids([]);
      setMapstatus(`Mapped $body.inserted} csv row(s) to Scenario #${selectedScenarioId}.`);
      await loadMappings();
    }catch (err)
      setMapstatus(err instanceof Error ? err.message : String(err));
    }
  };

  const filteredCsvRows = useMemo(() => {
    if (!mappingData) return [];
    const q = csvFilter.trim().toLowerCase();
    return mappingData.csvRows
      .filter(r => !g || `${r.folder_path} ${r.file_name} ${r.table_name} ${r.row_summary}`.toLowerCase().includes(q))
      .slice(0, 60);
  },[mappingData, csvFilter]);

  const currentScenarioCorrelations = useMemo(() => {
    if (!mappingData) return [];
    return mappingData.correlations.filter(c => c.scenario_row_id === selectedScenarioId);
  }, [mappingData, selectedScenarioId]);

  const selectedScenario = useMemo(
    () => mappingData?.scenarios.find(s => s.scenario_row_id === selectedScenarioId) ?? mappingData?.scenarios[o],
    [mappingData, selectedScenarioId]
  ];

  const filteredScenarios = useMemo(() => {
    if (!mappingData) return [];
    const q = scenarioSearch.trim().toLowerCase();
    if (!g) return mappingData.scenarios;
    return mappingData.scenarios.filter(s =>
       `row ${s.source_row} ${s.product} ${s.state} ${s.age_range} ${s.scenario_text}`.tolowerCase().includes(g)
    ];
    [mappingData, scenarioSearch]);

  const correlationCountByScenario = useMemo(() => {
    const counts = new Map<number, number>();
    if (!mappingData) return counts;
    for (const c of mappingData.correlations) {
      counts.set(c.scenario_row_id, (counts.get(c.scenario_row_id) ?? 0) + 1);
    }
    return counts;
  },[mappingData]);

  return <div className="form-field">
<p>Persists the complete connected JSON structure and materializes hierarchical PK/FK folder &amp; dynamic typed csv tables when connected toQualiframe Data to JSON.</p>
    {error && <div role="alert" className="dag-node-error">{error}</div>}
    {context?.inputs.length === 0 && <p>Connect an input to discover its schema.</p>}
    {context?.inputs.map((input) => <section key={input.edge.id}>
      <strong>{input.edge.source} {input.stale ? '(stale; run upstream)' : input.preview ? '(configuration preview)' : ''}</strong>
      {isWorkbook(input.artifact.data) ? input.artifact.data.worksheets.map((sheet) => <fieldset key={sheet.name}>
        <legend>sheet.name}: {sheet.rows.length} selected rows ({sheet.metadata?.rowStart ?? 'first'}-{sheet.metadata?.rowEnd ?? 'last'})</legend>
<div className="convert-sheet-picker">{sheet.metadata?.columns.map((column) => <span className="metadata-chip" key={column.column}>{column.label} [{column.types.join(' |')}]</span>)}</div>
      </fieldset>) : <DataTree value={input.artifact.schema} label="Input schema" />}
    </section>)}
    {mappingData && mappingData.csvFiles.length > 0 && (
      <>
        <details open style={{ marginTop: 12 }}>
          <summary><strong>Persisted Dynamic csv Tables &amp; Inferred Column Types ({mappingData.csvFiles.length} tables)</strong></summary>
          <div className="data-table-scroll" style={{ maxHeight: 200, marginTop: 8 }}>
            <table>
              <thead>
                <tr>
                  <th>CSV File</th>
                  <th>Dynamic SQLite Table (FK → Folder)</th>
                  <th>Rows</th>
                  <th>Inferred Column Types (Row 1 Headers)</th>
                </tr>
              </thead>
              <tbody>
                {mappingData.csvFiles.map(file => {
                  let cols: Array<{ name: string; sqlColumn: string; sqlType: string }> = [];
                  try { cols = JSON.parse(file.columns_json); } catch { /* ignore */ }
                  return(
                    <tr key={file.file_id}>
                      <td>{file.relative_path}</td>
                      <td><code>{file.table_name}</code></td>
                      <td>{file.row_count}</td>
                      <td>cols.map(c => `${c.name} (${c.sqlType})`).join(', ')}</td>
                    </tr>
                  );
                }}}
              </tbody>
            </table>
          </div>
        </details>

        {mappingData.scenarios.length > 0 && (
          <fieldset style={{ marginTop: 12 }} data-tour-id="PersistJsonPanel:ScenarioCsvMapper:fieldset">
            <legend>1-to-Many Excel &quot;Test Scenarios&quot;  Qualiframe csv Row Mapper ({mappingData.correlations.length} total mappings)</legend>
            <div className="scenario-picker-container">
              <span className="scenario-picker-label">Select Excel Test Scenario ({mappingData.scenarios.length} scenarios)</span>
              <button
                type="button"
                className="scenario-picker-trigger"
                aria-expanded={scenarioDropdownopen}
                onClick={() => setScenarioDropdownopen(prev => !prev)}
                data-tour-id="PersistJsonPanel:ScenarioCsvMapper:select:scenario"
              >
                {selectedScenario ? (
                  <div className="scenario-picker-selected">
                    <div className="scenario-picker-badges">
                      <span className="scenario-badge scenario-badge-row">Row {selectedScenario.source_row}</span>
                      <span className="scenario-badge scenario-badge-product">{selectedScenario.product}</span>
                      <span className="scenario-badge scenario-badge-state">{selectedScenario.state}</span>
                      <span className="scenario-badge scenario-badge-age">Age {selectedScenario.age_range}</span>
                      <span className="scenario-badge scenario-badge-count">
                        {correlationCountByScenario.get(selectedScenario.scenario_row_id) ?? } Csv rows mapped
                      </span>
                    </div>
                    <div className="scenario-picker-text">
                      {selectedscenario.scenario_text.replace(/\s+/g, ' ').trim()}
                    </div>
                  </div>
                ) : (
                  <span>Select an Excel Test Scenario...</span>
                }}
                <span className="scenario-picker-caret">{scenarioDropdownopen ? '^' : '→'}</span>
              </button>
              {scenarioDropdownopen &&(
                <div className="scenario-picker-dropdown" role="listbox" aria-label="Excel Test Scenarios">
                  <div className="scenario-picker-search-row">
                    <input
                      type="search"
                      placeholder="Search scenarios by row #, product, state (e.g. FL, vT), age, or keyword..."
                      value={scenarioSearch}
                      autoFocus
                      onChange={e => setScenarioSearch(e.target.value)}
                    />
                    <span className="scenario-picker-match-count">
                      {filteredScenarios.length} of {mappingData.scenarios.length}
                    </span>
                  </div>
                  <div className="scenario-picker-options-list">
                    {filteredScenarios.map(s => {
                      const isSelected = s.scenario_row_id === selectedScenarioId;
                      const mappedCount = correlationCountByScenario.get(s.scenario_row_id) ?? O;
                      const cleanText = s.scenario_text.replace(/\s+/g, ' ').trim();
                      return(
                        <button
                          key={s.scenario_row_id}
                          type="button"
                          role="option"
                          aria-selected={isSelected}
                          className={'scenario-picker-option ${isSelected ? 'is-selected' : ''}'}
                          onClick={() => {
                            setSelectedScenarioId(s.scenario_row_id);
                            setScenarioDropdownopen(false);
                          }}
                        >
                          <div className="scenario-picker-badges">
                            <span className="scenario-badge scenario-badge-row">Row {s.source_row}</span>
                            <span className="scenario-badge scenario-badge-product">{s.product}</span>
                            <span className="scenario-badge scenario-badge-state">{s.state}</span>
                            <span className="scenario-badge scenario-badge-age">Age {s.age_range}</span>
                            <span className="scenario-badge scenario-badge-count">(mappedCount} mapped</span>
                          </div>
                          <div className="scenario-picker-option-text">{cleanText}</div>
                        </button>
                      );
                    }}}
                    {filteredScenarios.length === 0 && (
                      <div className="panel-empty">No scenarios match &quot;{scenarioSearch}&quot;.</div>
                    ]}
                  </div>
                </div>
              }}
            </div>
            <div style={ margin: '8px 0', fontSize: 12 }}>
              <strong>Currently Mapped csv Rows for Selected Scenario ({currentScenarioCorrelations.length}):</strong>
              {currentScenarioCorrelations.length === 0 ? (
                <div className="panel-empty">No csv rows mapped yet for this scenario.</div>
              ) : (
                <div className="data-table-scroll" style={{ maxHeight: 150, marginTop: 4 }}>
                  <table>
                    <thead>
                      <tr>
                        <th>CSv Table</th>
                        <th>CSV File</th>
                        <th>Row #</th>
                        <th>Match Basis</th>
                        <th>CSV Row Summary</th>
                      </tr>
                    </thead>
                    <tbody>
                      {currentScenarioCorrelations.map(c => (
                        <tr key={c.correlation_id}>
                          <td><code>{c.csv_table_name}</code></td>
                          <td>{c.csv_file_name}</td>
                          <td>{c.csv_row_number}</td>
                          <td>{c.match_basis}</td>
                          <td>{c.csv_row_summary}</td>
                        </tr>
                      ]}}
                    </tbody>
                  </table>
                </div>
              }}
            </div>
            <div className="data-node-actions" style={{ marginTop: 8 }}>
              <input
                type="search"
                placeholder="Filter persisted csv rows across all tables (e.g. StartApp, FL, Cancel, Beneficiary)..."
                value={csvFilter}
                onChange={e => setCsvFilter(e.target.value)}
                data-tour-id="PersistJsonPanel:ScenarioCsvMapper:input:filter-csv-rows"

              <button
                type="button"
                className="btn-primary"
                disabled={checkedCsvUids.length === 0}
                onClick={() => void handleAddMappings()}
                data-tour-id="PersistJsonPanel:ScenarioCsvMapper:button:map-rows"
              >
                Map {checkedCsvUids.length} Selected CSv Row(s) (1:N)
              </button>
            </div>
            {mapstatus && <div role="status" style={{ fontSize: 12, marginTop: 4 }}>{mapstatus}</div>}
            <div className="data-table-scroll" style={{ maxHeight: 160, marginTop: 6 }}>
              <table>
                <thead>
                  <tr>
                    <th style={{ width: 28 }>Map</th>
                    <th>Folder</th>
                    <th>CSV File / Dynamic Table</th>
                    <th>Row #</th>
                    <th>CSV Row Summary</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredCsvRows.map(r => {
                    const checked = checkedcsvuids.includes(r.csv_row_uid);u
                    return(
                      <tr key={r.csv_row_uid}>
                        <td>
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={e =>
                              setCheckedCsvUids(prev =>
                                e.target.checked ? [...prev, r.csv_row_uidj : prev.filter(id => id !== r.csv_row_uid)
                               }
                            }
                            data-tour-id="PersistJsonPanel:ScenarioCsvMapper:input:check-csv-row"
                          />
                        </td>
                        <td>{r.folder_path}</td>
                        <td>{r.file_name}(<code>{r.table_name}</code>)</td>
                        <td>{r.row_number}</td>
                        <td>{r.row_summary}</td>
                       </tr>
                    );
                  }}}
                </tbody>
              </table>
            </div>
          </fieldset>
        }}
      </>
    ]}
  </div>;
};
export const MapDataSplitterPanel: React.FC< nodeId: string; config: Record<string, unknown>; onChange: (config: Record<string, unknown>) => void }>= ({ nodeId, config, onChange })=> {
  const { context, error } = useNodeContext(nodeId);
  const mappings = (config.mappings ?? []) as DataMapping[];
  const passthrough = (config.passthroughEdges ?? []) as string[];
const update = (id: string, patch: Partial<DataMapping>) => onChange({ ...config, mappings: mappings.map((mapping) => mapping.id === id ? {...mapping, ...patch } : mapping) });
  return(
    <div className="form-field">
      <p>Map any connected input to any connected output. outputs support multiple downstream connections; mappings are stored per connection.</p>
      {error && <div role="alert" className="dag-node-error">error}</div>}
      {!context?.outputs.length && <p>Connect downstream nodes to discover output destinations.</p>}
      {context?.outputs.map(({ edge, target }) => <fieldset key={edge.id}><legend>{target.label} ({target.id}:{edge.targetPort})</legend>
<label><input type="checkbox" checked={passthrough.includes(edge.id)} onChange={(event) => onChange({ ...config, passthroughEdges:event.target.checked ? [...passthrough, edge.id] : passthrough.filter((id) => id !== edge.id) })} data-tour-id='MetadataPanels:MapDataSplitterPanel:input:pass-through-all-inputs-' />Pass through all inputs when no mappings are defined</label>
<button type="button" onClick={() => onChange({ ...config, mappings: [...mappings,  id: crypto.randomuuID(), edgeId: edge.id, inputNodeId:context.inputs[oj?.edge.source, path: '/' }] })} data-tour-id='MetadataPanels:MapDataSplitterPanel:button:add-mapping'>Add mapping</button>
      </fieldset>)}
      {mappings.map((mapping) => {
const input = context?.inputs.find((input) => input.edge.source === mapping.inputNodeId) ?? (!mapping.inputNodeId ? context?.inputs[o] :undefined);
        const data = input?.artifact.data;
        const sheets = isWorkbook(data) ? data.worksheets : [];
        const sheet = sheets.find((sheet) => sheet.name === mapping.sheetName);
const invalid = !context?.outputs.some((output) => output.edge.id === mapping.edgeId) l !input || (mapping.sheetName && (!sheet llmapping.columns?.some((column) => !sheet.metadata?.columns.some((item) => item.column === column))));
        return(
          <fieldset key={mapping.id} className="persist-mapping-card">
            <legend>Mapping {invalid ? '(invalid: remap or remove)' : ''}</legend>
<label>Destination<select value=(mapping.edgeId} onChange={(event) => update(mapping.id, { edgeId: event.target.value })} data-tour-id='MetadataPanels:MapDataSplitterPanel:select:select-output'><option value="">Select output</option>{context?.outputs.map(({ edge, target }) =><option key={edge.id} value={edge.id}>{target.label} ({target.id})</option>)}</select></label>
<label>Input<select value={mapping.inputNodeId ?? input?.edge.source ?? ''} onChange={(event) => update(mapping.id, { inputNodeId:event.target.value, sheetName: undefined, columns: undefined, path: '/' )} data-tour-id='MetadataPanels:MapDataSplitterPanel:select:select-input'><option value="">Select input</option>{context?.inputs.map((input) => <option key={input.edge.id} value={input.edge.source}>{input.edge.source}</option>)}</select></label><option value="">Select input</option>{context?.inputs.map((input) => <option key={input.edge.id} value={input.edge.source}>{input.edge.source}</option>)}</select></label>
{sheets.length > 0 && <label>Sheet<select value={mapping.sheetName ?? ''} onChange={(event) => update(mapping.id, { sheetName:event.target.value || undefined, columns: undefined })} data-tour-id='MetadataPanels:MapDataSplitterPanel:select:use-json-path-instead'><optionvalue="">Use JSON path instead</option>{sheets.map((sheet) => <option key={sheet.name} value={sheet.name}>{sheet.name}</option>)}</select></label>}
            {mapping.sheetName ? <>
<div className="convert-sheet-picker">{sheet?.metadata?.columns.map((column) => <label className="metadata-chip" key={column.column}><input
                type="checkbox"
                checked=(mapping.columns === undefined || mapping.columns.includes(column.column)}
                onChange={(event) => {
                  const selected = mapping.columns ?? sheet.metadata!.columns.map((column) => column.column);
update(mapping.id, { columns: event.target.checked ? [...selected, column.column] : selected.filter((value) => value !==column.column));
                }}
                data-tour-id='MetadataPanels:MapDataSplitterPanel:input:checkbox' />{column.label}</label>)}</div>
<label>Start row<input type="number" min={sheet?.metadata?.rowStart ?? 1} value={mapping.rowStart ?? ''} placeholder={String(sheet?.metadata?.rowStart ?? 'First selected row')} onChange={(event) => update(mapping.id,  rowStart: event.target.value ?Number(event.target.value) : undefined )} data-tour-id='MetadataPanels:MapDataSplitterPanel:input:start-row' /></label>
<label>End row<input type="number" value={mapping.rowEnd ?? ''} placeholder={String(sheet?.metadata?.rowEnd ?? 'Last selected row')}onChange={(event) => update(mapping.id, { rowEnd: event.target.value ? Number(event.target.value) : undefined })} data-tour-id='MetadataPanels:MapDataSplitterPanel:input:end-row' /></label>
</> : <label>JSON path<select value={mapping.path ?? '/'} onChange={(event) => update(mapping.id, { path: event.target.value })} data-tour-id='MetadataPanels:MapDataSplitterPanel:select:json-path'>{(input ? schemaoptions(input.artifact.schema) : [{ path: '/', label: '/' }J).map((option)
<button type="button" onClick={() => onChange({ ...config, mappings: mappings.filter((item) => item.id !== mapping.id) })} data-tour-id='MetadataPanels:MapDataSplitterPanel:button:remove-mapping'>Remove mapping</button>
          </fieldset>
        };
      }]}
    </div>
  );
};
export const ConvertFigmaToJsonPanel: React.FC<{ nodeId: string; config: Record<string, unknown>; onChange: (config: Record<string, unknown>) => void;onValidationChange: (error: string | null) => void }> = ({ nodeId, config, onChange, onValidationChange }) => {
  const { context, error } = useNodeContext(nodeId);
  const [status, setstatus] = useState('');
  const [running, setRunning] = useState(false);
  const [metaPreview, setMetaPreview] = useState<string | null>(null);
  const [annotationText, setAnnotationText] = useState(JSON.stringify(config.annotations ?? {}, null, 2));
  const [annotationError, setAnnotationError] = useState<string | null>(null);
  const urls = useMemo(() => [...new Set(context?.inputs.flatMap((input) => discoverFigmaUrls(input.artifact.data)) ?? [j)], [context]);
  const selected = (config.selectedUrls ?? []) as string[];
  const fetchMeta = async () => {
    const target = String(config.url ?? selected[o] ?? urls[o] ?? '').trim();
    if (!target) { setMetaPreview('Enter a Figma URL/file key or select one below.'); return; }
    setMetaPreview('Fetching Figma file metadata...');
    try {
      const qs = target.startsWith('https:') ? `url=${encodeURIComponent(target)}` : `fileKey=${encodeURIComponent(target)}`;
      const res = await fetch(`/api/figma/file-metadata?${qs}`);
      const body = await res.json();
      if (!res.ok) throw new Error(body.error ?? 'Failed to fetch Figma metadata.');
setMetaPreview(`"${body.name}" (vs{body.version ?? `-`}) : ${body.pages?.length ?? O} page(s) : ${body.componentCount ?? O} component(s) :${body.componentVariants?.length ?? O} variant set(s) [via ${body.authSource}]`);
    } catch(err){
      setMetaPreview(err instanceof Error ? err.message : String(err));
    }
  };
  const run = async () => {
    setRunning(true); setstatus('):
    try {
const response = await fetch(`/api/nodes/${encodeURIComponent(nodeId)}/run`, { method: 'POST', headers: { 'Content-Type': 'application/json' },body: JSON.stringify(config) });
      const body = await response.json();
      if (!response.ok) throw new Error(body.error ?? 'Figma extraction failed.');
      setstatus(`Persisted ${body.count} design(s), run #${body.runId}.`);
    } catch (error) { setstatus(error instanceof Error ? error.message : String(error)); }
    finally { setRunning(false); }
  };
  return(
    <div className="form-field">
      <FigmaAuthBadge />
      {error && <p role="alert">{error}</p>}
<label>Figma URL or file key<input value={string(config.url ?? '')} onChange={(event) => onChange( ...config, url: event.target.value })} data-tour-id='MetadataPanels:ConvertFigmaToJsonPanel:input:figma-url-or-file-key' /></label>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center', margin: '6px o' }}>
        <button type="button" className="btn-secondary" onClick={() => void fetchMeta()}>Fetch File Metadata &amp; Variants</button>
      </div>
      {metaPreview && <p role="status">{metaPreview}</p>}
<label><input type="checkbox" checked={Boolean(config.batchAll)} onChange={(event) => onChange({ ...config, batchAll: event.target.checked })}data-tour-id='MetadataPanels:ConvertFigmaToJsonPanel:input:process-all-discovered-u' />Process all discovered URLs</label>
      <label>Connected Figma URL queue ({urls.length})</label>
      {!urls.length && <p>No Figma URLs found in the connected selected data. You can also enter one above.</p>}
{urls.map((url) => <label key={url} className="metadata-chip"><input type="checkbox" checked={selected.includes(url)} onChange={(event) =>onChange({ ...config, selectedurls: event.target.checked ? [...selected, url] : selected.filter((item) => item !== url) )} data-tour-id='MetadataPanels:ConvertFigmaToJsonPanel:input:checkbox' />{url}</label>)}
{selected.filter((url) => !urls.includes(url)).length > 0 && <p role="alert">Some saved uRLs are no longer present upstream. Re-select the queuebefore running.</p>}
      <details><summary>Supplemental Figma node annotations</summary>
        <p>Override ambiguous controls or layouts by canonical Figma node ID. For example:</p>
<pre>{JSON.stringify({ '12:34': { kind: 'field', label: 'Preferred channel', fieldType: 'select', required: true, options: ['Email', 'Phone']}, '12:35': { kind: 'section', layoutColumns: 2 } }, null, 2)}</pre>
        <textarea
          aria-label="Figma annotations JSON"
          rows={10}
          value={annotationText}
          onChange={(event) => {
            setAnnotationText(event.target.value);
            try {
              const annotations = validateFigmaAnnotations(JSON.parse(event.target.value));
              onChange({ ...config, annotations ); setAnnotationError(null); onValidationChange(null);.
} catch (error) { const message = error instanceof Error ? error.message : String(error); setAnnotationError(message);  UonValidationChange(message); }
          }}
          data-tour-id='MetadataPanels:ConvertFigmaToJsonPanel:textarea:figma-annotations-json' />
        {annotationError && <p role="alert">{annotationError}</p>}
      </details>
      <FigmawebhooksSection />
<button disabled={running || Boolean(annotationError)} type="button" onClick={run} data-tour-id='MetadataPanels:ConvertFigmaToJsonPanel:button:extracting'>{running ? 'Extracting...' : 'Run selected / batch'}</button>
      {status && <p role="status">{status}</p>}
    </div>
  );
};
export const DataTree: React.FC<{ value: unknown; label?: string }> = ({ value, label = 'Data' }) => {
  const [open, setopen] = useState(false);
  const [limit, setLimit] = useState(50);
  if (!value || typeof value !== 'object') return <div className="data-scalar"><strong>{label}:</strong> {string(value)}</div>;
  const entries = Object.entries(value);
  const groups = new Map<string, Array<[string, unknown]>>();
  for (const entry of entries.slice(O, limit)) {
    const type = entry[1] === null ? 'null' : Array.isArray(entry[1]) ? 'array' : typeof entry[1];
    groups.set(type, [...(groups.get(type) ?? []), entry]);
  }
  return(
    <details onToggle={(event) => setopen(event.currentTarget.open)}>
      <summary>{label} ({Array.isArray(value) ? 'array' : 'object'}, {entries.length} elements)</summary>
{open && <div className="data-tree">{[...groups].map(([type, rows]) => <details key={type} open><summary>{type} ({rows.length})</summary><table><tbody>{rows.map(([key, child]) => <tr key={key}><td><DataTree label={key} value={child} /></td></tr>)}</tbody></table></details>)}
{entries.length > limit && <button type="button" onClick={() => setLimit(limit + 50)} data-tour-id='MetadataPanels:DataTree:button:show-next-50'>Show next 50</button>}</div>}
    </details>
  );
};
export const EdgeDataViewer: React.FC<{ edge: GraphEdge; onClose: () => void; onRemove: () => void }> = ( edge, onClose, onRemove ) => {
  const { context, error  = useNodeContext(edge.target);
  const input = context?.inputs.find((input) => input.edge.id === edge.id);
  return(
<div className="modal-backdrop" onClick={onClose} data-tour-id='MetadataPanels:EdgeDataViewer:div:close-disconnect'><div className="modal modal-wide" onClick={(event) => event.stopPropagation()} data-tour-id='MetadataPanels:EdgeDataViewer:div:close-disconnect-2'>
<div className="modal-header"><h3>{edge.source} → {edge.target}</h3><button onClick={onClose} data-tour-id='MetadataPanels:EdgeDataViewer:button:close'>Close</button></div>
<div className="modal-body">{error && <p role="alert">{error}</p>}{input && <><p>{input.stale ? 'Stale output: run upstream nodes.': input.preview ? 'Live configuration preview; not yet persisted.' : 'Persisted output'} - revision {input.artifact.revision</p><DataTree value={input.artifact.schema} label="Schema" /><DataTree value={input.artifact.data} label="Data" /></>}</div>
<div className="modal-footer"><button onClick={onRemove} data-tour-id='MetadataPanels:EdgeDataViewer:button:disconnect'>Disconnect</button></div>
                </div></div>
  );
};
