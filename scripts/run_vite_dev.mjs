#!/usr/bin/env node
/**
 * Resilient auto-restarting supervisor for the Small-Fling Vite dev server.
 *
 * Prevents silent web-server abends and port-5173 collisions by:
 * 1. Proactively detecting and reclaiming any stale listener on the target port
 *    (via `scripts/free_ports.ps1`) before spawning Vite and on rapid EADDRINUSE exits.
 * 2. Running Vite directly via Node (avoiding npm/cmd wrapper signal issues) with
 *    stdin detached + CI=true so ConPTY/terminal stdin EOF cannot trigger Vite's
 *    `process.stdin.on('end', closeServerAndExit)` shutdown hook.
 * 3. Logging every launch, unexpected exit code/signal, port reclaim, and restart to
 *    `server/storage/logs/vite_web.log` and `server/storage/logs/vite_crash.log`.
 * 4. Automatically restarting Vite with bounded backoff if it exits unexpectedly,
 *    while terminating the full child process tree cleanly on SIGINT / SIGTERM / SIGHUP.
 */

import { spawn, spawnSync } from 'node:child_process'
import fs from 'node:fs'
import net from 'node:net'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const PROJECT_ROOT = path.resolve(__dirname, '..')
const WEB_DIR = path.join(PROJECT_ROOT, 'web')
const VITE_BIN = path.join(WEB_DIR, 'node_modules', 'vite', 'bin', 'vite.js')
const FREE_PORTS_SCRIPT = path.join(PROJECT_ROOT, 'scripts', 'free_ports.ps1')
const LOG_DIR = path.join(PROJECT_ROOT, 'server', 'storage', 'logs')
const VITE_LOG_FILE = path.join(LOG_DIR, 'vite_web.log')
const VITE_CRASH_LOG_FILE = path.join(LOG_DIR, 'vite_crash.log')

const MAX_RAPID_CRASHES = 5
const HEALTHY_UPTIME_MS = 30_000

function appendLog(filePath, level, message) {
  try {
    fs.mkdirSync(LOG_DIR, { recursive: true })
    const line = `${new Date().toISOString()} [supervisor pid=${process.pid}] [${level}] ${message}\n`
    fs.appendFileSync(filePath, line, 'utf8')
  } catch {
    // never crash on logging I/O
  }
}

const rawArgs = process.argv.slice(2)
const viteArgs = rawArgs[0] === '--' ? rawArgs.slice(1) : rawArgs

// Support override command via env for automated testing of supervisor restart behavior
const customScript = process.env.SMALL_FLING_VITE_SUPERVISOR_TARGET || ''
const targetEntry = customScript ? path.resolve(customScript) : VITE_BIN
const targetCwd = customScript ? process.cwd() : WEB_DIR

function parseTargetPort(args) {
  for (let i = 0; i < args.length; i += 1) {
    const a = args[i]
    if (a === '--port' || a === '-p') {
      const next = Number(args[i + 1])
      if (Number.isInteger(next) && next > 0 && next <= 65535) return next
    } else if (a.startsWith('--port=')) {
      const val = Number(a.slice('--port='.length))
      if (Number.isInteger(val) && val > 0 && val <= 65535) return val
    }
  }
  return customScript ? 0 : 5173
}

const TARGET_PORT = parseTargetPort(viteArgs)

function canBindPort(port, host) {
  return new Promise((resolve) => {
    const srv = net.createServer()
    srv.unref()
    srv.once('error', () => resolve(false))
    srv.once('listening', () => {
      srv.close(() => resolve(true))
    })
    srv.listen({ port, host, exclusive: true })
  })
}

async function isPortOccupied(port) {
  if (!port || port <= 0) return false
  const canBindAny = await canBindPort(port, '0.0.0.0')
  if (!canBindAny) return true
  const canBindLoopback = await canBindPort(port, '127.0.0.1')
  return !canBindLoopback
}

async function ensureTargetPortFree(reason) {
  if (!TARGET_PORT || TARGET_PORT <= 0) return true
  if (!(await isPortOccupied(TARGET_PORT))) return true

  const msg = `Port ${TARGET_PORT} is occupied (${reason}) — reclaiming stale listener before starting Vite...`
  appendLog(VITE_LOG_FILE, 'WARN', msg)
  console.warn(`[Vite Supervisor] ${msg}`)

  if (process.platform === 'win32' && fs.existsSync(FREE_PORTS_SCRIPT)) {
    const res = spawnSync(
      'powershell.exe',
      [
        '-NoProfile',
        '-ExecutionPolicy',
        'Bypass',
        '-File',
        FREE_PORTS_SCRIPT,
        '-Ports',
        String(TARGET_PORT),
        '-TimeoutMs',
        '5000',
        '-ExcludePids',
        String(process.pid),
      ],
      { encoding: 'utf8', timeout: 10_000 }
    )
    const out = `${res.stdout || ''} ${res.stderr || ''}`.trim().replace(/\s+/g, ' ')
    appendLog(VITE_LOG_FILE, res.status === 0 ? 'INFO' : 'ERROR', `free_ports.ps1 exit=${res.status}: ${out}`)
  }

  // Wait briefly for OS socket release
  const deadline = Date.now() + 3000
  while (Date.now() < deadline) {
    if (!(await isPortOccupied(TARGET_PORT))) {
      appendLog(VITE_LOG_FILE, 'INFO', `Port ${TARGET_PORT} confirmed free and ready for Vite bind.`)
      return true
    }
    await new Promise((r) => setTimeout(r, 150))
  }

  const stillBusy = `Port ${TARGET_PORT} is still occupied after reclaim attempt.`
  appendLog(VITE_CRASH_LOG_FILE, 'PORT_OCCUPIED', stillBusy)
  appendLog(VITE_LOG_FILE, 'ERROR', stillBusy)
  console.error(`[Vite Supervisor] ${stillBusy}`)
  return false
}

let child = null
let shuttingDown = false
let rapidCrashCount = 0
let restartCount = 0
let restartTimer = null

function forceKillChildTree(pid) {
  if (!pid) return
  if (process.platform === 'win32') {
    try {
      spawnSync('taskkill.exe', ['/F', '/T', '/PID', String(pid)], { stdio: 'ignore', timeout: 3000 })
    } catch {
      // ignore
    }
  } else {
    try {
      process.kill(pid, 'SIGKILL')
    } catch {
      // ignore
    }
  }
}

async function startChild() {
  if (shuttingDown) return

  if (TARGET_PORT > 0) {
    await ensureTargetPortFree(`pre-launch attempt #${restartCount + 1}`)
  }
  if (shuttingDown) return

  const launchedAt = Date.now()
  appendLog(
    VITE_LOG_FILE,
    'INFO',
    `Launching Vite dev server (attempt #${restartCount + 1}): node ${targetEntry} ${viteArgs.join(' ')}`
  )

  child = spawn(process.execPath, [targetEntry, ...viteArgs], {
    cwd: targetCwd,
    // Keep stdout/stderr inherited for VS Code problemMatcher; detach stdin so terminal EOF cannot exit Vite.
    stdio: ['ignore', 'inherit', 'inherit'],
    env: {
      ...process.env,
      // Prevent Vite's setupSIGTERMListener from binding process.stdin.on('end', closeServerAndExit).
      CI: 'true',
      FORCE_COLOR: process.env.FORCE_COLOR || '1',
      SMALL_FLING_VITE_SUPERVISED: '1',
    },
  })

  child.on('error', (err) => {
    const msg = `Failed to spawn Vite child process: ${err?.code || err?.name}: ${err?.message || err}`
    appendLog(VITE_CRASH_LOG_FILE, 'SPAWN_ERROR', msg)
    appendLog(VITE_LOG_FILE, 'ERROR', msg)
    console.error(`[Vite Supervisor] ${msg}`)
  })

  child.on('exit', async (code, signal) => {
    const livedMs = Date.now() - launchedAt
    child = null

    if (shuttingDown) {
      appendLog(VITE_LOG_FILE, 'INFO', `Vite stopped cleanly during shutdown (code=${code}, signal=${signal}, lived=${Math.round(livedMs / 1000)}s)`)
      process.exit(0)
      return
    }

    const detail = `Vite exited unexpectedly (code=${code}, signal=${signal}, uptime=${Math.round(livedMs / 1000)}s, restarts=${restartCount})`
    appendLog(VITE_CRASH_LOG_FILE, 'UNEXPECTED_EXIT', detail)
    appendLog(VITE_LOG_FILE, 'ERROR', detail)

    if (livedMs >= HEALTHY_UPTIME_MS) {
      rapidCrashCount = 0
    } else {
      rapidCrashCount += 1
    }

    if (rapidCrashCount >= MAX_RAPID_CRASHES) {
      const haltMsg = `Halting supervisor after ${rapidCrashCount} consecutive rapid crashes (<${HEALTHY_UPTIME_MS / 1000}s each). Inspect ${VITE_CRASH_LOG_FILE}.`
      appendLog(VITE_CRASH_LOG_FILE, 'SUPERVISOR_HALT', haltMsg)
      appendLog(VITE_LOG_FILE, 'ERROR', haltMsg)
      console.error(`[Vite Supervisor] ${haltMsg}`)
      process.exit(code || 1)
      return
    }

    restartCount += 1
    const delayMs = Math.min(10_000, 1000 * Math.pow(2, Math.min(rapidCrashCount, 3)))
    console.warn(`[Vite Supervisor] ${detail} — auto-restarting in ${delayMs}ms...`)
    restartTimer = setTimeout(() => {
      restartTimer = null
      void startChild()
    }, delayMs)
  })
}

function shutdown(sig) {
  if (shuttingDown) return
  shuttingDown = true
  if (restartTimer) {
    clearTimeout(restartTimer)
    restartTimer = null
  }
  appendLog(VITE_LOG_FILE, 'INFO', `Supervisor received ${sig}; stopping Vite child...`)
  if (child && !child.killed) {
    const childPid = child.pid
    try {
      child.kill('SIGTERM')
    } catch {
      // ignore
    }
    const forceTimer = setTimeout(() => {
      if (child && !child.killed) {
        appendLog(VITE_LOG_FILE, 'WARN', `Force-killing Vite child tree pid=${childPid} after ${sig} grace timeout`)
        forceKillChildTree(childPid)
      }
      process.exit(0)
    }, 1500)
    forceTimer.unref()
  } else {
    process.exit(0)
  }
}

process.on('SIGINT', () => shutdown('SIGINT'))
process.on('SIGTERM', () => shutdown('SIGTERM'))
process.on('SIGHUP', () => shutdown('SIGHUP'))

void startChild()
