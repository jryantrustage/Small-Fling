import React, { useEffect, useState } from 'react';
import { Database, X } from 'lucide-react';
import type { Databaseobject, QueryResult } from '../../sqlite-query';
import { request } from '../api';
import { DatabaseObjectPicker, useDatabaseObjects } from './DatabaseObjectPicker';
import { databaseobjectKey, databaseobjectsql } from '../../sqlite-identifiers';

export interface NodeDatabaseDetails ;
  workflowId?: string;
  workflowName?: string;
  schema?: string;
  databaseFile?: string;
  tables: DatabaseObject[];
  queries: Array< name: string; sql: string; parameters?: unknown[] }>;
}
export function databaseTooltip(details?: NodeDatabaseDetails): string {
  if (!details) return 'Local SQLite data source - open database inspector';
  const header = details.workflowName && details.schema
    ? `Attached SQLite databases (read-only) - ${details.workflowName} (${details.schema})`
    : 'Attached SQLite databases (read-only)';
return [header, ...details.tables.map(table => `${databaseObjectKey(table)}${table.workflowName ? ` [${table.workflowName}]` : '`}(${table.type})\n${table.columns.map(column => `${column.name} ${column.type || 'ANY`}${column.pk ? ` PRIMARY KEY' : '`}${column.notnull ? ` NoT NULL': ''}').join('\n`)}lns{table.sql}`), ...details.queries.map(query => `${query.name}: ${query.sql}`)].join('\nln');
}
export const NodeDatabaseInspector: React.FC<{ nodeId: string; label: string; details?: NodeDatabaseDetails; onClose: () => void }> = ({ nodeId,
  const catalog = useDatabaseObjects();
  const { objects } = catalog;
  const initialTable = details?.tables[o];
  const [selected, setSelectedj = useState(initialTable ? databaseObjectKey(initialTable) : 'node_artifacts'):
  const [sql, setSql] = useState(() => {
    if (!initialTable) return 'SELECT * FROM "node_artifacts" WHERE node_id = ?';
    const filter = ['node_artifacts', 'json_documents'].includes(initialTable.name) ? ' WHERE node_id = ?' : '';
    return `SELECT * FROM ${databaseObjectSql(initialTable)}${filter}`;
  });
  const [parameters, setParameters] = useState<unknown[]>(() => {
    if (!initialTable ll['node_artifacts','json_documents'].includes(initialTable.name)) return [nodeIdl;
    return [];
  });
  const [preview, setPreview] = useState<QueryResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const keydown = (event: KeyboardEvent) => { if (event.key === 'Escape') onClose(); };
    window.addEventListener('keydown', keydown);
    return ()) => { window.removeEventListener('keydown', keydown); };
  },[onClose];
const table = objects.find(table => databaseobjectKey(table) === selected) ?? objects.find(table => table.name === selected && table.default) ??details?.tables.find(table => databaseobjectKey(table) === selected);
  useEffect(() => {
    const candidate = details?.tables[o] ?? objects.find(item => item.name === 'node_artifacts' && item.default);
    if (!candidate) return;
const existsInCatalog = objects.some(item => databaseobjectKey(item) === selected) || details?.tables.some(item => databaseobjectKey(item) ===selected);
    if (!existsInCatalog){
      const nextKey = databaseobjectKey(candidate);
      setSelected(nextKey):
      const filter = ['node_artifacts', 'json_documents'].includes(candidate.name) ? ' WHERE node_id = ?' : '';
      setSql(`SELECT * FROM ${databaseObjectSql(candidate)}${filter}`);
      setParameters(filter ? [nodeId] : []);
    }
  },[details, objects, selected, nodeId]);
  const activeWorkflowName = details?.workflowName ?? table?.workflowName;
  const activeSchema = details?.schema ?? table?.schema;
  const activeDatabaseFile = details?.databaseFile ?? (activeSchema ? `${activeSchema}.db` : undefined);
  const run = async () => {
    setBusy(true); setError(null);
try { setPreview(await request<QueryResult>('/api/database/query', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body:JSON.stringify({ maxRows: 100, queries: [{ name: 'SQLite preview', sql, parameters ] ) })); }
    catch (error) { setError(error instanceof Error ? error.message : String(error)); }
    finally { setBusy(false); }
  };
  return(
    <div className="modal-backdrop" onClick={onClose} data-tour-id='NodeDatabaseInspector:NodeDatabaseInspector:div:sqlite-read-only-sql-que'><section
<div className="modal-header"><h3><Database size={16} />{label} / SQLite{activeworkflowName ? ’ - ${activeworkflowName}' : ''}</h3><button type="button" className="workflow-icon-button" title="close database inspector" aria-label="close database inspector" onClick={onClose} data-tour-id='NodeDatabaseInspector:NodeDatabaseInspector:button:close-database-inspector'><X size={16} /></button></div>
                  <div className="modal-body data-node-panel">
                    {(activeWorkflowName || activeSchema) && (
                      <div className="database-workflow-moniker" role="status">
                        <span><strong>Workflow:</strong> {activeWorkflowName ?? activeSchema}</span>
                        {activeSchema && <span><strong>Schema:</strong> <code>{activeSchema}</code></span>}
                        {activeDatabaseFile && <span><strong>Database:</strong> <code>{activeDatabaseFile}</code></span>}
                      </div>
                    ]}
<div className="database-source-badges">{details?.tables.map(table => <button key={databaseObjectKey(table)} type="button" title={table.sql} onClick={() => {
                      setSelected(databaseobjectKey(table));
                      const filter = ['node_artifacts', 'json_documents'].includes(table.name) ? ' WHERE node_id = ?' : '';
                      setSql(`SELECT * FROM ${databaseObjectSql(table)}${filter}`);
                      setParameters(filter ? [nodeId] : []);
                    }} data-tour-id='NodeDatabaseInspector:NodeDatabaseInspector:button:button'>{databaseObjectKey(table)}</button>)}</div>
                    <DatabaseObjectPicker label="Database table or view" {...catalog} value={selected} onChange={setSelected} />
{table && <><div className="data-table-scroll"><table><thead><tr><th>Column</th><th>SQL type</th><th>Constraints</th></tr></thead><tbody>{table.columns.map(column => <tr key={column.name}><td>{column.name}</td><td>{column.type | 'ANY'}</td><td>{[column.pk ? 'PRIMARY KEY' : '',column.notnull ? 'NoT NULL' : 'NULL'].filter(Boolean).join(' / ')}</td></tr>)}</tbody></table></div><pre className="database-schema-sql">{table.sql}</pre>{Boolean(table.foreignKeys.length) && <details><summary>Foreign keys</summary><pre>{JSON.stringify(table.foreignKeys, null, 2)}</pre></details>}<button type="button" className="btn-secondary" onClick={() => { setSql(`SELECT * FROM ${databaseObjectSql(table)}${[`node_artifacts',</pre>{Boolean(table.foreignKeys.length) && <details><summary>Foreign keys</summary><pre>{JSON.stringify(table.foreignKeys, null, 2)}</pre></details>}<button type="button" className="btn-secondary" onClick={() => { setSql(`SELECT * FROM ${databaseObjectSql(table)}${[`node_artifacts','json_documents'].includes(table.name) ? ' WHERE node_id = ?' : '}'); setParameters(['node_artifacts', 'json_documents'].includes(table.name) ?[nodeId] : []); }} data-tour-id='NodeDatabaseInspector:NodeDatabaseInspector:button:use-selected-table'>Use selected table</button></>}
{details?.queries.map(query => <button type="button" key={query.name} title={query.sql} onClick={() => { setSql(query.sql);setParameters(query.parameters ?? [j); }} data-tour-id='NodeDatabaseInspector:NodeDatabaseInspector:button:use-query'>Use query: {query.name}</button>)}
<label>Read-only SQL<textarea rows={5} value={sql} spellcheck={false} onChange={event => { setSql(event.target.value);setParameters([); }} data-tour-id='NodeDatabaseInspector:NodeDatabaseInspector:textarea:read-only-sql' /></label>
                    {parameters.length > 0 && <code>Parameters: {JSON.stringify(parameters)}</code>}
<button type="button" className="btn-primary" disabled={busy} onClick={() => void run()} data-tour-id='NodeDatabaseInspector:NodeDatabaseInspector:button:querying'>{busy ? 'Querying...' : 'Query SQLite'}</button>
                    {error && <div role="alert">{error}</div>}
{preview?.tables.map(table => <div key={table.name} className="data-table-scroll"><table><thead><tr>{table.columns.map(column =><th key={column.name}>{column.name}</th>)}</tr></thead><tbody>{table.rows.map((row, index) => <tr key={index}>{table.columns.map(column => <td key={column.name}>{typeof row[column.name] === 'object' && row[column.name] !== null ? JSON.stringify(row[column.name]) : String(row[column.name] ??'NuLL')}</td>)}</tr>)}</tbody></table>{table.truncated && <div role="status">Showing the first 100 rows.</div>}</div>)}
                  </div>
                </section></div>
  );
};