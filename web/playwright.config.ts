import { availableParallelism } from 'node:os';
import { defineConfig, devices } from '@playwright/test';
import { WORKER, stateFile } from './e2e/authState';
import { serverUrl } from './e2e/servers';

// Every worker has a real manager of its own (e2e/servers.ts): the page talks to the real API and the local agent shows
// up as the only client. Needs `pnpm build` first (the server serves automaton_manager/webui).
const MAX_WORKERS = 6;
// a CI runner is too small for two: no faster, and slow enough for specs to miss their moment
const LOCAL_WORKERS = Math.min(MAX_WORKERS, Math.max(1, Math.floor(availableParallelism() / 2)));

export default defineConfig({
  testDir: 'e2e',
  globalSetup: './e2e/servers.ts',
  // the specs of one file share what they leave on the server, so a file stays whole in one worker
  fullyParallel: false,
  workers: process.env.CI ? 1 : LOCAL_WORKERS,
  forbidOnly: !!process.env.CI,
  reporter: process.env.CI ? 'github' : 'list',
  use: {
    ...devices['Desktop Chrome'],
    baseURL: serverUrl(WORKER),
    storageState: stateFile(WORKER),
    trace: 'retain-on-failure',
    // Linux would round every letter to whole pixels, and text would be wider there than on Windows
    launchOptions: { args: ['--font-render-hinting=none'] },
  },
});
