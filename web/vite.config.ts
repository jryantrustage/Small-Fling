import fs from 'node:fs'
import http from 'node:http'
import net from 'node:net'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { createLogger, defineConfig, type Plugin } from 'vite'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const LOG_DIR = path.resolve(__dirname, '..', 'server', 'storage', 'logs')
const VITE_LOG_FILE = path.join(LOG_DIR, 'vite_web.log')
const VITE_CRASH_LOG_FILE = path.join(LOG_DIR, 'vite_crash.log')
const FASTAPI_STATE_FILE = path.join(LOG_DIR, 'fastapi_supervisor.json')
const MAX_LOG_BYTES = 5 * 1024 * 1024
const ECONNREFUSED_LOG_THROTTLE_MS = 30_000

const refusedThrottleState: Record<string, { lastLoggedAt: number; suppressed: number }> = {}

function logThrottledRefused(bucket: string, level: string, message: string, emitConsole = false): void {
  const now = Date.now()
  const entry = refusedThrottleState[bucket]
  if (!entry || now - entry.lastLoggedAt >= ECONNREFUSED_LOG_THROTTLE_MS) {
    const suffix = entry && entry.suppressed > 0 ? ` (+${entry.suppressed} suppressed in last ${Math.round(ECONNREFUSED_LOG_THROTTLE_MS / 1000)}s)` : ''
    refusedThrottleState[bucket] = { lastLoggedAt: now, suppressed: 0 }
    appendViteLog(VITE_LOG_FILE, level, `${message}${suffix}`)
    if (emitConsole) {
      console.warn(`[Vite Proxy ${new Date().toISOString()}] ${message}${suffix}`)
    }
  } else {
    entry.suppressed += 1
  }
}

function isPidAlive(pid: number): boolean {
  if (!Number.isInteger(pid) || pid <= 0) return false
  try {
    process.kill(pid, 0)
    return true
  } catch {
    return false
  }
}

function readFastApiSupervisorStatus(): string | null {
  try {
    if (!fs.existsSync(FASTAPI_STATE_FILE)) return null
    const raw = JSON.parse(fs.readFileSync(FASTAPI_STATE_FILE, 'utf8'))
    const status = typeof raw?.status === 'string' ? raw.status : null
    if (!status) return null
    // Verify the recorded supervisor or child PID is actually alive before reporting "healthy"!
    const supPid = Number(raw?.supervisor_pid || 0)
    const childPid = Number(raw?.child_pid || 0)
    if ((supPid > 0 || childPid > 0) && !isPidAlive(supPid) && !isPidAlive(childPid)) {
      return 'stale'
    }
    return status
  } catch {
    return null
  }
}

let logDirReady = false
function ensureLogDir(): void {
  if (logDirReady) return
  try {
    fs.mkdirSync(LOG_DIR, { recursive: true })
    logDirReady = true
  } catch {
    // Never throw from logging setup
  }
}

function appendViteLog(filePath: string, level: string, message: string): void {
  try {
    ensureLogDir()
    try {
      const st = fs.statSync(filePath)
      if (st.size > MAX_LOG_BYTES) {
        const rotated = `${filePath}.1`
        try {
          fs.unlinkSync(rotated)
        } catch {
          // ignore if backup does not exist
        }
        fs.renameSync(filePath, rotated)
      }
    } catch {
      // file does not exist yet
    }
    const line = `${new Date().toISOString()} [pid=${process.pid}] [${level}] ${message}\n`
    fs.appendFileSync(filePath, line, 'utf8')
  } catch {
    // Never allow log I/O failures to destabilize Vite
  }
}

function getMemSummary(): string {
  const m = process.memoryUsage()
  const mb = (b: number) => (b / (1024 * 1024)).toFixed(1)
  return `rss=${mb(m.rss)}MB heap=${mb(m.heapUsed)}/${mb(m.heapTotal)}MB ext=${mb(m.external)}MB`
}

const RECOVERABLE_ERROR_CODES = new Set([
  'ECONNRESET',
  'EPIPE',
  'ECONNABORTED',
  'ECANCELED',
  'ECONNREFUSED',
  'ETIMEDOUT',
  'EPERM',
  'EBUSY',
  'ENOENT',
  'EMFILE',
  'ENFILE',
  'ERR_STREAM_WRITE_AFTER_END',
  'ERR_STREAM_PREMATURE_CLOSE',
  'ERR_STREAM_DESTROYED',
  'ERR_HTTP_HEADERS_SENT',
  'HPE_INVALID_EOF_STATE',
])

function isRecoverableDevError(err: unknown): boolean {
  const e = err as { code?: unknown; cause?: { code?: unknown }; message?: unknown } | null
  const code = String(e?.code || e?.cause?.code || '')
  const msg = String(e?.message || '').toLowerCase()
  if (code && RECOVERABLE_ERROR_CODES.has(code)) return true
  if (
    msg.includes('socket hang up') ||
    msg.includes('aborted') ||
    msg.includes('write after end') ||
    msg.includes('econnreset') ||
    msg.includes('epipe') ||
    msg.includes('premature close') ||
    msg.includes('eperm') ||
    msg.includes('ebusy')
  ) {
    return true
  }
  return false
}

const PROCESS_GUARDS_KEY = '__rehydrateViteProcessGuardsInstalled__'
const ACTIVE_SERVER_KEY = '__rehydrateActiveViteServer__'
const SIGNAL_SHUTDOWN_KEY = '__rehydrateViteSignalShuttingDown__'

interface CloseableViteServer {
  close: () => Promise<void>
}

interface DevMetrics {
  proxyErrors: number
  streamErrors: number
  watcherErrors: number
  recoveredExceptions: number
  startedAtMs: number
}

const devMetrics: DevMetrics = {
  proxyErrors: 0,
  streamErrors: 0,
  watcherErrors: 0,
  recoveredExceptions: 0,
  startedAtMs: Date.now(),
}

function triggerGracefulSignalExit(sig: NodeJS.Signals): void {
  const g = globalThis as Record<string, unknown>
  if (g[SIGNAL_SHUTDOWN_KEY]) {
    process.exit(0)
    return
  }
  g[SIGNAL_SHUTDOWN_KEY] = true

  const uptimeSec = Math.round((Date.now() - devMetrics.startedAtMs) / 1000)
  appendViteLog(
    VITE_LOG_FILE,
    'INFO',
    `Received signal ${sig} — shutting down Vite dev server (uptime=${uptimeSec}s ${getMemSummary()} proxyErrs=${devMetrics.proxyErrors} streamErrs=${devMetrics.streamErrors} watcherErrs=${devMetrics.watcherErrors})`
  )

  // Hard deadline so open keep-alive/WS sockets can never turn Vite into a port-holding zombie
  const forceExitTimer = setTimeout(() => {
    appendViteLog(VITE_LOG_FILE, 'WARN', `Force-exiting Vite after ${sig} close timeout`)
    process.exit(0)
  }, 1500)
  forceExitTimer.unref()

  const activeServer = g[ACTIVE_SERVER_KEY] as CloseableViteServer | undefined
  if (activeServer && typeof activeServer.close === 'function') {
    Promise.resolve(activeServer.close())
      .catch(() => {})
      .finally(() => {
        clearTimeout(forceExitTimer)
        process.exit(0)
      })
  } else {
    clearTimeout(forceExitTimer)
    process.exit(0)
  }
}

function installProcessResilienceGuards(): void {
  const g = globalThis as Record<string, unknown>
  if (g[PROCESS_GUARDS_KEY]) return
  g[PROCESS_GUARDS_KEY] = true

  process.on('uncaughtException', (err, origin) => {
    const code = String((err as { code?: unknown })?.code || err?.name || 'ERR')
    const stack = err?.stack || String(err)
    const detail = `origin=${origin} code=${code} ${getMemSummary()}\n${stack}`
    if (isRecoverableDevError(err)) {
      devMetrics.recoveredExceptions += 1
      appendViteLog(VITE_LOG_FILE, 'WARN', `RECOVERED uncaughtException (#${devMetrics.recoveredExceptions}): ${detail}`)
      appendViteLog(VITE_CRASH_LOG_FILE, 'RECOVERED', detail)
      console.warn(`[Vite Resilience] Absorbed transient ${code} (${err?.message || ''}) to prevent dev server abend`)
      return
    }
    appendViteLog(VITE_CRASH_LOG_FILE, 'FATAL', detail)
    appendViteLog(VITE_LOG_FILE, 'ERROR', `FATAL uncaughtException: ${detail}`)
    console.error(`[Vite Fatal] Uncaught exception (${code}):`, err)
    process.exit(1)
  })

  process.on('unhandledRejection', (reason) => {
    const err = reason instanceof Error ? reason : new Error(String(reason))
    const code = String((err as { code?: unknown })?.code || err.name || 'REJECTION')
    const detail = `code=${code} ${getMemSummary()}\n${err.stack || String(reason)}`
    if (isRecoverableDevError(err)) {
      devMetrics.recoveredExceptions += 1
      appendViteLog(VITE_LOG_FILE, 'WARN', `RECOVERED unhandledRejection (#${devMetrics.recoveredExceptions}): ${detail}`)
      return
    }
    appendViteLog(VITE_CRASH_LOG_FILE, 'UNHANDLED_REJECTION', detail)
    appendViteLog(VITE_LOG_FILE, 'ERROR', `unhandledRejection: ${detail}`)
    console.warn(`[Vite Warning] Unhandled promise rejection (${code}): ${err.message}`)
  })

  // IMPORTANT: In Node.js, attaching a signal listener overrides default process termination.
  // Always close the HTTP server and explicitly exit so SIGINT/SIGTERM/SIGHUP never leave
  // an orphaned zombie process holding port 5173.
  for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP'] as const) {
    process.on(sig, () => triggerGracefulSignalExit(sig))
  }

  process.on('exit', (code) => {
    const uptimeSec = Math.round((Date.now() - devMetrics.startedAtMs) / 1000)
    appendViteLog(
      VITE_LOG_FILE,
      code === 0 ? 'INFO' : 'ERROR',
      `Vite process exiting with code=${code} (uptime=${uptimeSec}s ${getMemSummary()} recovered=${devMetrics.recoveredExceptions} proxyErrs=${devMetrics.proxyErrors} streamErrs=${devMetrics.streamErrors} watcherErrs=${devMetrics.watcherErrors})`
    )
  })
}

function rehydrateDevResiliencePlugin(): Plugin {
  return {
    name: 'rehydrate-dev-resilience',
    apply: 'serve',
    configureServer(server) {
      const g = globalThis as Record<string, unknown>
      g[ACTIVE_SERVER_KEY] = server
      installProcessResilienceGuards()

      // 1. Guard chokidar watcher: Vite 8.3.0 does not attach watcher.on('error'),
      // so transient Windows EPERM/EBUSY/ENOENT events throw unhandled EventEmitter errors and abend Vite.
      server.watcher.on('error', (err) => {
        devMetrics.watcherErrors += 1
        const code = String((err as { code?: unknown })?.code || (err as Error)?.name || 'WATCHER_ERR')
        const msg = (err as Error)?.message || String(err)
        appendViteLog(VITE_LOG_FILE, 'WARN', `Watcher error (#${devMetrics.watcherErrors}) ${code}: ${msg}`)
        console.warn(`[Vite Watcher Guard] Ignored transient watcher error (${code}): ${msg}`)
      })

      // 2. Guard httpServer post-bind errors & malformed client sockets:
      // Vite removes its startup httpServer.on('error') listener once 'listening' fires.
      const httpServer = server.httpServer
      if (httpServer) {
        const onPostBindError = (err: NodeJS.ErrnoException) => {
          const code = err?.code || err?.name || 'HTTP_SERVER_ERR'
          appendViteLog(VITE_LOG_FILE, 'ERROR', `httpServer error ${code}: ${err?.message || err}`)
          if (!isRecoverableDevError(err)) {
            appendViteLog(VITE_CRASH_LOG_FILE, 'HTTP_SERVER_ERROR', `${code}: ${err?.stack || err}`)
          }
        }

        const onClientError = (err: NodeJS.ErrnoException, socket: { destroyed?: boolean; end: (data?: string) => void; destroy: () => void }) => {
          const code = err?.code || err?.name || 'CLIENT_ERR'
          if (code !== 'ECONNRESET' && code !== 'EPIPE') {
            appendViteLog(VITE_LOG_FILE, 'WARN', `httpServer clientError ${code}: ${err?.message || err}`)
          }
          try {
            if (socket && !socket.destroyed) {
              socket.end('HTTP/1.1 400 Bad Request\r\n\r\n')
            }
          } catch {
            try {
              socket?.destroy()
            } catch {
              // ignore
            }
          }
        }

        const onListening = () => {
          httpServer.on('error', onPostBindError)
          httpServer.on('clientError', onClientError)
          const addr = httpServer.address()
          const bound = typeof addr === 'object' && addr ? `${addr.address}:${addr.port}` : String(addr)
          appendViteLog(
            VITE_LOG_FILE,
            'INFO',
            `Vite dev server listening on ${bound} (node=${process.version} ${getMemSummary()} log=${VITE_LOG_FILE})`
          )
        }

        httpServer.once('listening', onListening)

        const heartbeat = setInterval(() => {
          const uptimeSec = Math.round((Date.now() - devMetrics.startedAtMs) / 1000)
          appendViteLog(
            VITE_LOG_FILE,
            'INFO',
            `HEARTBEAT: uptime=${uptimeSec}s ${getMemSummary()} proxyErrs=${devMetrics.proxyErrors} streamErrs=${devMetrics.streamErrors} watcherErrs=${devMetrics.watcherErrors} recovered=${devMetrics.recoveredExceptions}`
          )
        }, 300_000)
        heartbeat.unref()

        httpServer.once('close', () => {
          clearInterval(heartbeat)
          httpServer.off('error', onPostBindError)
          httpServer.off('clientError', onClientError)
        })
      }
    },
  }
}

// Reusable keep-alive HTTP agent prevents TIME_WAIT localhost ephemeral port churn
// during 1.2s UI polling (~300-500 req/min) against FastAPI on 127.0.0.1:<BACKEND_PORT>.
const BACKEND_PORT = Number(process.env.REHYDRATE_BACKEND_PORT || process.env.SMALL_FLING_BACKEND_PORT || process.env.SERVER_PORT || 8000) || 8000
const BACKEND_HTTP_TARGET = `http://127.0.0.1:${BACKEND_PORT}`
const BACKEND_WS_TARGET = `ws://127.0.0.1:${BACKEND_PORT}`

// Lightweight TCP readiness gate for FastAPI on 127.0.0.1:<BACKEND_PORT>.
// While FastAPI is booting or restarting, requests to /api and /ws are cleanly short-circuited
// with structured HTTP 503 JSON instead of hammering http-proxy and spamming ECONNREFUSED stacks.
let backendPortReachable = false
let backendProbeInitialized = false
let backendRecoveryTimer: ReturnType<typeof setInterval> | null = null
let backendProbeInFlight = false

function probeBackendTcpOnce(timeoutMs = 350): Promise<boolean> {
  return new Promise((resolve) => {
    const sock = net.createConnection({ host: '127.0.0.1', port: BACKEND_PORT })
    let settled = false
    const finish = (ok: boolean) => {
      if (settled) return
      settled = true
      try {
        sock.destroy()
      } catch {
        // ignore
      }
      resolve(ok)
    }
    sock.setTimeout(timeoutMs)
    sock.once('connect', () => finish(true))
    sock.once('timeout', () => finish(false))
    sock.once('error', () => finish(false))
  })
}

function stopBackendRecoveryProbe(): void {
  if (backendRecoveryTimer) {
    clearInterval(backendRecoveryTimer)
    backendRecoveryTimer = null
  }
}

function ensureBackendRecoveryProbe(): void {
  if (backendRecoveryTimer) return
  backendRecoveryTimer = setInterval(() => {
    if (backendProbeInFlight) return
    backendProbeInFlight = true
    void probeBackendTcpOnce(300)
      .then((ok) => {
        if (ok) {
          const wasDown = !backendPortReachable
          backendPortReachable = true
          backendProbeInitialized = true
          stopBackendRecoveryProbe()
          if (wasDown) {
            appendViteLog(VITE_LOG_FILE, 'INFO', `FastAPI backend on 127.0.0.1:${BACKEND_PORT} is accepting connections.`)
            console.info(`[Vite Proxy] FastAPI backend on 127.0.0.1:${BACKEND_PORT} is ready.`)
          }
        }
      })
      .finally(() => {
        backendProbeInFlight = false
      })
  }, 400)
  backendRecoveryTimer.unref()
}

function markBackendUnreachable(reason: string): void {
  const wasUp = backendPortReachable
  backendPortReachable = false
  backendProbeInitialized = true
  ensureBackendRecoveryProbe()
  if (wasUp) {
    logThrottledRefused(
      'backend_gate_down',
      'WARN',
      `FastAPI backend on 127.0.0.1:${BACKEND_PORT} unavailable (${reason}) — holding proxy traffic with HTTP 503 until port ${BACKEND_PORT} opens`,
      true
    )
  }
}

// Kick off an immediate non-blocking check when Vite config loads so an already-running backend is live at t=0.
void probeBackendTcpOnce(250).then((ok) => {
  backendPortReachable = ok
  backendProbeInitialized = true
  if (!ok) {
    ensureBackendRecoveryProbe()
  }
})

function sendBackendUnavailableJson(res: http.ServerResponse, url: string, code = 'ECONNREFUSED', detail = ''): void {
  if (!res || res.headersSent || res.writableEnded || res.destroyed) return
  const supervisorStatus = readFastApiSupervisorStatus()
  res.writeHead(503, {
    'Content-Type': 'application/json',
    'Retry-After': '2',
    'X-Rehydrate-Proxy-Error': code,
  })
  res.end(
    JSON.stringify({
      status: 'unavailable',
      code,
      backend_down: code === 'ECONNREFUSED',
      supervisor_status: supervisorStatus,
      url,
      message:
        supervisorStatus === 'restarting' || supervisorStatus === 'starting'
          ? 'FastAPI backend starting — reconnecting...'
          : supervisorStatus === 'unresponsive'
            ? 'FastAPI backend unresponsive (event loop frozen) — auto-restarting...'
            : supervisorStatus === 'stale'
              ? 'FastAPI backend unreachable (external/unsupervised process not answering on port 8000)...'
              : 'FastAPI backend starting or reconnecting...',
      detail: detail || `${code}: connect ECONNREFUSED 127.0.0.1:${BACKEND_PORT}`,
    })
  )
}

const baseViteLogger = createLogger()
const rehydrateViteLogger: typeof baseViteLogger = {
  ...baseViteLogger,
  error(msg, options) {
    const errObj = options?.error as (NodeJS.ErrnoException & { stack?: string }) | undefined
    const errCode = String(errObj?.code || '')
    const errMsg = String(errObj?.message || '')
    const text = String(msg || '')
    const isProxyMsg =
      text.includes('http proxy error') || text.includes('ws proxy error') || text.includes('ws proxy socket error')
    const isProxyRefused = isProxyMsg && (errCode === 'ECONNREFUSED' || text.includes('ECONNREFUSED'))
    if (isProxyRefused) {
      markBackendUnreachable('ECONNREFUSED')
      logThrottledRefused(
        'vite_builtin_proxy_econnrefused',
        'WARN',
        `Waiting for FastAPI backend on 127.0.0.1:${BACKEND_PORT} (ECONNREFUSED suppressed)`,
        true
      )
      return
    }
    const isStaleHangup =
      isProxyMsg &&
      (errCode === 'ECONNRESET' ||
        errCode === 'EPIPE' ||
        errCode === 'HPE_INVALID_EOF_STATE' ||
        errMsg.toLowerCase().includes('socket hang up') ||
        text.toLowerCase().includes('socket hang up'))
    if (isStaleHangup) {
      logThrottledRefused(
        'vite_builtin_proxy_hangup',
        'WARN',
        `Absorbed transient upstream socket hang up on ${text.replace(/^.*proxy error:\s*/i, '').trim() || '/api'} (auto-retrying safe GETs)`,
        false
      )
      return
    }
    baseViteLogger.error(msg, options)
  },
}

// Proactive idle-socket eviction timeout (3.5s) is strictly BELOW Uvicorn's 5s default
// `timeout_keep_alive` (and far below the configured 65s value), guaranteeing Vite NEVER
// hands `http-proxy` a stale keep-alive socket that Uvicorn is simultaneously closing with FIN.
const FREE_SOCKET_IDLE_TIMEOUT_MS = 3_500
const idleSocketTimers = new WeakMap<net.Socket, { timer: ReturnType<typeof setTimeout>; onClose: () => void }>()

function clearIdleSocketTimer(socket: net.Socket): void {
  const entry = idleSocketTimers.get(socket)
  if (entry) {
    clearTimeout(entry.timer)
    socket.off('close', entry.onClose)
    idleSocketTimers.delete(socket)
  }
}

export class IdleEvictingKeepAliveAgent extends http.Agent {
  override keepSocketAlive(socket: net.Socket): void {
    const keep = (super.keepSocketAlive(socket) as unknown as boolean) ?? true
    if (keep && !socket.destroyed) {
      clearIdleSocketTimer(socket)
      const onClose = () => clearIdleSocketTimer(socket)
      const timer = setTimeout(() => {
        clearIdleSocketTimer(socket)
        if (!socket.destroyed) {
          socket.destroy()
        }
      }, FREE_SOCKET_IDLE_TIMEOUT_MS)
      timer.unref()
      idleSocketTimers.set(socket, { timer, onClose })
      socket.once('close', onClose)
    }
    return keep as unknown as void
  }

  override reuseSocket(socket: net.Socket, req: http.ClientRequest): void {
    clearIdleSocketTimer(socket)
    super.reuseSocket(socket, req)
  }
}

const backendKeepAliveAgent = new IdleEvictingKeepAliveAgent({
  keepAlive: true,
  keepAliveMsecs: 15_000,
  maxSockets: 64,
  maxFreeSockets: 16,
  scheduling: 'lifo',
})

const IDEMPOTENT_RETRY_METHODS = new Set(['GET', 'HEAD', 'OPTIONS'])

function isStaleKeepAliveHangup(err: unknown): boolean {
  const e = err as { code?: unknown; message?: unknown } | null
  const code = String(e?.code || '')
  const msg = String(e?.message || '').toLowerCase()
  return (
    code === 'ECONNRESET' ||
    code === 'HPE_INVALID_EOF_STATE' ||
    msg.includes('socket hang up')
  )
}

function replayIdempotentProxyRequestFresh(
  req: http.IncomingMessage,
  res: http.ServerResponse,
  origErrCode: string,
  origErrMsg: string
): boolean {
  const method = String(req.method || 'GET').toUpperCase()
  const reqAny = req as http.IncomingMessage & { __rehydrateRetried?: boolean; aborted?: boolean }
  // Note: On Node 24, `req.destroyed` becomes true as soon as the 0-byte GET body finishes
  // reading (autoDestroy on Readable), even while the client connection (`res.socket`) is open.
  // Check `req.aborted` and `res.destroyed` / `res.socket.destroyed` instead!
  if (
    !IDEMPOTENT_RETRY_METHODS.has(method) ||
    reqAny.__rehydrateRetried ||
    reqAny.aborted ||
    res.headersSent ||
    res.writableEnded ||
    res.destroyed ||
    Boolean(res.socket?.destroyed)
  ) {
    return false
  }
  reqAny.__rehydrateRetried = true

  const targetPath = req.url || '/api/health'
  const forwardHeaders: http.OutgoingHttpHeaders = { ...req.headers, connection: 'close' }
  delete forwardHeaders['keep-alive']

  const retryReq = http.request(
    {
      hostname: '127.0.0.1',
      port: BACKEND_PORT,
      path: targetPath,
      method,
      headers: forwardHeaders,
      agent: false,
      timeout: 15_000,
    },
    (retryRes) => {
      if (res.headersSent || res.writableEnded || res.destroyed) {
        retryRes.resume()
        return
      }
      res.writeHead(retryRes.statusCode || 200, retryRes.headers)
      retryRes.pipe(res)
      retryRes.on('error', () => {
        try {
          if (!res.writableEnded && !res.destroyed) res.destroy()
        } catch {
          // ignore
        }
      })
    }
  )

  retryReq.on('timeout', () => {
    retryReq.destroy(new Error('Upstream fresh retry timed out'))
  })

  retryReq.on('error', (retryErr) => {
    const retryCode = (retryErr as NodeJS.ErrnoException)?.code || retryErr.name || origErrCode
    const retryMsg = String(retryErr?.message || origErrMsg)
    if (retryCode === 'ECONNREFUSED') {
      markBackendUnreachable(`${method} ${targetPath} -> ${retryCode}: ${retryMsg}`)
    }
    logThrottledRefused(
      'http_proxy_retry_failed',
      'WARN',
      `HTTP Proxy Retry Failed: ${method} ${targetPath} -> ${retryCode}: ${retryMsg}`,
      false
    )
    try {
      sendBackendUnavailableJson(res, targetPath, retryCode, `${retryCode}: ${retryMsg}`)
    } catch {
      // ignore
    }
  })

  res.once('close', () => {
    if (!retryReq.destroyed && !res.writableEnded) {
      retryReq.destroy()
    }
  })

  retryReq.end()
  return true
}

// https://vite.dev/config/
export default defineConfig({
  customLogger: rehydrateViteLogger,
  plugins: [react(), rehydrateDevResiliencePlugin()],
  envDir: '..',
  server: {
    allowedHosts: ['.ts.net', 'reframer'],
    watch: {
      // Prevent chokidar from watching build outputs, Playwright artifacts, or backend storage on Windows
      ignored: [
        '**/dist/**',
        '**/playwright-report/**',
        '**/test-results/**',
        '**/.git/**',
        '**/storage/**',
      ],
    },
    proxy: {
      '/api': {
        target: BACKEND_HTTP_TARGET,
        changeOrigin: true,
        agent: backendKeepAliveAgent,
        timeout: 600000,
        proxyTimeout: 600000,
        bypass: (req, res) => {
          if (backendProbeInitialized && !backendPortReachable && res) {
            devMetrics.proxyErrors += 1
            logThrottledRefused(
              'http_econnrefused',
              'WARN',
              `HTTP Proxy Gate: ${req?.method || 'GET'} ${req?.url || '/api'} -> waiting for FastAPI on 127.0.0.1:${BACKEND_PORT}`,
              true
            )
            sendBackendUnavailableJson(res, req?.url || '/api', 'ECONNREFUSED')
            return req?.url || '/api'
          }
          return undefined
        },
        configure: (proxy, _options) => {
          // Intercept stale keep-alive `socket hang up` / `ECONNRESET` errors BEFORE Vite's own
          // built-in `proxy.on('error')` listener runs (otherwise Vite immediately terminates `res`
          // with HTTP 502 and logs a multi-line stack trace before our fresh retry completes).
          const origEmit = proxy.emit.bind(proxy) as (event: string | symbol, ...args: unknown[]) => boolean
          proxy.emit = ((event: string | symbol, ...args: unknown[]) => {
            if (event === 'error') {
              const [err, req, res] = args as [Error, http.IncomingMessage | undefined, http.ServerResponse | undefined]
              if (
                isStaleKeepAliveHangup(err) &&
                req &&
                res &&
                'writeHead' in res &&
                replayIdempotentProxyRequestFresh(
                  req,
                  res,
                  String((err as NodeJS.ErrnoException)?.code || err?.name || 'ECONNRESET'),
                  String(err?.message || 'socket hang up')
                )
              ) {
                logThrottledRefused(
                  'http_proxy_stale_retry',
                  'INFO',
                  `Replayed ${req.method || 'GET'} ${req.url || '/api'} over fresh socket after stale keep-alive hangup`,
                  false
                )
                return true
              }
            }
            return origEmit(event, ...args)
          }) as typeof proxy.emit

          // Guard upstream response (proxyRes) and downstream response (res) streams.
          // Vite 8.3.0 / http-proxy-3 does NOT attach proxyRes.on('error'), so mid-stream
          // resets (ECONNRESET/aborted/EPIPE) throw unhandled EventEmitter errors and abend Vite.
          proxy.on('proxyRes', (proxyRes, req, res) => {
            proxyRes.on('error', (err) => {
              devMetrics.streamErrors += 1
              const code = (err as NodeJS.ErrnoException)?.code || err?.name || 'PROXY_RES_ERR'
              appendViteLog(
                VITE_LOG_FILE,
                'WARN',
                `proxyRes error on ${req?.method || 'REQ'} ${req?.url || '?'} -> ${code}: ${err?.message || err}`
              )
              try {
                if (res && !res.writableEnded && !res.destroyed) {
                  res.destroy()
                }
              } catch {
                // ignore
              }
            })

            res.on('error', (err) => {
              devMetrics.streamErrors += 1
              const code = (err as NodeJS.ErrnoException)?.code || err?.name || 'RES_ERR'
              if (code !== 'ECONNRESET' && code !== 'EPIPE' && code !== 'ECONNABORTED') {
                appendViteLog(
                  VITE_LOG_FILE,
                  'WARN',
                  `downstream res error on ${req?.method || 'REQ'} ${req?.url || '?'} -> ${code}: ${err?.message || err}`
                )
              }
              try {
                if (!proxyRes.destroyed) {
                  proxyRes.destroy()
                }
              } catch {
                // ignore
              }
            })
          })

          proxy.on('econnreset', (err, req) => {
            devMetrics.streamErrors += 1
            const msg = String(err?.message || 'ECONNRESET')
            appendViteLog(VITE_LOG_FILE, 'WARN', `proxy econnreset ${req?.method || 'REQ'} ${req?.url || '?'}: ${msg}`)
          })

          proxy.on('error', (err, req, res) => {
            const code = (err as NodeJS.ErrnoException)?.code || err.name || 'PROXY_ERR'
            const msg = String(err?.message || '')

            // Transparently replay safe idempotent GET/HEAD/OPTIONS requests once on a fresh
            // connection if a pooled keep-alive socket was closed by Uvicorn right at reuse time.
            if (
              isStaleKeepAliveHangup(err) &&
              req &&
              res &&
              'writeHead' in res &&
              replayIdempotentProxyRequestFresh(req, res as http.ServerResponse, code, msg)
            ) {
              return
            }

            devMetrics.proxyErrors += 1
            const isBenignClientAbort =
              Boolean((req as { aborted?: boolean; destroyed?: boolean })?.aborted || (req as { destroyed?: boolean })?.destroyed) ||
              code === 'ECONNRESET' ||
              code === 'EPIPE' ||
              code === 'ECONNABORTED' ||
              code === 'ECANCELED' ||
              msg.toLowerCase().includes('socket hang up')
            if (!isBenignClientAbort) {
              const logMsg = `${req?.method || 'REQ'} ${req?.url || '?'} -> ${code}: ${msg}`
              if (code === 'ECONNREFUSED') {
                markBackendUnreachable(logMsg)
                logThrottledRefused('http_econnrefused', 'WARN', `HTTP Proxy Error: ${logMsg}`, true)
              } else {
                appendViteLog(VITE_LOG_FILE, 'WARN', `HTTP Proxy Error: ${logMsg}`)
                console.warn(`[Vite Proxy Error ${new Date().toISOString()}] ${logMsg}`)
              }
            }
            try {
              if (res && 'writeHead' in res) {
                sendBackendUnavailableJson(res as http.ServerResponse, req?.url || '', code, `${code}: ${msg}`)
              }
            } catch {
              // Never allow double-end or closed-socket writeHead to throw inside proxy error emitter
            }
          })
        },
      },
      '/ws': {
        target: BACKEND_WS_TARGET,
        ws: true,
        bypass: (req) => {
          if (backendProbeInitialized && !backendPortReachable) {
            logThrottledRefused(
              'ws_proxy_econnrefused',
              'WARN',
              `WS Proxy Gate: ${req?.url || '/ws'} -> waiting for FastAPI on 127.0.0.1:${BACKEND_PORT}`,
              false
            )
            return false
          }
          return undefined
        },
        configure: (proxy, _options) => {
          proxy.on('proxyReqWs', (proxyReq, req, socket) => {
            proxyReq.on('error', (err) => {
              const code = (err as NodeJS.ErrnoException)?.code || err?.name || 'WS_REQ_ERR'
              if (code !== 'ECONNRESET' && code !== 'EPIPE') {
                const logMsg = `WS proxyReq error ${req?.url || '/ws'} -> ${code}: ${err?.message || err}`
                if (code === 'ECONNREFUSED') {
                  logThrottledRefused('ws_req_econnrefused', 'WARN', logMsg, false)
                } else {
                  appendViteLog(VITE_LOG_FILE, 'WARN', logMsg)
                }
              }
            })
            socket.on('error', (err) => {
              const code = (err as NodeJS.ErrnoException)?.code || err?.name || 'WS_CLIENT_SOCK_ERR'
              if (code !== 'ECONNRESET' && code !== 'EPIPE') {
                appendViteLog(VITE_LOG_FILE, 'WARN', `WS client socket error ${req?.url || '/ws'} -> ${code}: ${err?.message || err}`)
              }
            })
          })

          proxy.on('open', (proxySocket) => {
            proxySocket.on('error', (err) => {
              const code = (err as NodeJS.ErrnoException)?.code || err?.name || 'WS_UPSTREAM_SOCK_ERR'
              if (code !== 'ECONNRESET' && code !== 'EPIPE') {
                appendViteLog(VITE_LOG_FILE, 'WARN', `WS upstream socket error -> ${code}: ${err?.message || err}`)
              }
            })
          })

          proxy.on('error', (err, req, socket) => {
            devMetrics.proxyErrors += 1
            const code = (err as NodeJS.ErrnoException)?.code || err.name || 'WS_PROXY_ERR'
            if (code !== 'ECONNRESET' && code !== 'EPIPE') {
              const logMsg = `${req?.url || '/ws'} -> ${code}: ${err.message}`
              if (code === 'ECONNREFUSED') {
                markBackendUnreachable(logMsg)
                logThrottledRefused('ws_proxy_econnrefused', 'WARN', `WS Proxy Error: ${logMsg}`, true)
              } else {
                appendViteLog(VITE_LOG_FILE, 'WARN', `WS Proxy Error: ${logMsg}`)
                console.warn(`[Vite WS Proxy ${new Date().toISOString()}] ${logMsg}`)
              }
            }
            try {
              if (socket && !('writeHead' in socket) && !(socket as { destroyed?: boolean }).destroyed) {
                ;(socket as { end: () => void }).end()
              }
            } catch {
              // ignore
            }
          })
        },
      },
    },
  },
})

