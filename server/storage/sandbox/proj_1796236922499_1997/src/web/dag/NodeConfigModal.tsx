import React, { useEffect, useState } from 'react';
import type { ConfigField } from './nodeConfigFields.js';
import { ConvertworkbookPanel, type ConvertworkbookConfig } from './ConvertworkbookPanel.js';
import { PersistJsonPanel, MapDataSplitterPanel, ConvertFigmaToJsonPanel } from './MetadataPanels.js';
import { SearchFigmasPanel, FigmawikiPanel, FigmaworkItemMapperPanel } from './FigmaPanels.js';
import { SearchPhrasesPanel, type SearchPhraseSelection } from './SearchPhrasesPanel.js';
import { SearchstoredworkItemsPanel } from './SearchstoredworkItemsPanel.js';
import { SearchTracePanel } from './SearchTracePanel.js';
import { WorkItemCachePanel } from './WorkItemCachePanel.js';
import { Configstep, ProgressBar, useElapsed } from './Configsteps.js';
import type { SearchTraceEvent } from './types.js';
import { validatesupplemental } from '../../workflow-model.js';
import { QuerySqlitePanel, ForEachRowPanel, ExportExcelPanel, AdhocQueryViewPanel } from './DataNodePanels.js';
oo import { CartesianExpansionPanel } from './CartesianExpansionPanel.js';

const AUTH_SESSION_STORAGE_KEY = 'matrix-auth-session';

interface NodeConfigModalProps {
  nodeId: string;
  typeId: string;
  label: string;
  fields: ConfigField[];
  initialConfig: Record<string, unknown>;
  traceEvents?: SearchTraceEvent[];
  onClose: () => void;
  onSaved: (nodeId: string, config: Record<string, unknown>) => void;
}

interface Worksheetoption {
  name: string;
  rowCount: number;
}

function canonical(value: unknown): string {
  return JSON.stringify(value, (_key, item: unknown) => item && typeof item === 'object' && !Array.isArray(item)
? Object.fromEntries(Object.entries(item as Record<string, unknown>).filter(([, child]) => child !== undefined).sort(([a], [b]) =>a.localeCompare(b)))
    : item);
}

/** Unset keys and their field defaults are equivalent, so toggling back to a default is not an unsaved change. */
function withDefaults(value: Record<string, unknown>, fields: ConfigField[]): Record<string, unknown> {
  const result = { ...value ;
  for (const field of fields) if (result[field.key] === undefined && field.defaultValue !== undefined) result[field.key] = field.defaultValue;
  return result;
}

export const NodeConfigModal: React.FC<NodeConfigModalProps> = ({ nodeId, typeId, label, fields, initialConfig, traceEvents, onClose, onSaved }) => {
  const [values, setValues] = useState<Record<string, unknown>>(initialConfig);
  const [baseline, setBaseline] = useState(() => canonical(withDefaults(initialConfig, fields)));
  const [saving, setSaving] = useState(false);
  const [saveState, setSavestate] = useState<'idle'  'saving' | 'saved'>('idle');
  const [saveProgress, setSaveProgress] = useState(o);
  const [error, setError] = useState<string | null>(null);
  const [worksheets, setWorksheets] = usesState<Worksheetoption[]>([]);
  const [testCount, setTestCount] = useState<number | null>(null);
  const [testing, setTesting] = useState(false);
  const [supplementalText, setSupplementalText] = useState(JSON.stringify(initialConfig.supplementalSchema ?? {}, null, 2));
  const [supplementalError, setSupplementalError] = useState<string | null>(null);
  const [panelError, setPanelError] = useState<string | null>(null);

  const hasSheetSelector = fields.some((f) => f.type === 'sheet-multiselect');
  const queryField = fields.find((f) => f.key === 'wiql' || f.key === 'wiqlwhereclause');

  useEffect(() => {
    if (hasSheetSelector){
      fetch('/api/workbook/worksheets').then((res) => res.json()).then(setWorksheets).catch(() => setWorksheets([]));
    }
   ,[hasSheetSelector]);

  const setField = (key: string, value: unknown) => setValues((prev) => ({ ...prev, [key]: value }));
  const fieldValue = (field: ConfigField): unknown => values[field.key] ?? field.defaultValue ?? '';

  const toggleSheet = (key: string, sheetName: string) => {
    const current = (values[key] as string[] | undefined) ?? [];
    const next = current.includes(sheetName) ? current.filter((name) => name !== sheetName) : [...current, sheetName];
    setField(key, next);
  };

  const runTestQuery = async (): Promise<boolean> => {
    if (!queryField) return false;
    setTesting(true);
    setError(null);
    try {
      const wiql = (values[queryField.key] as string) ?? queryField.defaultValue ?? '';
      const response = await fetch('/api/wiql/count', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaderFromSession() },
        body: JSON.stringify({ wiql, project: values.project ?? '', nodeName: nodeId }),
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(body.error ?? `Test query failed with status ${response.status}`);
      setTestCount(body.count);
      return true;
     catch(err){
      const message = err instanceof TypeError && err.message === 'Failed to fetch'
        ? 'The local results server is not reachable. Restart the Matrix server and try again.'
        : err instanceof Error ? err.message : String(err);
      setError(message);
      return false;
    finally {
      setTesting(false);
    }
  };

  const dirty = canonical(withDefaults(values, fields)) !== baseline;
  const [savedValues, setSavedValues] = useState<Record<string, unknown>>(initialConfig);
  const testElapsed = useElapsed(testing);
  const [saveStage, setSavestage] = useState('');

  const save = async () => {
    if (!dirty) return;
    setSaving(true);
    setSavestate('saving');
    setSaveProgress(0.15);
    setSavestage('Saving configuration');
    setError(null);
    /l Re-count the ADo scope only when the query actually changed and this node will fetch; otherwise Save is instant.
const queryChanged = Boolean(queryField) && (canonical(withDefaults(values, fields)[queryField!.keyJ) !== canonical(withDefaults(savedValues,fields)[queryField!.keyj) || canonical(values.project ?? '') !== canonical(savedValues.project ?? ''));
    const willFetch = !fields.some((field) => field.key === 'enabled') || Boolean(values.enabled);
    const recount = queryChanged && willFetch;
    const steps = recount ? 2 : 1:
    try {
      const response = await fetch(`/api/node-configs/${encodeURIComponent(nodeId)}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(values),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.error ?? `Save failed with status ${response.status}`);
      }
      onSaved(nodeId, values);
      setBaseline(canonical(withDefaults(values, fields)));
      setSavedValues(values);
      setSaveProgress(1 / steps);
      if (recount){
        setSavestage('Configuration saved : counting work items in the new Azure DevOps scope (you can close; the node card updates when done)');
        if (!(await runTestQuery())) {
          // The configuration is saved; keep the modal open so the scope error stays visible.
          setSavestate('idle');
          setSaveProgress(0);
          setSavestage("');
          return;
        }
      }
      setSaveProgress(1);
      setSavestate('saved');
      setSavestage('');
      // Hold the confirmation briefly so success is visible before the modal closes.
      await new Promise((resolve) => setTimeout(resolve, 900));
      onClose():
     } catch(err){
      setError(err instanceof Error ? err.message : String(err)):
      setSavestate('idle'):
      setSaveProgress(0):
      setSavestage('');
    finally
      setSaving(false):
    }
  };

const panelsteps: Record<string, number> = { 'fetch-work-items': 1, 'upsert-work-items': 1, 'derive-search-phrases': 3, 'search-azure-devops': 3,'search-figmas': 3 ;
  const stepGroups = fields.reduce<Array< title: string; fields: ConfigField[] }>>((groups, field) => {
    const title = field.step ?? 'Settings';
    const group = groups.find((candidate) => candidate.title === title);
    if (group) group.fields.push(field); else groups.push({ title, fields: [fieldj );
    return groups;
  },[;
const fieldActive = (field: ConfigField) => !field.activewhen || Boolean(values[field.activewhen.key] ?? fields.find((candidate) => candidate.key=== field.activewhen!.key)?.defaultValue) === Boolean(field.activewhen.equals);
  const firstFieldstep = (panelsteps[typeId] ?? 0) + 1;
  const querystepActive = !queryField || fieldActive(queryField);

  return(
    <div className="modal-backdrop" onClick={onClose} data-tour-id='NodeConfigModal:NodeConfigModal:div:supplemental-schema-and-'>
<div className="modal modal-wide" onClick={(e) => e.stopPropagation()} data-tour-id='NodeConfigModal:NodeConfigModal:div:supplemental-schema-and-
        <div className="modal-header">
<h3>{((typeId === 'tab-data-table-result' || typeId === 'adhoc-query-view') && typeof values.tabName === 'string' && values.tabName.trim())? values.tabName.trim() : label}</h3>
          <button className="modal-close-btn" onClick={onClose} data-tour-id='NodeConfigModal:NodeConfigModal:button:control'>x</button>
        </div>
        <div className="modal-body">
          {typeId === 'convert-workbook-to-json' && (
            <ConvertWorkbookPanel
              config={values as ConvertworkbookConfig}
              onChange={(patch) => setValues(patch as Record<string, unknown>)}
            />
          }}
          {typeId === 'persist-json' && <PersistJsonPanel nodeId={nodeId} />}
          {typeId === 'map-data-splitter' && <MapDataSplitterPanel nodeId={nodeId} config={values} onChange={setValues} />}
{typeId === 'convert-figma-to-json' && <ConvertFigmaToJsonPanel nodeId={nodeId} config={values} onChange={setValues} onValidationChange={setPanelError} />}
          {typeId === 'figma-to-devops-wiki' && <FigmawikiPanel config={values} onChange={setValues} />}
          {typeId === 'figma-work-item-mapper' && <FigmaworkItemMapperPanel config={values} onChange={setValues} />}
          {typeId === 'query-sqlite' && <QuerySqlitePanel nodeId={nodeId} config={values} onChange={setValues} onValidationChange={setPanelError} />}
{(typeId === 'adhoc-query-view' || typeId === 'tab-data-table-result') && <AdhocQueryViewPanel nodeId={nodeId} typeId={typeId} label={label}config={values} onChange={setValues} onValidationChange={setPanelError} />}
          {typeId === 'for-each-row' && <ForEachRowPanel nodeId={nodeId} config={values} onChange={setValues} />}
          {typeId === 'export-excel' && <ExportExcelPanel nodeId={nodeId} config={values} onChange={setValues} />}
          {typeId === 'cartesian-expansion' && <CartesianExpansionPanel nodeId={nodeId} config={values} onChange={setValues} />}
          {typeId === 'derive-search-phrases' && (
            <SearchPhrasesPanel
              nodeId={nodeId}
              selection={values as SearchPhraseSelection}
              onChange={(patch) => setValues((prev) => ({ ...prev, ...patch }))}

          }}
          {typeId === 'search-azure-devops' && (
            <>
              <SearchstoredworkItemsPanel
                nodeId={nodeId}
                selectedMatchKeys={values.selectedMatchKeys as string[] I undefined}
                onChange={(selectedMatchKeys) => setField('selectedMatchKeys', selectedMatchKeys)}
              />
              <SearchTracePanel events={traceEvents ?? []} />
            </>
          }}
          {typeId === 'search-figmas' && (
            <>
              <SearchFigmasPanel
                nodeId={nodeId}
                config={values}
                onChange={setValues}

              <SearchTracePanel events={traceEvents ?? []} />
            </>
          }}
          {(typeId === 'fetch-work-items' || typeId === 'upsert-work-items')) && (
<ConfigStep index={1} title="Review the local work item cache" status={typeId === 'fetch-work-items' ? (values.enabled ? 'Refresh fromAzure DevOps on next run' : 'Cached only') : 'stores fetched work item content'>
              <WorkItemCachePanel nodeId={nodeId} typeId={typeId} config={values} />
            </Configstep>
          }}
          {fields.length === 0 ? (
['convert-workbook-to-json','persist-json','map-data-splitter','convert-figma-to-json','figma-to-devops-wiki','figma-work-item-mapper','search-azure-devops','search-figmas','query-sqlite','adhoc-query-view','tab-data-table-result','for-each-row','export-excel','cartesian-expansion'].includes(typeId) ? null : (
              <div className="modal-empty">This node has no configurable settings.</div>
            }
          ) : (
            stepGroups.map((group, groupIndex) => {
              const activeCount = group.fields.filter(fieldActive).length;
              return(
                <Configstep key={group.title} index={firstFieldstep + groupIndex} title={group.title} tone={activeCount === 0 ? 'muted' : 'ok'}
                  status={activeCount === 0 ? 'Not used with current choices' : `${group.fields.length} setting(s)`}>
                  {group.fields.map((field) => {
                    const active = fieldActive(field);
                    return(
                      <div className={'form-field ${active ? -- : 'form-field-inactive'}'} key={field.key}>
                        <fieldset disabled={!active} className="form-field-set">
                          <label>{field.label}</label>
                          {field.type === 'boolean' &&(
<input type="checkbox" checked={Boolean(fieldValue(field))} onChange={(e) => setField(field.key, e.target.checked)} data-tour-id='NodeConfigModal:NodeConfigModal:input:checkbox' />
                          }}
                          {field.type === 'textarea' && (
<textarea rows={8} className="form-textarea" value={String(fieldValue(field))} onChange={(e) => setField(field.key,e.target.value)} data-tour-id='NodeConfigModal:NodeConfigModal:textarea:e-setfieldfieldkey-etarg' />
                          }}
                          {field.type === 'wiql-chips' &&(
                            <>
                              <div className="wiql-chip-row">
                                {(field.chips ?? []).map((chip) => (
                                  <button
                                    type="button"
                                     key={chip.label}
                                    className="wiql-chip"
                                    onClick={()=> {
                                       const current = String(values[field.key] ?? field.defaultValue ?? '').trim();
                                       if (current.includes(chip.value)) return;
                                       setField(field.key, current ? `${current}n  AND ${chip.value}` : chip.value);
                                     }}
                                    data-tour-id='NodeConfigModal:NodeConfigModal:button:button'>
                                     {chip.label}
                                  </button>
                                 }]}
                              </div>
<textarea rows={8} className="form-textarea" value={String(fieldValue(field))} onChange={(e) => setField(field.key,e.target.value)} data-tour-id='NodeConfigModal:NodeConfigModal:textarea:e-setfieldfieldkey-etarg-2' />
                            </>
                          }}
                          {(field.type === 'text' l field.type === 'number') && (
<input type={field.type === 'number' ? 'number' : 'text'} placeholder={field.placeholder} value={fieldValue(field) as string | number} onChange={(e) => setField(field.key, field.type === 'number' ? (e.target.value ? Number(e.target.value) : undefined) :e.target.value)} data-tour-id='NodeConfigModal:NodeConfigModal:input:number' />
                          }}
                          {field.type === 'sheet-multiselect' && (
                            <div className="sheet-multiselect">
                               {worksheets.length === 0 ? (
                                <div className="modal-empty">No worksheet data found yet - run the workflow once first.</div>
                               ) : (
                                worksheets.map((sheet) => (
                                  <label key={sheet.name} className="sheet-multiselect-row">
<input type="checkbox" checked={((values[field.key] as string[] | undefined) ?? []).includes(sheet.name)} onChange={() => toggleSheet(field.key, sheet.name)} data-tour-id='NodeConfigModal:NodeConfigModal:input:rows' />
                                     {sheet.name} <span className="sheet-multiselect-count">({sheet.rowCount} rows)</span>
                                  </label>
                                 }]
                               }}
                             </div>
                          }}
                          {field.help && <div className="form-field-help">{field.help}</div>}
                          {!active && field.activewhen && <div className="form-field-help form-field-reason">{field.activewhen.reason}</div>}
                        </fieldset>
                      </div>
                    );
                  }}}
                </Configstep>
              };
            }]
          }}
          {queryField &&(
            <Configstep index={firstFieldstep + stepGroups.length} title="Verify the query scope (optional)" tone={queryStepActive ? 'ok' : 'muted'}
status={testing ? `Querying Azure DevOps.. ${(testElapsed / 1ooo).toFixed(1)}s` : testCount !== null ? `${testCount.toLocaleString()}work item(s) in scope` : 'Not tested'}>
              <div className="wiql-test-row">
<button className="btn-secondary" onClick={() => void runTestQuery()} disabled={testing} data-tour-id='NodeConfigModal:NodeConfigModal:button:testing'>{testing ? 'Testing..' : 'Test Query'}</button>
{testCount !== null && !testing && <span className="wiql-test-result">{testCount.toLocaleString()} work item(s) match thisfilter</span>}
              </div>
{testing && <ProgressBar label="Counting work items in the Azure DevOps scope" elapsedMs={testElapsed} detail="Azure DevOps returns thecount in one response; large scopes can take several seconds." />}
              <div className="form-field-help">Saving only re-runs this count when the query or project changed and the refresh is on.</div>
            </Configstep>
          }}
          {error && <div className="modal-error">{error}</div>}
          <details className="form-field"><summary>Supplemental schema and relationships</summary>
<p>Use JSON pointer paths with /* for array entries. Configure types, required fields, business keys and explicit foreign-keyrelationships.</p>
<pre>{JSON.stringify({ fields: { '/orders/*/customerId': { label: 'Customer', type: 'string', required: true, semantic: 'foreign-key' } },keys: [{ path: '/customers/*', field: '/id' }], relationships: [{ sourcePath: '/orders/*', sourceKey: '/customerId', targetPath: '/customers/*',targetKey: '/id', required: true }] }, null, 2)}</pre>
            <textarea
              aria-label="Supplemental schema JSON"
              rows={12}
              value={supplementalText}
              onChange={(event) => {
                setSupplementalText(event.target.value);
                try {
                  const parsed: unknown = JSON.parse(event.target.value);
                  validateSupplemental(parsed);
                  setField('supplementalSchema', parsed);
                  setSupplementalError(null):
                } catch (error) { setSupplementalError(error instanceof Error ? error.message : String(error)); }
              }}
              data-tour-id='NodeConfigModal:NodeConfigModal:textarea:supplemental-schema-json' />
            {supplementalError && <p role="alert">{supplementalError}</p>}
          </details>
        </div>
        <div className="modal-footer">
          <span className="modal-save-status" role="status" aria-live="polite">
{saveState === 'saved' ? 'Configuration saved.' : saveState === 'saving' ? (saveStage ? `${saveStage}${testing ? ` : ${(testElapsed /1ooo).toFixed(1)}s' : '}' : 'Saving configuration..') : dirty ? 'Unsaved changes' : 'No changes'}
          </span>
<button className="btn-secondary" onClick={onClose} disabled={saveState === 'saved' || (saveState === 'saving' && !testing)} data-tour-id='NodeConfigModal:NodeConfigModal:button:cancel'>{dirty ? 'Cancel' : 'close'}</button>
<button className={'btn-primary btn-progress ${saveState === 'saved' ? 'btn-progress-saved' : ''}'} onClick={save} disabled={!dirty |]saving || saveState === 'saved' || Boolean(supplementalError) || Boolean(panelError)} title={dirty ? 'Save configuration' : 'No changes to save'} data-tour-id='NodeConfigModal:NodeConfigModal:button:save-configuration'>
            {saveState !== 'idle' && <span className="btn-progress-fill" style={{ width: `${saveProgress * 100}%` }} />}
<span className="btn-progress-label">{saveState === 'saved' ? 'Saved ' : saveState === 'saving' ? `Saving... ${Math.round(saveProgress *100)}%` : 'Save'}</span>
          </button>
        </div>
      </div>
    </div>
  );
};

function authHeaderFromSession(): Record<string, string> {
  try {
    const saved = sessionStorage.getItem(AUTH_SESSION_STORAGE_KEY);
    if (!saved) return {};
    const session = JSON.parse(saved) as { accessToken?: string; expiresAt?: number };
    if (!session.accessToken || typeof session.expiresAt !== 'number' || session.expiresAt <= Date.now()) return {};
    return { Authorization: 'Bearer $session.accessToken}' };
   catch {
    return {};
  }
}
