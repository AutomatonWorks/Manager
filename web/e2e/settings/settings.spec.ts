import { expect, test } from '@playwright/test';
import { dragRow } from '../dragRow';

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

test('Alert thresholds saves a changed field and a blank item field shows it', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByTestId('event-card')).toHaveCount(3, { timeout: 15_000 });
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  await dialog.getByRole('tab', { name: 'Alert thresholds' }).click();
  // the game picker's General, not the Settings tab of the same name
  await dialog.getByLabel('Game', { exact: true }).getByRole('tab', { name: 'General' }).click();
  await dialog.locator('#th-general-events-lead_h').fill('72');
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toHaveCount(0);

  const table = (await (await page.request.get('/api/thresholds')).json()) as { thresholds: Record<string, { events: { lead_h: number } }> };
  // General writes its lines to every game
  expect(['genshin', 'zzz', 'hsr'].map((game) => table.thresholds[game].events.lead_h)).toEqual([72, 72, 72]);
  await page.locator('[data-testid="event-card"][data-game="zzz"]').getByRole('button', { name: 'Add a new item' }).click();
  await page.locator('#reminderModal').getByRole('tab', { name: 'Alert thresholds' }).click();
  const lead = page.locator('#reminderModal').getByLabel('Show before start', { exact: true });
  await expect(lead).toHaveValue('');
  await expect(lead).toHaveAttribute('placeholder', '3d');
});

test('Debug downloads the Ennead export as a JSON file', async ({ page }) => {
  // the real route fetches api.ennead.cc; the spec only checks the download, so the answer is canned
  await page.route('**/api/debug/ennead_export', (route) => route.fulfill({ json: { zzz: { events: [] } } }));
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  await dialog.getByRole('tab', { name: 'Debug' }).click();
  const download = page.waitForEvent('download');
  await dialog.getByTestId('export-ennead').click();
  expect((await download).suggestedFilename()).toBe('ennead_export.json');
});

test('Debug switches Dummy mode on the server at once, without Save', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  await dialog.getByRole('tab', { name: 'Debug' }).click();
  const toggle = dialog.getByLabel('Dummy mode');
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
  await dialog.getByTestId('test-push').click();
  await expect(dialog.getByText('Sent to 2 devices.')).toBeVisible();
  expect(posts).toBe(1);
});

test('Debug says why a test notification reached no device', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  await dialog.getByRole('tab', { name: 'Debug' }).click();
  await dialog.getByTestId('test-push').click();
  await expect(dialog.getByText(/Not sent: .*turn on the bell first/)).toBeVisible();
});
