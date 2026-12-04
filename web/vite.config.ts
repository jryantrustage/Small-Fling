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
            console.warn(
              `[Vite Proxy Error ${new Date().toISOString()}] ${req?.method || 'REQ'} ${req?.url || '?'} -> ${code}: ${err.message}`
            )
            if (res && 'writeHead' in res && !res.headersSent) {
              res.writeHead(503, { 'Content-Type': 'application/json' })
              res.end(
                JSON.stringify({
                  status: 'unavailable',
                  code,
                  url: req?.url || '',
                  message: 'Backend restarting or reconnecting...',
                  detail: `${code}: ${err.message}`,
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

