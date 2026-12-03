import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { request, type APIRequestContext } from '@playwright/test';

// The e2e server starts with no dashboard password. auth.setup.ts sets this one and saves the logged-in cookie
// here; every spec project loads it, so the specs run logged in. A fixed path, not a mkdtemp: the config is
// evaluated again in each worker, and they must all find the same file.
export const PASSWORD = 'e2e-dashboard-password';
export const EMAIL = 'tester@example.com';
export const STATE_FILE = join(tmpdir(), 'manager-e2e-session.json');

/** Logs in with PASSWORD and saves the fresh cookie as the shared state. */
export async function saveLoggedInState(api: APIRequestContext): Promise<void> {
  const response = await api.post('/api/auth/login', { data: { email: EMAIL, password: PASSWORD } });
  if (!response.ok()) {
    throw new Error(`e2e login failed: HTTP ${response.status()}`);
  }
  await api.storageState({ path: STATE_FILE });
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
