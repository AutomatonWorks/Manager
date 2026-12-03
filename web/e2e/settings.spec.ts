import { expect, test } from '@playwright/test';

// Settings > Games against the real manager. The other specs expect every game card, so the layout goes back to
// "none enabled" (which shows all of them) whatever happens here.

const DEFAULT_LAYOUT = ['genshin', 'zzz', 'hsr'].map((key) => ({ key, enabled: false }));

test.afterEach(async ({ page }) => {
  await page.request.put('/api/calendar/games', { data: { games: DEFAULT_LAYOUT } });
});

test('enabling one game in Settings leaves only its cards', async ({ page }) => {
  await page.goto('/');
  const cards = page.getByTestId('event-card');
  await expect(cards).toHaveCount(3, { timeout: 15_000 });

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  await dialog.getByRole('tab', { name: 'Games' }).click();
  await dialog.getByRole('button', { name: 'Move Honkai: Star Rail up' }).click();
  // the switch's checkbox is visually hidden, so the click goes to its track
  await dialog.locator('[data-game="hsr"] .track').click();
  await dialog.locator('[data-game="genshin"] .track').click();
  await expect(dialog.getByLabel('Enable Honkai: Star Rail')).toBeChecked();
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toHaveCount(0);

  await expect(cards).toHaveCount(2);
  await expect(cards.nth(0)).toHaveAttribute('data-game', 'genshin');
  await expect(cards.nth(1)).toHaveAttribute('data-game', 'hsr');
  await expect(page.getByTestId('banner-card')).toHaveCount(2);
});
