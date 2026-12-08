import { expect, test, type Page, type Route } from '@playwright/test';

// The update card: /api/update and the clients' `update` field are stubbed, since a real manager here is neither in
// a container nor has a PC with a newer app.

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

interface Stub {
  sent: unknown[];
  commandReply: Record<string, unknown>;
  clientUpdate: Record<string, unknown> | null;
}

async function open(page: Page, stub: Stub): Promise<void> {
  await page.route('**/api/update', async (route: Route) => {
    await route.fulfill({ json: { current: '0.66.151', latest: '0.66.160', available: true, kind: 'image' } });
  });
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.clients[0].version = '0.66.151';
    body.clients[0].update = stub.clientUpdate;
    await route.fulfill({ response, json: body });
  });
  await page.route('**/api/clients/*/command', async (route: Route) => {
    stub.sent.push(route.request().postDataJSON());
    await route.fulfill({ json: { ok: true, result: stub.commandReply } });
  });
  await page.goto('/');
}

test('the card lists the server and a PC, and Update asks the PC to update itself', async ({ page }) => {
  const stub: Stub = { sent: [], commandReply: { ok: true }, clientUpdate: { available: '0.66.160', state: 'idle' } };
  await open(page, stub);

  const card = page.getByTestId('update-card');
  await expect(card).toBeVisible({ timeout: 15_000 });
  await expect(card.getByText('Automaton Manager 0.66.160 is available', { exact: true })).toBeVisible();
  await expect(card.getByText('This server runs 0.66.151.', { exact: false })).toBeVisible();
  await expect(card.getByText('is available (has 0.66.151)', { exact: false })).toBeVisible();

  // while the PC reports it is downloading, the button stays off
  stub.clientUpdate = { available: '0.66.160', state: 'downloading' };
  await card.getByRole('button', { name: 'Update', exact: true }).click();
  await expect.poll(() => stub.sent.length).toBe(1);
  expect(stub.sent[0]).toMatchObject({ action: 'self_update' });
  await expect(card.getByRole('button', { name: 'Updating...', exact: true })).toBeDisabled();
});

test('a refused update says why, under the line', async ({ page }) => {
  const stub: Stub = {
    sent: [],
    commandReply: { ok: false, error: 'busy', detail: 'A run is in progress on this PC.' },
    clientUpdate: { available: '0.66.160', state: 'idle' },
  };
  await open(page, stub);

  const card = page.getByTestId('update-card');
  await card.getByRole('button', { name: 'Update', exact: true }).click();
  await expect(card.getByText('A run is in progress on this PC.', { exact: true })).toBeVisible();
  await expect(card.getByRole('button', { name: 'Update', exact: true })).toBeEnabled();
});

test('a failed update shows its error and can be retried', async ({ page }) => {
  const stub: Stub = {
    sent: [],
    commandReply: { ok: true },
    clientUpdate: { available: '0.66.160', state: 'failed', error: 'Not enough disk space.' },
  };
  await open(page, stub);

  const card = page.getByTestId('update-card');
  await expect(card.getByText('Not enough disk space.', { exact: true })).toBeVisible({ timeout: 15_000 });
  await expect(card.getByRole('button', { name: 'Update', exact: true })).toBeEnabled();
});

test('Later hides the card, and the page under it stays usable', async ({ page }) => {
  const stub: Stub = { sent: [], commandReply: { ok: true }, clientUpdate: { available: '0.66.160', state: 'idle' } };
  await open(page, stub);

  const card = page.getByTestId('update-card');
  await expect(card).toBeVisible({ timeout: 15_000 });
  await card.getByRole('button', { name: 'Later', exact: true }).click();
  await expect(card).toHaveCount(0);
  // the next poll still reports the update; the card stays away until the page reloads
  await page.waitForTimeout(500);
  await expect(card).toHaveCount(0);
  await page.reload();
  await expect(card).toBeVisible({ timeout: 15_000 });
});

test('no card when nothing is newer', async ({ page }) => {
  await page.route('**/api/update', async (route: Route) => {
    await route.fulfill({ json: { current: '0.66.151', latest: null, available: false, kind: 'none' } });
  });
  await page.goto('/');
  await expect(page.getByTestId('client-card')).toHaveCount(1, { timeout: 15_000 });
  await expect(page.getByTestId('update-card')).toHaveCount(0);
});
