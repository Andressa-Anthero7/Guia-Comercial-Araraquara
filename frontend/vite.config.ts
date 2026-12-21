import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import path from 'path';
import {defineConfig} from 'vite';

export default defineConfig(() => {
  const apiTarget = process.env.GCA_API_PROXY_TARGET || 'http://127.0.0.1:8000';
  const apiHostname = new URL(apiTarget).hostname;
  const proxyOptions = {
    target: apiTarget,
    // Keep the browser's Host for Django's same-origin CSRF checks on localhost.
    changeOrigin: !['127.0.0.1', 'localhost', '[::1]'].includes(apiHostname),
  };
  return {
    plugins: [react(), tailwindcss()],
    resolve: {
      alias: {
        '@': path.resolve(__dirname, '.'),
      },
    },
    server: {
      allowedHosts: true as const,
      proxy: {
        '/api': proxyOptions,
        // SEO pages are server-rendered by Django; keep them reachable from the
        // same local origin developers use for the Vite application.
        '/empresa': proxyOptions,
        '/eventos': proxyOptions,
        '/sitemap.xml': proxyOptions,
        '/robots.txt': proxyOptions,
      },
      // HMR is disabled in AI Studio via DISABLE_HMR env var.
      // Do not modifyâfile watching is disabled to prevent flickering during agent edits.
      hmr: process.env.DISABLE_HMR !== 'true',
      // Disable file watching when DISABLE_HMR is true to save CPU during agent edits.
      watch: process.env.DISABLE_HMR === 'true' ? null : {
        // Native build outputs are not Vite sources and can be locked on Windows.
        ignored: ['**/android/**', '**/test-results/**', '**/integration-results/**'],
      },
    },
  };
});
