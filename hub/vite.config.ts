import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      // Path alias for in-repo studios under modules/. Atlas v2 Stage 0 (D1):
      // node-studio lives at ../modules/node-studio/src and the Hub consumes
      // it via this alias (no npm file: dep, no symlink). Future studios
      // (rag-graph-pipeline Stage 2, agentic-studio Stage 3) extend this
      // pattern with their own alias entries.
      '@modules/node-studio': path.resolve(__dirname, '../modules/node-studio/src'),
    },
  },
  server: {
    host: true,
    allowedHosts: ['.trycloudflare.com', '.ngrok-free.dev', '.ngrok.io', 'localhost'],
  },
})
