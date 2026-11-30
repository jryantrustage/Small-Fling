import 'dotenv/config';
import { mkdir } from 'node:fs/promises';
import path from 'node:path';
import { LoggerService } from './logger-service.js';
import { startServer } from './server.js';
import { resolveWorkbookPath } from './workbook-path.js';
import { runWorkflow } from './workflow-runner.js';
import { WorkflowDatabase } from './database.js';
import { loadGraph } from './workflow-store.js';

function option(name: string, fallback?: string): string | undefined {
  const index = process.argv.indexOf(name);
  return index >= 0 ? process.argv[index + 1] : fallback;
}

const projectRoot = path.resolve(import.meta.dirname, '..');
let workbookPath = '';
const jsonPath = path.resolve(option('--json', path.join(projectRoot, 'output', 'workbook.json'))!);
const databasePath = path.resolve(option('--database', path.join(projectRoot, 'output','workflow.db'))!);
const mediaPath = path.resolve(option('--media', path.join(projectRoot, 'output', 'media'))!);
const maxPhrases = Number(option('--max-phrases', '0'));
const skipAzure = process.argv.includes('--no-azure');
const useEntraAuth = process.argv.includes('--entra');
const syncContent = process.argv.includes('--sync-content');
const skipResultsBrowser = process.argv.includes('--no-browser');

if (!Number.isInteger(maxPhrases) || maxPhrases < 0) throw new Error('--max-phrases must be zero (unlimited) or a positive integer.');

await mkdir(path.dirname(jsonPath), { recursive: true });
await mkdir(path.dirname(databasePath), { recursive: true });
const discoveryDatabase = await WorkflowDatabase.open(databasePath);
try {
  const graph = await loadGraph(discoveryDatabase);
  const configs = await discoveryDatabase.getNodeConfigs();
  if (process.argv.includes('--workbook') || graph.nodes.some((node) => node.type === 'convert-workbook-to-json' && !configs[node.id]?.selectedFile)) workbookPath = resolveWorkbookPath(process.argv, projectRoot);
} finally { await discoveryDatabase.close(); }

// Start the results web app immediately; it is a persistent loopback process that stays running
// regardless of whether a workflow run is ever triggered. Runs are now invoked on demand - either by
// this CLI's one-shot run below, or by clicking "Run Workflow" in the browser (POST /api/workflow/run).
const server = await startServer({ databasePath, mediaPath, jsonPath, launchBrowser: !skipResultsBrowser });

const database = await WorkflowDatabase.open(databasePath);
try {
  const { workbook, phrases, matches } = await runWorkflow(database, { workbookPath, jsonPath, mediaPath, inputDir: path.join(projectRoot, 'input'), maxPhrases, skipAzure, useEntraAuth, syncContent }, {
    onNodeState: (name, status, error) => {
      LoggerService.trace(status === 'failed' ? 'error' : 'info', 'workflow', `Node '${name}' -> ${status}${error ? `: ${error}` : ''}`);
      server.broadcastNodeState(name, status, error);
    },
    onSearchTrace: (event) => server.broadcastSearchTrace(event),
  });
  LoggerService.trace('info', 'workflow', `Completed run: ${workbook.worksheets.length} worksheets, ${phrases.length} search phrases, ${matches.length} work-item matches.`);
  console.log(`Completed run: ${workbook.worksheets.length} worksheets, ${phrases.length} search phrases, ${matches.length} work-item matches.`);
  console.log(`JSON: ${jsonPath}`);
  console.log(`SQLite: ${databasePath}`);
} finally {
  await database.close();
}
