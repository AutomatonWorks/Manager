import { spawn, spawnSync, type ChildProcess } from 'node:child_process';
import { closeSync, mkdirSync, openSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { request, type FullConfig } from '@playwright/test';
import { saveFirstSession, stateFile } from './authState';
import { seedIconLibrary } from './iconLibrary';

// Global setup: one real manager in standalone mode per worker, each on its own empty data folder and port, so what
// a Settings spec changes is only seen by the specs of its own worker, which run one after another.
const FIRST_PORT = 8799;
const START_TIMEOUT_MS = 120_000;
const POLL_MS = 100;
const WINDOWS = process.platform === 'win32';

export function serverUrl(worker: number): string {
  return `http://127.0.0.1:${FIRST_PORT + worker}`;
}

async function answers(url: string): Promise<boolean> {
  try {
    return (await fetch(`${url}/api/health`)).ok;
  } catch {
    return false;
  }
}

/** A fixed path, so a run that was killed leaves nothing the next one does not clear. */
function dataFolder(worker: number): string {
  return join(tmpdir(), `manager-e2e-data-${worker}`);
}

/** Retries: Windows holds the files of a killed server for a moment. */
function removeDataFolder(worker: number): void {
  rmSync(dataFolder(worker), { recursive: true, force: true, maxRetries: 20, retryDelay: POLL_MS });
}

/** Its log goes to `logDir`, which CI keeps when a spec fails. */
function start(worker: number, logDir: string): ChildProcess {
  const dataDir = dataFolder(worker);
  removeDataFolder(worker);
  mkdirSync(dataDir);
  seedIconLibrary(dataDir);
  const port = String(FIRST_PORT + worker);
  const log = openSync(join(logDir, `manager-${worker}.log`), 'w');
  const server = spawn('uv', ['run', '--project', '..', 'automaton-manager', '--data-dir', dataDir, 'standalone', '--port', port], {
    stdio: ['ignore', log, log],
    detached: !WINDOWS,
  });
  closeSync(log);
  return server;
}

/** `uv run` leaves the manager as its child: the whole tree goes. */
function stop(server: ChildProcess): void {
  if (server.pid === undefined || server.exitCode !== null) {
    return;
  }
  if (WINDOWS) {
    spawnSync('taskkill', ['/pid', String(server.pid), '/T', '/F']);
  } else {
    process.kill(-server.pid, 'SIGKILL');
  }
}

async function waitUntilUp(server: ChildProcess, url: string): Promise<void> {
  const deadline = Date.now() + START_TIMEOUT_MS;
  while (!(await answers(url))) {
    if (server.exitCode !== null || Date.now() > deadline) {
      throw new Error(`the e2e manager on ${url} did not start, see its log in test-results`);
    }
    await delay(POLL_MS);
  }
}

/** The server answers before its own agent connects, and until then the client list is empty. */
async function waitForAgent(url: string, worker: number): Promise<void> {
  const deadline = Date.now() + START_TIMEOUT_MS;
  const api = await request.newContext({ baseURL: url, storageState: stateFile(worker) });
  try {
    while ((await (await api.get('/api/clients')).json()).clients.length === 0) {
      if (Date.now() > deadline) {
        throw new Error(`the local agent never reached the e2e manager on ${url}, see its log in test-results`);
      }
      await delay(POLL_MS);
    }
  } finally {
    await api.dispose();
  }
}

export default async function startServers(config: FullConfig): Promise<() => void> {
  const urls = Array.from({ length: config.workers }, (_, worker) => serverUrl(worker));
  const taken = (await Promise.all(urls.map(answers))).indexOf(true);
  if (taken !== -1) {
    throw new Error(`${urls[taken]} already answers: stop that manager first`);
  }
  const logDir = config.projects[0].outputDir;
  mkdirSync(logDir, { recursive: true });
  const servers = urls.map((_, worker) => start(worker, logDir));
  const stopAll = (): void => {
    servers.forEach(stop);
    servers.forEach((_, worker) => removeDataFolder(worker));
  };
  try {
    await Promise.all(servers.map(async (server, worker) => {
      await waitUntilUp(server, urls[worker]);
      await saveFirstSession(urls[worker], worker);
      await waitForAgent(urls[worker], worker);
    }));
  } catch (error) {
    stopAll();
    throw error;
  }
  return stopAll;
}
