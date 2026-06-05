import path from 'path';
import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ mode }) => {
    const env = loadEnv(mode, '.', '');
    const ignoreExpectedProxyError = (err: any) => {
      if (err?.code === 'EPIPE' || err?.code === 'ECONNRESET') {
        return;
      }
      console.warn('[vite] proxy error:', err?.message || err);
    };

    return {
      server: {
        port: 3000,
        host: '0.0.0.0',
        allowedHosts: [
          '.ngrok-free.dev',
          '.ngrok.io',
          'localhost',
        ],
        proxy: {
          '/api': {
            target: 'http://localhost:8000',
            changeOrigin: true,
          },
          '/ws': {
            target: 'ws://localhost:8000',
            ws: true,
            configure: (proxy: any) => {
              proxy.on('error', ignoreExpectedProxyError);
            },
          },
        },
      },
      plugins: [react()],
      define: {
        'process.env.API_KEY': JSON.stringify(env.GEMINI_API_KEY),
        'process.env.GEMINI_API_KEY': JSON.stringify(env.GEMINI_API_KEY)
      },
      resolve: {
        alias: {
          '@': path.resolve(__dirname, '.'),
        }
      }
    };
});
