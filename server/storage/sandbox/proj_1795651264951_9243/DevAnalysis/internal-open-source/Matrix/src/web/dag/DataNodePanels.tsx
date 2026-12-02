import React, { useEffect, useState } from 'react';
import { Download, Play, Plus, Trash2 } from 'lucide-react';
import { useNodeContext } from './MetadataPanels';
import { resultTables } from '../../workflow-values';
import type { QueryResult, QueryTable } from '../../sqlite-query';
import type { ExcelColumnMap, ExcelSheetMap, ExcelType } from '../../excel-export';
import type { QueryViewConfig } from '../../query-view-config';
import { request } from '../api';
import { DatabaseObjectPicker, useDatabaseObjects } from './DatabaseObjectPicker';
import { databaseObjectKey, databaseObjectSql } from '../../sqlite-identifiers';

interface PanelProps { nodeId: string; config: Record<string, unknown>; onChange: (value: Record<string, unknown>) => void }
interface Query { name: string; sql: string; parameters?: unknown[] }
const quote = (value: string) => `"${value.replace(/"/g, '""')}"`;
const message = (error: unknown) => error instanceof Error ? error.message : String(error);

export const QuerySqlitePanel: React.FC<PanelProps & { onValidationChange: (error: string | null) => void; onPreview?: (result: QueryResult) => void }> = ({ config, onChange, onValidationChange, onPreview }) => {
  const catalog = useDatabaseObjects();
  const { objects } = catalog;
  const [objectName, setObjectName] = useState('work_items');
  const [selectedColumns, setSelectedColumns] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<QueryResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [drafts, setDrafts] = useState<Record<number, string>>({});
  const [parameterErrors, setParameterErrors] = useState<Record<number, string>>({});
  const queries = (config.queries ?? []) as Query[];
  const object = objects.find(object => databaseObjectKey(object) === objectName) ?? objects.find(object => object.name === objectName && object.default);
  const workItems = objects.find(object => object.name === 'work_items' && object.default);
  const figmaLinks = objects.find(object => object.name === 'figma_links' && object.default);
  const updateQuery = (index: number, patch: Partial<Query>) => onChange({ ...config, queries: queries.map((query, current) => current === index ? { ...query, ...patch } : query) });
  const append = (query: Query) => {
    let name = query.name;
    let suffix = 2;
    while (queries.some(existing => existing.name === name)) name = `${query.name}_${suffix++}`;
    onChange({ ...config, queries: [...queries, { ...query, name }] }); setPreview(null);
  };
  const run = async () => {
    setBusy(true); setError(null);
    try {
      const response = await fetch('/api/database/query', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(config) });
      const body = await response.json();
      if (!response.ok) throw new Error(body.error ?? 'Query failed.');
      setPreview(body);
      onPreview?.(body);
    } catch (error) { setError(message(error)); }
    finally { setBusy(false); }
  };
  return (
    <div className="data-node-panel">
      {error && <div role="alert" className="dag-node-error">{error}</div>}
      <DatabaseObjectPicker label="Database object" {...catalog} value={objectName} onChange={name => { setObjectName(name); setSelectedColumns([]); }} />
      {object?.derived && <div className="panel-empty">Same extracted links as the Figma results tab, refreshed from this workflow database's cached descriptions on every query. Work-item lists are JSON arrays stored as text.</div>}
      <div className="database-column-picker">{object?.columns.map(column => <label key={column.name}>
        <input type="checkbox" checked={selectedColumns.includes(column.name)} onChange={event => setSelectedColumns(event.target.checked ? [...selectedColumns, column.name] : selectedColumns.filter(name => name !== column.name))} data-tour-id='DataNodePanels:QuerySqlitePanel:input:pk-not-null' />
        <span>{column.name}</span><code>{column.type || 'ANY'}{column.pk ? ' PK' : ''}{column.notnull ? ' NOT NULL' : ''}</code>
      </label>)}</div>
      {Boolean(object?.foreignKeys.length) && <details><summary>Foreign keys ({object!.foreignKeys.length})</summary><pre>{JSON.stringify(object!.foreignKeys, null, 2)}</pre></details>}
      <div className="data-node-actions">
        <button type="button" disabled={!object || !selectedColumns.length || queries.length >= 10} onClick={() => { if (object) append({ name: object.name, sql: `SELECT ${selectedColumns.map(name => /INT/i.test(object.columns.find(column => column.name === name)?.type ?? '') ? `CAST(${quote(name)} AS TEXT) AS ${quote(name)}` : quote(name)).join(', ')}\nFROM ${databaseObjectSql(object)}`, parameters: [] }); }} data-tour-id='DataNodePanels:QuerySqlitePanel:button:add-selected-columns'><Plus size={16} />Add selected columns</button>
        <button type="button" disabled={queries.length >= 10 || !workItems} onClick={() => { if (workItems) append({ name: 'work_items', sql: `SELECT CAST(id AS TEXT) AS work_item_id, title, description_html\nFROM ${databaseObjectSql(workItems)}\nWHERE is_deleted = 0 AND description_html LIKE '%figma.com/%'`, parameters: [] }); }} data-tour-id='DataNodePanels:QuerySqlitePanel:button:figma-descriptions'><Plus size={16} />Figma descriptions</button>
        <button
          type="button"
          disabled={queries.length >= 10 || !figmaLinks}
          onClick={() => {
            if (!figmaLinks) return;
            setObjectName(databaseObjectKey(figmaLinks)); setSelectedColumns([]);
            append({ name: 'figma_links', sql: `SELECT url, work_item_ids, work_item_titles, work_item_urls, occurrence_count\nFROM ${databaseObjectSql(figmaLinks)}\nORDER BY url`, parameters: [] });
          }}
          data-tour-id='DataNodePanels:QuerySqlitePanel:button:figma-links-results-tab'><Plus size={16} />Figma links (Results tab)</button>
        <button type="button" disabled={queries.length >= 10} onClick={() => append({ name: 'Results', sql: 'SELECT 1 AS value', parameters: [] })} data-tour-id='DataNodePanels:QuerySqlitePanel:button:sql-query'><Plus size={16} />SQL query</button>
      </div>
      {queries.map((query, index) => <fieldset key={index} className="query-editor"><legend>Result {index + 1}</legend>
        <div className="data-node-actions"><label>Table name<input value={query.name} maxLength={120} onChange={event => updateQuery(index, { name: event.target.value })} data-tour-id='DataNodePanels:QuerySqlitePanel:input:table-name' /></label>
          <button type="button" className="workflow-icon-button" title="Remove query" aria-label={`Remove query ${index + 1}`} onClick={() => { onChange({ ...config, queries: queries.filter((_, current) => current !== index) }); setDrafts({}); setParameterErrors({}); onValidationChange(null); }} data-tour-id='DataNodePanels:QuerySqlitePanel:button:remove-query'><Trash2 size={16} /></button></div>
        <label>SQL<textarea rows={6} spellCheck={false} value={query.sql} onChange={event => updateQuery(index, { sql: event.target.value })} data-tour-id='DataNodePanels:QuerySqlitePanel:textarea:sql' /></label>
        <label>Bound parameters (JSON array)<textarea
          rows={2}
          value={drafts[index] ?? JSON.stringify(query.parameters ?? [])}
          onChange={event => {
            const text = event.target.value; setDrafts({ ...drafts, [index]: text });
            const errors = { ...parameterErrors }; delete errors[index];
            try {
              const parameters: unknown = JSON.parse(text);
              if (!Array.isArray(parameters) || parameters.some(value => value !== null && !['string', 'number', 'boolean'].includes(typeof value))) throw new Error('Use an array of scalar JSON parameters.');
              updateQuery(index, { parameters });
            } catch (error) { errors[index] = message(error); }
            setParameterErrors(errors); onValidationChange(Object.values(errors)[0] ?? null);
          }}
          data-tour-id='DataNodePanels:QuerySqlitePanel:textarea:bound-parameters-json-ar' /></label>
        {parameterErrors[index] && <div role="alert">{parameterErrors[index]}</div>}
      </fieldset>)}
      <div className="data-node-actions"><label>Maximum rows per table<input type="number" min={1} max={100000} value={Number(config.maxRows ?? 1000)} onChange={event => onChange({ ...config, maxRows: Number(event.target.value) })} data-tour-id='DataNodePanels:QuerySqlitePanel:input:maximum-rows-per-table' /></label>
        <button type="button" disabled={busy || !queries.length || Object.keys(parameterErrors).length > 0} onClick={() => void run()} data-tour-id='DataNodePanels:QuerySqlitePanel:button:querying'><Play size={16} />{busy ? 'Querying...' : 'Preview'}</button></div>
      {preview?.tables.map(table => <section key={table.name}><h4>{table.name}: {table.rows.length} rows{table.truncated ? ' (truncated)' : ''}</h4>
        <div className="data-table-scroll"><table><thead><tr>{table.columns.map(column => <th key={column.name}>{column.name}</th>)}</tr></thead><tbody>{table.rows.slice(0, 25).map((row, index) => <tr key={index}>{table.columns.map(column => <td key={column.name}>{row[column.name] === null ? 'NULL' : String(row[column.name] ?? '')}</td>)}</tr>)}</tbody></table></div>
      </section>)}
    </div>
  );
};

export const ForEachRowPanel: React.FC<PanelProps> = ({ nodeId, config, onChange }) => {
  const { context, error } = useNodeContext(nodeId);
  const tables = resultTables(context?.inputs.map(input => input.artifact.data) ?? []);
  return (
    <div className="data-node-panel">
      {error && <div role="alert">{error}</div>}
      <label>Input table<select value={String(config.tableName ?? (tables.length === 1 ? tables[0].name : ''))} onChange={event => onChange({ ...config, tableName: event.target.value })} data-tour-id='DataNodePanels:ForEachRowPanel:select:select-table'>
        <option value="">Select table</option>{tables.map(table => <option key={table.name} value={table.name}>{table.name} ({table.rows.length} rows){table.truncated ? ' · truncated' : ''}</option>)}
      </select></label>
      {context?.stale && <div role="status">Upstream output pending</div>}
    </div>
  );
};

const excelTypes: ExcelType[] = ['text', 'integer', 'number', 'boolean', 'date', 'datetime', 'json', 'decimal-text'];
function defaultColumn(table: QueryTable, name: string): ExcelColumnMap {
  const value = table.rows.find(row => row[name] !== null && row[name] !== undefined)?.[name];
  const declared = table.columns.find(column => column.name === name)?.type ?? '';
  const type: ExcelType = value && typeof value === 'object' ? 'json' : typeof value === 'boolean' ? 'boolean' : typeof value === 'number' ? (Number.isInteger(value) ? 'integer' : 'number') : /INT/i.test(declared) && typeof value === 'string' && value.replace(/^[+-]/, '').length <= 15 ? 'integer' : 'text';
  return { source: name, header: name, type, nullable: true };
}
export const ExportExcelPanel: React.FC<PanelProps> = ({ nodeId, config, onChange }) => {
  const { context, error } = useNodeContext(nodeId);
  const tables = resultTables(context?.inputs.map(input => input.artifact.data) ?? []);
  const sheets = (config.sheets ?? []) as ExcelSheetMap[];
  const update = (index: number, patch: Partial<ExcelSheetMap>) => onChange({ ...config, sheets: sheets.map((sheet, current) => current === index ? { ...sheet, ...patch } : sheet) });
  const artifact = context?.artifact?.data as { downloadUrl?: string; fileName?: string } | undefined;
  return (
    <div className="data-node-panel">
      {error && <div role="alert">{error}</div>}
      <label>Workbook filename<input value={String(config.fileName ?? 'workflow-export.xlsx')} onChange={event => onChange({ ...config, fileName: event.target.value })} data-tour-id='DataNodePanels:ExportExcelPanel:input:workbook-filename' /></label>
      <div className="data-node-actions"><button type="button" disabled={!tables.length} onClick={() => onChange({ ...config, sheets: tables.map(table => ({ table: table.name, sheetName: table.name.replace(/[\[\]:*?/\\]/g, '-').slice(0, 31), columns: table.columns.map(column => defaultColumn(table, column.name)) })) })} data-tour-id='DataNodePanels:ExportExcelPanel:button:reset-from-input-tables'><Plus size={16} />{sheets.length ? 'Reset from input tables' : 'Use input tables'}</button>
        {artifact?.downloadUrl && <a className="data-download" href={artifact.downloadUrl} download data-tour-id='DataNodePanels:ExportExcelPanel:a:download-workbook'><Download size={16} />Download workbook</a>}</div>
      {sheets.map((sheet, index) => {
        const table = tables.find(table => table.name === sheet.table);
        return (
          <fieldset key={index}><legend>{sheet.table}{table?.truncated ? ' (truncated)' : ''}</legend>
            <div className="data-node-actions"><label>Source table<select value={sheet.table} onChange={event => { const selected = tables.find(table => table.name === event.target.value)!; update(index, { table: selected.name, columns: selected.columns.map(column => defaultColumn(selected, column.name)) }); }} data-tour-id='DataNodePanels:ExportExcelPanel:select:source-table'>{!table && <option value={sheet.table}>{sheet.table} (unavailable)</option>}{tables.map(table => <option key={table.name} value={table.name}>{table.name}</option>)}</select></label>
              <label>Sheet name<input maxLength={31} value={sheet.sheetName ?? sheet.table} onChange={event => update(index, { sheetName: event.target.value })} data-tour-id='DataNodePanels:ExportExcelPanel:input:sheet-name' /></label>
              <button type="button" className="workflow-icon-button" title="Remove sheet" aria-label={`Remove sheet ${sheet.table}`} onClick={() => onChange({ ...config, sheets: sheets.filter((_, current) => current !== index) })} data-tour-id='DataNodePanels:ExportExcelPanel:button:remove-sheet'><Trash2 size={16} /></button></div>
            <div className="data-table-scroll"><table className="excel-map-table"><thead><tr><th>Include</th><th>Source column</th><th>Header</th><th>Excel type</th><th>Nullable</th></tr></thead><tbody>
              {[...new Set([...(table?.columns.map(column => column.name) ?? []), ...sheet.columns.map(column => column.source)])].map(source => {
                const mapping = sheet.columns.find(column => column.source === source);
                const changeColumn = (patch: Partial<ExcelColumnMap>) => update(index, { columns: sheet.columns.map(column => column.source === source ? { ...column, ...patch } : column) });
                return (
                  <tr key={source}><td><input aria-label={`Include ${source}`} type="checkbox" checked={Boolean(mapping)} onChange={event => update(index, { columns: event.target.checked ? [...sheet.columns, defaultColumn(table ?? { name: sheet.table, columns: [], rows: [], truncated: false }, source)] : sheet.columns.filter(column => column.source !== source) })} data-tour-id='DataNodePanels:ExportExcelPanel:input:include' /></td><td>{source}</td>
                    <td><input aria-label={`Header for ${source}`} disabled={!mapping} value={mapping?.header ?? source} onChange={event => changeColumn({ header: event.target.value })} data-tour-id='DataNodePanels:ExportExcelPanel:input:header-for' /></td>
                    <td><select aria-label={`Type for ${source}`} disabled={!mapping} value={mapping?.type ?? 'text'} onChange={event => changeColumn({ type: event.target.value as ExcelType })} data-tour-id='DataNodePanels:ExportExcelPanel:select:type-for'>{excelTypes.map(type => <option key={type}>{type}</option>)}</select></td>
                    <td><input aria-label={`Nullable ${source}`} disabled={!mapping} type="checkbox" checked={mapping?.nullable !== false} onChange={event => changeColumn({ nullable: event.target.checked })} data-tour-id='DataNodePanels:ExportExcelPanel:input:nullable' /></td></tr>
                );
              })}
            </tbody></table></div>
          </fieldset>
        );
      })}
    </div>
  );
};

export const AdhocQueryViewPanel: React.FC<PanelProps & { typeId?: string; label?: string; onValidationChange: (error: string | null) => void }> = ({ nodeId, typeId, label, config, onChange, onValidationChange }) => {
  const { context } = useNodeContext(nodeId);
  const [queryPreview, setQueryPreview] = useState<QueryResult | null>(null);
  const [preview, setPreview] = useState<QueryResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const settings = config as QueryViewConfig;
  const defaultSource: 'sqlite' | 'input' = typeId === 'tab-data-table-result' ? 'input' : 'sqlite';
  const effectiveSource: 'sqlite' | 'input' = settings.source ?? defaultSource;
  const defaultTabName = typeId === 'tab-data-table-result' ? (label || 'Tab Data Table Result') : (label || 'Adhoc Query View');
  useEffect(() => {
    if (effectiveSource === 'input') {
      onValidationChange(settings.tabName !== undefined && !settings.tabName.trim() ? 'Results tab name must contain 1 to 120 characters.' : null);
      return;
    }
    if (!Array.isArray(config.queries) || !config.queries.length) return;
    let cancelled = false;
    void request<QueryResult>('/api/database/query', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(config) }).then(result => { if (!cancelled) setQueryPreview(result); }).catch(error => { if (!cancelled) setError(message(error)); });
    return () => { cancelled = true; };
  }, [nodeId, effectiveSource, settings.tabName]);
  const tables = effectiveSource === 'input' ? resultTables(context?.inputs.map(input => input.artifact.data) ?? []) : queryPreview?.tables ?? [];
  const table = tables.find(table => table.name === settings.inputTable) ?? (tables.length === 1 ? tables[0] : undefined);
  const columns = table?.columns ?? [];
  const headers = settings.headers ?? columns.map(column => ({ column: column.name, header: column.name }));
  const update = (patch: QueryViewConfig) => { onChange({ ...config, ...patch }); setPreview(null); };
  const run = async () => {
    setBusy(true); setError(null);
    try { setPreview(await request<QueryResult>(`/api/nodes/${encodeURIComponent(nodeId)}/query-view/preview`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...config, source: effectiveSource }) })); }
    catch (error) { setError(message(error)); }
    finally { setBusy(false); }
  };
  return (
    <div className="data-node-panel adhoc-view-panel">
      <div className="data-node-actions">
        <label>Section<input value="Results" readOnly data-tour-id='DataNodePanels:AdhocQueryViewPanel:input:section' /></label>
        <label>{typeId === 'tab-data-table-result' ? 'Tab & DAG control name' : 'Tab name'}
          <input
            aria-label="Tab name"
            maxLength={120}
            placeholder={defaultTabName}
            value={settings.tabName ?? defaultTabName}
            onChange={event => update({ tabName: event.target.value })}
            data-tour-id='DataNodePanels:AdhocQueryViewPanel:input:tab-name'
          />
        </label>
      </div>
      <label>Data source<select value={effectiveSource} onChange={event => { update({ source: event.target.value as 'sqlite' | 'input', inputTable: undefined, headers: undefined, groupBy: [], sortBy: [], filters: [] }); setQueryPreview(null); }} data-tour-id='DataNodePanels:AdhocQueryViewPanel:select:local-sqlite-read-only-c'><option value="sqlite">Local SQLite (read-only)</option><option value="input">Connected DAG output</option></select></label>
      {effectiveSource === 'input' ? <div className="panel-empty">{tables.length ? `${tables.length} connected table(s)` : 'No connected table output is available.'}</div> : <QuerySqlitePanel nodeId={nodeId} config={config} onChange={onChange} onValidationChange={onValidationChange} onPreview={setQueryPreview} />}
      <label>Source table<select value={settings.inputTable ?? (tables.length === 1 ? tables[0].name : '')} onChange={event => update({ inputTable: event.target.value || undefined, headers: undefined, groupBy: [], sortBy: [], filters: [] })} data-tour-id='DataNodePanels:AdhocQueryViewPanel:select:select-table'><option value="">Select table</option>{tables.map(table => <option key={table.name} value={table.name}>{table.name} ({table.rows.length} rows)</option>)}</select></label>
      <fieldset><legend>Table headers</legend><div className="data-table-scroll"><table><thead><tr><th>Include</th><th>Column</th><th>Header</th></tr></thead><tbody>{columns.map(column => {
        const header = headers.find(header => header.column === column.name);
        return <tr key={column.name}><td><input aria-label={`Include result ${column.name}`} type="checkbox" checked={Boolean(header)} disabled={Boolean(header) && headers.length === 1} onChange={event => update({ headers: event.target.checked ? [...headers, { column: column.name, header: column.name }] : headers.filter(header => header.column !== column.name) })} data-tour-id='DataNodePanels:AdhocQueryViewPanel:input:include-result' /></td><td>{column.name}</td><td><input aria-label={`Result header for ${column.name}`} disabled={!header} value={header?.header ?? column.name} onChange={event => update({ headers: headers.map(header => header.column === column.name ? { ...header, header: event.target.value } : header) })} data-tour-id='DataNodePanels:AdhocQueryViewPanel:input:result-header-for' /></td></tr>;
      })}</tbody></table></div></fieldset>
      <fieldset><legend>Group by</legend><div className="database-column-picker">{columns.map(column => <label key={column.name}><input type="checkbox" checked={settings.groupBy?.includes(column.name) ?? false} onChange={event => update({ groupBy: event.target.checked ? [...(settings.groupBy ?? []), column.name] : settings.groupBy?.filter(name => name !== column.name) })} data-tour-id='DataNodePanels:AdhocQueryViewPanel:input:checkbox' />{column.name}</label>)}</div></fieldset>
      <fieldset><legend>Sort</legend>{(settings.sortBy ?? []).map((sort, index) => <div className="data-node-actions" key={index}><select aria-label={`Sort column ${index + 1}`} value={sort.column} onChange={event => update({ sortBy: settings.sortBy!.map((sort, current) => current === index ? { ...sort, column: event.target.value } : sort) })} data-tour-id='DataNodePanels:AdhocQueryViewPanel:select:sort-column'>{columns.map(column => <option key={column.name}>{column.name}</option>)}</select><select aria-label={`Sort direction ${index + 1}`} value={sort.direction} onChange={event => update({ sortBy: settings.sortBy!.map((sort, current) => current === index ? { ...sort, direction: event.target.value as 'asc' | 'desc' } : sort) })} data-tour-id='DataNodePanels:AdhocQueryViewPanel:select:sort-direction'><option value="asc">Ascending</option><option value="desc">Descending</option></select><button type="button" className="workflow-icon-button" title="Remove sort" aria-label={`Remove sort ${index + 1}`} onClick={() => update({ sortBy: settings.sortBy!.filter((_, current) => current !== index) })} data-tour-id='DataNodePanels:AdhocQueryViewPanel:button:remove-sort'><Trash2 size={14} /></button></div>)}<button type="button" disabled={!columns.length || (settings.sortBy?.length ?? 0) >= 10} onClick={() => update({ sortBy: [...(settings.sortBy ?? []), { column: columns[0].name, direction: 'asc' }] })} data-tour-id='DataNodePanels:AdhocQueryViewPanel:button:add-sort'><Plus size={14} />Add sort</button></fieldset>
      <fieldset><legend>Filters</legend>{(settings.filters ?? []).map((filter, index) => <div className="data-node-actions" key={index}><select aria-label={`Filter column ${index + 1}`} value={filter.column} onChange={event => update({ filters: settings.filters!.map((filter, current) => current === index ? { ...filter, column: event.target.value } : filter) })} data-tour-id='DataNodePanels:AdhocQueryViewPanel:select:filter-column'>{columns.map(column => <option key={column.name}>{column.name}</option>)}</select><select aria-label={`Filter operator ${index + 1}`} value={filter.operator} onChange={event => update({ filters: settings.filters!.map((filter, current) => current === index ? { ...filter, operator: event.target.value } : filter) })} data-tour-id='DataNodePanels:AdhocQueryViewPanel:select:filter-operator'>{['eq', 'ne', 'contains', 'gt', 'gte', 'lt', 'lte', 'is-null', 'is-not-null'].map(operator => <option key={operator}>{operator}</option>)}</select><input aria-label={`Filter value ${index + 1}`} disabled={filter.operator.startsWith('is-')} value={String(filter.value ?? '')} onChange={event => update({ filters: settings.filters!.map((filter, current) => current === index ? { ...filter, value: event.target.value } : filter) })} data-tour-id='DataNodePanels:AdhocQueryViewPanel:input:filter-value' /><button type="button" className="workflow-icon-button" title="Remove filter" aria-label={`Remove filter ${index + 1}`} onClick={() => update({ filters: settings.filters!.filter((_, current) => current !== index) })} data-tour-id='DataNodePanels:AdhocQueryViewPanel:button:remove-filter'><Trash2 size={14} /></button></div>)}<button type="button" disabled={!columns.length || (settings.filters?.length ?? 0) >= 30} onClick={() => update({ filters: [...(settings.filters ?? []), { column: columns[0].name, operator: 'contains', value: '' }] })} data-tour-id='DataNodePanels:AdhocQueryViewPanel:button:add-filter'><Plus size={14} />Add filter</button></fieldset>
      <button type="button" className="btn-primary" disabled={busy} onClick={() => void run()} data-tour-id='DataNodePanels:AdhocQueryViewPanel:button:querying'><Play size={14} />{busy ? 'Querying...' : 'Preview Results'}</button>
      {error && <div role="alert">{error}</div>}
      {preview?.tables.map(table => <div key={table.name} className="data-table-scroll"><h4>Results / {table.name} ({table.rows.length} rows){table.truncated ? ' - truncated' : ''}</h4><table><thead><tr>{(settings.headers ?? table.columns.map(column => ({ column: column.name, header: column.name }))).map(header => <th key={header.column}>{header.header}</th>)}</tr></thead><tbody>{table.rows.slice(0, 25).map((row, index) => <tr key={index}>{(settings.headers ?? table.columns.map(column => ({ column: column.name, header: column.name }))).map(header => <td key={header.column}>{String(row[header.column] ?? '')}</td>)}</tr>)}</tbody></table></div>)}
    </div>
  );
};
