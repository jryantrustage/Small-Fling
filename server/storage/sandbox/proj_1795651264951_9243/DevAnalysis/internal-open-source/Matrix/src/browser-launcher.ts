import { exec } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import path from 'node:path';
import { LoggerService } from './logger-service.js';

/**
 * Ensures a loopback TCP port (e.g. 4300 or 5173) is free before starting a server.
 * If a stale local process from a previous session is holding the port, it is terminated so
 */
export async function ensureLoopbackPortFree(port: number, host = '127.0.0.1'): Promise<void> {
  const isOccupied = await new Promise<boolean>((resolve) => {
    const tester = net.createServer();
    tester.once('error', (err: NodeJS.ErrnoException) => {
      resolve(err.code === 'EADDRINUSE');
    });
    tester.once('listening', () => {
      tester.close(() => resolve(false));
    });
    tester.listen(port, host);
  });

  if (!isOccupied) return;

  LoggerService.trace('warn', 'server', `Port ${host}:${port} is occupied by a previous process; reclaiming port ${port}...`);

  if (process.platform === 'win32') {
    await new Promise<void>((resolve) => {
      exec(`netstat -ano -p tcp`, (err, stdout) => {
        if (err || !stdout) {
          resolve();
          return;
        }
        const pids = new Set<number>();
        for (const line of stdout.split(/\r?\n/)) {
          const trimmed = line.trim();
          if (!trimmed.startsWith('TCP')) continue;
          const parts = trimmed.split(/\s+/);
          if (parts.length < 5) continue;
          const localAddr = parts[1];
          const state = parts[3];
          const pid = Number.parseInt(parts[4], 10);
          if (
            state === 'LISTENING' &&
            localAddr.endsWith(`:${port}`) &&
            Number.isInteger(pid) &&
            pid > 0 &&
            pid !== process.pid
          ) {
            pids.add(pid);
          }
        }
        if (pids.size === 0) {
          resolve();
          return;
        }
        const killCmd = [...pids].map((pid) => `Stop-Process -Id ${pid} -Force -ErrorAction SilentlyContinue`).join('; ');
        exec(`powershell -NoProfile -Command "${killCmd}"`, () => {
          setTimeout(resolve, 350);
        });
      });
    });
  } else {
    await new Promise<void>((resolve) => {
      exec(`lsof -ti tcp:${port}`, (err, stdout) => {
        if (err || !stdout) {
          resolve();
          return;
        }
        const pids = stdout
          .split(/\r?\n/)
          .map((s) => Number.parseInt(s.trim(), 10))
          .filter((pid) => Number.isInteger(pid) && pid > 0 && pid !== process.pid);
        for (const pid of pids) {
          try { process.kill(pid, 'SIGKILL'); } catch { /* ignore */ }
        }
        setTimeout(resolve, 300);
      });
    });
  }
}

export function isLoopbackPortListening(port: number, host = '127.0.0.1'): Promise<boolean> {
  return new Promise((resolve) => {
    const socket = net.createConnection({ port, host });
    socket.setTimeout(350);
    socket.once('connect', () => {
      socket.destroy();
      resolve(true);
    });
    socket.once('timeout', () => {
      socket.destroy();
      resolve(false);
    });
    socket.once('error', () => {
      socket.destroy();
      resolve(false);
    });
  });
}

export interface LaunchOptions {
  url: string;
  browser?: 'msedge' | 'edge' | 'chrome' | 'auto';
}

/** Resolves the full filesystem path for Microsoft Edge on Windows if present. */
export function getEdgePath(): string {
  const candidates = [
    'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
    path.join(process.env.LOCALAPPDATA || '', 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
  ];
  for (const candidate of candidates) {
    try {
      if (candidate && fs.existsSync(candidate)) return `"${candidate}"`;
    } catch { /* ignore and try next candidate */ }
  }
  return 'msedge';
}

/** Resolves the full filesystem path for Google Chrome on Windows if present. */
export function getChromePath(): string {
  const candidates = [
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
    path.join(process.env.LOCALAPPDATA || '', 'Google', 'Chrome', 'Application', 'chrome.exe'),
  ];
  for (const candidate of candidates) {
    try {
      if (candidate && fs.existsSync(candidate)) return `"${candidate}"`;
    } catch { /* ignore and try next candidate */ }
  }
  return 'chrome';
}

/** Builds the CLI spawn command for Microsoft Edge or Google Chrome in App Mode. */
export function getLaunchCommand(options: LaunchOptions, platform: string = process.platform): string {
  const { url, browser = 'auto' } = options;
  const isWindows = platform === 'win32';
  const chosenBrowser = (browser !== 'auto' ? browser : process.env.TARGET_BROWSER || 'msedge').toLowerCase();
  const proxyFlags = '--no-proxy-server --proxy-bypass-list="<-loopback>;127.0.0.1;localhost"';

  if (isWindows) {
    const edgeExe = getEdgePath();
    const chromeExe = getChromePath();
    if (chosenBrowser === 'chrome') return `start "" ${chromeExe} --app="${url}" ${proxyFlags}`;
    return `start "" ${edgeExe} --app="${url}" ${proxyFlags}`;
  }
  if (platform === 'darwin') {
    return chosenBrowser === 'chrome'
      ? `open -a "Google Chrome" --args --app="${url}" ${proxyFlags}`
      : `open -a "Microsoft Edge" --args --app="${url}" ${proxyFlags}`;
  }
  return chosenBrowser === 'chrome' ? `google-chrome --app="${url}" ${proxyFlags}` : `microsoft-edge --app="${url}" ${proxyFlags}`;
}

/** Spawns Microsoft Edge (or Chrome) in minimal Window App Mode (--app=URL), with system-shell fallback. */
export function launchAppMode(options: LaunchOptions): string {
  const command = getLaunchCommand(options);
  LoggerService.trace('info', 'browser-launcher', `Launching browser in App Mode targeting ${options.url}`, { command });

  exec(command, (err) => {
    if (err) {
      LoggerService.trace('warn', 'browser-launcher', `Primary browser launch failed, falling back to default system shell open: ${err.message}`);
      const fallbackCmd = process.platform === 'win32' ? `start "" "${options.url}"` : `open "${options.url}"`;
      exec(fallbackCmd, (fallbackErr) => {
        if (fallbackErr) {
          LoggerService.trace('error', 'browser-launcher', `System shell open fallback also failed: ${fallbackErr.message}`);
        } else {
          LoggerService.trace('info', 'browser-launcher', `Fallback browser window launched targeting ${options.url}`);
        }
      });
    } else {
      LoggerService.trace('info', 'browser-launcher', `Browser window successfully launched targeting ${options.url}`);
    }
  });

  return command;
}
