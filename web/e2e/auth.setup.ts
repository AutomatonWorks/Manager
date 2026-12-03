import { expect, test } from '@playwright/test';
import { EMAIL, PASSWORD, STATE_FILE } from './authState';

// Runs before every spec project: the fresh e2e server has no password yet, so set one (that logs this context
// in) and save the cookie for the specs.
test('set the dashboard password and save the session', async ({ request }) => {
  const response = await request.post('/api/auth/setup', { data: { email: EMAIL, password: PASSWORD } });
  expect(response.ok()).toBe(true);
  await request.storageState({ path: STATE_FILE });
});
