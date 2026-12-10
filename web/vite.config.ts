import { readFileSync } from 'node:fs';
import { defineConfig } from 'vitest/config';
import { svelte } from '@sveltejs/vite-plugin-svelte';

const version = readFileSync(new URL('../automaton_manager/VERSION', import.meta.url), 'utf-8').trim();
// the dev server proxies to a manager started with `standalone` or `serve` on its default port
const managerUrl = 'http://127.0.0.1:8420';

export default defineConfig({
  plugins: [svelte()],
  define: {
    __APP_VERSION__: JSON.stringify(version),
  },
  build: {
    // served by the FastAPI app from the package (automaton_manager/webui, gitignored)
    outDir: '../automaton_manager/webui',
    emptyOutDir: true,
  },
  server: {
    proxy: {
      '/api': managerUrl,
      '/ws': { target: managerUrl, ws: true },
    },
  },
  test: {
    include: ['src/**/*.test.ts'],
  },
});
