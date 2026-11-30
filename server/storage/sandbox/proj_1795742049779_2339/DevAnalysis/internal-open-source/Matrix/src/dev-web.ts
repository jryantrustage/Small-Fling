import 'dotenv/config';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createServer as createViteServer } from 'vite';
import { ensureLoopbackPortFree, isLoopbackPortListening, launchAppMode } from './browser-launcher.js';
import { LoggerService } from './logger-service.js';
import { startServer } from './server.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const projectRoot = path.resolve(__dirname, '..');
const HOST = '127.0.0.1';
const VITE_PORT = 5173;
const API_PORT = process.env.PORT ? Number.parseInt(process.env.PORT, 10) : 4300;

async function waitForApiOrStartFallback(): Promise<void> {
  // When launched via the Compound configuration, "Debug Results Server" starts concurrently.
  // Poll briefly for port 4300; if not listening (e.g. "Debug Web UI (Edge)" launched standalone), start it here.
  for (let i = 0; i < 8; i += 1) {
    if (await isLoopbackPortListening(API_PORT, HOST)) {
      LoggerService.trace('info', 'dev-web', `Detected Results API server listening at http://${HOST}:${API_PORT}`);
      return;
    }
    await new Promise((r) => setTimeout(r, 350));
  }

  LoggerService.trace('info', 'dev-web', `Starting embedded Results API server on http://${HOST}:${API_PORT}...`);
  const databasePath = path.resolve(projectRoot, 'output', 'workflow.db');
  await startServer({ databasePath, launchBrowser: false });
}

async function main(): Promise<void> {
  const skipBrowser = process.argv.includes('--no-browser');

  await ensureLoopbackPortFree(VITE_PORT, HOST);
  await waitForApiOrStartFallback();

  const vite = await createViteServer({
    root: projectRoot,
    configFile: path.join(projectRoot, 'vite.config.ts'),
    server: {
      host: HOST,
      port: VITE_PORT,
      strictPort: true,
    },
  });

  await vite.listen();
  const url = `http://${HOST}:${VITE_PORT}`;
  LoggerService.trace('info', 'dev-web', `Vite Web UI server listening at ${url} (proxying /api and /ws -> http://${HOST}:${API_PORT})`);

  if (!skipBrowser) {
    launchAppMode({ url, browser: 'msedge' });
  }
}

main().catch((err) => {
  LoggerService.trace('critical', 'dev-web', `Failed to start Web UI dev server: ${err instanceof Error ? err.message : String(err)}`);
  process.exitCode = 1;
});
