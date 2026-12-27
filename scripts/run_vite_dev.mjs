#!/usr/bin/env node
/**
 * Resilient auto-restarting supervisor for the Rehydrate Vite dev server.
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
const FASTAPI_SUPERVISOR_SCRIPT = path.join(PROJECT_ROOT, 'scripts', 'run_fastapi_server.py')
const LOG_DIR = path.join(PROJECT_ROOT, 'server', 'storage', 'logs')
const VITE_LOG_FILE = path.join(LOG_DIR, 'vite_web.log')
const VITE_CRASH_LOG_FILE = path.join(LOG_DIR, 'vite_crash.log')
const FASTAPI_STATE_FILE = path.join(LOG_DIR, 'fastapi_supervisor.json')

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

function envFirst(...names) {
  for (const n of names) {
    if (process.env[n] !== undefined && process.env[n] !== '') return process.env[n]
  }
  return undefined
}

// Support override command via env for automated testing of supervisor restart behavior
const customScript = envFirst('REHYDRATE_VITE_SUPERVISOR_TARGET', 'SMALL_FLING_VITE_SUPERVISOR_TARGET') || ''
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

// FastAPI backend self-healing watchdog configuration:
// Enabled by default for standard studio runs (no custom test target) unless explicitly disabled
// via REHYDRATE_AUTO_ENSURE_BACKEND=0. Never interferes with an active/starting debugpy or
// standalone FastAPI supervisor; only self-heals when port 8000 is persistently ECONNREFUSED
// with zero backend processes running.
const BACKEND_PORT = Number(envFirst('REHYDRATE_BACKEND_PORT', 'SMALL_FLING_BACKEND_PORT', 'SERVER_PORT') || 8000)
const autoEnsureRaw = envFirst('REHYDRATE_AUTO_ENSURE_BACKEND', 'SMALL_FLING_AUTO_ENSURE_BACKEND')
const AUTO_ENSURE_BACKEND = autoEnsureRaw !== undefined ? autoEnsureRaw !== '0' : !customScript
const BACKEND_WATCHDOG_GRACE_MS = Math.max(
  0,
  Number(envFirst('REHYDRATE_BACKEND_WATCHDOG_GRACE_MS', 'SMALL_FLING_BACKEND_WATCHDOG_GRACE_MS') || 12_000)
)
const BACKEND_WATCHDOG_INTERVAL_MS = Math.max(
  250,
  Number(envFirst('REHYDRATE_BACKEND_WATCHDOG_INTERVAL_MS', 'SMALL_FLING_BACKEND_WATCHDOG_INTERVAL_MS') || 5_000)
)
const BACKEND_WATCHDOG_THRESHOLD = Math.max(
  1,
  Number(envFirst('REHYDRATE_BACKEND_WATCHDOG_THRESHOLD', 'SMALL_FLING_BACKEND_WATCHDOG_THRESHOLD') || 5)
)
const BACKEND_WATCHDOG_COOLDOWN_MS = Math.max(
  2_000,
  Number(envFirst('REHYDRATE_BACKEND_WATCHDOG_COOLDOWN_MS', 'SMALL_FLING_BACKEND_WATCHDOG_COOLDOWN_MS') || 30_000)
)
const BACKEND_WATCHDOG_HUNG_THRESHOLD = Math.max(
  BACKEND_WATCHDOG_THRESHOLD + 2,
  Number(envFirst('REHYDRATE_BACKEND_WATCHDOG_HUNG_THRESHOLD', 'SMALL_FLING_BACKEND_WATCHDOG_HUNG_THRESHOLD') || 18)
)
const PYTHON_EXECUTABLE = envFirst('REHYDRATE_PYTHON', 'SMALL_FLING_PYTHON') || 'python'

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
let managedBackendChild = null
let backendWatchdogTimer = null
let backendWatchdogStartTimer = null
let backendWatchdogBusy = false
let consecutiveBackendRefused = 0
let lastBackendAutoLaunchAt = 0
let shuttingDown = false
let rapidCrashCount = 0
let restartCount = 0
let restartTimer = null

function isPidAlive(pid) {
  if (!Number.isInteger(pid) || pid <= 0) return false
  try {
    process.kill(pid, 0)
    return true
  } catch {
    return false
  }
}

function probeBackendTcp(port) {
  return new Promise((resolve) => {
    if (!port || port <= 0) {
      resolve('disabled')
      return
    }
    const sock = net.createConnection({ host: '127.0.0.1', port })
    let settled = false
    const finish = (status) => {
      if (settled) return
      settled = true
      try {
        sock.destroy()
      } catch {
        // ignore
      }
      resolve(status)
    }
    sock.setTimeout(1500)
    sock.once('connect', () => finish('open'))
    sock.once('timeout', () => finish('timeout'))
    sock.once('error', (err) => {
      const code = err && typeof err === 'object' ? err.code : ''
      finish(code === 'ECONNREFUSED' ? 'refused' : 'error')
    })
  })
}

function inspectActiveExternalBackendProcess() {
  // 1. Check FastAPI supervisor state file (matching the monitored port)
  const statePath =
    BACKEND_PORT === 8000
      ? FASTAPI_STATE_FILE
      : path.join(LOG_DIR, `fastapi_supervisor_${BACKEND_PORT}.json`)
  try {
    if (fs.existsSync(statePath)) {
      const state = JSON.parse(fs.readFileSync(statePath, 'utf8'))
      if (Number(state?.port) === BACKEND_PORT) {
        const supPid = Number(state?.supervisor_pid || 0)
        const childPid = Number(state?.child_pid || 0)
        if (isPidAlive(supPid) || isPidAlive(childPid)) {
          return {
            active: true,
            pid: isPidAlive(childPid) ? childPid : supPid,
            isDebugpy: false,
            isSupervised: true,
          }
        }
      }
    }
  } catch {
    // ignore malformed or racing state file
  }

  // 2. On Windows, verify no debugpy, standalone python server/main.py, run_fastapi_server.py,
  // or ports:clean server task is mid-startup. Use -EncodedCommand (UTF-16LE Base64) so
  // PowerShell CLI argument parsing never strips quotes around -Filter or regex patterns.
  const customPattern = envFirst('REHYDRATE_EXTERNAL_BACKEND_PATTERN', 'SMALL_FLING_EXTERNAL_BACKEND_PATTERN') || ''
  const shouldInspectProcesses =
    process.platform === 'win32' &&
    (Boolean(customPattern) || (BACKEND_PORT === 8000 && !envFirst('REHYDRATE_FASTAPI_SUPERVISOR_TARGET', 'SMALL_FLING_FASTAPI_SUPERVISOR_TARGET')))
  if (shouldInspectProcesses) {
    try {
      const matchExpr =
        customPattern ||
        '(^|[\\\\/\\s"\'])server[\\\\/]main\\.py|run_fastapi_server\\.py|free_ports\\.ps1.*8000'
      const escapedExpr = matchExpr.replace(/'/g, "''")
      const psScript = [
        `$pat = '${escapedExpr}'`,
        "$procs = Get-CimInstance Win32_Process -Filter \"Name LIKE 'python%' OR Name LIKE 'powershell%'\" -ErrorAction SilentlyContinue",
        '$hit = $procs | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -and ($_.CommandLine -match $pat) } | Select-Object -First 1',
        'if ($hit) { $dbg = if ($hit.CommandLine -match "debugpy") { "1" } else { "0" }; Write-Output "$($hit.ProcessId)|$dbg" }',
      ].join('; ')
      const encoded = Buffer.from(psScript, 'utf16le').toString('base64')
      const res = spawnSync('powershell.exe', ['-NoProfile', '-EncodedCommand', encoded], {
        encoding: 'utf8',
        timeout: 5000,
      })
      const rawLine = (res.stdout || '').trim()
      if (rawLine) {
        const [pidTok, dbgTok] = rawLine.split('|')
        const foundPid = Number(pidTok)
        if (Number.isInteger(foundPid) && foundPid > 0) {
          return {
            active: true,
            pid: foundPid,
            isDebugpy: dbgTok === '1',
            isSupervised: false,
          }
        }
      }
    } catch {
      // ignore probe failure
    }
  }
  return { active: false, pid: 0, isDebugpy: false, isSupervised: false }
}

function hasActiveExternalBackendProcess() {
  return inspectActiveExternalBackendProcess().active
}

function launchManagedBackend(reason) {
  if (shuttingDown) return
  if (managedBackendChild && !managedBackendChild.killed && managedBackendChild.exitCode === null) {
    return
  }
  if (!fs.existsSync(FASTAPI_SUPERVISOR_SCRIPT)) {
    appendLog(VITE_LOG_FILE, 'WARN', `Cannot auto-recover FastAPI backend: missing ${FASTAPI_SUPERVISOR_SCRIPT}`)
    return
  }

  lastBackendAutoLaunchAt = Date.now()
  const msg = `FastAPI backend on port ${BACKEND_PORT} unreachable (${reason}) — auto-launching supervised FastAPI backend...`
  appendLog(VITE_LOG_FILE, 'WARN', msg)
  try {
    console.warn(`[Vite Supervisor] ${msg}`)
  } catch {
    // Ignore EPIPE if parent IDE terminal ConPTY closed
  }

  const childEnv = {
    ...process.env,
    PYTHONUNBUFFERED: '1',
    PYTHONIOENCODING: 'utf-8',
    SERVER_PORT: String(BACKEND_PORT),
    REHYDRATE_SUPERVISOR_EXCLUDE_PIDS: String(process.pid),
    REHYDRATE_FASTAPI_DETACHED_STDIO: '1',
  }

  // Use stdio='ignore' for auto-launched FastAPI so a closed/un-drained IDE ConPTY pipe
  // can NEVER fill its buffer and deadlock FastAPI stdout/stderr writes overnight.
  // All FastAPI diagnostics and supervisor events still write to backend.log & backend_supervisor.log.
  const backendProc = spawn(
    PYTHON_EXECUTABLE,
    [FASTAPI_SUPERVISOR_SCRIPT, '--port', String(BACKEND_PORT)],
    {
      cwd: PROJECT_ROOT,
      stdio: 'ignore',
      detached: process.platform !== 'win32',
      env: childEnv,
    }
  )

  managedBackendChild = backendProc
  backendProc.on('error', (err) => {
    const errMsg = `Failed to auto-launch FastAPI supervisor: ${err?.code || err?.name}: ${err?.message || err}`
    appendLog(VITE_LOG_FILE, 'ERROR', errMsg)
    console.error(`[Vite Supervisor] ${errMsg}`)
    if (managedBackendChild === backendProc) {
      managedBackendChild = null
    }
  })
  backendProc.on('exit', (code, signal) => {
    appendLog(
      VITE_LOG_FILE,
      shuttingDown ? 'INFO' : 'WARN',
      `Auto-launched FastAPI supervisor exited (code=${code}, signal=${signal})`
    )
    if (managedBackendChild === backendProc) {
      managedBackendChild = null
    }
  })
}

async function runBackendWatchdogTick() {
  if (shuttingDown || !AUTO_ENSURE_BACKEND || backendWatchdogBusy) return
  backendWatchdogBusy = true
  try {
    const status = await probeBackendTcp(BACKEND_PORT)
    if (status === 'open') {
      if (consecutiveBackendRefused > 0) {
        appendLog(VITE_LOG_FILE, 'INFO', `FastAPI backend on port ${BACKEND_PORT} recovered and accepting connections.`)
      }
      consecutiveBackendRefused = 0
      return
    }
    if (status !== 'refused') {
      // Timeout or transient network error (backend may be busy on heavy OCR/LLM call) — never interfere
      return
    }

    consecutiveBackendRefused += 1
    if (consecutiveBackendRefused < BACKEND_WATCHDOG_THRESHOLD) {
      return
    }

    const now = Date.now()
    if (now - lastBackendAutoLaunchAt < BACKEND_WATCHDOG_COOLDOWN_MS) {
      return
    }

    if (managedBackendChild && !managedBackendChild.killed && managedBackendChild.exitCode === null) {
      return
    }

    const extBackend = inspectActiveExternalBackendProcess()
    if (extBackend.active) {
      if (consecutiveBackendRefused >= BACKEND_WATCHDOG_HUNG_THRESHOLD) {
        const allowRecoverDebugpy =
          envFirst('REHYDRATE_AUTO_RECOVER_HUNG_DEBUGPY', 'SMALL_FLING_AUTO_RECOVER_HUNG_DEBUGPY') === '1'
        if (!extBackend.isDebugpy && !extBackend.isSupervised) {
          const hungMsg = `Unresponsive orphaned FastAPI process pid=${extBackend.pid} refused port ${BACKEND_PORT} ${consecutiveBackendRefused}x — reclaiming and auto-launching supervised FastAPI backend.`
          appendLog(VITE_LOG_FILE, 'WARN', hungMsg)
          console.warn(`[Vite Supervisor] ${hungMsg}`)
          forceKillChildTree(extBackend.pid)
          launchManagedBackend(`HUNG_EXTERNAL_PID_${extBackend.pid}_x${consecutiveBackendRefused}`)
          consecutiveBackendRefused = 0
          return
        }
        if (extBackend.isDebugpy && allowRecoverDebugpy) {
          const dbgRecoverMsg = `Hung debugpy FastAPI pid=${extBackend.pid} refused port ${BACKEND_PORT} ${consecutiveBackendRefused}x — recycling per REHYDRATE_AUTO_RECOVER_HUNG_DEBUGPY=1.`
          appendLog(VITE_LOG_FILE, 'WARN', dbgRecoverMsg)
          forceKillChildTree(extBackend.pid)
          launchManagedBackend(`HUNG_DEBUGPY_PID_${extBackend.pid}_x${consecutiveBackendRefused}`)
          consecutiveBackendRefused = 0
          return
        }
        // Throttle hung-debugger warnings to once every 12 ticks (~60s) instead of spamming every 5s
        if (
          consecutiveBackendRefused === BACKEND_WATCHDOG_HUNG_THRESHOLD ||
          consecutiveBackendRefused % 12 === 0
        ) {
          const warnMsg = `Port ${BACKEND_PORT} refused (${consecutiveBackendRefused}x): existing ${extBackend.isDebugpy ? 'debugpy' : 'FastAPI'} pid=${extBackend.pid} appears HUNG/frozen (not accepting TCP connections). Restart the backend debugger or terminate pid=${extBackend.pid} to allow automatic recovery.`
          appendLog(VITE_LOG_FILE, 'ERROR', warnMsg)
          console.error(`[Vite Supervisor] ${warnMsg}`)
        }
        return
      }
      appendLog(
        VITE_LOG_FILE,
        'INFO',
        `Port ${BACKEND_PORT} refused (${consecutiveBackendRefused}x) but an existing FastAPI/debugpy process (pid=${extBackend.pid}) is active — waiting for startup.`
      )
      return
    }

    launchManagedBackend(`ECONNREFUSED x${consecutiveBackendRefused}`)
    consecutiveBackendRefused = 0
  } finally {
    backendWatchdogBusy = false
  }
}

function startBackendWatchdog() {
  if (!AUTO_ENSURE_BACKEND || !BACKEND_PORT || BACKEND_PORT <= 0) return
  appendLog(
    VITE_LOG_FILE,
    'INFO',
    `FastAPI backend watchdog armed (port=${BACKEND_PORT}, grace=${BACKEND_WATCHDOG_GRACE_MS}ms, interval=${BACKEND_WATCHDOG_INTERVAL_MS}ms, threshold=${BACKEND_WATCHDOG_THRESHOLD})`
  )
  backendWatchdogStartTimer = setTimeout(() => {
    backendWatchdogStartTimer = null
    if (shuttingDown) return
    void runBackendWatchdogTick()
    backendWatchdogTimer = setInterval(() => {
      void runBackendWatchdogTick()
    }, BACKEND_WATCHDOG_INTERVAL_MS)
    backendWatchdogTimer.unref()
  }, BACKEND_WATCHDOG_GRACE_MS)
  backendWatchdogStartTimer.unref()
}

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
      REHYDRATE_VITE_SUPERVISED: '1',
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
  if (backendWatchdogStartTimer) {
    clearTimeout(backendWatchdogStartTimer)
    backendWatchdogStartTimer = null
  }
  if (backendWatchdogTimer) {
    clearInterval(backendWatchdogTimer)
    backendWatchdogTimer = null
  }
  appendLog(VITE_LOG_FILE, 'INFO', `Supervisor received ${sig}; stopping Vite child...`)

  if (managedBackendChild && !managedBackendChild.killed && managedBackendChild.exitCode === null) {
    const bPid = managedBackendChild.pid
    appendLog(VITE_LOG_FILE, 'INFO', `Stopping auto-launched FastAPI supervisor pid=${bPid}...`)
    try {
      managedBackendChild.kill('SIGTERM')
    } catch {
      // ignore
    }
    setTimeout(() => {
      if (managedBackendChild && !managedBackendChild.killed && managedBackendChild.exitCode === null) {
        forceKillChildTree(bPid)
      }
    }, 1000).unref()
  }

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
      if (managedBackendChild && !managedBackendChild.killed && managedBackendChild.exitCode === null) {
        forceKillChildTree(managedBackendChild.pid)
      }
      process.exit(0)
    }, 1500)
    forceTimer.unref()
  } else {
    if (managedBackendChild && !managedBackendChild.killed && managedBackendChild.exitCode === null) {
      forceKillChildTree(managedBackendChild.pid)
    }
    process.exit(0)
  }
}

process.on('SIGINT', () => shutdown('SIGINT'))
process.on('SIGTERM', () => shutdown('SIGTERM'))
process.on('SIGHUP', () => shutdown('SIGHUP'))

startBackendWatchdog()
void startChild()
