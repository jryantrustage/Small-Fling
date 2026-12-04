import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  envDir: '..',
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        timeout: 180000,
        proxyTimeout: 180000,
        configure: (proxy, _options) => {
          proxy.on('error', (err, req, res) => {
            const code = (err as any)?.code || err.name || 'PROXY_ERR'
            const msg = String(err?.message || '')
            const isBenignClientAbort =
              Boolean((req as any)?.aborted || (req as any)?.destroyed) ||
              code === 'ECONNRESET' ||
              code === 'EPIPE' ||
              code === 'ECONNABORTED' ||
              code === 'ECANCELED' ||
              msg.toLowerCase().includes('socket hang up')
            if (!isBenignClientAbort) {
              console.warn(
                `[Vite Proxy Error ${new Date().toISOString()}] ${req?.method || 'REQ'} ${req?.url || '?'} -> ${code}: ${msg}`
              )
            }
            if (res && 'writeHead' in res && !res.headersSent) {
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
          })
        },
      },
      '/ws': {
        target: 'ws://127.0.0.1:8000',
        ws: true,
        configure: (proxy, _options) => {
          proxy.on('error', (err, req, _socket) => {
            const code = (err as any)?.code || err.name || 'WS_PROXY_ERR'
            if (code !== 'ECONNRESET' && code !== 'EPIPE') {
              console.warn(`[Vite WS Proxy ${new Date().toISOString()}] ${req?.url || '/ws'} -> ${code}: ${err.message}`)
            }
          })
        },
      },
    },
  },
})

