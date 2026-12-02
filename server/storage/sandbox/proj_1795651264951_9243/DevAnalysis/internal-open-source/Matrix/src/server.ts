import 'dotenv/config';
import cors from 'cors';
import express from 'express';
import fs from 'node:fs';
import path from 'node:path';
import XLSX from 'xlsx';
import { createServer as createHttpServer } from 'node:http';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { WebSocketServer, WebSocket } from 'ws';
import { ensureLoopbackPortFree, isLoopbackPortListening, launchAppMode } from './browser-launcher.js';
import { countWorkItemsByWiql, type AzureDevOpsAuth, type SearchTraceEvent } from './azure-devops-service.js';
import { WorkflowDatabase } from './database.js';
import { LoggerService } from './logger-service.js';
import { acquireEntraToken, clearEntraSession, getEntraSessionStatus } from './msal-auth-service.js';
import { resolveWorkbookPath } from './workbook-path.js';
import { loadWorkbook } from './workbook-cache.js';
import { availableColumns } from './workbook-selection.js';
import { applyConvertWorkbookSelection, runWorkflow } from './workflow-runner.js';
import { registerWorkflowRoutes, resolveNodeContext } from './workflow-routes.js';
import { envelope, loadGraph, revision, saveArtifact } from './workflow-store.js';
import { validateDataNodeConfig, validateMappingConfig, validateSupplemental } from './workflow-model.js';
import { upstreamRevisionInput } from './workflow-data.js';
import { registerFigmaRoutes } from './figma-routes.js';
import { validateFigmaAnnotations } from './figma-service.js';
import { loadEntraConfig } from './config.js';
import { executeFigmaNode } from './figma-workflow.js';
import { editWorkflow } from './workflow-history.js';
import type { ProcessTraceEvent } from './types.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const projectRoot = path.resolve(__dirname, '..');

// This server is meant to be a persistent loopback process - the whole point of moving workflow runs
// behind a "Run Workflow" button instead of a one-shot CLI invocation is that it keeps running across
// many runs. An unhandled rejection or exception must never silently kill it (Node terminates the
// process on unhandled rejections by default), so trap both here and just log instead of crashing.
process.on('unhandledRejection', (reason) => {
  const message = reason instanceof Error ? reason.message : String(reason);
  LoggerService.trace('critical', 'server', `Unhandled promise rejection (server kept running): ${message}`, { stack: reason instanceof Error ? reason.stack : undefined });
});
process.on('uncaughtException', (err) => {
  LoggerService.trace('critical', 'server', `Uncaught exception (server kept running): ${err.message}`, { stack: err.stack });
});

const HOST = process.env.HOST || '127.0.0.1';
const PORT = process.env.PORT ? Number.parseInt(process.env.PORT, 10) : 4300;

export interface StartServerOptions {
  databasePath: string;
  inputDir?: string;
  mediaPath?: string;
  jsonPath?: string;
  launchBrowser?: boolean;
  targetBrowser?: 'msedge' | 'chrome';
}

export interface StartedServer {
  url: string;
  close: () => Promise<void>;
  broadcastNodeState: (nodeName: string, status: string, error?: string) => void;
  broadcastSearchTrace: (event: SearchTraceEvent) => void;
  broadcastProcessTrace: (event: ProcessTraceEvent) => void;
}

export async function startServer(options: StartServerOptions): Promise<StartedServer> {
  const initialized = await WorkflowDatabase.open(options.databasePath);
  await initialized.close();
  const app = express();
  app.use(cors());
  app.use(express.json());
  app.use(LoggerService.requestTraceMiddleware);

  const mediaPath = options.mediaPath ?? path.join(projectRoot, 'output', 'media');
  if (fs.existsSync(mediaPath)) {
    app.use('/media', express.static(mediaPath));
  }

  const distPublicPath = path.join(projectRoot, 'dist', 'public');
  const hasBuiltWebApp = fs.existsSync(path.join(distPublicPath, 'index.html'));

  // Guards against overlapping "Run Workflow" clicks - the DAG is invoked on demand from the UI now,
  // rather than automatically once at process startup, so this loopback server can stay running indefinitely.
  let runInProgress = false;
  let cachedEntraToken: string | null = null;

  let viteDevServer: any = null;
  if (!hasBuiltWebApp) {
    try {
      const { createServer: createViteServer } = await import('vite');
      viteDevServer = await createViteServer({ root: projectRoot, server: { middlewareMode: true }, appType: 'spa' });
      app.use(viteDevServer.middlewares);
      LoggerService.trace('info', 'server', 'Vite dev middleware attached for on-the-fly results app compilation.');
    } catch (err: any) {
      LoggerService.trace('warn', 'server', `Vite dev middleware unavailable: ${err.message}`);
    }
  } else {
    app.use(express.static(distPublicPath));
  }

  app.get('/api/health', (_req, res) => {
    res.json({ status: 'ok' });
  });

  app.get('/api/results/latest', async (_req, res, next) => {
    try {
      const database = await WorkflowDatabase.open(options.databasePath);
      try {
        const summary = await database.getLatestRunSummary();
        res.json(summary);
      } finally {
        await database.close();
      }
    } catch (err) {
      next(err);
    }
  });

  registerWorkflowRoutes(app, options.databasePath, options.inputDir ?? path.join(projectRoot, 'input'), () => runInProgress, {
    begin: () => { if (runInProgress) return false; runInProgress = true; return true; },
    end: () => { runInProgress = false; },
  });
  registerFigmaRoutes(app, options.databasePath);
  app.post('/api/nodes/:nodeId/run', async (req, res, next) => {
    if (runInProgress) { res.status(409).json({ error: 'A workflow run is already in progress.' }); return; }
    if (!req.body || typeof req.body !== 'object' || Array.isArray(req.body)) { res.status(400).json({ error: 'Node configuration must be an object.' }); return; }
    runInProgress = true;
    try {
      const database = await WorkflowDatabase.open(options.databasePath);
      try {
        const graph = await loadGraph(database);
        const node = graph.nodes.find((candidate) => candidate.id === req.params.nodeId);
        if (!node || node.type !== 'convert-figma-to-json') { res.status(400).json({ error: 'Individual execution is available for Convert Figma to JSON nodes.' }); return; }
        const config = req.body as Record<string, unknown>;
        validateFigmaAnnotations(config.annotations);
        if (config.supplementalSchema !== undefined) validateSupplemental(config.supplementalSchema);
        const configs = { ...await database.getNodeConfigs(), [node.id]: config };
        const context = await resolveNodeContext(database, graph, configs, node.id, options.inputDir ?? path.join(projectRoot, 'input'));
        if (context.inputs.some((input) => input.stale)) throw new Error('Run the stale upstream nodes before extracting Figma data.');
        const runId = await database.createRun('Figma extraction');
        broadcast({ type: 'node-state', nodeName: node.id, status: 'running' });
        await database.saveNodeState(runId, node.id, 'running');
        try {
          const results = await executeFigmaNode(options.databasePath, runId, node.id, config, context.inputs.map((input) => input.artifact.data));
          await saveArtifact(database, runId, envelope(node.id, results), revision(upstreamRevisionInput(graph, node.id, configs)));
          await database.saveNodeState(runId, node.id, 'completed');
          broadcast({ type: 'node-state', nodeName: node.id, status: 'completed' });
          res.json({ runId, count: results.length });
        } catch (error) {
          const message = error instanceof Error ? error.message : String(error);
          await database.saveNodeState(runId, node.id, 'failed', message);
          broadcast({ type: 'node-state', nodeName: node.id, status: 'failed', error: message });
          throw error;
        }
      } finally { await database.close(); }
    } catch (error) { next(error); }
    finally { runInProgress = false; }
  });

  app.get('/api/workflow/running', (_req, res) => {
    res.json({ running: runInProgress });
  });

  // Invoked by the "Run Workflow" button in the UI - the canvas then watches /ws for live node-state
  // and search-trace updates instead of the caller having to poll for completion.
  app.post('/api/workflow/run', async (req, res, next) => {
    if (runInProgress) {
      res.status(409).json({ error: 'A workflow run is already in progress.' });
      return;
    }

    let workbookPath: string;
    try {
      const body = req.body ?? {};
      const database = await WorkflowDatabase.open(options.databasePath);
      try {
        const graph = await loadGraph(database);
        const configs = await database.getNodeConfigs();
        workbookPath = typeof body.workbookPath === 'string' && body.workbookPath.trim()
          ? path.resolve(body.workbookPath)
          : graph.nodes.some((node) => node.type === 'convert-workbook-to-json' && !configs[node.id]?.selectedFile) ? resolveWorkbookPath(process.argv, projectRoot) : '';
      } finally { await database.close(); }
    } catch (err) {
      next(err);
      return;
    }

    const body = req.body ?? {};
    const jsonPath = options.jsonPath ?? path.join(projectRoot, 'output', 'workbook.json');
    const runMediaPath = options.mediaPath ?? mediaPath;
    const maxPhrases = Number.isInteger(body.maxPhrases) ? Math.max(0, Number(body.maxPhrases)) : 0;
    const skipAzure = Boolean(body.skipAzure);
    const authorization = req.header('authorization') ?? '';
    const bearerToken = authorization.match(/^Bearer\s+(.+)$/i)?.[1];
    const accessToken = typeof body.accessToken === 'string' && body.accessToken ? body.accessToken : (bearerToken || (getEntraSessionStatus().authenticated ? cachedEntraToken : undefined) || undefined);
    const useEntraAuth = Boolean(body.useEntraAuth) || Boolean(accessToken);
    const syncContent = Boolean(body.syncContent);

    runInProgress = true;
    res.json({ status: 'started' });

    // Everything past this point happens after the HTTP response was already sent, so any failure here
    // (including a concurrent-write SQLITE_BUSY from the polling GET routes) must never reach res/next -
    // doing so would throw ERR_HTTP_HEADERS_SENT, which as an unhandled rejection kills the whole process.
    try {
      const database = await WorkflowDatabase.open(options.databasePath);
      try {
        await runWorkflow(database, { workbookPath, jsonPath, mediaPath: runMediaPath, inputDir: options.inputDir ?? path.join(projectRoot, 'input'), maxPhrases, skipAzure, useEntraAuth, accessToken, syncContent }, {
          onNodeState: (name, status, error) => {
            LoggerService.trace(status === 'failed' ? 'error' : 'info', 'workflow', `Node '${name}' -> ${status}${error ? `: ${error}` : ''}`);
            broadcast({ type: 'node-state', nodeName: name, status, error });
          },
          onSearchTrace: (event) => broadcast({ type: 'search-trace', ...event }),
          onProcessTrace: (event) => broadcast({ type: 'process-trace', ...event }),
        });
      } finally {
        await database.close();
      }
    } catch (err: any) {
      LoggerService.trace('error', 'server', `Workflow run failed: ${err.message}`);
    } finally {
      runInProgress = false;
    }
  });

  app.get('/api/phrases/latest', async (_req, res, next) => {
    try {
      const database = await WorkflowDatabase.open(options.databasePath);
      try {
        res.json(await database.getLatestPhrases());
      } finally {
        await database.close();
      }
    } catch (err) {
      next(err);
    }
  });

  app.get('/api/auth/config', (_req, res) => {
    const timeoutMinutes = Number(process.env.AUTH_SESSION_TIMEOUT_MINUTES) || 5;
    res.json({ sessionTimeoutMs: timeoutMinutes * 60_000, ...getEntraSessionStatus() });
  });
  app.post('/api/auth/logout', (_req, res) => {
    cachedEntraToken = null;
    clearEntraSession();
    res.json({ status: 'ok' });
  });

  app.post('/api/auth/login', async (_req, res, next) => {
    try {
      const tenantId = process.env.ADO_TENANT_ID;
      const clientId = process.env.ADO_CLIENT_ID;
      const scope = process.env.ADO_SCOPE;
      if (!tenantId || !clientId || !scope) {
        res.status(400).json({ error: 'Set ADO_TENANT_ID, ADO_CLIENT_ID and ADO_SCOPE to enable sign-in.' });
        return;
      }
      const accessToken = await acquireEntraToken(loadEntraConfig());
      cachedEntraToken = accessToken;
      res.json({ accessToken, ...getEntraSessionStatus() });
    } catch (err: any) {
      res.status(401).json({ error: err.message ?? 'Authentication failed.' });
    }
  });

  app.get('/api/node-configs', async (_req, res, next) => {
    try {
      const database = await WorkflowDatabase.open(options.databasePath);
      try {
        await loadGraph(database);
        res.json(await database.getNodeConfigs());
      } finally {
        await database.close();
      }
    } catch (err) {
      next(err);
    }
  });

  app.put('/api/node-configs/:nodeName', async (req, res, next) => {
    if (runInProgress) { res.status(409).json({ error: 'Wait for the workflow run before changing configuration.' }); return; }
    if (!req.body || typeof req.body !== 'object' || Array.isArray(req.body)) { res.status(400).json({ error: 'Node configuration must be an object.' }); return; }
    try {
      if (req.body.supplementalSchema !== undefined) validateSupplemental(req.body.supplementalSchema);
      if (req.body.annotations !== undefined) validateFigmaAnnotations(req.body.annotations);
      validateMappingConfig(req.body);
      validateDataNodeConfig(req.body);
    }
    catch (error) { res.status(400).json({ error: error instanceof Error ? error.message : String(error) }); return; }
    try {
      const database = await WorkflowDatabase.open(options.databasePath);
      try {
        await loadGraph(database);
        await editWorkflow(database, `Configuring ${req.params.nodeName}`, () => database.saveNodeConfig(req.params.nodeName, req.body));
        res.json({ status: 'ok' });
      } finally {
        await database.close();
      }
    } catch (err) {
      next(err);
    }
  });

  app.get('/api/node-positions', async (_req, res, next) => {
    try {
      const database = await WorkflowDatabase.open(options.databasePath);
      try {
        res.json(await database.getNodePositions());
      } finally {
        await database.close();
      }
    } catch (err) {
      next(err);
    }
  });

  app.put('/api/node-positions/:nodeName', async (req, res, next) => {
    if (runInProgress) { res.status(409).json({ error: 'Wait for the workflow run before moving nodes.' }); return; }
    try {
      const { x, y } = req.body ?? {};
      if (typeof x !== 'number' || typeof y !== 'number' || !Number.isFinite(x) || !Number.isFinite(y)) {
        res.status(400).json({ error: 'x and y must be finite numbers' });
        return;
      }
      const database = await WorkflowDatabase.open(options.databasePath);
      try {
        await loadGraph(database);
        await editWorkflow(database, `Moving ${req.params.nodeName}`, () => database.saveNodePosition(req.params.nodeName, x, y));
        res.json({ status: 'ok' });
      } finally {
        await database.close();
      }
    } catch (err) {
      next(err);
    }
  });

  // --- "Convert Workbook to JSON" node config form: browse /input, inspect the selected file's sheets/
  // columns, preview the transformed rows, and persist a conversion into the local DB on demand. ---

  const inputDir = options.inputDir ?? path.join(projectRoot, 'input');

  function resolveInputFile(fileName: string): string {
    const resolved = path.resolve(inputDir, fileName);
    if (resolved !== inputDir && !resolved.startsWith(inputDir + path.sep)) {
      throw new Error('Invalid file name.');
    }
    return resolved;
  }

  app.get('/api/input-files', (_req, res, next) => {
    try {
      res.setHeader('Cache-Control', 'no-store');
      if (!fs.existsSync(inputDir)) {
        res.json([]);
        return;
      }
      const files = fs.readdirSync(inputDir, { withFileTypes: true })
        .filter((entry) => entry.isFile() && !entry.name.startsWith('~$') && /\.(xlsx|xlsm|xls)$/i.test(entry.name))
        .map((entry) => entry.name)
        .sort((a, b) => a.localeCompare(b));
      res.json(files);
    } catch (err) {
      next(err);
    }
  });

  app.get('/api/input-files/:file/sheets', (req, res, next) => {
    try {
      const fullPath = resolveInputFile(req.params.file);
      if (!fs.existsSync(fullPath)) {
        res.status(404).json({ error: 'File not found.' });
        return;
      }
      // bookSheets skips parsing cell data entirely - just reads the sheet name index for speed.
      const workbook = XLSX.readFile(fullPath, { bookSheets: true });
      res.json(workbook.SheetNames);
    } catch (err) {
      next(err);
    }
  });

  // Streams NDJSON progress (read bytes, parse, per-sheet conversion) followed by the full outline:
  // every sheet's row count and column labels, so the form never waits on per-sheet requests.
  app.get('/api/input-files/:file/outline', async (req, res) => {
    let fullPath: string;
    try { fullPath = resolveInputFile(req.params.file); }
    catch (err) { res.status(400).json({ error: err instanceof Error ? err.message : String(err) }); return; }
    if (!fs.existsSync(fullPath)) { res.status(404).json({ error: 'File not found.' }); return; }
    res.status(200).setHeader('Content-Type', 'application/x-ndjson; charset=utf-8');
    res.setHeader('Cache-Control', 'no-store');
    res.flushHeaders();
    const send = (message: unknown) => { if (!res.writableEnded) res.write(`${JSON.stringify(message)}\n`); };
    try {
      const loaded = await loadWorkbook(fullPath, (progress) => send({ type: 'progress', ...progress }));
      send({
        type: 'outline', bytes: loaded.bytes, cached: loaded.cached, parseMs: loaded.parseMs,
        sheets: loaded.document.worksheets.map((sheet) => ({ name: sheet.name, rowCount: sheet.rows.length, columns: availableColumns(sheet).map(({ column, label }) => ({ column, label })) })),
      });
    } catch (err) {
      send({ type: 'error', error: err instanceof Error ? err.message : String(err) });
    }
    res.end();
  });

  app.get('/api/input-files/:file/sheets/:sheet/columns', async (req, res, next) => {
    try {
      const fullPath = resolveInputFile(req.params.file);
      if (!fs.existsSync(fullPath)) {
        res.status(404).json({ error: 'File not found.' });
        return;
      }
      const { document } = await loadWorkbook(fullPath);
      const sheet = document.worksheets.find((s) => s.name === req.params.sheet);
      if (!sheet) {
        res.status(404).json({ error: 'Sheet not found.' });
        return;
      }
      res.json({ columns: availableColumns(sheet).map(({ column, label }) => ({ column, label })), rowCount: sheet.rows.length });
    } catch (err) {
      next(err);
    }
  });

  // POST (not GET) because the selected-columns array and row range are easier to carry in a body.
  app.post('/api/input-files/:file/sheets/:sheet/rows', async (req, res, next) => {
    try {
      const fullPath = resolveInputFile(req.params.file);
      if (!fs.existsSync(fullPath)) {
        res.status(404).json({ error: 'File not found.' });
        return;
      }
      const { selectedColumns, rowStart, rowEnd } = req.body ?? {};
      const { document } = await loadWorkbook(fullPath);
      let filtered;
      try { filtered = applyConvertWorkbookSelection(document, { selectedSheet: req.params.sheet, selectedColumns, rowStart, rowEnd }); }
      catch (err) { res.status(400).json({ error: err instanceof Error ? err.message : String(err) }); return; }
      const sheet = filtered.worksheets.find((s) => s.name === req.params.sheet);
      if (!sheet) {
        res.status(404).json({ error: 'Sheet not found.' });
        return;
      }
      res.json({
        rowCount: sheet.rows.length,
        rows: sheet.rows.slice(0, 200).map((row) => ({ row: row.row, values: row.cells.map((c) => c.value) })),
      });
    } catch (err) {
      next(err);
    }
  });

  // Applies the current selection to the source file, writes output/workbook.json, and persists the
  // resulting worksheet(s) as a new run in the local DB — the "store into the local db" action.
  app.post('/api/input-files/:file/convert', async (req, res, next) => {
    try {
      const fullPath = resolveInputFile(req.params.file);
      if (!fs.existsSync(fullPath)) {
        res.status(404).json({ error: 'File not found.' });
        return;
      }
      const { sheet, selectedColumns, rowStart, rowEnd, selectedSheets, sheetSelections } = req.body ?? {};
      const document = { ...applyConvertWorkbookSelection((await loadWorkbook(fullPath)).document, { selectedSheet: sheet, selectedColumns, rowStart, rowEnd, selectedSheets, sheetSelections }), generatedAt: new Date().toISOString() };
      const jsonPath = options.jsonPath ?? path.join(projectRoot, 'output', 'workbook.json');
      await fs.promises.mkdir(path.dirname(jsonPath), { recursive: true });
      await fs.promises.writeFile(jsonPath, JSON.stringify(document, null, 2));

      const database = await WorkflowDatabase.open(options.databasePath);
      try {
        const runId = await database.createRun(fullPath);
        await database.saveWorkbook(runId, document);
        res.json({ status: 'ok', runId, worksheetCount: document.worksheets.length });
      } finally {
        await database.close();
      }
    } catch (err) {
      next(err);
    }
  });

  app.get('/api/workbook/worksheets', async (_req, res, next) => {
    try {
      const jsonPath = options.jsonPath ?? path.join(projectRoot, 'output', 'workbook.json');
      if (!fs.existsSync(jsonPath)) {
        res.json([]);
        return;
      }
      const workbook = JSON.parse(await fs.promises.readFile(jsonPath, 'utf-8'));
      const sheets = (workbook.worksheets ?? []).map((sheet: { name: string; rows: unknown[] }) => ({ name: sheet.name, rowCount: sheet.rows?.length ?? 0 }));
      res.json(sheets);
    } catch (err) {
      next(err);
    }
  });

  // Column/row preview for the "Convert Workbook to JSON" node's config form, so a user can pick exactly
  // which columns and row range should be included the next time the workbook is converted.
  app.get('/api/workbook/worksheets/:name/preview', async (req, res, next) => {
    try {
      const jsonPath = options.jsonPath ?? path.join(projectRoot, 'output', 'workbook.json');
      if (!fs.existsSync(jsonPath)) {
        res.json({ columns: [], rowCount: 0, sampleRows: [] });
        return;
      }
      const workbook = JSON.parse(await fs.promises.readFile(jsonPath, 'utf-8'));
      const sheet = (workbook.worksheets ?? []).find((s: { name: string }) => s.name === req.params.name);
      if (!sheet) {
        res.json({ columns: [], rowCount: 0, sampleRows: [] });
        return;
      }
      const columnNumbers = [...new Set<number>(sheet.rows.flatMap((row: { cells: Array<{ column: number }> }) => row.cells.map((cell) => cell.column)))];
      const headerRow = sheet.rows[0];
      const columns = sheet.metadata?.columns ?? columnNumbers.map((columnNumber) => {
        const headerCell = headerRow?.cells.find((c: { column: number }) => c.column === columnNumber);
        return { column: columnNumber, label: headerCell?.value != null ? String(headerCell.value) : `Column ${columnNumber}` };
      });
      const sampleRows = sheet.rows.slice(0, 10).map((row: { row: number; cells: Array<{ column: number; value: unknown }> }) => ({
        row: row.row,
        values: row.cells.map((c) => c.value),
      }));
      res.json({ columns, rowCount: sheet.rows.length, sampleRows });
    } catch (err) {
      next(err);
    }
  });

  app.post('/api/wiql/count', async (req, res, next) => {
    try {
      const { wiql, project, nodeName } = req.body ?? {};
      if (typeof wiql !== 'string' || !wiql.trim()) {
        res.status(400).json({ error: 'wiql is required' });
        return;
      }
      const url = process.env.AZURE_DEVOPS_ORG_URL || (process.env.ADO_ORGANIZATION ? `https://dev.azure.com/${process.env.ADO_ORGANIZATION}` : undefined);
      const authorization = req.header('authorization') ?? '';
      const bearerToken = authorization.match(/^Bearer\s+(.+)$/i)?.[1];
      const effectiveBearer = bearerToken || cachedEntraToken;
      const token = process.env.AZURE_DEVOPS_PAT;
      if (!url || (!token && !effectiveBearer)) {
        res.status(400).json({ error: 'Set AZURE_DEVOPS_ORG_URL plus AZURE_DEVOPS_PAT, or sign in with Entra ID, to test a WIQL query from the web app.' });
        return;
      }
      const auth: AzureDevOpsAuth = effectiveBearer ? { type: 'entra', token: effectiveBearer } : { type: 'pat', token: token! };
      const count = await countWorkItemsByWiql(url, auth, wiql, typeof project === 'string' ? project : undefined);
      const targetNode = typeof nodeName === 'string' ? nodeName : 'fetch-work-items';
      const at = new Date().toISOString();
      try {
        const database = await WorkflowDatabase.open(options.databasePath);
        try { await database.setSyncState(`wiql-count:${targetNode}`, JSON.stringify({ count, at })); }
        finally { await database.close(); }
      } catch (error) {
        LoggerService.trace('warn', 'server', `Unable to remember test query count: ${error instanceof Error ? error.message : String(error)}`);
      }
      broadcast({ type: 'wiql-count', nodeName: targetNode, count });
      res.json({ count, at });
    } catch (err) {
      next(err);
    }
  });

  if (hasBuiltWebApp) {
    app.get('/', (_req, res) => res.sendFile(path.join(distPublicPath, 'index.html')));
  }
  app.use('/favorcon.ico', express.static(path.join(distPublicPath, 'favorcon.ico')));
  app.use(LoggerService.notFoundMiddleware);
  app.use(LoggerService.errorMiddleware);

  const httpServer = createHttpServer(app);

  const wss = new WebSocketServer({ server: httpServer, path: '/ws' });
  function broadcast(event: unknown): void {
    const payload = JSON.stringify(event);
    for (const client of wss.clients) {
      if (client.readyState === WebSocket.OPEN) client.send(payload);
    }
  }

  await ensureLoopbackPortFree(PORT, HOST);
  await new Promise<void>((resolve, reject) => {
    httpServer.once('error', reject);
    httpServer.listen(PORT, HOST, () => {
      httpServer.removeListener('error', reject);
      resolve();
    });
  });
  const url = `http://${HOST}:${PORT}`;
  LoggerService.trace('info', 'server', `Loopback results server listening at ${url}`);

  if (options.launchBrowser !== false) {
    setTimeout(async () => {
      const viteListening = await isLoopbackPortListening(5173, HOST);
      if (viteListening) {
        LoggerService.trace('info', 'server', 'Vite dev server is active on http://127.0.0.1:5173; Edge launch handled by Web UI dev server.');
        return;
      }
      launchAppMode({ url, browser: options.targetBrowser || (process.env.TARGET_BROWSER as any) || 'msedge' });
    }, 900);
  }

  return {
    url,
    close: () => new Promise<void>((resolve, reject) => {
      wss.close();
      httpServer.close((err) => (err ? reject(err) : resolve()));
      viteDevServer?.close();
    }),
    broadcastNodeState: (nodeName: string, status: string, error?: string) => broadcast({ type: 'node-state', nodeName, status, error }),
    broadcastSearchTrace: (event: SearchTraceEvent) => broadcast({ type: 'search-trace', ...event }),
    broadcastProcessTrace: (event: ProcessTraceEvent) => broadcast({ type: 'process-trace', ...event }),
  };
}

// Allow running the results server standalone (e.g. 'tsx src/server.ts' or 'node dist/server.js')
// against the default output database, without re-running the workbook workflow.
if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  const databasePath = path.resolve(projectRoot, 'output', 'workflow.db');
  startServer({ databasePath, launchBrowser: !process.argv.includes('--no-browser') }).catch((err) => {
    LoggerService.trace('critical', 'server', `Fatal server startup error: ${err.message}`);
    process.exitCode = 1;
  });
}
