import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { request, type APIRequestContext } from '@playwright/test';

// Each worker's e2e server starts with no dashboard password. The global setup (servers.ts) sets this one and saves the
// logged-in cookie in that worker's state file, which its specs load, so they run logged in. A fixed path, not a
// mkdtemp: the config is evaluated again in each worker, and it must find the file the setup wrote.
export const PASSWORD = 'e2e-dashboard-password';
export const EMAIL = 'tester@example.com';
/** Which worker this process is; 0 in the main process, where Playwright does not set it. */
export const WORKER = Number(process.env.TEST_PARALLEL_INDEX ?? 0);

export function stateFile(worker: number): string {
  return join(tmpdir(), `manager-e2e-session-${worker}.json`);
}

/** Sets the password of a fresh server (that logs this context in) and saves the cookie for the specs. The
 * multi-account tour is marked seen for this user, or it would pop up over every spec that shows two accounts;
 * tour.spec.ts brings it back with a mocked /api/tours. */
export async function saveFirstSession(baseURL: string, worker: number): Promise<void> {
  const api = await request.newContext({ baseURL });
  try {
    const setup = await api.post('/api/auth/setup', { data: { email: EMAIL, password: PASSWORD } });
    const tour = await api.put('/api/tours/multiAccount');
    if (!setup.ok() || !tour.ok()) {
      throw new Error(`e2e setup failed: HTTP ${setup.status()} and ${tour.status()}`);
    }
    await api.storageState({ path: stateFile(worker) });
  } finally {
    await api.dispose();
  }
}

/** Logs in with PASSWORD and saves the fresh cookie as the shared state. */
export async function saveLoggedInState(api: APIRequestContext): Promise<void> {
  const response = await api.post('/api/auth/login', { data: { email: EMAIL, password: PASSWORD } });
  if (!response.ok()) {
    throw new Error(`e2e login failed: HTTP ${response.status()}`);
  }
  await api.storageState({ path: stateFile(WORKER) });
}

/** A password change ends every session, the shared one too: log in again and rewrite the shared state. */
export async function renewSharedState(baseURL: string): Promise<void> {
  const api = await request.newContext({ baseURL });
  try {
    await saveLoggedInState(api);
  } finally {
    await api.dispose();
  }
}
