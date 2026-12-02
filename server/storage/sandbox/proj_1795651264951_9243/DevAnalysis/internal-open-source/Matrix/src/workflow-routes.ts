import type { Express, Request, Response, NextFunction } from 'express';
import path from 'node:path';
import { WorkflowDatabase } from './database.js';
import { graphDefinitions } from './workflow-definition.js';
import { inferSchema, NODE_TYPES, type DataEnvelope, type WorkflowGraph, type GraphEdge, type GraphNode } from './workflow-model.js';
import { deriveFromData, mapEdgeData, readSelectedWorkbook, upstreamRevisionInput } from './workflow-data.js';
import { dataRevision, envelope, latestArtifact, latestArtifactSummaries, loadGraph, revision, saveGraph } from './workflow-store.js';
import { historyState, moveHistory, fullHistory, restoreToHistory } from './workflow-history.js';
import { renameWorkflow, renameTableNode } from './workflow-rename.js';
import { requireLocalRequest } from './local-request.js';
import { fetchSyncKey } from './workflow-runner.js';
import type { SearchPhrase } from './types.js';
import { createWorkflow, deleteWorkflowById, exportWorkflow, listWorkflows, renameWorkflowById, selectWorkflow, validateWorkflowDocument } from './workflow-workspaces.js';
import { databaseObjects, executeSqliteQuery, nodeDatabaseObjects } from './sqlite-query.js';
import { iterationRows } from './workflow-values.js';
import { executeQueryView, resolveTabDataTableResult } from './query-view.js';
import { executeCartesianExpansion } from './cartesian-expansion.js';
import { readCatalog, workflowFile } from './workflow-databases.js';
import { quoteIdentifier } from './sqlite-identifiers.js';

interface ResolvedOutput { artifact: DataEnvelope; stale: boolean; preview: boolean }
export interface NodeContext {
  inputs: Array<ResolvedOutput & { edge: GraphEdge }>;
  outputs: Array<{ edge: GraphEdge; target: GraphNode }>;
  artifact: (DataEnvelope & { runId: number; configRevision: string }) | null;
  previewArtifact: DataEnvelope | null;
  stale: boolean;
  warnings: string[];
}
export async function resolveNodeContext(database: WorkflowDatabase, graph: WorkflowGraph, configs: Record<string, Record<string, unknown>>, nodeId: string, inputDir: string): Promise<NodeContext> {
  const node = graph.nodes.find((node) => node.id === nodeId);
  if (!node) throw new Error('Node not found.');
  const memo = new Map<string, ResolvedOutput>();
  const warnings: string[] = [];
  const rowMapped = (id: string): boolean => {
    const type = graph.nodes.find(node => node.id === id)?.type;
    return type === 'for-each-row' || (!['export-excel', 'adhoc-query-view', 'tab-data-table-result'].includes(type ?? '') && graph.edges.some(edge => edge.target === id && rowMapped(edge.source)));
  };
  async function resolve(id: string): Promise<ResolvedOutput> {
    const cached = memo.get(id);
    if (cached) return cached;
    const current = graph.nodes.find((candidate) => candidate.id === id)!;
    const config = configs[id] ?? {};
    const saved = await latestArtifact(database, id);
    const configRevision = revision(upstreamRevisionInput(graph, id, configs));
    const inputs: Array<{ nodeId: string; data: unknown; artifact: DataEnvelope; stale: boolean; preview: boolean }> = [];
    for (const edge of graph.edges.filter((edge) => edge.target === id)) {
      const upstream = await resolve(edge.source);
      const source = graph.nodes.find((candidate) => candidate.id === edge.source)!;
      inputs.push({ nodeId: edge.source, ...upstream, data: source.type === 'map-data-splitter' ? (upstream.artifact.data as Record<string, unknown> | null)?.[edge.id] : upstream.artifact.data });
    }
    let data: unknown;
    let preview = true;
    let stale = inputs.some((input) => input.stale);
    if (current.type === 'convert-workbook-to-json') {
      try { data = readSelectedWorkbook(inputDir, '', config); }
      catch (error) {
        // A missing or unreadable source must not blank every downstream form; fall back to the last saved output.
        warnings.push(`${current.label}: ${error instanceof Error ? error.message : String(error)}${saved ? ' Showing the last saved output.' : ''}`);
        data = saved?.data ?? null;
        stale = true;
      }
    } else if (['persist-json', 'map-data-splitter', 'derive-search-phrases', 'query-sqlite', 'adhoc-query-view', 'tab-data-table-result', 'for-each-row', 'cartesian-expansion'].includes(current.type)) {
      try {
        if (current.type === 'persist-json') data = inputs[0]?.data;
        else if (current.type === 'cartesian-expansion') data = executeCartesianExpansion(inputs.map(input => input.data), config);
        else if (current.type === 'query-sqlite') data = await executeSqliteQuery(database.filePath, config);
        else if (current.type === 'adhoc-query-view') data = await executeQueryView(database.filePath, inputs.map(input => input.data), config);
        else if (current.type === 'tab-data-table-result') data = (await resolveTabDataTableResult(database, inputs.map(input => input.data), config, current.label)).table.rows;
        else if (current.type === 'for-each-row') data = iterationRows(inputs[0]?.data, config.tableName);
        else if (current.type === 'map-data-splitter') {
          const streamInput = inputs.find(input => rowMapped(input.nodeId));
          const count = Array.isArray(streamInput?.data) ? streamInput.data.length : 0;
          data = Object.fromEntries(graph.edges.filter(edge => edge.source === id).map(edge => [edge.id, streamInput
            ? Array.from({ length: count }, (_, index) => mapEdgeData(inputs.map(input => ({ nodeId: input.nodeId, data: rowMapped(input.nodeId) ? (input.data as unknown[])[index] : input.data })), config, edge))
            : mapEdgeData(inputs, config, edge)]));
        } else {
          const source = inputs[0];
          data = source && rowMapped(source.nodeId) && Array.isArray(source.data) ? source.data.map(row => deriveFromData(row, config)) : deriveFromData(source?.data, config);
        }
      } catch (error) {
        // Unavailable upstream data or an outdated mapping is reported once and the saved output is shown instead.
        if (!stale || saved) warnings.push(`${current.label}: ${error instanceof Error ? error.message : String(error)}${saved ? ' Showing the last saved output.' : ''}`);
        data = saved?.data ?? null;
        stale = true;
      }
    } else {
      data = saved?.data ?? null;
      preview = false;
      stale = stale || !saved || saved.configRevision !== configRevision || inputs.some((input) => input.preview);
    }
    const artifact = saved && !stale && saved.configRevision === configRevision && dataRevision(saved.data) === dataRevision(data) ? saved : envelope(id, data ?? null, config.supplementalSchema as DataEnvelope['supplemental']);
    if (artifact === saved) preview = false;
    const result = { artifact, stale, preview };
    memo.set(id, result);
    return result;
  }
  const inputs: NodeContext['inputs'] = [];
  for (const edge of graph.edges.filter((edge) => edge.target === node.id)) {
    const source = graph.nodes.find((candidate) => candidate.id === edge.source)!;
    const resolved = await resolve(edge.source);
    const data = source.type === 'map-data-splitter' ? (resolved.artifact.data as Record<string, unknown> | null)?.[edge.id] : resolved.artifact.data;
    const artifact = envelope(edge.source, data ?? null, resolved.artifact.supplemental);
    if (!['export-excel', 'adhoc-query-view', 'tab-data-table-result'].includes(node.type) && rowMapped(edge.source) && Array.isArray(data)) artifact.schema = inferSchema(data).items ?? inferSchema(null);
    inputs.push({ edge, ...resolved, artifact });
  }
  const saved = await latestArtifact(database, node.id);
  return {
    inputs,
    outputs: graph.edges.filter((edge) => edge.source === node.id).map((edge) => ({ edge, target: graph.nodes.find((candidate) => candidate.id === edge.target)! })),
    artifact: saved,
    previewArtifact: node.type === 'derive-search-phrases' ? envelope(node.id, deriveFromData(inputs[0]?.artifact.data, configs[node.id] ?? {})) : null,
    stale: !saved || inputs.some((input) => input.stale || input.preview) || saved.configRevision !== revision(upstreamRevisionInput(graph, node.id, configs)),
    warnings,
  };
}
export function registerWorkflowRoutes(app: Express, databasePath: string, inputDir: string, isRunning: () => boolean, workspaceLock?: { begin: () => boolean; end: () => void }): void {
  const workspaceRoute = (action: (database: WorkflowDatabase, body: unknown, id?: string) => Promise<unknown>, mutates = false) =>
    async (req: Request, res: Response, next: NextFunction) => {
      if (mutates && (isRunning() || (workspaceLock && !workspaceLock.begin()))) { res.status(409).json({ error: 'Wait for the active workflow run before switching workflows.' }); return; }
      try {
        const database = await WorkflowDatabase.open(databasePath);
        try { res.json(await action(database, req.body, req.params.id)); }
        finally { await database.close(); }
      } catch (error) {
        if (error instanceof Error && !('code' in error)) { res.status(400).json({ error: error.message }); return; }
        next(error);
      } finally { if (mutates) workspaceLock?.end(); }
    };
  app.get('/api/workflows', workspaceRoute(database => listWorkflows(database)));
  app.get('/api/workflows/export', requireLocalRequest, workspaceRoute(database => exportWorkflow(database)));
  app.post('/api/workflows', requireLocalRequest, workspaceRoute(async (database, body) => ({ id: await createWorkflow(database, body && typeof body === 'object' && 'name' in body ? body.name : undefined) }), true));
  app.post('/api/workflows/import', requireLocalRequest, workspaceRoute(async (database, body) => {
    const document = validateWorkflowDocument(body);
    return { id: await createWorkflow(database, document.name, document) };
  }, true));
  app.post('/api/workflows/:id/select', requireLocalRequest, workspaceRoute(async (database, _body, id) => {
    await selectWorkflow(database, id!); return { activeId: id };
  }, true));
  app.put('/api/workflows/options', requireLocalRequest, workspaceRoute(async (database, body) => {
    if (!body || typeof body !== 'object' || Array.isArray(body)) throw new Error('Workflow options must be an object.');
    return database.saveWorkflowOptions(body as Record<string, unknown>);
  }));
  app.get('/api/workflows/options', workspaceRoute(database => database.getWorkflowOptions()));
  app.put('/api/workflows/:id', requireLocalRequest, workspaceRoute(async (database, body, id) => {
    return renameWorkflowById(database, id!, body && typeof body === 'object' && 'name' in body ? (body as { name?: unknown }).name : undefined);
  }, true));
  app.delete('/api/workflows/:id', requireLocalRequest, workspaceRoute(async (database, _body, id) => {
    return deleteWorkflowById(database, id!);
  }, true));
  app.get('/api/database/objects', requireLocalRequest, async (_req, res, next) => {
    try { res.json(await databaseObjects(databasePath)); } catch (error) { next(error); }
  });
  app.get('/api/database/connections', requireLocalRequest, async (_req, res, next) => {
    try {
      const catalog = await readCatalog(databasePath);
      res.json({ activeId: catalog.activeId, connections: catalog.workflows.map(workflow => {
        const file = workflowFile(databasePath, workflow);
        return { workflowId: workflow.id, name: workflow.name, schema: workflow.schema_name, path: file, active: workflow.id === catalog.activeId,
          attachSql: `ATTACH DATABASE '${file.replace(/'/g, "''")}' AS ${quoteIdentifier(workflow.schema_name)};` };
      }) });
    } catch (error) { next(error); }
  });
  app.get('/api/workflow/database', requireLocalRequest, async (_req, res, next) => {
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        const graph = await loadGraph(database);
        const configs = await database.getNodeConfigs();
        const catalog = await readCatalog(databasePath);
        const activeWorkflow = catalog.workflows.find(workflow => workflow.id === catalog.activeId);
        const objects = await databaseObjects(databasePath);
        res.json(Object.fromEntries(graph.nodes.map(node => [node.id, {
          workflowId: activeWorkflow?.id,
          workflowName: activeWorkflow?.name,
          schema: activeWorkflow?.schema_name,
          databaseFile: activeWorkflow?.database_file,
          tables: nodeDatabaseObjects(node.type, configs[node.id] ?? {}, objects),
          queries: configs[node.id]?.queries ?? [],
        }])));
      } finally { await database.close(); }
    } catch (error) { next(error); }
  });
  app.get('/api/workflow/results-views', requireLocalRequest, async (_req, res, next) => {
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        const graph = await loadGraph(database);
        const configs = await database.getNodeConfigs();
        const views = [];
        for (const node of graph.nodes.filter(node => node.type === 'adhoc-query-view')) {
          const config = configs[node.id] ?? {};
          try {
            const useInput = config.source === 'input' || (config.source === undefined && (!Array.isArray(config.queries) || config.queries.length === 0));
            const inputs = useInput ? (await resolveNodeContext(database, graph, configs, node.id, inputDir)).inputs.map(input => input.artifact.data) : [];
            if (useInput && (!Array.isArray(config.queries) || config.queries.length === 0) && inputs.length > 0) {
              const resolved = await resolveTabDataTableResult(database, inputs, config, String(config.tabName || node.label));
              views.push({ nodeId: node.id, name: resolved.table.name, config, table: resolved.table, availableTables: resolved.availableTables });
            } else {
              const result = await executeQueryView(databasePath, inputs, config);
              views.push({ nodeId: node.id, name: result.tables[0].name, config, table: result.tables[0] });
            }
          } catch (error) { views.push({ nodeId: node.id, name: config.tabName || node.label, config, error: error instanceof Error ? error.message : String(error) }); }
        }
        for (const node of graph.nodes.filter(node => node.type === 'tab-data-table-result')) {
          const config = configs[node.id] ?? {};
          try {
            if (config.source === 'sqlite' && Array.isArray(config.queries) && config.queries.length > 0) {
              const result = await executeQueryView(databasePath, [], config);
              views.push({ nodeId: node.id, name: result.tables[0].name, config, table: result.tables[0] });
            } else {
              const context = await resolveNodeContext(database, graph, configs, node.id, inputDir);
              const inputs = context.inputs.map(i => i.artifact.data);
              const resolved = await resolveTabDataTableResult(database, inputs, config, String(config.tabName || node.label));
              views.push({
                nodeId: node.id,
                name: resolved.table.name,
                config,
                table: resolved.table,
                availableTables: resolved.availableTables,
              });
            }
          } catch (error) { views.push({ nodeId: node.id, name: config.tabName || node.label, config, error: error instanceof Error ? error.message : String(error) }); }
        }
        res.json({ views });
      } finally { await database.close(); }
    } catch (error) { next(error); }
  });
  app.post('/api/nodes/:nodeId/query-view/preview', requireLocalRequest, async (req, res) => {
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        const graph = await loadGraph(database);
        const node = graph.nodes.find(node => node.id === req.params.nodeId && ['adhoc-query-view', 'tab-data-table-result'].includes(node.type));
        if (!node) { res.status(404).json({ error: 'Adhoc Query View node not found.' }); return; }
        const config = req.body ?? {};
        const useInput = config.source === 'input' || (node.type === 'tab-data-table-result' && config.source !== 'sqlite');
        const inputs = useInput ? (await resolveNodeContext(database, graph, await database.getNodeConfigs(), req.params.nodeId, inputDir)).inputs.map(input => input.artifact.data) : [];
        if (node.type === 'tab-data-table-result' && useInput) {
          const resolved = await resolveTabDataTableResult(database, inputs, config, String(config.tabName || node.label));
          res.json({ tables: [resolved.table] });
        } else {
          res.json(await executeQueryView(databasePath, inputs, config));
        }
      } finally { await database.close(); }
    } catch (error) { res.status(400).json({ error: error instanceof Error ? error.message : String(error) }); }
  });
  app.post('/api/database/query', requireLocalRequest, async (req, res) => {
    try { res.json(await executeSqliteQuery(databasePath, req.body ?? {})); }
    catch (error) { res.status(400).json({ error: error instanceof Error ? error.message : String(error) }); }
  });
  app.get('/api/exports/:file', requireLocalRequest, (req, res) => {
    if (!/^[a-f0-9-]{36}-[a-zA-Z0-9][a-zA-Z0-9._-]{0,100}\.xlsx$/.test(req.params.file)) { res.status(400).json({ error: 'Invalid export filename.' }); return; }
    res.download(path.resolve(path.dirname(databasePath), 'exports', req.params.file), error => {
      if (error && !res.headersSent) res.status(404).json({ error: 'Export file not found.' });
    });
  });
  app.get('/api/workflow/history', async (_req, res, next) => {
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try { res.json(await historyState(database)); }
      finally { await database.close(); }
    } catch (error) { next(error); }
  });
  app.get('/api/workflow/history/full', async (_req, res, next) => {
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try { res.json(await fullHistory(database)); }
      finally { await database.close(); }
    } catch (error) { next(error); }
  });
  app.post('/api/workflow/history/reset', requireLocalRequest, async (_req, res, next) => {
    if (isRunning()) { res.status(409).json({ error: 'Wait for the workflow run before resetting changes.' }); return; }
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        const first = await database.get<{ id: number; before_json: string }>('SELECT id, before_json FROM workflow_edits ORDER BY id ASC LIMIT 1');
        if (!first) { res.json(await historyState(database)); return; }
        await database.exec('BEGIN IMMEDIATE');
        try {
          const state = JSON.parse(first.before_json);
          await database.setSyncState('workflow:graph:v1', JSON.stringify(state.graph));
          await database.run('DELETE FROM node_configs');
          for (const [id, config] of Object.entries(state.configs as Record<string, Record<string, unknown>>)) await database.saveNodeConfig(id, config);
          await database.run('DELETE FROM node_positions');
          for (const [id, position] of Object.entries(state.positions as Record<string, { x: number; y: number }>)) await database.saveNodePosition(id, position.x, position.y);
          await database.setSyncState('workflow:edit-cursor', '0');
          await database.exec('COMMIT');
        } catch (err) { await database.exec('ROLLBACK'); throw err; }
        res.json(await historyState(database));
      } finally { await database.close(); }
    } catch (error) { next(error); }
  });
  app.post('/api/workflow/history/restore/:id', requireLocalRequest, async (req, res, next) => {
    if (isRunning()) { res.status(409).json({ error: 'Wait for the workflow run before restoring changes.' }); return; }
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        await restoreToHistory(database, Number(req.params.id));
        res.json(await historyState(database));
      } finally { await database.close(); }
    } catch (error) { next(error); }
  });
  app.post('/api/workflow/history/:direction', requireLocalRequest, async (req, res, next) => {
    if (isRunning()) { res.status(409).json({ error: 'Wait for the workflow run before undoing or redoing edits.' }); return; }
    if (req.params.direction !== 'undo' && req.params.direction !== 'redo') { res.status(400).json({ error: 'Invalid history direction.' }); return; }
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        await moveHistory(database, req.params.direction);
        res.json(await historyState(database));
      } finally { await database.close(); }
    } catch (error) { next(error); }
  });
  app.post('/api/workflow/rename-table-node', requireLocalRequest, async (req, res, next) => {
    if (isRunning()) { res.status(409).json({ error: 'Wait for the workflow run before renaming tables.' }); return; }
    if (!req.body || typeof req.body !== 'object' || typeof req.body.nodeId !== 'string' || typeof req.body.oldTableName !== 'string' || typeof req.body.newTableName !== 'string') {
      res.status(400).json({ error: 'Expected nodeId, oldTableName, and newTableName.' }); return;
    }
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        res.setHeader('Content-Type', 'application/x-ndjson; charset=utf-8');
        res.flushHeaders();
        for await (const progress of renameTableNode(database, req.body.nodeId, req.body.oldTableName, req.body.newTableName)) {
          res.write(`${JSON.stringify(progress)}\n`);
        }
        res.end();
      } finally { await database.close(); }
    } catch (error) { if (!res.headersSent) res.status(500).json({ error: error instanceof Error ? error.message : String(error) }); }
  });
  app.get('/api/workflow/toolbox', (_req, res) => res.json(NODE_TYPES));
  app.get(['/api/workflow/graph', '/api/workflow/definition'], async (req, res, next) => {
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        const graph = await loadGraph(database);
        res.json(req.path.endsWith('/definition') ? graphDefinitions(graph) : graph);
      } finally { await database.close(); }
    } catch (error) { next(error); }
  });
  app.put('/api/workflow/graph', requireLocalRequest, async (req, res, next) => {
    if (isRunning()) { res.status(409).json({ error: 'Wait for the active workflow run before editing the graph.' }); return; }
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        await saveGraph(database, req.body?.graph ?? req.body, req.body?.graph ? req.body.positions : undefined);
        res.json({ status: 'ok' });
      } catch (error) { res.status(400).json({ error: error instanceof Error ? error.message : String(error) }); }
      finally { await database.close(); }
    } catch (error) { next(error); }
  });
  app.get('/api/nodes/:nodeId/context', async (req, res, next) => {
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        const graph = await loadGraph(database);
        if (!graph.nodes.some((node) => node.id === req.params.nodeId)) { res.status(404).json({ error: 'Node not found.' }); return; }
        res.json(await resolveNodeContext(database, graph, await database.getNodeConfigs(), req.params.nodeId, inputDir));
      } finally { await database.close(); }
    } catch (error) { next(error); }
  });
  app.get('/api/workflow/artifacts', async (_req, res, next) => {
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try { res.json(await latestArtifactSummaries(database)); }
      finally { await database.close(); }
    } catch (error) { next(error); }
  });
  /** Local work item cache status so fetch/persist/search nodes can show what is available without calling Azure DevOps. */
  app.get('/api/work-items/cache', async (_req, res, next) => {
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        const graph = await loadGraph(database);
        const configs = await database.getNodeConfigs();
        const [total, media, byType, newest] = await Promise.all([
          database.get<{ count: number }>('SELECT COUNT(*) AS count FROM work_items WHERE is_deleted = 0'),
          database.get<{ count: number }>('SELECT COUNT(*) AS count FROM work_item_media'),
          database.all<{ name: string; count: number }>("SELECT COALESCE(NULLIF(work_item_type,''),'Unknown') AS name, COUNT(*) AS count FROM work_items WHERE is_deleted = 0 GROUP BY name ORDER BY count DESC"),
          database.get<{ value: string | null }>('SELECT MAX(changed_date) AS value FROM work_items WHERE is_deleted = 0'),
        ]);
        const watermarks: Record<string, string | null> = {};
        const testQueries: Record<string, { count: number; at: string }> = {};
        for (const node of graph.nodes.filter((candidate) => candidate.type === 'fetch-work-items')) {
          watermarks[node.id] = await database.getSyncState(fetchSyncKey(configs[node.id] ?? {})) ?? null;
          const tested = await database.getSyncState(`wiql-count:${node.id}`);
          if (tested) { try { testQueries[node.id] = JSON.parse(tested); } catch { /* ignore legacy values */ } }
        }
        res.json({ workItemCount: total?.count ?? 0, mediaAssetCount: media?.count ?? 0, workItemsByType: byType, newestChangedDate: newest?.value ?? null, watermarks, testQueries });
      } finally { await database.close(); }
    } catch (error) { next(error); }
  });
  app.delete('/api/nodes/:nodeId/sync-state', requireLocalRequest, async (req, res, next) => {
    if (isRunning()) { res.status(409).json({ error: 'Wait for the workflow run before resetting incremental sync.' }); return; }
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        const graph = await loadGraph(database);
        if (!graph.nodes.some((node) => node.id === req.params.nodeId && node.type === 'fetch-work-items')) { res.status(404).json({ error: 'Fetch Work Items node not found.' }); return; }
        const configs = await database.getNodeConfigs();
        await database.run('DELETE FROM sync_state WHERE key = ?', [fetchSyncKey(configs[req.params.nodeId] ?? {})]);
        res.json({ status: 'ok' });
      } finally { await database.close(); }
    } catch (error) { next(error); }
  });
  /** Unfiltered phrase candidates for the chip editor; exclusions/custom phrases are applied by the editor, not removed here. */
  app.get('/api/nodes/:nodeId/phrase-candidates', async (req, res, next) => {
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        const graph = await loadGraph(database);
        const node = graph.nodes.find((candidate) => candidate.id === req.params.nodeId);
        if (!node || node.type !== 'derive-search-phrases') { res.status(404).json({ error: 'Derive Search Phrases node not found.' }); return; }
        const configs = await database.getNodeConfigs();
        const context = await resolveNodeContext(database, graph, configs, node.id, inputDir);
        const config = configs[node.id] ?? {};
        const phrases = deriveFromData(context.inputs[0]?.artifact.data, config.maxPhrases === undefined ? {} : { maxPhrases: config.maxPhrases });
        res.json({
          phrases,
          inputs: context.inputs.map((input) => ({ nodeId: input.edge.source, label: graph.nodes.find((candidate) => candidate.id === input.edge.source)?.label ?? input.edge.source, stale: input.stale, preview: input.preview })),
          savedCount: Array.isArray(context.artifact?.data) ? context.artifact!.data.length : null,
          stale: context.stale,
          warnings: context.warnings,
        });
      } finally { await database.close(); }
    } catch (error) { next(error); }
  });
  /** Saved matches for a search node instance plus freshness, without upstream payloads. */
  app.get('/api/nodes/:nodeId/matches', async (req, res, next) => {
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        const graph = await loadGraph(database);
        const node = graph.nodes.find((candidate) => candidate.id === req.params.nodeId);
        if (!node || !['search-azure-devops', 'search-figmas'].includes(node.type)) { res.status(404).json({ error: 'Search node not found.' }); return; }
        const context = await resolveNodeContext(database, graph, await database.getNodeConfigs(), node.id, inputDir);
        const phraseInput = context.inputs.find((input) => input.edge.targetPort === 'phrases');
        const savedAt = context.artifact ? (await database.get<{ started_at: string }>('SELECT started_at FROM workflow_runs WHERE id=?', [context.artifact.runId]))?.started_at ?? null : null;
        res.json({
          matches: Array.isArray(context.artifact?.data) ? context.artifact!.data : [],
          savedAt,
          phraseCount: Array.isArray(phraseInput?.artifact.data) ? phraseInput!.artifact.data.length : 0,
          phraseSource: phraseInput ? graph.nodes.find((candidate) => candidate.id === phraseInput.edge.source)?.label ?? phraseInput.edge.source : null,
          stale: context.stale,
          warnings: context.warnings,
        });
      } finally { await database.close(); }
    } catch (error) { next(error); }
  });
  /** Streams a search of the connected phrases against cached work items (NDJSON), without running the workflow or calling Azure DevOps. */
  app.get('/api/nodes/:nodeId/search-preview', async (req, res) => {
    const send = (message: unknown) => { if (!res.writableEnded) res.write(`${JSON.stringify(message)}\n`); };
    let headersSent = false;
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        const graph = await loadGraph(database);
        const node = graph.nodes.find((candidate) => candidate.id === req.params.nodeId);
        if (!node || !['search-azure-devops', 'search-figmas'].includes(node.type)) { res.status(404).json({ error: 'Search node not found.' }); return; }
        res.status(200).setHeader('Content-Type', 'application/x-ndjson; charset=utf-8');
        res.setHeader('Cache-Control', 'no-store');
        res.flushHeaders();
        headersSent = true;
        const started = Date.now();
        send({ type: 'progress', stage: 'phrases', done: 0, total: 1 });
        const context = await resolveNodeContext(database, graph, await database.getNodeConfigs(), node.id, inputDir);
        const phrases = context.inputs.filter((input) => input.edge.targetPort === 'phrases').flatMap((input) => Array.isArray(input.artifact.data) ? input.artifact.data as SearchPhrase[] : []);
        if (phrases.some((phrase) => typeof phrase?.phrase !== 'string')) throw new Error('Connected input does not contain search phrases.');
        send({ type: 'progress', stage: 'phrases', done: 1, total: 1, phrases: phrases.length });
        const matches = await database.searchStoredWorkItems(phrases, (progress) => send({ type: 'progress', stage: 'search', ...progress }));
        send({ type: 'result', matches, phraseCount: phrases.length, stale: context.stale, warnings: context.warnings, ms: Date.now() - started });
      } finally { await database.close(); }
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      if (headersSent) send({ type: 'error', error: message });
      else { res.status(500).json({ error: message }); return; }
    }
    res.end();
  });

  /** Returns persisted Excel Test Scenarios, Qualiframe CSV rows, and 1-to-Many correlations for interactive mapping. */
  app.get('/api/qualiframe/mapping-options', requireLocalRequest, async (_req, res) => {
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        const hasMainFiles = await database.get<{ name: string }>(
          "SELECT name FROM main.sqlite_schema WHERE type = 'table' AND name = 'qualiframe_csv_files'"
        );
        if (!hasMainFiles) {
          res.json({ scenarios: [], csvFiles: [], csvRows: [], correlations: [] });
          return;
        }
        const scenarios = await database.all<Record<string, unknown>>(
          'SELECT scenario_row_id, worksheet_name, source_row, product, channel, state, age_range, scenario_text FROM main.excel_test_scenarios ORDER BY source_row ASC'
        ).catch(() => []);
        const csvFiles = await database.all<Record<string, unknown>>(
          'SELECT file_id, folder_id, file_name, relative_path, table_name, row_count, column_count, columns_json FROM main.qualiframe_csv_files ORDER BY relative_path ASC'
        ).catch(() => []);
        const csvRows = await database.all<Record<string, unknown>>(
          'SELECT csv_row_uid, file_id, folder_id, folder_path, file_name, table_name, row_number, scenario_name, flow_name, product_code, state_code, row_summary FROM main.qualiframe_csv_rows ORDER BY table_name ASC, row_number ASC'
        ).catch(() => []);
        const correlations = await database.all<Record<string, unknown>>(
          'SELECT correlation_id, scenario_row_id, excel_source_row, excel_product, excel_state, excel_scenario_text, csv_row_uid, csv_folder_path, csv_file_name, csv_table_name, csv_row_number, csv_scenario_name, csv_flow_name, match_basis, match_score, csv_row_summary FROM main.scenario_csv_correlations ORDER BY excel_source_row ASC, match_score DESC'
        ).catch(() => []);
        res.json({ scenarios, csvFiles, csvRows, correlations });
      } finally { await database.close(); }
    } catch (error) {
      res.status(400).json({ error: error instanceof Error ? error.message : String(error) });
    }
  });

  /** Adds 1-to-Many physical mappings from an Excel Test Scenario to multiple Qualiframe CSV rows across CSV tables. */
  app.post('/api/qualiframe/correlations', requireLocalRequest, async (req, res) => {
    try {
      const { scenarioRowId, csvRowUids } = (req.body ?? {}) as { scenarioRowId?: number; csvRowUids?: string[] };
      if (typeof scenarioRowId !== 'number' || !Array.isArray(csvRowUids) || csvRowUids.length === 0) {
        res.status(400).json({ error: 'scenarioRowId and a non-empty csvRowUids array are required.' });
        return;
      }
      const database = await WorkflowDatabase.open(databasePath);
      try {
        const scenario = await database.get<{
          scenario_row_id: number;
          run_id: number;
          worksheet_name: string;
          source_row: number;
          product: string;
          channel: string;
          state: string;
          age_range: string;
          scenario_text: string;
        }>('SELECT * FROM main.excel_test_scenarios WHERE scenario_row_id = ?', [scenarioRowId]);
        if (!scenario) {
          res.status(404).json({ error: 'Excel Test Scenario not found. Run Persist JSON first.' });
          return;
        }
        let inserted = 0;
        for (const uid of csvRowUids) {
          const csvRow = await database.get<{
            csv_row_uid: string;
            file_id: number;
            folder_id: number;
            folder_path: string;
            file_name: string;
            table_name: string;
            row_number: number;
            scenario_name: string | null;
            flow_name: string | null;
            product_code: string | null;
            state_code: string | null;
            row_summary: string;
          }>('SELECT * FROM main.qualiframe_csv_rows WHERE csv_row_uid = ?', [String(uid)]);
          if (!csvRow) continue;
          const existing = await database.get<{ correlation_id: number }>(
            'SELECT correlation_id FROM main.scenario_csv_correlations WHERE scenario_row_id = ? AND csv_row_uid = ?',
            [scenario.scenario_row_id, csvRow.csv_row_uid]
          );
          if (existing) continue;
          await database.run(
            `INSERT INTO main.scenario_csv_correlations (
              run_id, scenario_row_id, excel_worksheet, excel_source_row, excel_product, excel_channel, excel_state, excel_age_range, excel_scenario_text,
              csv_row_uid, file_id, folder_id, csv_folder_path, csv_file_name, csv_table_name, csv_row_number,
              csv_scenario_name, csv_flow_name, csv_product, csv_state, match_basis, match_score, csv_row_summary
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
            [
              scenario.run_id,
              scenario.scenario_row_id,
              scenario.worksheet_name,
              scenario.source_row,
              scenario.product,
              scenario.channel,
              scenario.state,
              scenario.age_range,
              scenario.scenario_text,
              csvRow.csv_row_uid,
              csvRow.file_id,
              csvRow.folder_id,
              csvRow.folder_path,
              csvRow.file_name,
              csvRow.table_name,
              csvRow.row_number,
              csvRow.scenario_name,
              csvRow.flow_name,
              csvRow.product_code,
              csvRow.state_code,
              'Manual 1:N Mapping',
              100,
              csvRow.row_summary,
            ]
          );
          inserted += 1;
        }
        res.json({ status: 'ok', inserted });
      } finally { await database.close(); }
    } catch (error) {
      res.status(400).json({ error: error instanceof Error ? error.message : String(error) });
    }
  });

  app.delete('/api/qualiframe/correlations/:correlationId', requireLocalRequest, async (req, res) => {
    try {
      const database = await WorkflowDatabase.open(databasePath);
      try {
        await database.run('DELETE FROM main.scenario_csv_correlations WHERE correlation_id = ?', [Number(req.params.correlationId)]);
        res.json({ status: 'ok' });
      } finally { await database.close(); }
    } catch (error) {
      res.status(400).json({ error: error instanceof Error ? error.message : String(error) });
    }
  });
}
