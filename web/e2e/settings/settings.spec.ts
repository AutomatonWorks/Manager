import { expect, test } from '../test';
import { dragRow } from '../dragRow';
import { expectMoveButtons } from '../moveButtons';

// Settings > Games against the real manager. The other specs expect every game card, so every game is enabled
// again whatever happens here.

const DEFAULT_LAYOUT = ['genshin', 'zzz', 'hsr'].map((key) => ({ key, enabled: true }));

test.afterEach(async ({ page }) => {
  await page.request.put('/api/calendar/games', { data: { games: DEFAULT_LAYOUT } });
  const table = (await (await page.request.get('/api/thresholds')).json()) as { thresholds: Record<string, { events: Record<string, number> }> };
  for (const lines of Object.values(table.thresholds)) {
    lines.events.lead_h = 48;
  }
  await page.request.put('/api/thresholds', { data: { thresholds: table.thresholds } });
});

test('disabling a game in Settings removes its cards', async ({ page }) => {
  await page.goto('/');
  const cards = page.getByTestId('event-card');
  await expect(cards).toHaveCount(3, { timeout: 15_000 });

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  await dialog.getByRole('tab', { name: 'Games' }).click();
  await dialog.getByRole('button', { name: 'Move Honkai: Star Rail up' }).click();
  // the switch's checkbox is visually hidden, so the click goes to its track
  await dialog.locator('[data-game="zzz"] .track').click();
  await expect(dialog.getByLabel('Enable Zenless Zone Zero')).not.toBeChecked();
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toHaveCount(0);

  await expect(cards).toHaveCount(2);
  await expect(cards.nth(0)).toHaveAttribute('data-game', 'genshin');
  await expect(cards.nth(1)).toHaveAttribute('data-game', 'hsr');
  await expect(page.getByTestId('banner-card')).toHaveCount(2);
});

test('dragging a game by its name in Settings reorders its cards on Save', async ({ page }) => {
  await page.goto('/');
  const cards = page.getByTestId('event-card');
  await expect(cards).toHaveCount(3, { timeout: 15_000 });
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  await dialog.getByRole('tab', { name: 'Games' }).click();
  const rows = dialog.locator('[data-game]');
  await dragRow(page, rows.nth(0).getByTestId('drag-grip'), rows.nth(2));
  await expect(rows.nth(2)).toHaveAttribute('data-game', 'genshin');
  await expect(rows.nth(0)).toHaveAttribute('data-game', 'zzz');
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toHaveCount(0);
  await expect(cards.nth(2)).toHaveAttribute('data-game', 'genshin');
});

test('a disabled game has a dim name and can still be moved', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  await dialog.getByRole('tab', { name: 'Games' }).click();
  await expect(dialog.getByRole('heading', { name: 'Dashboard order' })).toBeVisible();
  const rows = dialog.locator('[data-game]');
  const row = dialog.locator('[data-game="zzz"]');
  const name = row.getByText('Zenless Zone Zero');
  const dots = row.locator('.drag-dots');
  await expect(dots).toHaveCSS('opacity', '1');
  const dim = await dots.evaluate((node) => getComputedStyle(node).color);
  await expect(name).not.toHaveCSS('color', dim);

  await row.locator('.track').click();
  await expect(name).toHaveCSS('color', dim);
  await dragRow(page, name, rows.nth(2));
  await expect(rows.nth(2)).toHaveAttribute('data-game', 'zzz');
  await dialog.getByRole('button', { name: 'Move Zenless Zone Zero up' }).press('Enter');
  await expect(rows.nth(1)).toHaveAttribute('data-game', 'zzz');

  await row.locator('.track').click();
  await expect(name).not.toHaveCSS('color', dim);
});

test('the Games rows have the shared move buttons', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  await dialog.getByRole('tab', { name: 'Games' }).click();
  await expectMoveButtons(page, dialog.locator('[data-game]').first());
  await expectMoveButtons(page, dialog.locator('[data-game]').last());
});

test('Alert thresholds saves a changed field and a blank item field shows it', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByTestId('event-card')).toHaveCount(3, { timeout: 15_000 });
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  await dialog.getByRole('tab', { name: 'Alert thresholds' }).click();
  await dialog.getByRole('tab', { name: 'All games' }).click();
  const before = dialog.getByLabel('Show before start', { exact: true });
  await expect(before).toHaveValue('2d');
  await dialog.getByRole('button', { name: 'Increase Show before start by 12 hours' }).click();
  await expect(before).toHaveValue('2d 12h');
  await before.fill('72h');
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toHaveCount(0);

  const table = (await (await page.request.get('/api/thresholds')).json()) as { thresholds: Record<string, { events: { lead_h: number } }> };
  // All games writes the edited field to each visible game
  expect(['genshin', 'zzz', 'hsr'].map((game) => table.thresholds[game].events.lead_h)).toEqual([72, 72, 72]);
  await page.locator('[data-testid="event-card"][data-game="zzz"]').getByRole('button', { name: 'Add a new item' }).click();
  await page.locator('#reminderModal').getByRole('tab', { name: 'Alert thresholds' }).click();
  const lead = page.locator('#reminderModal').getByLabel('Show before start', { exact: true });
  await expect(lead).toHaveValue('');
  await expect(lead).toHaveAttribute('placeholder', '3d');
});

test('Debug identifies the active export and downloads Ennead as a JSON file', async ({ page }) => {
  // the real route fetches api.ennead.cc; the spec only checks the download, so the answer is canned
  const pending = Promise.withResolvers<void>();
  await page.route('**/api/debug/ennead_export', async (route) => {
    await pending.promise;
    await route.fulfill({ json: { zzz: { events: [] } } });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  await dialog.getByRole('tab', { name: 'Debug' }).click();
  await expect(dialog.getByRole('heading', { name: 'API exports (JSON)' })).toBeVisible();
  await expect(dialog.locator('.source .sub')).toHaveText(['Game Notes', 'Calendar events', 'Calendar events']);
  await page.setViewportSize({ width: 320, height: 640 });
  const buttons = dialog.getByRole('button', { name: /^Download/ });
  const ennead = dialog.getByTestId('export-ennead');
  const download = page.waitForEvent('download');
  await ennead.click();
  try {
    await expect(buttons).toHaveText(['Download', 'Downloading...', 'Download']);
    await expect(ennead).toHaveAttribute('aria-busy', 'true');
    await expect(dialog.getByTestId('export-hoyo')).toBeDisabled();
    await expect(dialog.getByTestId('export-automatonworks')).toBeDisabled();
    expect(await dialog.locator('.modal-body').evaluate((node) => node.scrollWidth > node.clientWidth)).toBe(false);
    expect(await ennead.evaluate((node) => node.scrollWidth > node.clientWidth)).toBe(false);
  } finally {
    pending.resolve();
  }
  expect((await download).suggestedFilename()).toBe('ennead_export.json');
  await expect(buttons).toHaveText(['Download', 'Download', 'Download']);
  await expect(dialog.getByTestId('export-automatonworks')).toBeEnabled();
});

test('Debug switches Dummy mode on the server at once, without Save', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  await dialog.getByRole('tab', { name: 'Debug' }).click();
  const toggle = dialog.getByLabel('Dummy mode');
  await expect(dialog.getByRole('heading', { name: 'Tests', exact: true })).toBeVisible();
  await expect(dialog.getByText('Simulate runs without opening games. Applies immediately.')).toBeVisible();
  await expect(toggle).toBeEnabled();
  await expect(toggle).not.toBeChecked();
  // the switch's input is hidden behind its track: the label takes the click
  await dialog.locator('label.switch', { has: page.getByTestId('dummy-mode') }).click();
  await expect(toggle).toBeChecked();
  await expect.poll(async () => (await (await page.request.get('/api/debug/dummy_mode')).json()).enabled).toBe(true);
  await dialog.locator('label.switch', { has: page.getByTestId('dummy-mode') }).click();
  await expect.poll(async () => (await (await page.request.get('/api/debug/dummy_mode')).json()).enabled).toBe(false);
});

test('Debug sends a test notification and says how many devices got it', async ({ page }) => {
  let posts = 0;
  await page.route('**/api/push/test', (route) => {
    posts += 1;
    return route.fulfill({ json: { ok: true, sent: 2 } });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  await dialog.getByRole('tab', { name: 'Debug' }).click();
  await dialog.getByRole('button', { name: 'Send test' }).click();
  await expect(dialog.getByText('Sent to 2 devices.')).toBeVisible();
  expect(posts).toBe(1);
});

test('Debug says why a test notification reached no device', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  await dialog.getByRole('tab', { name: 'Debug' }).click();
  await dialog.getByTestId('test-push').click();
  await expect(dialog.getByText('Not sent. Check the notification bell and browser permissions.')).toBeVisible();
  await page.route('**/api/push/test', (route) => route.fulfill({ status: 503, json: { detail: 'Service unavailable' } }));
  await dialog.getByRole('button', { name: 'Send test' }).click();
  await expect(dialog.getByText('Not sent. Service unavailable')).toBeVisible();
});
