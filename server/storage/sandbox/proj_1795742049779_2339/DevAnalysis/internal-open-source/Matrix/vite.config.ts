import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { ensureLoopbackPortFree } from './src/browser-launcher.js';

const serverPort = process.env.PORT ? Number.parseInt(process.env.PORT, 10) : 4300;
const vitePort = 5173;

export default defineConfig(async ({ command, mode }) => {
  if (command === 'serve' && mode !== 'test') {
    await ensureLoopbackPortFree(vitePort, '127.0.0.1');
  }
  return {
    plugins: [react()],
    build: {
      outDir: 'dist/public',
      emptyOutDir: true,
    },
    server: {
      // Bind explicitly to 127.0.0.1 (not just "localhost") so it matches the loopback
      // results server's HOST and can't silently resolve to a different address (e.g. ::1).
      host: '127.0.0.1',
      port: vitePort,
      strictPort: true,
      proxy: {
        '/api': { target: `http://127.0.0.1:${serverPort}`, changeOrigin: false },
        '/auth/figma': `http://127.0.0.1:${serverPort}`,
        // Node-state and WIQL-count updates arrive over this socket; without ws:true it never connects
        // when the web app is served from the standalone Vite dev server (port 5173).
        '/ws': { target: `ws://127.0.0.1:${serverPort}`, ws: true },
      },
    },
  };
});
