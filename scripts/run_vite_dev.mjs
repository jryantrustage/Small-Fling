#!/usr/bin/env node
/**
 * Resilient auto-restarting supervisor for the Small-Fling Vite dev server.
 *
 * Prevents silent web-server abends by:
 * 1. Running Vite directly via Node (avoiding npm/cmd wrapper signal issues) with
 *    stdin detached + CI=true so ConPTY/terminal stdin EOF cannot trigger Vite's
 *    `process.stdin.on('end', closeServerAndExit)` shutdown hook.
 * 2. Logging every launch, unexpected exit code/signal, and automatic restart to
 *    `server/storage/logs/vite_web.log` and `server/storage/logs/vite_crash.log`.
 * 3. Automatically restarting Vite with bounded backoff if it exits unexpectedly,
 *    while shutting down cleanly without restarting on SIGINT / SIGTERM / SIGHUP.
 */

import { spawn } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const PROJECT_ROOT = path.resolve(__dirname, '..')
const WEB_DIR = path.join(PROJECT_ROOT, 'web')
const VITE_BIN = path.join(WEB_DIR, 'node_modules', 'vite', 'bin', 'vite.js')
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

let child = null
let shuttingDown = false
let rapidCrashCount = 0
let restartCount = 0
let restartTimer = null

function startChild() {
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

  child.on('exit', (code, signal) => {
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
      startChild()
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
    try {
      child.kill('SIGTERM')
    } catch {
      // ignore
    }
    const forceTimer = setTimeout(() => {
      try {
        if (child && !child.killed) child.kill('SIGKILL')
      } catch {
        // ignore
      }
      process.exit(0)
    }, 2000)
    forceTimer.unref()
  } else {
    process.exit(0)
  }
}

process.on('SIGINT', () => shutdown('SIGINT'))
process.on('SIGTERM', () => shutdown('SIGTERM'))
process.on('SIGHUP', () => shutdown('SIGHUP'))

startChild()
