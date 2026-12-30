import { expect, test, type APIRequestContext } from '@playwright/test';

// PIN pairing with the real server: the "PC" is this spec asking through the open /api/pair routes, the user is
// the page typing the PIN that PC was given. The names are invented.

interface Asked {
  pollId: string;
  pin: string;
}

async function ask(api: APIRequestContext, name: string): Promise<Asked> {
  const response = await api.post('/api/pair/request', { data: { clientId: `e2e-${name}`, name } });
  expect(response.ok()).toBe(true);
  return (await response.json()) as Asked;
}

async function pollState(api: APIRequestContext, asked: Asked): Promise<Record<string, unknown>> {
  return (await (await api.get(`/api/pair/request/${asked.pollId}`)).json()) as Record<string, unknown>;
}

function wrongPin(pin: string): string {
  return String((Number(pin) + 1) % 10000).padStart(4, '0');
}

test('approving needs the PIN the PC shows: a wrong one is refused, the right one lets it in', async ({ page }) => {
  const asked = await ask(page.request, 'TEST-PAIR-A');
  await page.goto('/');
  const notice = page.getByTestId('pair-notice').filter({ hasText: 'TEST-PAIR-A' });
  await expect(notice.getByRole('heading')).toHaveText('TEST-PAIR-A wants to connect', { timeout: 15_000 });
  await expect(notice).toContainText('Enter the 4-digit PIN shown on that PC.');
  const approve = notice.getByRole('button', { name: 'Approve' });
  await expect(approve).toBeDisabled();

  const field = notice.getByLabel('PIN');
  await field.fill(wrongPin(asked.pin));
  await page.route('**/api/pair/approve', (route) => route.abort('connectionfailed'), { times: 1 });
  await approve.click();
  await expect(notice.getByRole('alert')).toContainText("Couldn't reach Manager");
  await expect(field).toHaveValue(wrongPin(asked.pin));
  await approve.click();
  await expect(notice.getByRole('alert')).toHaveText('Wrong PIN. 2 attempts left.');
  await expect(field).toHaveValue('');
  await expect(field).toBeFocused();
  await expect(field).toHaveAttribute('aria-invalid', 'true');
  expect(await pollState(page.request, asked)).toEqual({ state: 'pending' });

  await field.fill(asked.pin);
  await field.press('Enter');
  await expect(notice).toHaveCount(0);
  const approved = await pollState(page.request, asked);
  expect(approved.state).toBe('approved');
  expect(approved.agentPath).toBe('/ws/agent');
  expect(typeof approved.agentToken).toBe('string');
});

test('reject turns the PC away', async ({ page }) => {
  const asked = await ask(page.request, 'TEST-PAIR-B');
  await page.goto('/');
  const notice = page.getByTestId('pair-notice').filter({ hasText: 'TEST-PAIR-B' });
  await expect(notice).toHaveCount(1, { timeout: 15_000 });
  await notice.getByRole('button', { name: 'Reject' }).click();
  await expect(notice).toHaveCount(0);
  expect(await pollState(page.request, asked)).toEqual({ state: 'rejected' });
});
