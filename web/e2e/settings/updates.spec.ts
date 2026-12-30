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
  /** what the PC reports once it has been sent a command */
  updateAfterCommand?: Record<string, unknown>;
}

/** Waits until the manager has what the click saves, so a reload reads it. */
async function saved(page: Page, click: () => Promise<void>): Promise<void> {
  const answer = page.waitForResponse((response) =>
    response.url().includes('/api/dashboard_state/') && (response.request().method() === 'PUT'));
  await click();
  expect((await answer).ok()).toBe(true);
}

async function open(page: Page, stub: Stub, managerVersion = '0.66.160'): Promise<void> {
  await page.route('**/api/update', async (route: Route) => {
    await route.fulfill({ json: { current: '0.66.151', latest: managerVersion, available: true, kind: 'image' } });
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
    stub.clientUpdate = stub.updateAfterCommand ?? stub.clientUpdate;
    await route.fulfill({ json: { ok: true, result: stub.commandReply } });
  });
  await page.goto('/');
}

test('the card lists the server and a PC, and Update asks the PC to update itself', async ({ page }) => {
  const stub: Stub = { sent: [], commandReply: { ok: true }, clientUpdate: { available: '0.66.160', state: 'idle' } };
  await open(page, stub);

  const card = page.getByTestId('update-card');
  await expect(card).toBeVisible({ timeout: 15_000 });
  await expect(card.getByText('Automaton Manager', { exact: true })).toBeVisible();
  await expect(card.getByText('0.66.151 to 0.66.160', { exact: true })).toHaveCount(2);

  // while the PC reports it is downloading, the button stays off
  stub.updateAfterCommand = { available: '0.66.160', state: 'downloading' };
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
  await expect(card.getByRole('button', { name: 'Retry', exact: true })).toBeEnabled();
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
  await card.getByRole('button', { name: 'Retry', exact: true }).click();
  await expect.poll(() => stub.sent.length).toBe(1);
});

test('Hide until reload is temporary', async ({ page }) => {
  const stub: Stub = { sent: [], commandReply: { ok: true }, clientUpdate: { available: '0.66.160', state: 'idle' } };
  await open(page, stub);

  const card = page.getByTestId('update-card');
  await expect(card).toBeVisible({ timeout: 15_000 });
  await card.getByRole('button', { name: 'Hide until reload' }).click();
  await expect(card).toHaveCount(0);
  // the next poll still reports the update; the card stays away until the page reloads
  await page.waitForResponse((response) => new URL(response.url()).pathname === '/api/clients', { timeout: 15_000 });
  await expect(card).toHaveCount(0);
  await page.reload();
  await expect(card).toBeVisible({ timeout: 15_000 });
});

test('Dismiss all remembers both Manager and PC versions on reload', async ({ page }) => {
  const stub: Stub = { sent: [], commandReply: { ok: true }, clientUpdate: { available: '0.66.172', state: 'idle' } };
  await open(page, stub, '0.66.171');
  const card = page.getByTestId('update-card');
  await expect(card.locator('.update-line')).toHaveCount(2, { timeout: 15_000 });
  await saved(page, () => card.getByRole('button', { name: 'Dismiss all' }).click());
  await page.reload();
  await expect(page.getByTestId('client-card')).toHaveCount(1, { timeout: 15_000 });
  await page.waitForResponse((response) => new URL(response.url()).pathname === '/api/clients', { timeout: 15_000 });
  await expect(card).toHaveCount(0);
  stub.clientUpdate = { available: '0.66.173', state: 'idle' };
  await expect(card.locator('.update-line')).toHaveCount(1, { timeout: 15_000 });
  await expect(card).toContainText('0.66.173');
});

async function openWithAutomatons(page: Page, version: string): Promise<void> {
  const names = ['Genshin-Automaton', 'ZZZ-Automaton'];
  await page.route('**/api/automaton-updates', async (route: Route) => {
    const releases = Object.fromEntries(names.map((app) => [`AutomatonWorks/${app}`, { version, url: 'https://example.invalid' }]));
    await route.fulfill({ json: { releases } });
  });
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.clients[0].automatons = names.map((app) => ({
      id: app,
      status: { state: 'closed' },
      manifest: {
        app, appVersion: '1.0.0', commonsVersion: '2.79.0', releaseRepo: `AutomatonWorks/${app}`,
        launchModes: [], macros: [], remoteOps: [], remoteSettings: {}, locks: [],
      },
    }));
    await route.fulfill({ response, json: body });
  });
  await page.goto('/');
}

test('a dismissed automaton update stays away after a reload, until a newer version', async ({ page }) => {
  await openWithAutomatons(page, '1.1.0');
  const card = page.getByTestId('update-card');
  await expect(card.locator('.update-line')).toHaveCount(2, { timeout: 15_000 });

  await saved(page, () => card.getByRole('button', { name: /^Dismiss Genshin-Automaton/ }).click());
  await expect(card.locator('.update-line')).toHaveCount(1);
  await page.reload();
  await expect(card.getByText('ZZZ-Automaton', { exact: true })).toBeVisible({ timeout: 15_000 });
  await expect(card.locator('.update-line')).toHaveCount(1);

  await saved(page, () => card.getByRole('button', { name: /^Dismiss ZZZ-Automaton/ }).click());
  await expect(card).toHaveCount(0);
  await page.reload();
  await expect(page.getByTestId('client-card')).toHaveCount(1, { timeout: 15_000 });
  await page.waitForResponse((response) => new URL(response.url()).pathname === '/api/clients', { timeout: 15_000 });
  await expect(card).toHaveCount(0);

  await page.unrouteAll({ behavior: 'ignoreErrors' });
  await openWithAutomatons(page, '1.2.0');
  await expect(card.locator('.update-line')).toHaveCount(2, { timeout: 15_000 });
});

test('no card when nothing is newer', async ({ page }) => {
  await page.route('**/api/update', async (route: Route) => {
    await route.fulfill({ json: { current: '0.66.151', latest: null, available: false, kind: 'none' } });
  });
  await page.goto('/');
  await expect(page.getByTestId('client-card')).toHaveCount(1, { timeout: 15_000 });
  await expect(page.getByTestId('update-card')).toHaveCount(0);
});
