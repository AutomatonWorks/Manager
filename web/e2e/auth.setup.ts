import { expect, test } from '@playwright/test';
import { EMAIL, PASSWORD, STATE_FILE } from './authState';

// Runs before every spec project: the fresh e2e server has no password yet, so set one (that logs this context
// in) and save the cookie for the specs. The multi-account tour is marked seen for this user, or it would pop up over
// every spec that shows two accounts; tour.spec.ts brings it back with a mocked /api/tours.
test('set the dashboard password and save the session', async ({ request }) => {
  const response = await request.post('/api/auth/setup', { data: { email: EMAIL, password: PASSWORD } });
  expect(response.ok()).toBe(true);
  expect((await request.put('/api/tours/multiAccount')).ok()).toBe(true);
  await request.storageState({ path: STATE_FILE });
});
