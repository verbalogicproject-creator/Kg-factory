import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      // Path aliases for in-repo studios under modules/. Hub consumes each via
      // this map (no npm file: dep, no symlink). Stage 0 wired node-studio;
      // Stage 1 adds aria-core. Subsequent stages extend with their own entries.
      '@modules/node-studio': path.resolve(__dirname, '../modules/node-studio/src'),
      '@modules/aria-core': path.resolve(__dirname, '../modules/aria-core/src'),
      '@modules/rag-graph-pipeline': path.resolve(__dirname, '../modules/rag-graph-pipeline/src'),
      '@modules/agentic-studio': path.resolve(__dirname, '../modules/agentic-studio/src'),
    },
  },
  server: {
    host: true,
    allowedHosts: ['.trycloudflare.com', '.ngrok-free.dev', '.ngrok.io', 'localhost'],
  },
})
