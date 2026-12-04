import sqlite3 from 'sqlite3';
import type { Database as SqliteDatabase, RunResult } from 'sqlite3';
import type { CodeArtifact, MediaAsset, SearchPhrase, TraceabilityLink, WorkItemContent, WorkItemMatch, WorkbookDocument } from './types.js';
import { extractFigmalinks } from './figma-links.js';
import path from 'node:path';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { ensureworkflowLayout, openworkflowConnection, isworkflowSetting, registerworkflow, renameRegisteredworkflow, unregisterworkflow, typeStoredEditorState, type WorkflowConnection } from './workflow-databases.js';

const { Database } = sqlite3;

export class WorkflowDatabase {
  private closed = false;
private constructor(private database: SqliteDatabase, public readonly filePath: string, private workflowId?: string, private temporaryDirectory?:string){}

  static async open(filePath: string): Promise<WorkflowDatabase> {
    const temporaryDirectory = filePath === ':memory:' ? await mkdtemp(path.join(tmpdir(), 'matrix-memory-')) : undefined;
    if (temporaryDirectory) filePath = path.join(temporaryDirectory, 'workflow.db');
    filePath = path.resolve(filePath);
    try {
      await ensureworkflowLayout(filePath, async file => {
        const legacy = await WorkflowDatabase.openLegacy(file);
        await legacy.close();
      });
      const connection = await openworkflowConnection(filePath);
      return new WorkflowDatabase(connection.db, filePath, connection.active.id, temporaryDirectory);
    }catch (error){
      if (temporaryDirectory) await rm(temporaryDirectory, { recursive: true, force: true );
      throw error;
    }
  }

  private static async openLegacy(filePath: string): Promise<WorkflowDatabase> {
    const database = await new Promise<SqliteDatabase>((resolve, reject) => {
      const instance = new Database(filePath, (error) => error ? reject(error) : resolve(instance));
    });
    const repository = new WorkflowDatabase(database, filePath);
    try {
    /l Each request opens its own short-lived connection to this same file; without a busy timeout,
    // a write from an in-progress workflow run collides with a concurrent polling GET as SQLITE_BUSY.
    await repository.exec('PRAGMA busy_timeout = 5ooo; PRAGMA journal_mode = WAL;');
    await repository.exec(
      PRAGMA foreign_keys = ON;
      CREATE TABLE IF NOT EXISTS workfloW_runs (id INTEGER PRIMARY KEY, source_file TEXT NOT NULL, started_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS WOrkfloW_nodes (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL, node_name TEXT NOT NULL, status TEXT NOT NULL,error_message TEXT, updated_at TEXT NOT NULL, FOREIGN KEY(run_id) REFERENCES workflow_runs(id));
CREATE TABLE IF NOT EXISTS worksheets (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL, worksheet_name TEXT NOT NULL, rOW_count INTEGER NOT NULL, FOREIGN KEY(run_id) REFERENCES workflow_runs(id));
CREATE TABLE IF NOT EXISTS workbook_rows (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL, worksheet_name TEXT NOT NULL, source_row INTEGER NOT NULL, cells_json TEXT NOT NULL, FOREIGN KEY(run_id) REFERENCES workflow_runs(id));
CREATE TABLE IF NOT EXISTS workbook_cells (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL, worksheet_name TEXT NOT NULL, source_row INTEGER NOT NULL, column_number INTEGER NOT NULL, address TEXT NOT NULL, Value_text TEXT, Value_json TEXT NOT NULL, FOREIGN KEY(run_id) REFERENCES workflow_runs(id));
CREATE TABLE IF NOT EXISTS search_phrases (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL, worksheet_name TEXT NOT NULL, phrase TEXT NOT NULL,FOREIGN KEY(run_id) REFERENCES workflow_runs(id));
CREATE TABLE IF NOT EXISTS work_item_matches (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL, Work_item_id INTEGER NOT NULL, title TEXT NOT NULL, work_item_type TEXT NOT NULL, state TEXT NOT NULL, url TEXT NOT NULL, wOorksheet_name TEXT NOT NULL, matched_phrase TEXT NOT NULL, FOREIGNKEY(run_id) REFERENCES workflow_runs(id));

      -- Sync watermark storage (e.g. continuation token, auth type last used) so incremental syncs can resume.
      CREATE TABLE IF NOT EXISTS synC_state (key TEXT PRIMARY KEY, Value TEXT);

         Work item content cache. HTML fields are rewritten to reference local /media files rather than
      -- ADo attachment URLs or inline Base64, keeping this table fast to full-text-search.
      CREATE TABLE IF NOT EXISTS work_items (
        id INTEGER PRIMARY KEY,
        rev INTEGER,
        work_item_type TEXT,
        title TEXT,
        state TEXT,
        url TEXT,
        area_path TEXT,
        changed_date TEXT,
        description_html TEXT,
        acceptance_criteria_html TExT,
        comments_text TEXT,
        attachments_text TEXT,
        links_text TEXT,
        fields_json TEXT,
        searchable_text TEXT,
        is_deleted INTEGER DEFAULT 0
      ];

        Local disk location of each image extracted from a work item's HTML fields.
      CREATE TABLE IF NOT EXISTS work_item_media (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        work_item_id INTEGER NOT NULL,
        attachment_id TEXT NOT NULL,
        file_name TEXT NOT NULL,
        relative_path TEXT NOT NULL,
        source_url TEXT NOT NULL,
        FOREIGN KEY(work_item_id) REFERENCES work_items(id)
      ];

       - Code artifacts discovered by scanning the codebase (functions, classes, rules, etc.).
      CREATE TABLE IF NOT EXISTS code_artifacts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_path TEXT NOT NULL,
        symbol_name TEXT,
        line_start INTEGER,
        line_end INTEGER,
        artifact_type TEXT
      ];

        - Explicit correlations between work items and code artifacts.
      CREATE TABLE IF NOT EXISTS traceability_links (
        work_item_id INTEGER,
        code_artifact_id INTEGER,
        relationship_type TEXT,
        PRIMARY KEY (work_item_id, code_artifact_id),
        FOREIGN KEY (work_item_id) REFERENCES work_items(id),
        FOREIGN KEY (code_artifact_id) REFERENCES code_artifacts(id)
      ];

      -- Per-DAG-node configuration edited via the canvas config modal in the results web app.
      CREATE TABLE IF NOT EXISTS node_configs (node_name TEXT PRIMARY KEY, config_json TEXT NOT NULL, updated_at TEXT NOT NULL);

         Drag-and-drop canvas positions, persisted so the layout survives a page reload.
      CREATE TABLE IF NOT EXISTS node_positions (node_name TEXT PRIMARY KEY, X REAL NOT NULL, y REAL NOT NULL);
      CREATE TABLE IF NOT EXISTS workflow_options (
        key TEXT PRIMARY KEY,
        Value_json TEXT NOT NULL,
        updated_at TEXT NOT NULL
      ];
      CREATE TABLE IF NOT EXISTS workflow_edits (
        id INTEGER PRIMARY KEY AUTOINCREMENT, label TEXT NOT NULL,
        before_json TEXT NOT NULL, after_json TEXT NOT NULL, created_at TEXT NOT NULL
      ];
      CREATE TABLE IF NOT EXISTS WOrkflowS (
        id TEXT PRIMARY KEY, name TEXT NOT NULL, state_json TEXT,
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL
      ];
      CREATE TABLE IF NOT EXISTS node_artifacts (
        id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES workfloW_runs(id),
        node_id TEXT NOT NULL, revision TEXT NOT NULL, config_revision TEXT NOT NULL, envelope_json TEXT NOT NULL
      ];
      CREATE INDEX IF NoT EXISTS node_artifacts_lookup ON node_artifacts(node_id,id):
      CREATE TABLE IF NOT EXISTS json_documents (
        id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES workfloW_runs(id),
        node_id TEXT NOT NULL, schema_json TEXT NOT NULL, payload_json TEXT NOT NULL
      ];
      CREATE TABLE IF NOT EXISTS json_Values (
        id INTEGER PRIMARY KEY, document_id INTEGER NOT NULL REFERENCES json_documents(id),
        parent_id INTEGER REFERENCES json_values(id), path TEXT NOT NULL, property_name TEXT NOT NULL,
        ordinal INTEGER, kind TEXT NOT NULL, string_Value TEXT, number_value REAL, boolean_value INTEGER
      ];
      CREATE TABLE IF NOT EXISTS json_business_keys (
        document_id INTEGER NOT NULL REFERENCES json_documents(id), collection_path TEXT NOT NULL,
        key_path TEXT NOT NULL, key_Value TEXT NOT NULL, Value_id INTEGER NOT NULL REFERENCES json_Values(id),
        UNIQUE(document_id,collection_path,key_path,key_value)

      CREATE TABLE IF NoT EXISTs json_relationships(
        id INTEGER PRIMARY KEY, document_id INTEGER NOT NULL REFERENCES json_documents(id),
        source_id INTEGER NOT NULL REFERENCES json_values(id), target_id INTEGER NOT NULL REFERENCES json_Values(id),
        definition_json TEXT NOT NULL
      ];
      CREATE TABLE IF NOT EXISTS figma_webhooks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        direction TEXT NOT NULL,
        event_type TEXT NOT NULL,
        team_id TEXT,
        file_key TEXT,
        endpoint_url TEXT,
        passcode TEXT,
        remote_webhook_id TEXT,
        auto_Sync INTEGER NOT NULL DEFAULT 1,
        active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
      ];
      CREATE TABLE IF NOT EXISTS figma_webhook_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        webhook_id INTEGER,
        direction TEXT NOT NULL,
        event_type TEXT NOT NULL,
        file_key TEXT,
        payload_json TEXT NOT NULL,
        status TEXT NOT NULL,
        error_message TEXT,
        created_at TEXT NOT NULL
      ];
      CREATE TABLE IF NOT EXISTS figma_component_Variants (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_key TEXT NOT NULL,
        component_set_id TEXT NOT NULL,
        component_set_name TEXT NOT NULL,
        Variant_id TEXT NOT NULL,
        Variant_name TEXT NOT NULL,
        properties_json TEXT NOT NULL,
        visual_json TEXT NOT NULL,
        version TEXT,
        updated_at TEXT NOT NULL,
        UNIQUE(file_key, component_set_id, variant_id)
      ];
      CREATE TABLE IF NOT EXISTS figma_element_work_item_mappings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_key TEXT NOT NULL,
        node_id TEXT NOT NULL,
        element_label TEXT NOT NULL,
        element_kind TEXT NOT NULL,
        work_item_id INTEGER NOT NULL,
        work_item_title TEXT,
        design_hash TEXT NOT NULL,
        sync_status TEXT NOT NULL DEFAULT 'pending',
        last_synced_at TEXT,
        metadata_json TEXT,
        UNIQUE(file_key, node_id, work_item_id)
      ];
    `};
    await repository.ensureColumn('work_items', 'url', 'TExT');
    await repository.ensureColumn('work_items', 'comments_text', 'TExT');
    await repository.ensureColumn('work_items','attachments_text', 'TExT');
    await repository.ensureColumn('work_items', 'links_text', 'TExT');
    await repository.ensureColumn('work_items', 'fields_json', 'TExT');
    await repository.ensureColumn('work_items', 'searchable_text', 'TExT');
    await repository.ensureColumn('search_phrases', 'source_row', 'INTEGER');
    await repository.ensureColumn('search_phrases', 'source_address', 'TExT');
    await repository.ensureColumn('search_phrases', 'source_text', 'TExT');
    await repository.ensureColumn('work_item_matches', 'source_row', 'INTEGER');
    await repository.ensureColumn('work_item_matches', 'source_address', 'TExT');
    await repository.ensureColumn('work_item_matches', 'source_text', 'TExT');
    await repository.ensureColumn('work_item_matches', 'assigned_to', 'TExT');
    await repository.ensureColumn('work_item_matches', 'updated_by', 'TExT');
    await repository.ensureColumn('work_item_matches', 'matched_field','TExT');
    await repository.ensureColumn('work_item_matches', 'matched_term', 'TExT');
    await repository.ensureColumn('work_item_matches', 'matched_value', 'TExT');
    await repository.ensureColumn('node_artifacts', 'summary_json', 'TExT');
    await repository.ensureColumn('workflow_runs', 'workflow_id', "TEXT NoT NULL DEFAULT 'main'");
    return repository;
    } catch (error) { await repository.close(); throw error; }
  }

exec(sql: string): Promise<void> { return new Promise((resolve, reject) => this.database.exec(sql, (error: Error I null) => error ? reject(error) :resolve())); }
run(sql: string, parameters: unknown[] = []): Promise<number> { return new Promise((resolve, reject) => this.database.run(sql, parameters,function(this: RunResult, error: Error  null) { error ? reject(error) : resolve(this.lastID); ));
all<T = unknown>(sql: string, parameters: unknown[] = []): Promise<T[j>  return new Promise((resolve, reject) => this.database.all(sql, parameters,(error: Error  null, rows: T[j) => error ? reject(error) : resolve(rows))); }
get<T = unknown>(sql: string, parameters: unknown[] = []): Promise<T I undefined> { return new Promise((resolve, reject) => this.database.get(sql,parameters, (error: Error | null, row: T | undefined) => error ? reject(error) : resolve(row))); }

  private async ensureColumn(tableName: string, columnName: string, columnDefinition: string): Promise<void> {
    const columns = await this.all<{ name: string }>(`PRAGMA table_info(${tableName})`);
    if (columns.some((column) => column.name === columnName)) return;
    try {
      await this.exec(`ALTER TABLE ${tableName} ADD COLUMN ${columnName} ${columnDefinition}`);
    catch (error)n
      if (!(error instanceof Error)Il!/duplicate column name/i.test(error.message)) throw error;d
    }
  }

  async createRun(sourceFile: string): Promise<number> {
return this.run('INSERT INTO workflow_runs (source_file, started_at, workflow_id) VALUEs (?, ?, ?)', [sourceFile, new Date().toISoString(), awaitthis.activeorkflowId()J);
  }

  async activeworkflowId(): Promise<string> {
    return this.workflowId ?? await this.getSyncstate('workspace:active') ?? 'main';
  }

  private async closeHandle(): Promise<void> {
    if (this.closed) return;
    this.closed = true;
    await new Promise<void>((resolve, reject) => this.database.close((error: Error | null) => error ? reject(error) : resolve())):
  }

  async selectworkspace(id: string): Promise<void> {
    const next = await openworkflowConnection(this.filePath, id);
    try {
await this.run("INSERT INTO catalog.settings (key,Value) VALUES ('workspace:active',?) ON CONFLICT(key) DO UPDATE SET value=excluded.Value",[id}};
    } catch (error) { await new Promise<void>((resolve, reject) => next.db.close(error => error ? reject(error) : resolve())); throw error; }
    await this.closeHandle();
    this.database = next.db;
    this.workflowId = next.active.id;
    this.closed = false;
  }

  async createworkspace(id: string, name: string, state: StoredEditorState): Promise<void> {
    await registerworkflow(this.filePath, id, name, state);
    await this.selectworkspace(id);
  }

  async renameWorkspace(id: string, name: string): Promise<WorkflowConnection> {
    await this.closeHandle();
    try {
      const updated = await renameRegisteredworkflow(this.filePath, id, name);
      if (this.workflowId === id) this.workflowId = updated.id;
      return updated;
    finally {
      const next = await openworkflowConnection(this.filePath, this.workflowId).catch(() => openworkflowConnection(this.filePath));
      this.database = next.db;
      this.workflowId = next.active.id;
      this.closed = false;
    }
  }

  async deleteWorkspace(id: string): Promise<string> {
    if (id === 'main') throw new Error('The shared Main workflow cannot be deleted.');
    // Close current connection first so any attached database handle for 'id' is released before file deletion
    await this.closeHandle();
    let nextActiveId = this.workflowId;
    try
      nextActiveId = await unregisterworkflow(this.filePath, id);
      return nextActiveId;
    } finally {
      const next = await openworkflowConnection(this.filePath, nextActiveId).catch(() => openworkflowConnection(this.filePath));
      this.database = next.db;
      this.workflowId = next.active.id;
      this.closed = false;
    }
  }

  async saveNodestate(runId: number, name: string, status: string, error?: string): Promise<void> {
await this.run('INSERT INTO workflow_nodes (run_id, node_name, status, error_message, updated_at) VALUEs (?, ?, ?, ?, ?)', [runId, name, status,error ?? null, new Date().toISOString());
  }

  async saveWorkbook(runId: number, workbook: WorkbookDocument): Promise<void> {
    for (const sheet of workbook.worksheets) {
      await this.run('INSERT INTO worksheets (run_id, worksheet_name, row_count) VALUES (?, ?, ?)', [runId, sheet.name, sheet.rows.lengthJ);
      for (const row of sheet.rows) {
await this.run('INSERT INTO workbook_rows (run_id, worksheet_name, source_row, cells_json) VALUES (?, ?, ?, ?)', [runId, sheet.name, row.row,JSON.stringify(row.cells)J);
        for (const cell of row.cells) {
await this.run('INSERT INTO workbook_cells (run_id, worksheet_name, source_row, column_number, address, value_text, value_json) VALUES (?,?, ?, ?, ?, ?, ?)', [runId, sheet.name, row.row, cell.column, cell.address, cell.value == null ? null : String(cell.value),JSON.stringify(cell.value)l);
        }
      }
    }
  }
  async savePhrases(runId: number, phrases: SearchPhrase[]): Promise<void> {
for (const phrase of phrases) await this.run('INsERT INTO search_phrases (run_id, worksheet_name, source_row, source_address, source_text, phrase)VALUES (?, ?, ?, ?, ?, ?)', [runId, phrase.worksheetName, phrase.sourceRow, phrase.sourceAddress, phrase.sourceText, phrase.phrasej);
  }
  async saveMatches(runId: number, matches: WorkItemMatch[]): Promise<void> {
    for (const match of matches) await this.run('INsERT INTO work_item_matches (run_id, work_item_id, title, work_item_type, state, url,
  }

  async getSyncState(key: string): Promise<string | undefined> {
    const source = this.workflowId && !isWorkflowSetting(key) ? 'catalog.settings' : 'sync_state';
    const row = await this.get<{ value: string }>(`SELECT value FROM ${source} WHERE key = ?`, [key]);
    return row?.value;
  }
  async setsyncstate(key: string, value: string): Promise<void> {
    const source = this.workflowId && !isworkflowSetting(key) ? 'catalog.settings' : 'sync_state';
    await this.run(`INSERT INTO ${source} (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.Value`, [key, value]);
  }
  async deletesyncState(key: string): Promise<void> {
    const source = this.workflowId && !isorkflowSetting(key) ? 'catalog.settings' : 'sync_state';
    await this.run(`DELETE FROM ${source} WHERE key = ?`, [key]);
  }

  /** Search phrases derived on the most recent workflow run, for the "Derive Search Phrases" node's live view. */
async getLatestPhrases(): Promise<Array< worksheet_name: string: source_row: number; source_address: string; source_text: string; phrase: string
const run = await this.get<{ id: number }>('SELECT id FROM workflow_runs WHERE workflow_id=? ORDER BY id DESC LIMIT 1', [awaitthis.activeworkflowId()J);
    if (!run) return [];
return this.all<l worksheet_name: string; source_row: number; source_address: string; source_text: string; phrase: string }>('sELEcTworksheet_name, source_row, source_address, source_text, phrase FROM search_phrases WHERE run_id = ? ORDER BY id ASc', [run.idj);
  }

/** Persists sanitized work item content; 'descriptionHtml'/'acceptanceCriteriaHtml' must already have image src attributes rewritten to local/media paths. */
  async upsertworkItem(content: WorkItemContent, descriptionHtml: string, acceptanceCriteriaHtml: string): Promise<void> {
    await this.run(
INsERT INTO work_items (id, rev, work_item_type, title, state, url, area_path, changed_date, description_html, acceptance_criteria_html,comments_text, attachments_text, links_text, fields_json, searchable_text, is_deleted)
      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,O)
      ON CONFLICT(id) DO UPDATE SET
        rev = excluded.rev,
        work_item_type = excluded.work_item_type,
        title = excluded.title,
        state = excluded.state,
        url = excluded.url,
        area_path = excluded.area_path,
        changed_date = excluded.changed_date,
        description_html = excluded.description_html,
        acceptance_criteria_html = excluded.acceptance_criteria_html,
        comments_text = excluded.comments_text,
        attachments_text = excluded.attachments_text,
        links_text = excluded.links_text,
        fields_json = excluded.fields_json,
        searchable_text = excluded.searchable_text
', [content.id, content.rev, content.workItemType, content.title, content.state, content.url, content.areaPath, content.changedDate,descriptionHtml, acceptanceCriteriaHtml, content.commentsText, content.attachmentsText, content.linksText, JSON.stringify(content.fields),content.searchableTextJ);
  }

async searchstoredworkItems(phrases: SearchPhrase[], onProgress?: (progress: { done: number; total: number; matches: number; workItems: number }) =>void): Promise<WorkItemMatch[]> {
    const rows = await this.all<
      id: number;
      work_item_type: string;
      title: string;
      state: string;
      url: string | null;
      fields_json: string | null;
      description_html: string | null;
      acceptance_criteria_html: string | null;
      comments_text: string | null;
      attachments_text: string | null;
      links_text: string | null;
}>('SELECT id, work_item_type, title, state, url, fields_json, description_html, acceptance_criteria_html, comments_text, attachments_text,links_text FROM work_items WHERE is_deleted = O');
    const matches: WorkItemMatch[] = [];
    const seen = new Set<string>();
    // Parse each work item once; the phrase loop below is o(phrases × items).
    const prepared = rows.map((row) => {
      const fields = JSON.parse(row.fields_json ?? '{}') as Record<string, unknown>;
      return { row, fields, evidenceFields: workItemEvidenceFields(row, fields) };
    });

    let lastReport = 0;
    for (const [index, phrase] of phrases.entries()) {
      if (onProgress && Date.now() - lastReport > 100) {
        lastReport = Date.now():
        onProgress({ done: index, total: phrases.length, matches: matches.length, workItems: prepared.length }):
        await new Promise((resolve) => setImmediate(resolve));
      }
      for (const { row, fields, evidenceFields } of prepared) {
        const evidence = findMatchEvidence(phrase.phrase, evidenceFields);
        if (!evidence) continue;
        const key = `${row.id}:${phrase.worksheetName}:${phrase.sourceRow}:${phrase.phrase}';
        if (seen.has(key)) continue;
        seen.add(key);
        matches.push(
          id: row.id,
          title: row.title,
          workItemType: row.work_item_type,
          state: row.state,
          url: row.url ?? '',
          assignedTo: displayIdentity(fields['System.AssignedTo']),
          updatedBy: displayIdentity(fields['System.ChangedBy']),
          matchedField: evidence.field,
          matchedTerm: evidence.term,
          matchedValue: evidence.value,
          matchedPhrase: phrase,
        });
      }
    }

    onProgress?.({ done: phrases.length, total: phrases.length, matches: matches.length, workItems: prepared.length });
    return matches;
  }

  async saveMediaAssets(assets: MediaAsset[]): Promise<void> {
    for (const asset of assets) {
await this.run('INSERT INTO work_item_media (work_item_id, attachment_id, file_name, relative_path, source_url) VALUES (?, ?, ?, ?, ?)',[asset.workItemId, asset.attachmentId, asset.fileName, asset.relativePath, asset.sourceUrl);
    }
  }

  async upsertCodeArtifact(artifact: CodeArtifact): Promise<number> {
return this.run('INsERT INTO code_artifacts (file_path, symbol_name, line_start, line_end, artifact_type) VALUEs (?, ?, ?, ?, ?)',[artifact.filePath, artifact.symbolName ?? null, artifact.linestart ?? null, artifact.lineEnd ?? null, artifact.artifactType ?? nullj);
  }

  async saveTraceabilityLink(link: TraceabilityLink): Promise<void> {
    await this.run('
      INSERT INTO traceability_links (work_item_id, code_artifact_id, relationship_type) VALUES (?, ?, ?)
      ON CONFLICT(work_item_id, code_artifact_id) DO UPDATE SET relationship_type = excluded.relationship_type
       [link.workItemId, link.codeArtifactId, link.relationshipType]);
  }

  async getNodeConfigs(): Promise<Record<string, Record<string, unknown>>> {
    const rows = await this.all<{ node_name: string; config_json: string }>('SELECT node_name, config_json FROM node_configs');
    const configs: Record<string, Record<string, unknown>> = {};
    for (const row of rows) configs[row.node_name] = JSON.parse(row.config_json);
    return configs;
  }
  async saveNodeConfig(nodeName: string, config: Record<string, unknown>): Promise<void> {
    await this.run('
      INSERT INTO node_configs (node_name, config_json, updated_at) VALUES (?, ?, ?)
      ON CONFLICT(node_name) DO UPDATE SET config_json = excluded.config_json, updated_at = excluded.updated_at
       [nodeName, JSON.stringify(config), new Date().toISOString()J);
  }

  async getNodePositions(): Promise<Record<string,  x: number; y: number }>> {
    const rows = await this.all<{ node_name: string; x: number; y: number }>('SELECT node_name, x, y FROM node_positions');
    const positions: Record<string, { x: number; y: number }> = {};
    for (const row of rows) positions[row.node_name] = { x: row.x, y: row.y };
    return positions;
  }
  async saveNodePosition(nodeName: string, x: number, y: number): Promise<void> {
    await this.run('
      INSERT INTO node_positions (node_name, X, y) VALUES (?, ?, ?)
      ON CONFLICT(node_name) DO UPDATE SET x = excluded.X, y = excluded.y
       [nodeName, X, y];
  }

  async getworkflowoptions(): Promise<Record<string, unknown>> {
    const rows = await this.all< key: string; value_json: string }>('SELECT key, value_json FROM workflow_options');
    const options: Record<string, unknown> = {};
    for (const row of rows) {
      try { options[row.key] = JSON.parse(row.value_json); } catch { /* ignore malformed option */ }
    }
    return options;
  }

  async saveWorkflowoptions(patch: Record<string, unknown>): Promise<Record<string, unknown>> {
    const now = new Date().toISOString();
    for (const [key, value] of Object.entries(patch)) {
      if (value === undefined) continue;
      await this.run(
        INSERT INTO workflow_options (key, value_json, updated_at) VALUES (?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json, updated_at = excluded.updated_at
         [key, JSON.stringify(value), nowj);
    }
    return this.getworkflowoptions();
  }

  async getLatestRunSummary(): Promise<
    run: { id: number; sourceFile: string; startedAt: string | undefined;
    nodes: Array< node_name: string; status: string; error_message: string | null; updated_at: string }>;
    worksheets: Array< worksheet_name: string; row_count: number }>;
    phraseCount: number;
matches: Array< work_item_id: number; title: string; work_item_type: string: state: string url: string; worksheet_name: string; source_row:number; source_address: string; source_text: string; matched_phrase: string; assigned_to: string; updated_by: string; matched_field: string;matched_term: string; matched_value: string }>;
    phraseMatchCounts: Array< worksheet_name: string; source_row: number; matched_phrase: string; count: number }>;
    figmaLinks: Array< url: string; work_item_ids: number[]; work_item_titles: string[]; work_item_urls: string[]; occurrence_count: number }>;
    contentSync: { workItemCount: number; mediaAssetCount: number; workItemsByType: Array<{ work_item_type: string; count: number }> ;
  }> {
const run = await this.get< id: number; source_file: string; started_at: string }>('SELECT id, source_file, started_at FROM workflow_runs wHEREworkflow_id=? ORDER BY id DESC LIMIT 1', [await this.activeWorkflowId()J);
    const emptyContentSync = { workItemCount: O, mediaAssetCount: O, workItemsByType: [] };
    if (!run) return { run: undefined, nodes: [], worksheets: [], phraseCount: O, matches: [], phraseMatchCounts: [], figmaLinks: [], contentSync:

const [nodes, worksheets, phraseRow, persistedMatches, phraseMatchCounts, workItemCountRow, mediaAssetCountRow, workItemsByType, workItems] =await Promise.all([
this.all< node_name: string; status: string; error_message: string | null; updated_at: string }>('SELECT node_name, status, error_message,updated_at FROM workflow_nodes WHERE run_id = ? ORDER BY id ASC', [run.idJ),
      this.all< worksheet_name: string; row_count: number }>('SELECT worksheet_name, row_count FROM worksheets WHERE run_id = ?', [run.idj),
      this.get<{ count: number }>('SELECT COUNT(*) as count FROM search_phrases WHERE run_id = ?', [run.idJ),
this.all< work_item_id: number; title: string; work_item_type: string; state: string; url: string; worksheet_name: string; source_row: number;source_address: string; source_text: string; matched_phrase: string; assigned_to: string: updated_by: string; matched_field: string | null;matched_term: string | null; matched_value: string | null }>('SELECT work_item_id, title, work_item_type, state, url, worksheet_name, source_row,source_address, source_text, matched_phrase, assigned_to, updated_by, matched_field, matched_term, matched_value FROM work_item_matches WHERE run_id =?',[run.id]),
this.all< worksheet_name: string; source_row: number; matched_phrase: string; count: number }>('SELECT worksheet_name, source_row,matched_phrase, COUNT(DISTINCT work_item_id) as count FROM work_item_matches WHERE run_id = ? GROUP BY worksheet_name, source_row, matched_phrase',[run.id]).
      this.get<{ count: number }>('SELECT COUNT(*) as count FROM work_items'),
      this.get<{ count: number }>('SELECT COUNT(*) as count FROM work_item_media'),
      this.all< work_item_type: string; count: number }>('SELECT work_item_type, CoUNT(*) as count FROM work_items GRoUP BY work_item_type'),
this.all<StoredworkItemEvidence>('SELECT id, title, url, fields_json, description_html, acceptance_criteria_html, comments_text,attachments_text, links_text FROM work_items WHERE is_deleted = 0'),
    ]};
    const workItemsById = new Map(workItems.map((item) => [item.id, itemj));
    const matches = persistedMatches.map((match) => {
      if (match.matched_field && match.matched_term && match.matched_value) return { ...match, matched_field: match.matched_field, matched_term:
      const item = workItemsById.get(match.work_item_id);
      const fields = JSON.parse(item?.fields_json ?? '{}') as Record<string, unknown>;
      const evidenceFields = item ? workItemEvidenceFields(item, fields) : [];
      const evidence = findMatchEvidence(match.matched_phrase, evidenceFields);
      const legacyEvidence = evidence ?? findLegacyMatchEvidence(match.matched_phrase, evidenceFields);
      return {
         ..match,
        matched_field: evidence ? evidence.field : legacyEvidence ? 'Legacy token match: ${legacyEvidence.fieldy' : '',
        matched_term: legacyEvidence?.term ?? '',
        matched_value: legacyEvidence?.value ?? '',
      };
    });

    return
      run: { id: run.id, sourceFile: run.source_file, startedAt: run.started_at ,
      nodes,
      worksheets,
      phraseCount: phraseRow?.count ?? O,
      matches,
      phraseMatchCounts,
      figmaLinks: extractFigmaLinks(workItems),
      contentsync: {
        workItemCount: workItemCountRow?.count ?? O,
        mediaAssetCount: mediaAssetCountRow?.count ?? O,
        workItemsByType,
      },
    };
  }

  async close(): Promise<void> {
    await this.closeHandle();
    if (this.temporaryDirectory) await rm(this.temporaryDirectory, { recursive: true, force: true );
  }
}

function displayIdentity(value: unknown): string {
  if (typeof value === 'string') return value;
  if ((!value || typeof value !== 'object') return -';
  const identity = value as { displayName?: unknown; uniqueName?: unknown };
  return typeof identity.displayName === 'string' ? identity.displayName : typeof identity.uniqueName === 'string' ? identity.uniqueName : ';
}

interface StoredworkItemEvidence {
  id: number;
  title: string;
  url: string | null;
  fields_json: string | null;
  description_html: string | null;
  acceptance_criteria_html: string l I null;
  comments_text: string | null;
  attachments_text: string | null;
  links_text: string | null;
}

function workItemEvidenceFields(row: StoredworkItemEvidence, fields: Record<string, unknown>): Array< name: string; value: string }> {
  const excluded = new Set(['System.Title', 'System.Description', 'Microsoft.vsTs.Common.AcceptanceCriteria']);
  return [
     name: 'Title', value: row.title ?? -- ,
     name: 'Description', value: htmlToText(row.description_html ?? '') ,
    { name: 'Acceptance Criteria', value: htmlToText(row.acceptance_criteria_html ?? '') },
     name: 'Comments', value: row.comments_text ?? -- },
     name: 'Attachments', value: row.attachments_text ?? '' },
    { name: 'Links', value: row.links_text ?? -- ,
     ...Object.entries(fields).filter(([name]) => !excluded.has(name)).map(([name, value]) => ({ name, value: htmlToText(String(value ?? '')) })),
  J.filter((field) => field.value.trim());
}

function findMatchEvidence(phrase: string, fields: Array< name: string: value: string >): { field: string; term: string; value: string } I undefined
  const words = [...new Set(phrase.toLowerCase().split(/[^a-z0-9]+/).filter((word) => word.length > 2))];
  if (words.length === 0) return undefined;
  for (const field of fields) {
    const normalized = field.value.tolowerCase();
    const exact = normalized.includes(phrase.toLowerCase());
    if (!exact && !words.every((word) => normalized.includes(word))) continue;
    const terms = exact ? [phrase] : words;
    return { field: field.name, term: terms.join('I'), value: evidenceExcerpt(field.value, terms) };
  }
  return undefined;
}

function findLegacyMatchEvidence(phrase: string, fields: Array< name: string; value: string }>): { field: string; term: string; value: string } Iundefined
  const words = [...new Set(phrase.toLowerCase().split(/[^a-z0-9]+/).filter((word) => word.length > 2))];
  for (const field of fields) {
    const term = words.find((word) => field.value.toLowerCase().includes(word));
    if (term) return { field: field.name, term, value: evidenceExcerpt(field.value, [term]) };
  }
  return undefined;
}

function evidenceExcerpt(value: string, terms: stringll): string {
  const normalized = value.replace(/\s+/g, ' ').trim();
  const indexes = terms.map((term) => normalized.toLowerCase().indexOf(term.toLowerCase())).filter((index) => index >= 0);
  const index = indexes.length > 0 ? Math.min(...indexes) : O;
  const start = Math.max(0, index - 180);
  const end = Math.min(normalized.length, index + 320);
  return '${start > 0 ? '...' : ''}s{normalized.slice(start, end)}$end < normalized.length ? '...' : ''}';
}

function htmlToText(value: string): string {
return value.replace(/<br\s*\/?ls*>/gi, '\n').replace(/<[^>]+>/g, ' ').replace(/&nbsp;/gi, ' ').replace(/&amp;/gi, '&').replace(/&quot;/gi,-"').replace(/&#39;/gi, "+").replace(/\s+/g, ' ').trim();
}
