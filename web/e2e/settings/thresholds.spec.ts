import { expect, test, type Page } from '../test';
import type { ThresholdData, ThresholdTable } from '../../src/lib/settings/thresholdsApi';

async function openThresholds(page: Page) {
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  await dialog.getByRole('tab', { name: 'Alert thresholds' }).click();
  await expect(dialog.getByRole('tab', { name: 'All games' })).toBeVisible();
  return dialog;
}

test('opening shared thresholds keeps differences until a specific field is edited', async ({ page }) => {
  const data: ThresholdData = await (await page.request.get('/api/thresholds')).json();
  data.thresholds.zzz!.events = { lead_h: 36, warn_pct: 25, urgent_pct: 10 };
  data.thresholds.zzz!.banner.amber_h = 60;
  const writes: ThresholdTable[] = [];
  await page.route('**/api/thresholds', async (route) => {
    if (route.request().method() === 'PUT') {
      writes.push(route.request().postDataJSON().thresholds);
    }
    await route.fulfill({ json: data });
  });
  await page.goto('/');
  const dialog = await openThresholds(page);
  const lead = dialog.getByLabel('Show before start', { exact: true });
  const warning = dialog.locator('#th-general-events-warn_pct');
  await expect(lead).toHaveAttribute('placeholder', 'Mixed');
  await expect(warning).toHaveValue('');
  await expect(warning).toHaveAttribute('placeholder', 'Mixed');
  await expect(dialog.locator('#th-general-banner-amber_h')).toHaveAttribute('placeholder', 'Mixed');
  await dialog.getByRole('tab', { name: 'General', exact: true }).click();
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toHaveCount(0);
  expect(writes).toEqual([data.thresholds]);

  await openThresholds(page);
  await warning.fill('33');
  await dialog.getByRole('tab', { name: 'Games', exact: true }).click();
  await dialog.getByRole('tab', { name: 'Alert thresholds' }).click();
  await expect(warning).toHaveValue('33');
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toHaveCount(0);
  const expected = structuredClone(data.thresholds);
  for (const game of data.games) {
    expected[game]!.events.warn_pct = 33;
  }
  expect(writes[1]).toEqual(expected);
});

test('threshold columns fit phones and an invalid duration returns to the field before saving', async ({ page }) => {
  await page.goto('/');
  const dialog = await openThresholds(page);
  const lead = dialog.getByLabel('Show before start', { exact: true });
  const games = dialog.getByRole('tablist', { name: 'Game' });
  const body = dialog.locator('.modal-body');
  for (const width of [1280, 390, 320]) {
    await page.setViewportSize({ width, height: 720 });
    await games.getByRole('tab', { name: 'All games' }).click();
    expect(await body.evaluate((node) => node.scrollWidth > node.clientWidth)).toBe(false);
    await games.getByRole('tab', { name: 'Genshin Impact' }).click();
    expect(await body.evaluate((node) => node.scrollWidth > node.clientWidth)).toBe(false);
    const controls = dialog.locator('[data-line="resin"] .num-wrap, [data-line="expedition"] .num-wrap');
    await expect(controls).toHaveCount(3);
    const [warning, urgent, expedition] = await controls.evaluateAll((nodes) => nodes.map((node) => node.getBoundingClientRect().left));
    expect(warning).toBeLessThan(urgent);
    expect(expedition).toBe(warning);
  }
  await games.getByRole('tab', { name: 'All games' }).click();
  await lead.fill('12h');
  await dialog.getByRole('button', { name: 'Decrease Show before start by 12 hours' }).click();
  await expect(lead).toHaveValue('1h');
  await lead.fill('31d');
  await dialog.getByRole('tab', { name: 'General', exact: true }).click();
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(lead).toBeFocused();
  await expect(lead).toHaveAccessibleDescription('Enter 30d or less.');
  await dialog.getByRole('button', { name: 'Cancel' }).click();
});
