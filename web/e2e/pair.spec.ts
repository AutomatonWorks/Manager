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
  await expect(notice).toContainText('TEST-PAIR-A wants to connect to this manager. Type the PIN shown on that PC.', {
    timeout: 15_000,
  });
  const approve = notice.getByRole('button', { name: 'Approve' });
  await expect(approve).toBeDisabled();

  await notice.getByLabel('PIN').fill(wrongPin(asked.pin));
  await approve.click();
  await expect(notice.getByRole('alert')).toContainText('Wrong PIN');
  expect(await pollState(page.request, asked)).toEqual({ state: 'pending' });

  await notice.getByLabel('PIN').fill(asked.pin);
  await notice.getByLabel('PIN').press('Enter');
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
