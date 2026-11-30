import sqlite3 from 'sqlite3';
import path from 'node:path';
import { access, mkdir, readdir, rename, rm, stat, writeFile } from 'node:fs/promises';
import { createHash, randomUUID } from 'node:crypto';
import { pathToFileURL } from 'node:url';
import { setTimeout as delay } from 'node:timers/promises';
import { isDeepStrictEqual } from 'node:util';
import { quoteIdentifier, qualifiedIdentifier } from './sqlite-identifiers.js';

export interface WorkflowConnection {
  id: string;
  name: string;
  schema_name: string;
  database_file: string;
  created_at: string;
  updated_at: string;
}
export interface WorkflowCatalog {
  activeId: string;
  workflows: WorkflowConnection[];
}
interface SchemaObject { type: string; name: string; tbl_name: string; sql: string }
export interface StoredEditorState {
  graph: unknown;
  configs: Record<string, Record<string, unknown>>;
  positions: Record<string, { x: number; y: number }>;
  edits: Array<{ id: number; label: string; before_json: string; after_json: string; created_at: string }>;
  cursor: string;
}

const localTables = new Set([
  'workflow_runs', 'workflow_nodes', 'worksheets', 'workbook_rows', 'workbook_cells',
  'search_phrases', 'work_item_matches', 'node_artifacts', 'json_documents', 'json_values',
  'json_business_keys', 'json_relationships', 'sync_state', 'node_configs', 'node_positions', 'workflow_edits', 'workflow_options',
]);
const editorTables = new Set(['sync_state', 'node_configs', 'node_positions', 'workflow_edits', 'workflow_options']);
const runTables = new Set(['workflow_nodes', 'worksheets', 'workbook_rows', 'workbook_cells', 'search_phrases', 'work_item_matches', 'node_artifacts', 'json_documents']);
const documentTables = new Set(['json_values', 'json_business_keys', 'json_relationships']);
const layoutJobs = new Map<string, Promise<void>>();
export const isWorkflowSetting = (key: string): boolean => key.startsWith('workflow:') || key.startsWith('wiql-count:');

export function openSqlite(file: string, readonly = false): Promise<sqlite3.Database> {
  return new Promise((resolve, reject) => {
    const db = new sqlite3.Database(file, (readonly ? sqlite3.OPEN_READONLY : sqlite3.OPEN_READWRITE | sqlite3.OPEN_CREATE) | sqlite3.OPEN_URI,
      error => error ? reject(error) : resolve(db));
    db.configure('busyTimeout', 5000);
  });
}
export const closeSqlite = (db: sqlite3.Database): Promise<void> => new Promise((resolve, reject) => db.close(error => error ? reject(error) : resolve()));
export const sqlExec = (db: sqlite3.Database, sql: string): Promise<void> => new Promise((resolve, reject) => db.exec(sql, error => error ? reject(error) : resolve()));
export const sqlRun = (db: sqlite3.Database, sql: string, parameters: unknown[] = []): Promise<void> =>
  new Promise((resolve, reject) => db.run(sql, parameters, error => error ? reject(error) : resolve()));
export const sqlAll = <T>(db: sqlite3.Database, sql: string, parameters: unknown[] = []): Promise<T[]> =>
  new Promise((resolve, reject) => db.all(sql, parameters, (error, rows: T[]) => error ? reject(error) : resolve(rows)));

export function workflowDirectory(catalogPath: string): string {
  return path.join(path.dirname(catalogPath), `${path.parse(catalogPath).name}.workflows`);
}
export function workflowFile(catalogPath: string, workflow: WorkflowConnection): string {
  if (!/^[a-z_][a-z0-9_]*$/.test(workflow.schema_name) || workflow.database_file !== `${workflow.schema_name}.db`) {
    throw new Error(`Invalid registered database for workflow ${workflow.name}.`);
  }
  return path.join(workflowDirectory(catalogPath), workflow.database_file);
}
export function workflowSchemaName(name: string, id: string, existing: string[]): string {
  let base = name.normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 48) || 'workflow';
  if (!/^[a-z_]/.test(base) || ['main', 'temp', 'catalog'].includes(base)) base = `workflow_${base}`;
  if (!existing.includes(base)) return base;
  return `${base}_${createHash('sha256').update(id).digest('hex').slice(0, 12)}`;
}
async function exists(file: string): Promise<boolean> {
  try { await access(file); return true; }
  catch (error) { if ((error as NodeJS.ErrnoException).code === 'ENOENT') return false; throw error; }
}
async function renameWithRetry(from: string, to: string): Promise<void> {
  for (let attempt = 0; ; attempt++) {
    try { await rename(from, to); return; }
    catch (error) {
      if (process.platform !== 'win32' || attempt >= 10 || !['EPERM', 'EBUSY', 'EACCES'].includes((error as NodeJS.ErrnoException).code ?? '')) throw error;
      // Windows scanners or transient readers can briefly retain handles after SQLite closes its files.
      await delay(150 * (attempt + 1));
    }
  }
}
async function removeWithRetry(file: string): Promise<void> {
  for (let attempt = 0; ; attempt++) {
    try { await rm(file, { force: true }); return; }
    catch (error) {
      if (process.platform !== 'win32' || attempt >= 10 || !['EPERM', 'EBUSY', 'EACCES'].includes((error as NodeJS.ErrnoException).code ?? '')) return;
      await delay(100 * (attempt + 1));
    }
  }
}
function replaceSchemaInSql(sql: string, oldSchema: string, newSchema: string): string {
  if (!oldSchema || oldSchema === newSchema) return sql;
  const escaped = oldSchema.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const quotedPattern = new RegExp(`"${escaped.replace(/"/g, '""')}"\\s*\\.`, 'gi');
  const barePattern = new RegExp(`\\b${escaped}\\s*\\.`, 'gi');
  return sql
    .replace(quotedPattern, `${quoteIdentifier(newSchema)}.`)
    .replace(barePattern, `${newSchema}.`);
}
async function rewriteSchemaReferencesInFile(file: string, oldSchema: string, newSchema: string): Promise<void> {
  if (!oldSchema || oldSchema === newSchema || !await exists(file)) return;
  const db = await openSqlite(file);
  try {
    const hasConfigs = await sqlAll<{ name: string }>(db, "SELECT name FROM sqlite_schema WHERE type='table' AND name='node_configs'");
    if (!hasConfigs.length) return;
    const rows = await sqlAll<{ node_name: string; config_json: string }>(db, 'SELECT node_name, config_json FROM node_configs WHERE config_json LIKE ?', [`%${oldSchema}%`]);
    for (const row of rows) {
      try {
        const config = JSON.parse(row.config_json) as Record<string, unknown>;
        let changed = false;
        if (Array.isArray(config.queries)) {
          for (const query of config.queries as Array<Record<string, unknown>>) {
            if (query && typeof query.sql === 'string') {
              const updatedSql = replaceSchemaInSql(query.sql, oldSchema, newSchema);
              if (updatedSql !== query.sql) {
                query.sql = updatedSql;
                changed = true;
              }
            }
          }
        }
        if (typeof config.tableName === 'string' && config.tableName.toLowerCase().startsWith(`${oldSchema.toLowerCase()}.`)) {
          config.tableName = `${newSchema}.${config.tableName.slice(oldSchema.length + 1)}`;
          changed = true;
        }
        if (changed) {
          await sqlRun(db, 'UPDATE node_configs SET config_json=?, updated_at=? WHERE node_name=?', [JSON.stringify(config), new Date().toISOString(), row.node_name]);
        }
      } catch {
        // Ignore malformed config JSON
      }
    }
  } finally {
    await closeSqlite(db);
  }
}
async function moveWorkflowDatabaseFile(from: string, to: string): Promise<void> {
  if (from === to) return;
  if (await exists(from)) {
    const db = await openSqlite(from);
    try {
      await sqlExec(db, 'PRAGMA wal_checkpoint(TRUNCATE); PRAGMA journal_mode=DELETE;');
    } catch {
      // Continue with file move even if WAL truncation was skipped
    } finally {
      await closeSqlite(db);
    }
  }
  await removeWithRetry(`${from}-wal`);
  await removeWithRetry(`${from}-shm`);
  if (await exists(to)) {
    await removeWithRetry(to);
    await removeWithRetry(`${to}-wal`);
    await removeWithRetry(`${to}-shm`);
  }
  await renameWithRetry(from, to);
  const moved = await openSqlite(to);
  try {
    await sqlExec(moved, 'PRAGMA journal_mode=WAL;');
  } finally {
    await closeSqlite(moved);
  }
}
async function cleanupOrphanedFiles(catalogPath: string, workflows: WorkflowConnection[]): Promise<void> {
  const dir = workflowDirectory(catalogPath);
  if (!await exists(dir)) return;
  const validFiles = new Set<string>(['migration.json']);
  for (const workflow of workflows) {
    validFiles.add(workflow.database_file);
    validFiles.add(`${workflow.database_file}-wal`);
    validFiles.add(`${workflow.database_file}-shm`);
  }
  const entries = await readdir(dir).catch(() => [] as string[]);
  for (const entry of entries) {
    if (!validFiles.has(entry) && (entry.endsWith('.db') || entry.endsWith('.db-wal') || entry.endsWith('.db-shm'))) {
      await removeWithRetry(path.join(dir, entry));
    }
  }
}
export async function reconcileCatalog(catalogPath: string): Promise<void> {
  if (!await exists(catalogPath)) return;
  const db = await openSqlite(catalogPath);
  try {
    if (!await isCatalog(db)) return;
    const workflows = await sqlAll<WorkflowConnection>(db, 'SELECT id,name,schema_name,database_file,created_at,updated_at FROM workflows ORDER BY created_at,id');
    const assignedSchemas: string[] = [];
    const validWorkflows: WorkflowConnection[] = [];
    const schemaUpdates: Array<{ oldSchema: string; newSchema: string }> = [];
    for (const workflow of workflows) {
      if (workflow.id === 'main') {
        assignedSchemas.push(workflow.schema_name);
        validWorkflows.push(workflow);
        continue;
      }
      const expectedSchema = workflowSchemaName(workflow.name, workflow.id, assignedSchemas);
      const expectedFile = `${expectedSchema}.db`;
      const currentPath = path.join(workflowDirectory(catalogPath), workflow.database_file);
      const expectedPath = path.join(workflowDirectory(catalogPath), expectedFile);
      if (workflow.schema_name !== expectedSchema || workflow.database_file !== expectedFile) {
        if (await exists(currentPath)) {
          await moveWorkflowDatabaseFile(currentPath, expectedPath);
        }
        if (await exists(expectedPath)) {
          const oldSchema = workflow.schema_name;
          workflow.schema_name = expectedSchema;
          workflow.database_file = expectedFile;
          await sqlRun(db, 'UPDATE workflows SET schema_name=?, database_file=? WHERE id=?', [expectedSchema, expectedFile, workflow.id]);
          schemaUpdates.push({ oldSchema, newSchema: expectedSchema });
        }
      }
      const resolvedPath = path.join(workflowDirectory(catalogPath), workflow.database_file);
      if (await exists(resolvedPath)) {
        assignedSchemas.push(workflow.schema_name);
        validWorkflows.push(workflow);
      } else {
        await sqlRun(db, 'DELETE FROM workflows WHERE id=?', [workflow.id]);
      }
    }
    const active = await sqlAll<{ value: string }>(db, "SELECT value FROM settings WHERE key='workspace:active'");
    const activeId = active[0]?.value;
    if (!activeId || !validWorkflows.some(workflow => workflow.id === activeId)) {
      await sqlRun(db, "INSERT INTO settings (key,value) VALUES ('workspace:active','main') ON CONFLICT(key) DO UPDATE SET value=excluded.value");
    }
    for (const update of schemaUpdates) {
      for (const workflow of validWorkflows) {
        await rewriteSchemaReferencesInFile(workflowFile(catalogPath, workflow), update.oldSchema, update.newSchema);
      }
    }
    await cleanupOrphanedFiles(catalogPath, validWorkflows);
  } finally {
    await closeSqlite(db);
  }
}
async function isCatalog(db: sqlite3.Database): Promise<boolean> {
  return (await sqlAll(db, "SELECT name FROM sqlite_schema WHERE name='matrix_catalog'")).length > 0;
}
export async function readCatalog(catalogPath: string): Promise<WorkflowCatalog> {
  const db = await openSqlite(catalogPath, true);
  try {
    if (!await isCatalog(db)) throw new Error('This database needs the attached-workflow migration. Open it with WorkflowDatabase before querying.');
    const version = await sqlAll<{ version: number }>(db, 'SELECT version FROM matrix_catalog');
    if (version.length !== 1 || version[0].version !== 1) throw new Error('Unsupported workflow catalog version.');
    const workflows = await sqlAll<WorkflowConnection>(db, 'SELECT id,name,schema_name,database_file,created_at,updated_at FROM workflows ORDER BY created_at,id');
    const active = await sqlAll<{ value: string }>(db, "SELECT value FROM settings WHERE key='workspace:active'");
    const activeId = active[0]?.value;
    if (!activeId || !workflows.some(workflow => workflow.id === activeId)) throw new Error('The active workflow is missing from the database catalog.');
    if (!workflows.some(workflow => workflow.id === 'main')) throw new Error('The shared Main workflow database is missing from the catalog.');
    if (workflows.length > 10) throw new Error('This SQLite build supports at most 10 attached workflow databases.');
    for (const workflow of workflows) await access(workflowFile(catalogPath, workflow));
    return { activeId, workflows };
  } finally { await closeSqlite(db); }
}

export async function attachWorkflow(db: sqlite3.Database, catalogPath: string, workflow: WorkflowConnection, readonly: boolean): Promise<void> {
  const file = workflowFile(catalogPath, workflow);
  await access(file);
  const uri = pathToFileURL(file);
  uri.searchParams.set('mode', readonly ? 'ro' : 'rw');
  await sqlRun(db, `ATTACH DATABASE ? AS ${quoteIdentifier(workflow.schema_name)}`, [uri.href]);
}
export async function openWorkflowConnection(catalogPath: string, selectedId?: string) {
  const catalog = await readCatalog(catalogPath);
  const active = catalog.workflows.find(workflow => workflow.id === (selectedId ?? catalog.activeId));
  if (!active) throw new Error('Workflow not found.');
  const db = await openSqlite(workflowFile(catalogPath, active));
  try {
    await sqlExec(db, `
      PRAGMA foreign_keys=ON;
      CREATE TABLE IF NOT EXISTS workflow_options (
        key TEXT PRIMARY KEY,
        value_json TEXT NOT NULL,
        updated_at TEXT NOT NULL
      );
    `);
    await sqlRun(db, 'ATTACH DATABASE ? AS catalog', [catalogPath]);
    // Do not attach the primary file twice: BEGIN IMMEDIATE would try to lock it twice.
    for (const workflow of catalog.workflows) if (workflow.id !== active.id) await attachWorkflow(db, catalogPath, workflow, false);
    return { db, active, catalog };
  } catch (error) { await closeSqlite(db); throw error; }
}

async function createCatalog(file: string, workflows: WorkflowConnection[], settings: Array<{ key: string; value: string }>, activeId: string, backup: string | null): Promise<void> {
  const db = await openSqlite(file);
  try {
    await sqlExec(db, `
      CREATE TABLE matrix_catalog (version INTEGER NOT NULL, migrated_at TEXT NOT NULL, backup_file TEXT);
      CREATE TABLE workflows (id TEXT PRIMARY KEY, name TEXT NOT NULL, schema_name TEXT NOT NULL UNIQUE,
        database_file TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
      CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT);
    `);
    await sqlRun(db, 'INSERT INTO matrix_catalog VALUES (1,?,?)', [new Date().toISOString(), backup]);
    for (const workflow of workflows) await sqlRun(db, 'INSERT INTO workflows VALUES (?,?,?,?,?,?)',
      [workflow.id, workflow.name, workflow.schema_name, workflow.database_file, workflow.created_at, workflow.updated_at]);
    for (const setting of settings.filter(setting => !isWorkflowSetting(setting.key))) {
      await sqlRun(db, 'INSERT INTO settings VALUES (?,?)', [setting.key, setting.value]);
    }
    await sqlRun(db, "INSERT INTO settings VALUES ('workspace:active',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", [activeId]);
    const expectedSettings = new Map(settings.filter(setting => !isWorkflowSetting(setting.key)).map(setting => [setting.key, setting.value]));
    expectedSettings.set('workspace:active', activeId);
    const storedSettings = await sqlAll<{ key: string; value: string }>(db, 'SELECT key,value FROM settings');
    if (storedSettings.length !== expectedSettings.size || storedSettings.some(setting => expectedSettings.get(setting.key) !== setting.value)) {
      throw new Error('Global settings verification failed during migration.');
    }
  } finally { await closeSqlite(db); }
}

async function installSchema(file: string, objects: SchemaObject[], include: (object: SchemaObject) => boolean): Promise<void> {
  const db = await openSqlite(file);
  try {
    await sqlExec(db, 'PRAGMA journal_mode=WAL;');
    for (const object of objects.filter(object => object.type === 'table' && include(object))) await sqlExec(db, object.sql);
    for (const object of objects.filter(object => object.type === 'index' && include(object))) await sqlExec(db, object.sql);
  } finally { await closeSqlite(db); }
}
async function restoreEditor(db: sqlite3.Database, state: StoredEditorState): Promise<void> {
  if (state.graph !== undefined) await sqlRun(db, "INSERT INTO sync_state VALUES ('workflow:graph:v1',?)", [JSON.stringify(state.graph)]);
  await sqlRun(db, "INSERT INTO sync_state VALUES ('workflow:edit-cursor',?)", [state.cursor ?? '0']);
  for (const [id, config] of Object.entries(state.configs)) await sqlRun(db, 'INSERT INTO node_configs VALUES (?,?,?)', [id, JSON.stringify(config), new Date().toISOString()]);
  for (const [id, position] of Object.entries(state.positions)) await sqlRun(db, 'INSERT INTO node_positions VALUES (?,?,?)', [id, position.x, position.y]);
  for (const edit of state.edits) await sqlRun(db, 'INSERT INTO workflow_edits VALUES (?,?,?,?,?)', [edit.id, edit.label, edit.before_json, edit.after_json, edit.created_at]);
  const configs = await sqlAll<{ node_name: string; config_json: string }>(db, 'SELECT node_name,config_json FROM node_configs');
  const positions = await sqlAll<{ node_name: string; x: number; y: number }>(db, 'SELECT node_name,x,y FROM node_positions');
  const edits = await sqlAll<StoredEditorState['edits'][number]>(db, 'SELECT id,label,before_json,after_json,created_at FROM workflow_edits ORDER BY id');
  const graph = await sqlAll<{ value: string }>(db, "SELECT value FROM sync_state WHERE key='workflow:graph:v1'");
  const cursor = await sqlAll<{ value: string }>(db, "SELECT value FROM sync_state WHERE key='workflow:edit-cursor'");
  if (configs.length !== Object.keys(state.configs).length || configs.some(row => row.config_json !== JSON.stringify(state.configs[row.node_name]))
    || positions.length !== Object.keys(state.positions).length || positions.some(row => row.x !== state.positions[row.node_name]?.x || row.y !== state.positions[row.node_name]?.y)
    || !isDeepStrictEqual(edits, [...state.edits].sort((a, b) => a.id - b.id))
    || graph[0]?.value !== JSON.stringify(state.graph) || cursor[0]?.value !== (state.cursor ?? '0')) {
    throw new Error('Restored workflow editor state did not match its saved snapshot.');
  }
}
async function copyVerified(db: sqlite3.Database, table: string, selection: string, parameters: unknown[] = []): Promise<number> {
  const destination = qualifiedIdentifier('migration_target', table);
  await sqlRun(db, `INSERT INTO ${destination} ${selection}`, parameters);
  const expected = (await sqlAll<{ n: number }>(db, `SELECT count(*) AS n FROM (${selection})`, parameters))[0].n;
  const actual = (await sqlAll<{ n: number }>(db, `SELECT count(*) AS n FROM ${destination}`))[0].n;
  const missing = await sqlAll(db, `SELECT 1 FROM (${selection} EXCEPT SELECT * FROM ${destination}) LIMIT 1`, parameters);
  const extra = await sqlAll(db, `SELECT 1 FROM (SELECT * FROM ${destination} EXCEPT ${selection}) LIMIT 1`, parameters);
  if (expected !== actual || missing.length || extra.length) throw new Error(`Migration verification failed for ${table}.`);
  return actual;
}
async function checkDatabase(file: string): Promise<void> {
  const db = await openSqlite(file, true);
  try {
    const integrity = await sqlAll<Record<string, string>>(db, 'PRAGMA integrity_check');
    if (integrity.length !== 1 || Object.values(integrity[0])[0] !== 'ok') throw new Error(`SQLite integrity check failed for ${file}.`);
    const foreignKeys = await sqlAll(db, 'PRAGMA foreign_key_check');
    if (foreignKeys.length) throw new Error(`Foreign-key validation failed for ${file}: ${JSON.stringify(foreignKeys.slice(0, 5))}`);
  } finally { await closeSqlite(db); }
}

export async function ensureWorkflowLayout(catalogPath: string, initializeLegacy: (file: string) => Promise<void>): Promise<void> {
  catalogPath = path.resolve(catalogPath);
  let job = layoutJobs.get(catalogPath);
  if (!job) {
    job = (async () => {
      if (await exists(catalogPath)) {
        const db = await openSqlite(catalogPath, true);
        let catalogReady = false;
        try { catalogReady = await isCatalog(db); }
        finally { await closeSqlite(db); }
        if (catalogReady) {
          await reconcileCatalog(catalogPath);
          await readCatalog(catalogPath);
          return;
        }
      }
      const lock = `${catalogPath}.migration-lock`;
      await writeFile(lock, String(process.pid), { flag: 'wx' });
      try {
        const hadData = await exists(catalogPath) && (await stat(catalogPath)).size > 0;
        await initializeLegacy(catalogPath);
        await migrateLegacy(catalogPath, hadData);
      } finally { await rm(lock); }
    })();
    layoutJobs.set(catalogPath, job);
    job.catch(() => { layoutJobs.delete(catalogPath); });
  }
  await job;
}

async function migrateLegacy(catalogPath: string, backupRequired: boolean): Promise<void> {
  const source = await openSqlite(catalogPath);
  const suffix = randomUUID();
  const stagedDirectory = `${workflowDirectory(catalogPath)}.migrating-${suffix}`;
  const stagedCatalog = `${catalogPath}.migrating-${suffix}`;
  const backup = backupRequired ? `${catalogPath}.before-attachments-${suffix}.bak` : null;
  const counts: Array<{ workflow: string; table: string; rows: number }> = [];
  let sourceClosed = false;
  try {
    await sqlExec(source, 'PRAGMA wal_checkpoint(TRUNCATE);');
    if (backup) await sqlRun(source, 'VACUUM INTO ?', [backup]);
    const objects = await sqlAll<SchemaObject>(source, "SELECT type,name,tbl_name,sql FROM sqlite_schema WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY rowid");
    const tables = objects.filter(object => object.type === 'table' && object.name !== 'workflows');
    const settings = await sqlAll<{ key: string; value: string }>(source, 'SELECT key,value FROM sync_state');
    const activeId = settings.find(setting => setting.key === 'workspace:active')?.value ?? 'main';
    const legacy = await sqlAll<{ id: string; name: string; state_json: string | null; created_at: string; updated_at: string }>(source, 'SELECT * FROM workflows ORDER BY created_at,id');
    if (!legacy.some(workflow => workflow.id === 'main')) legacy.unshift({ id: 'main', name: 'Main workflow', state_json: null, created_at: new Date().toISOString(), updated_at: new Date().toISOString() });
    if (legacy.length > 10) throw new Error('Migration requires at most 10 workflows for this SQLite build.');
    if (!legacy.some(workflow => workflow.id === activeId)) throw new Error('The legacy active workflow is missing.');
    const unknownOwners = await sqlAll(source, `SELECT DISTINCT workflow_id FROM workflow_runs WHERE workflow_id NOT IN (${legacy.map(() => '?').join(',')})`, legacy.map(workflow => workflow.id));
    if (unknownOwners.length) throw new Error('Some legacy runs have no owning workflow. Migration was not applied.');
    const workflows: WorkflowConnection[] = [];
    for (const workflow of legacy) {
      const schema = workflowSchemaName(workflow.name, workflow.id, workflows.map(item => item.schema_name));
      workflows.push({ id: workflow.id, name: workflow.name, schema_name: schema, database_file: `${schema}.db`, created_at: workflow.created_at, updated_at: workflow.updated_at });
    }
    if (await exists(workflowDirectory(catalogPath))) throw new Error('The workflow database directory already exists. Review it before retrying migration.');
    await mkdir(stagedDirectory);
    for (const workflow of workflows) {
      const targetFile = path.join(stagedDirectory, workflow.database_file);
      const include = (object: SchemaObject) => object.tbl_name !== 'workflows' && (workflow.id === 'main' || localTables.has(object.tbl_name));
      await installSchema(targetFile, objects, include);
      await sqlRun(source, 'ATTACH DATABASE ? AS migration_target', [targetFile]);
      let transaction = false;
      try {
        await sqlExec(source, 'BEGIN');
        transaction = true;
        for (const table of tables.filter(include)) {
          if (editorTables.has(table.name)) continue;
          let condition = '';
          let parameters: unknown[] = [];
          if (table.name === 'workflow_runs') { condition = ' WHERE workflow_id=?'; parameters = [workflow.id]; }
          else if (runTables.has(table.name)) { condition = ' WHERE run_id IN (SELECT id FROM main.workflow_runs WHERE workflow_id=?)'; parameters = [workflow.id]; }
          else if (documentTables.has(table.name)) { condition = ' WHERE document_id IN (SELECT id FROM main.json_documents WHERE run_id IN (SELECT id FROM main.workflow_runs WHERE workflow_id=?))'; parameters = [workflow.id]; }
          const selection = `SELECT * FROM ${qualifiedIdentifier('main', table.name)}${condition}`;
          const actual = await copyVerified(source, table.name, selection, parameters);
          counts.push({ workflow: workflow.schema_name, table: table.name, rows: actual });
        }
        if (workflow.id === activeId) {
          for (const name of ['node_configs', 'node_positions', 'workflow_edits', 'sync_state']) {
            const condition = name === 'sync_state' ? " WHERE substr(key,1,9)='workflow:' OR substr(key,1,11)='wiql-count:'" : '';
            const rows = await copyVerified(source, name, `SELECT * FROM ${qualifiedIdentifier('main', name)}${condition}`);
            counts.push({ workflow: workflow.schema_name, table: name, rows });
          }
        }
        await sqlExec(source, `DELETE FROM migration_target.sqlite_sequence;
          INSERT INTO migration_target.sqlite_sequence SELECT s.name,s.seq FROM main.sqlite_sequence s
          JOIN migration_target.sqlite_schema t ON t.name=s.name WHERE t.type='table';`);
        await sqlExec(source, 'COMMIT');
        transaction = false;
      } catch (error) { if (transaction) await sqlExec(source, 'ROLLBACK'); throw error; }
      finally { await sqlExec(source, 'DETACH DATABASE migration_target'); }
      const target = await openSqlite(targetFile);
      try {
        if (workflow.id !== activeId) {
          const saved = legacy.find(item => item.id === workflow.id)?.state_json;
          if (!saved) throw new Error(`Missing saved editor state for ${workflow.name}.`);
          await restoreEditor(target, JSON.parse(saved) as StoredEditorState);
        }
        for (const object of objects.filter(object => ['view', 'trigger'].includes(object.type) && include(object))) await sqlExec(target, object.sql);
      } finally { await closeSqlite(target); }
      await checkDatabase(targetFile);
    }
    for (const table of tables.filter(table => !editorTables.has(table.name))) {
      const sourceCount = (await sqlAll<{ n: number }>(source, `SELECT count(*) AS n FROM ${quoteIdentifier(table.name)}`))[0].n;
      if (counts.filter(row => row.table === table.name).reduce((sum, row) => sum + row.rows, 0) !== sourceCount) throw new Error(`Some rows in ${table.name} could not be assigned to a workflow.`);
    }
    await createCatalog(stagedCatalog, workflows, settings, activeId, backup);
    await checkDatabase(stagedCatalog);
    await sqlExec(source, 'PRAGMA wal_checkpoint(TRUNCATE);');
    await closeSqlite(source); sourceClosed = true;
    await writeFile(path.join(stagedDirectory, 'migration.json'), JSON.stringify({ version: 1, source: catalogPath, backup, migratedAt: new Date().toISOString(), activeId, workflows, counts }, null, 2));
    await renameWithRetry(stagedDirectory, workflowDirectory(catalogPath));
    try { await renameWithRetry(stagedCatalog, catalogPath); }
    catch (error) {
      try { await renameWithRetry(workflowDirectory(catalogPath), stagedDirectory); }
      catch (rollbackError) { throw new AggregateError([error, rollbackError], `Migration commit failed. Preserve the source and backup; inspect ${workflowDirectory(catalogPath)} before retrying.`); }
      throw error;
    }
  } finally { if (!sourceClosed) await closeSqlite(source); }
}

export async function registerWorkflow(catalogPath: string, id: string, name: string, state: StoredEditorState): Promise<void> {
  const registry = await openSqlite(catalogPath);
  let createdFile: string | undefined;
  let transaction = false;
  try {
    await sqlExec(registry, 'BEGIN IMMEDIATE');
    transaction = true;
    const catalog = await readCatalog(catalogPath);
    if (catalog.workflows.length >= 10) throw new Error('This SQLite build supports at most 10 attached workflow databases.');
    const now = new Date().toISOString();
    const schema = workflowSchemaName(name, id, catalog.workflows.map(workflow => workflow.schema_name));
    const workflow: WorkflowConnection = { id, name, schema_name: schema, database_file: `${schema}.db`, created_at: now, updated_at: now };
    const template = await openSqlite(workflowFile(catalogPath, catalog.workflows.find(workflow => workflow.id === 'main')!), true);
    let objects: SchemaObject[];
    try { objects = await sqlAll<SchemaObject>(template, "SELECT type,name,tbl_name,sql FROM sqlite_schema WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY rowid"); }
    finally { await closeSqlite(template); }
    const file = workflowFile(catalogPath, workflow);
    await writeFile(file, '', { flag: 'wx' });
    createdFile = file;
    await installSchema(file, objects, object => localTables.has(object.tbl_name));
    const target = await openSqlite(file);
    try { await restoreEditor(target, state); }
    finally { await closeSqlite(target); }
    await sqlRun(registry, 'INSERT INTO workflows VALUES (?,?,?,?,?,?)', [id, name, schema, workflow.database_file, now, now]);
    await sqlExec(registry, 'COMMIT');
    transaction = false;
  } catch (error) {
    if (transaction) await sqlExec(registry, 'ROLLBACK');
    if (createdFile) await rm(createdFile);
    throw error;
  }
  finally { await closeSqlite(registry); }
}

export async function renameRegisteredWorkflow(catalogPath: string, id: string, newName: string): Promise<WorkflowConnection> {
  await reconcileCatalog(catalogPath);
  const catalog = await readCatalog(catalogPath);
  let target = catalog.workflows.find(workflow => workflow.id === id);
  if (!target && /^[0-9a-f]{8}-[0-9a-f]{4}-/i.test(id) && catalog.activeId !== 'main') {
    target = catalog.workflows.find(workflow => workflow.id === catalog.activeId);
  }
  if (!target) throw new Error('Workflow not found.');
  const otherSchemas = catalog.workflows.filter(workflow => workflow.id !== target!.id).map(workflow => workflow.schema_name);
  const nextSchema = target.id === 'main' ? target.schema_name : workflowSchemaName(newName, target.id, otherSchemas);
  const nextDatabaseFile = `${nextSchema}.db`;
  const oldFile = workflowFile(catalogPath, target);
  const newFile = path.join(workflowDirectory(catalogPath), nextDatabaseFile);
  const oldSchema = target.schema_name;
  const now = new Date().toISOString();
  if (oldFile !== newFile) {
    await moveWorkflowDatabaseFile(oldFile, newFile);
  }
  const registry = await openSqlite(catalogPath);
  try {
    await sqlRun(
      registry,
      'UPDATE workflows SET name=?, schema_name=?, database_file=?, updated_at=? WHERE id=?',
      [newName, nextSchema, nextDatabaseFile, now, target.id]
    );
  } catch (error) {
    if (oldFile !== newFile && await exists(newFile) && !await exists(oldFile)) {
      await moveWorkflowDatabaseFile(newFile, oldFile).catch(() => undefined);
    }
    throw error;
  } finally {
    await closeSqlite(registry);
  }
  if (oldSchema !== nextSchema) {
    for (const workflow of catalog.workflows) {
      const file = workflow.id === target.id ? newFile : workflowFile(catalogPath, workflow);
      await rewriteSchemaReferencesInFile(file, oldSchema, nextSchema);
    }
  }
  return {
    ...target,
    name: newName,
    schema_name: nextSchema,
    database_file: nextDatabaseFile,
    updated_at: now,
  };
}

export async function unregisterWorkflow(catalogPath: string, id: string): Promise<string> {
  if (id === 'main') throw new Error('The shared Main workflow cannot be deleted.');
  await reconcileCatalog(catalogPath);
  const catalog = await readCatalog(catalogPath);
  let target = catalog.workflows.find(workflow => workflow.id === id);
  if (!target && /^[0-9a-f]{8}-[0-9a-f]{4}-/i.test(id)) {
    if (catalog.activeId !== 'main') {
      target = catalog.workflows.find(workflow => workflow.id === catalog.activeId);
    } else {
      await cleanupOrphanedFiles(catalogPath, catalog.workflows);
      return 'main';
    }
  }
  if (!target) throw new Error('Workflow not found.');
  const nextActiveId = catalog.activeId === target.id ? 'main' : catalog.activeId;
  const registry = await openSqlite(catalogPath);
  let transaction = false;
  try {
    await sqlExec(registry, 'BEGIN IMMEDIATE');
    transaction = true;
    await sqlRun(registry, 'DELETE FROM workflows WHERE id=?', [target.id]);
    await sqlRun(registry, "INSERT INTO settings (key,value) VALUES ('workspace:active',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", [nextActiveId]);
    await sqlExec(registry, 'COMMIT');
    transaction = false;
  } catch (error) {
    if (transaction) await sqlExec(registry, 'ROLLBACK');
    throw error;
  } finally {
    await closeSqlite(registry);
  }
  const file = workflowFile(catalogPath, target);
  await removeWithRetry(file);
  await removeWithRetry(`${file}-wal`);
  await removeWithRetry(`${file}-shm`);
  await cleanupOrphanedFiles(catalogPath, catalog.workflows.filter(workflow => workflow.id !== target!.id));
  return nextActiveId;
}
