import sqlite3 from 'sqlite3';
import SqlParser from 'node-sql-parser';
import { extractFigmaLinks, type FigmaWorkItem } from './figma-links.js';
import { attachWorkflow, closeSqlite, openSqlite, readCatalog, sqlAll, type WorkflowCatalog } from './workflow-databases.js';
import { databaseObjectKey, qualifiedIdentifier, quoteIdentifier } from './sqlite-identifiers.js';
export { quoteIdentifier } from './sqlite-identifiers.js';

const parser = new SqlParser.Parser();
const privateObjects = new Set(['sync_state', 'node_configs', 'node_positions', 'workflow_edits', 'workflow_options', 'workflows', 'settings', 'matrix_catalog']);
export interface DatabaseColumn { name: string; type: string; notnull: number; pk: number }
export interface DatabaseObject { name: string; schema?: string; workflowId?: string; workflowName?: string; active?: boolean; default?: boolean; derived?: boolean; type: string; sql: string; columns: DatabaseColumn[]; foreignKeys: unknown[] }
export interface QueryTable { name: string; columns: Array<{ name: string; type: string }>; rows: Record<string, unknown>[]; truncated: boolean }
export interface QueryResult { tables: QueryTable[] }
interface Reference { schema: string | null; name: string }

async function connection<T>(databasePath: string, action: (database: sqlite3.Database, catalog: WorkflowCatalog) => Promise<T>): Promise<T> {
  const catalog = await readCatalog(databasePath);
  const database = await openSqlite(':memory:');
  try {
    for (const workflow of catalog.workflows) await attachWorkflow(database, databasePath, workflow, true);
    const timeout = setTimeout(() => database.interrupt(), 5000);
    try { return await action(database, catalog); }
    finally { clearTimeout(timeout); }
  } finally { await closeSqlite(database); }
}
function tableReferences(sql: string): Reference[] {
  return parser.tableList(sql, { database: 'Sqlite' }).filter(reference => reference.startsWith('select::')).map(reference => {
    const [, schema, name] = reference.split('::');
    return { schema: schema === 'null' ? null : schema.toLowerCase(), name: name.toLowerCase() };
  });
}
function resolveObject(reference: Reference, objects: DatabaseObject[], activeSchema: string): DatabaseObject {
  const candidates = objects.filter(object => object.name.toLowerCase() === reference.name);
  const object = reference.schema && reference.schema !== 'main'
    ? candidates.find(object => object.schema?.toLowerCase() === reference.schema)
    : candidates.find(object => object.schema === activeSchema) ?? candidates.find(object => object.default) ?? (candidates.length === 1 ? candidates[0] : undefined);
  if (!object) throw new Error(`Object is not queryable: ${reference.schema ? `${reference.schema}.` : ''}${reference.name}`);
  return object;
}
async function inventory(database: sqlite3.Database, catalog: WorkflowCatalog): Promise<DatabaseObject[]> {
  const result: DatabaseObject[] = [];
  const activeSchema = catalog.workflows.find(workflow => workflow.id === catalog.activeId)!.schema_name;
  const orderedWorkflows = [...catalog.workflows].sort((a, b) => (a.id === catalog.activeId ? -1 : b.id === catalog.activeId ? 1 : 0));
  for (const workflow of orderedWorkflows) {
    const schema = workflow.schema_name;
    const isActiveWorkflow = workflow.id === catalog.activeId;
    const objects = await sqlAll<{ name: string; type: string; sql: string }>(database, `SELECT name,type,sql FROM ${quoteIdentifier(schema)}.sqlite_schema WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY name`);
    const byName = new Map(objects.map(object => [object.name.toLowerCase(), object]));
    const readable = (name: string, visited = new Set<string>()): boolean => {
      if (privateObjects.has(name) || visited.has(name)) return false;
      const object = byName.get(name);
      if (!object) return false;
      if (object.type !== 'view') return true;
      try { return tableReferences(object.sql).every(reference => (!reference.schema || ['main', schema].includes(reference.schema)) && readable(reference.name, new Set([...visited, name]))); }
      catch { return false; }
    };
    for (const object of objects) if (readable(object.name.toLowerCase())) {
      result.push({ ...object, schema, workflowId: workflow.id, workflowName: workflow.name, active: isActiveWorkflow,
        columns: await sqlAll<DatabaseColumn>(database, 'SELECT name,type,"notnull",pk FROM pragma_table_info(?,?)', [object.name, schema]),
        foreignKeys: await sqlAll(database, 'SELECT * FROM pragma_foreign_key_list(?,?)', [object.name, schema]),
      });
    }
    if (byName.has('work_items')) {
      if (byName.has('figma_links')) throw new Error(`${schema}.figma_links is reserved for the derived Figma results table.`);
      result.push({
        name: 'figma_links', schema, workflowId: workflow.id, workflowName: workflow.name, active: isActiveWorkflow, derived: true, type: 'table',
        sql: `CREATE TEMP TABLE ${quoteIdentifier(`__matrix_${schema}_figma_links`)} (url TEXT PRIMARY KEY, work_item_ids TEXT, work_item_titles TEXT, work_item_urls TEXT, occurrence_count INTEGER)`,
        columns: ['url', 'work_item_ids', 'work_item_titles', 'work_item_urls', 'occurrence_count'].map(name => ({
          name, type: name === 'occurrence_count' ? 'INTEGER' : 'TEXT', pk: name === 'url' ? 1 : 0, notnull: 0,
        })),
        foreignKeys: [],
      });
    }
  }
  const sharedSchema = catalog.workflows.find(workflow => workflow.id === 'main')!.schema_name;
  for (const object of result) {
    const siblings = result.filter(candidate => candidate.name === object.name);
    const preferred = siblings.find(candidate => candidate.schema === activeSchema) ?? siblings.find(candidate => candidate.schema === sharedSchema) ?? siblings[0];
    object.default = object === preferred;
  }
  return result;
}
export async function databaseObjects(databasePath: string): Promise<DatabaseObject[]> {
  return connection(databasePath, inventory);
}
async function loadFigmaLinks(database: sqlite3.Database, object: DatabaseObject): Promise<void> {
  const items = await sqlAll<FigmaWorkItem>(database, `SELECT id, title, url, description_html FROM ${qualifiedIdentifier(object.schema!, 'work_items')} WHERE is_deleted = 0 ORDER BY id`);
  await sqlAll(database, object.sql);
  await sqlAll(database, `INSERT INTO ${quoteIdentifier(`__matrix_${object.schema}_figma_links`)}
    SELECT json_extract(value, '$.url'), json_extract(value, '$.work_item_ids'),
      json_extract(value, '$.work_item_titles'), json_extract(value, '$.work_item_urls'),
      json_extract(value, '$.occurrence_count')
    FROM json_each(?)`, [JSON.stringify(extractFigmaLinks(items))]);
}
function qualifyTables(value: unknown, objects: DatabaseObject[], activeSchema: string): void {
  if (Array.isArray(value)) { value.forEach(item => qualifyTables(item, objects, activeSchema)); return; }
  if (!value || typeof value !== 'object') return;
  const record = value as Record<string, unknown>;
  if (Array.isArray(record.from)) for (const item of record.from) {
    if (!item || typeof item !== 'object' || typeof item.table !== 'string') continue;
    const object = resolveObject({ schema: typeof item.db === 'string' ? item.db.toLowerCase() : null, name: item.table.toLowerCase() }, objects, activeSchema);
    item.db = object.derived ? 'temp' : object.schema;
    item.table = object.derived ? `__matrix_${object.schema}_figma_links` : object.name;
    if (object.derived && !item.as) item.as = object.name;
  }
  for (const child of Object.values(record)) qualifyTables(child, objects, activeSchema);
}
export function nodeDatabaseObjects(type: string, config: Record<string, unknown>, objects: DatabaseObject[]): DatabaseObject[] {
  const storage: Record<string, string[]> = {
    'fetch-work-items': ['work_items'], 'upsert-work-items': ['work_items', 'work_item_media'],
    'convert-workbook-to-json': ['worksheets', 'workbook_rows', 'workbook_cells'],
    'persist-json': [
      'json_documents', 'json_values', 'json_business_keys', 'json_relationships', 'worksheets', 'workbook_rows',
      'qualiframe_folders', 'qualiframe_csv_files', 'qualiframe_csv_rows', 'excel_test_scenarios', 'scenario_csv_correlations',
    ],
    'qualiframe-scanner': [
      'qualiframe_folders', 'qualiframe_csv_files', 'qualiframe_csv_rows', 'excel_test_scenarios', 'scenario_csv_correlations',
    ],
    'cartesian-expansion': ['cartesian_user_stories'],
    'tab-data-table-result': [
      'cartesian_user_stories', 'scenario_csv_correlations', 'qualiframe_csv_rows', 'qualiframe_csv_files', 'qualiframe_folders', 'excel_test_scenarios',
    ],
    'derive-search-phrases': ['search_phrases'], 'search-azure-devops': ['work_items', 'work_item_matches', 'search_phrases'],
    'search-figmas': ['work_items', 'work_item_media', 'figma_links'], 'persist-work-item-matches': ['work_item_matches'],
    'sync-work-item-content': ['work_items', 'work_item_media', 'figma_links'], 'convert-figma-to-json': ['code_artifacts', 'traceability_links'],
  };
  const names = new Set(['node_artifacts', ...(storage[type] ?? [])]);
  const includeDynamicQualiframe = ['persist-json', 'qualiframe-scanner', 'tab-data-table-result'].includes(type);
  const references: Reference[] = [];
  if (['query-sqlite', 'adhoc-query-view'].includes(type) && Array.isArray(config.queries)) {
    for (const query of config.queries) {
      try { references.push(...tableReferences(query.sql)); } catch { /* Invalid drafts are reported by query validation. */ }
    }
  }
  const matched = objects.filter(object => (object.default && (names.has(object.name) || (includeDynamicQualiframe && object.name.startsWith('qf_')))) || references.some(reference =>
    reference.name === object.name.toLowerCase() && (reference.schema ? reference.schema === object.schema : object.default)));
  return matched.sort((a, b) => {
    const aActive = a.active ? 0 : 1;
    const bActive = b.active ? 0 : 1;
    if (aActive !== bActive) return aActive - bActive;
    const aArtifact = a.name === 'node_artifacts' ? 0 : 1;
    const bArtifact = b.name === 'node_artifacts' ? 0 : 1;
    if (aArtifact !== bArtifact) return aArtifact - bArtifact;
    return a.name.localeCompare(b.name);
  });
}
export async function executeSqliteQuery(databasePath: string, config: Record<string, unknown>): Promise<QueryResult> {
  if (!Array.isArray(config.queries) || !config.queries.length || config.queries.length > 10) throw new Error('Configure between 1 and 10 named queries.');
  const maxRows = config.maxRows ?? 1000;
  if (typeof maxRows !== 'number' || !Number.isInteger(maxRows) || maxRows < 1 || maxRows > 100000) throw new Error('Row limit must be between 1 and 100000.');
  return connection(databasePath, async (database, catalog) => {
    const objects = await inventory(database, catalog);
    const activeSchema = catalog.workflows.find(workflow => workflow.id === catalog.activeId)!.schema_name;
    const tables: QueryTable[] = [];
    const loadedDerived = new Set<string>();
    for (const query of config.queries as Array<{ name: string; sql: string; parameters?: unknown[] }>) {
      if (!query || typeof query.name !== 'string' || !query.name.trim() || query.name.length > 120 || tables.some(table => table.name === query.name)) throw new Error('Each query needs a unique result table name.');
      if (typeof query.sql !== 'string' || query.sql.length > 50000) throw new Error('Query SQL must be a string shorter than 50000 characters.');
      const ast = parser.astify(query.sql, { database: 'Sqlite' });
      if (Array.isArray(ast) || ast.type !== 'select' || ast.with || ('into' in ast && ast.into)) throw new Error('Use one read-only SELECT per result table. Database attachments are managed by the workflow catalog; WITH and SELECT INTO are not supported.');
      const references = tableReferences(query.sql).map(reference => resolveObject(reference, objects, activeSchema));
      const parameters = query.parameters ?? [];
      if (!Array.isArray(parameters) || parameters.some(value => value !== null && !['string', 'number', 'boolean'].includes(typeof value))) throw new Error('Query parameters must be an array of scalar JSON values.');
      for (const object of references.filter(object => object.derived)) {
        const key = databaseObjectKey(object);
        if (!loadedDerived.has(key)) { await loadFigmaLinks(database, object); loadedDerived.add(key); }
      }
      qualifyTables(ast, objects, activeSchema);
      const sql = parser.sqlify(ast, { database: 'Sqlite' });
      const rows = await sqlAll<Record<string, unknown>>(database, `SELECT * FROM (${sql}) LIMIT ?`, [...parameters, maxRows + 1]);
      const names = new Set(rows.flatMap(row => Object.keys(row)));
      const sourceColumns = references.flatMap(object => object.columns);
      if (!rows.length) for (const column of ast.columns as Array<{ as?: string; expr?: { type: string; column?: string } }>) {
        if (column.as) names.add(column.as);
        else if (column.expr?.column === '*') sourceColumns.forEach(source => names.add(source.name));
        else if (column.expr?.column) names.add(column.expr.column);
      }
      const columns = [...names].map(name => ({ name, type: sourceColumns.find(column => column.name === name)?.type ?? '' }));
      for (const row of rows) for (const [key, value] of Object.entries(row)) {
        if (typeof value === 'number' && (!Number.isFinite(value) || (Number.isInteger(value) && !Number.isSafeInteger(value)))) throw new Error(`Column ${key} exceeds safe JSON numeric precision. CAST it AS TEXT in SQL.`);
        if (Buffer.isBuffer(value)) row[key] = value.toString('base64');
      }
      tables.push({ name: query.name.trim(), columns, rows: rows.slice(0, maxRows), truncated: rows.length > maxRows });
    }
    return { tables };
  });
}
