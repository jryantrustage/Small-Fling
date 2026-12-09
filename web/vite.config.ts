import fs from 'node:fs'
import http from 'node:http'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const LOG_DIR = path.resolve(__dirname, '..', 'server', 'storage', 'logs')
const VITE_LOG_FILE = path.join(LOG_DIR, 'vite_web.log')
const VITE_CRASH_LOG_FILE = path.join(LOG_DIR, 'vite_crash.log')
const MAX_LOG_BYTES = 5 * 1024 * 1024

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

const PROCESS_GUARDS_KEY = '__smallFlingViteProcessGuardsInstalled__'
const ACTIVE_SERVER_KEY = '__smallFlingActiveViteServer__'
const SIGNAL_SHUTDOWN_KEY = '__smallFlingViteSignalShuttingDown__'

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

function smallFlingDevResiliencePlugin(): Plugin {
  return {
    name: 'small-fling-dev-resilience',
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
// during 1.2s UI polling (~300-500 req/min) against FastAPI on 127.0.0.1:8000.
const backendKeepAliveAgent = new http.Agent({
  keepAlive: true,
  keepAliveMsecs: 15_000,
  maxSockets: 64,
  maxFreeSockets: 16,
  scheduling: 'lifo',
})

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), smallFlingDevResiliencePlugin()],
  envDir: '..',
  server: {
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
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        agent: backendKeepAliveAgent,
        timeout: 180000,
        proxyTimeout: 180000,
        configure: (proxy, _options) => {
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
            devMetrics.proxyErrors += 1
            const code = (err as NodeJS.ErrnoException)?.code || err.name || 'PROXY_ERR'
            const msg = String(err?.message || '')
            const isBenignClientAbort =
              Boolean((req as { aborted?: boolean; destroyed?: boolean })?.aborted || (req as { destroyed?: boolean })?.destroyed) ||
              code === 'ECONNRESET' ||
              code === 'EPIPE' ||
              code === 'ECONNABORTED' ||
              code === 'ECANCELED' ||
              msg.toLowerCase().includes('socket hang up')
            if (!isBenignClientAbort) {
              const logMsg = `${req?.method || 'REQ'} ${req?.url || '?'} -> ${code}: ${msg}`
              appendViteLog(VITE_LOG_FILE, 'WARN', `HTTP Proxy Error: ${logMsg}`)
              console.warn(`[Vite Proxy Error ${new Date().toISOString()}] ${logMsg}`)
            }
            try {
              if (res && 'writeHead' in res && !res.headersSent && !res.writableEnded && !res.destroyed) {
                res.writeHead(503, { 'Content-Type': 'application/json' })
                res.end(
                  JSON.stringify({
                    status: 'unavailable',
                    code,
                    url: req?.url || '',
                    message: 'Backend restarting or reconnecting...',
                    detail: `${code}: ${msg}`,
                  })
                )
              }
            } catch {
              // Never allow double-end or closed-socket writeHead to throw inside proxy error emitter
            }
          })
        },
      },
      '/ws': {
        target: 'ws://127.0.0.1:8000',
        ws: true,
        configure: (proxy, _options) => {
          proxy.on('proxyReqWs', (proxyReq, req, socket) => {
            proxyReq.on('error', (err) => {
              const code = (err as NodeJS.ErrnoException)?.code || err?.name || 'WS_REQ_ERR'
              if (code !== 'ECONNRESET' && code !== 'EPIPE') {
                appendViteLog(VITE_LOG_FILE, 'WARN', `WS proxyReq error ${req?.url || '/ws'} -> ${code}: ${err?.message || err}`)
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
              appendViteLog(VITE_LOG_FILE, 'WARN', `WS Proxy Error: ${logMsg}`)
              console.warn(`[Vite WS Proxy ${new Date().toISOString()}] ${logMsg}`)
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

