import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { defineConfig, devices } from '@playwright/test';
import { STATE_FILE } from './e2e/authState';

// A real manager in standalone mode on its own empty data folder: the page talks to the real API and the
// local agent shows up as the only client. Needs `pnpm build` first (the server serves automaton_manager/webui).
const PORT = 8799;
const dataDir = mkdtempSync(join(tmpdir(), 'manager-e2e-'));

export default defineConfig({
  testDir: 'e2e',
  fullyParallel: false,
  // one server, one data folder: Settings specs change what every other spec sees (which game cards show)
  workers: 1,
  forbidOnly: !!process.env.CI,
  reporter: process.env.CI ? 'github' : 'list',
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'setup', testMatch: /auth\.setup\.ts/ },
    { name: 'chromium', use: { ...devices['Desktop Chrome'], storageState: STATE_FILE }, dependencies: ['setup'] },
  ],
  webServer: {
    command: `uv run --project .. automaton-manager --data-dir "${dataDir}" standalone --port ${PORT}`,
    url: `http://127.0.0.1:${PORT}/api/health`,
    reuseExistingServer: false,
    timeout: 120_000,
  },
});
