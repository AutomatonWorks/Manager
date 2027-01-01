import { expect, test, type Locator, type Page } from '../test';

// Settings > General's own controls against the real manager: the help beside the run limits, and the backup fields
// that follow the Automatic backups switch.

const SCHEDULE = { auto: true, intervalHours: 12, keep: 16 };

test.beforeEach(async ({ page }) => {
  await page.request.put('/api/backups/settings', { data: SCHEDULE });
});

test.afterEach(async ({ page }) => {
  await page.request.put('/api/backups/settings', { data: SCHEDULE });
});

async function openGeneral(page: Page): Promise<Locator> {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.locator('#settingsModal');
  await expect(settings.getByRole('heading', { name: 'Run limits' })).toBeVisible();
  return settings;
}

test('the run limits explain themselves, and closing the help keeps Settings open', async ({ page }) => {
  const settings = await openGeneral(page);
  const maxHelp = settings.getByRole('button', { name: 'Max run time help' });
  const stallHelp = settings.getByRole('button', { name: 'Stall timeout help' });
  const maxText = settings.getByText('Maximum total duration of a run');
  const stallText = settings.getByText('Time allowed without log activity. Any new activity resets the timer.');
  await expect(maxHelp).toHaveAttribute('aria-expanded', 'false');

  await maxHelp.click();
  await expect(maxText).toBeVisible();
  await expect(maxHelp).toHaveAttribute('aria-expanded', 'true');
  await maxHelp.click();
  await expect(maxText).toHaveCount(0);

  await maxHelp.press('Enter');
  await expect(maxText).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(maxText).toHaveCount(0);
  await expect(settings).toBeVisible();
  await expect(maxHelp).toBeFocused();

  await page.keyboard.press('Enter');
  await expect(maxText).toBeVisible();
  await page.keyboard.press('Tab');
  await expect(maxText).toHaveCount(0);

  await stallHelp.click();
  await expect(stallText).toBeVisible();
  await settings.getByRole('heading', { name: 'Refresh intervals' }).click();
  await expect(stallText).toHaveCount(0);

  await page.keyboard.press('Escape');
  await expect(settings).toHaveCount(0);
});

test('the help and the backup buttons fit a narrow phone', async ({ page }) => {
  const settings = await openGeneral(page);
  await page.setViewportSize({ width: 320, height: 640 });
  const body = settings.locator('.modal-body');
  for (const subject of ['Max run time', 'Stall timeout']) {
    const help = settings.getByRole('button', { name: `${subject} help` });
    await help.click();
    const text = settings.getByRole('status').filter({ hasText: /\S/ });
    await expect(text.locator('span')).toBeInViewport({ ratio: 1 });
    expect(await body.evaluate((node) => node.scrollWidth - node.clientWidth)).toBeLessThanOrEqual(0);
    await help.click();
  }
  await settings.getByRole('button', { name: 'Clear data...' }).scrollIntoViewIfNeeded();
  expect(await body.evaluate((node) => node.scrollWidth - node.clientWidth)).toBeLessThanOrEqual(0);
});

test('turning automatic backups off disables their fields and keeps their values', async ({ page }) => {
  const settings = await openGeneral(page);
  const every = settings.getByLabel('Back up every');
  const keep = settings.getByLabel('Keep automatic backups');
  // the switch's checkbox is visually hidden, so the click goes to its track
  const track = settings.locator('label.switch', { has: page.locator('#backupAuto') });
  await expect(every).toBeEnabled();
  await every.fill('20');
  await keep.fill('9');

  await track.click();
  await expect(every).toBeDisabled();
  await expect(keep).toBeDisabled();
  await expect(every).toHaveValue('20');
  await expect(keep).toHaveValue('9');
  for (const name of ['Back up now', 'Restore', 'Clear data...']) {
    await expect(settings.getByRole('button', { name, exact: true })).toBeEnabled();
  }

  await settings.getByRole('button', { name: 'Save' }).click();
  await expect(settings).toHaveCount(0);
  const saved = await (await page.request.get('/api/backups/settings')).json();
  expect(saved).toMatchObject({ auto: false, intervalHours: 20, keep: 9 });

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await expect(every).toBeDisabled();
  await track.click();
  await expect(every).toBeEnabled();
  await expect(every).toHaveValue('20');
  await expect(keep).toHaveValue('9');
});

test('Clear data... sits apart at the right and still asks what to clear', async ({ page }) => {
  const settings = await openGeneral(page);
  const clear = settings.getByRole('button', { name: 'Clear data...' });
  const restoreBox = await settings.getByRole('button', { name: 'Restore', exact: true }).boundingBox();
  const clearBox = await clear.boundingBox();
  expect(clearBox!.x - (restoreBox!.x + restoreBox!.width)).toBeGreaterThan(40);

  await clear.click();
  const apply = page.locator('#backupApplyModal');
  await expect(apply.getByRole('heading', { name: 'Choose sections to clear' })).toBeVisible();
  await apply.getByRole('button', { name: 'Cancel' }).click();
  await expect(apply).toHaveCount(0);
  await expect(settings).toBeVisible();
});
