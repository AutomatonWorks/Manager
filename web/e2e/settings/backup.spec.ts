import { expect, test } from '../test';

// Settings > General against the real manager: the saved fields, then Back up now and Restore. Whatever happens here,
// every section a backup holds goes back to its defaults (Clear does exactly that) and so does the schedule.

const NAME = 'E2E Backup Wiki';

test.afterEach(async ({ page }) => {
  await page.request.post('/api/backups/clear', { data: {} });
  await page.request.put('/api/backups/settings', { data: { auto: true, intervalHours: 12, keep: 16 } });
});

test('General saves its fields, and a backup restores a link deleted after it', async ({ page, baseURL }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.locator('#settingsModal');
  await expect(settings.getByLabel('Game notes (HoYoLAB)')).toBeEnabled();
  await expect(settings.getByRole('button', { name: 'MJPEG' })).toHaveCount(0);
  await settings.getByLabel('Event calendar').fill('3');
  await settings.getByLabel('Keep automatic backups').fill('7');
  await settings.getByRole('button', { name: 'Save' }).click();
  await expect(settings).toHaveCount(0);
  expect(await (await page.request.get('/api/calendar/interval')).json()).toEqual({ hours: 3 });
  expect(((await (await page.request.get('/api/backups/settings')).json()) as { keep: number }).keep).toBe(7);

  const added = await page.request.post('/api/links', {
    data: { name: NAME, url: 'https://wiki.example/', favicon: new URL('/icon-192.png', baseURL).href, type: 'information' },
  });
  const linkId = ((await added.json()) as { id: string }).id;
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await settings.getByRole('button', { name: 'Back up now' }).click();
  // the list is read when it opens: opened before the backup lands, it would not hold it
  await expect(settings.getByRole('button', { name: 'Backed up' })).toBeVisible();
  await settings.getByRole('button', { name: 'Restore', exact: true }).click();
  const list = page.locator('#backupsModal');
  // turning automatic backups on makes one at once, in the same second as this one: pick the manual row by name
  const newest = list.locator('.sched-row').filter({ has: page.locator('.link-name', { hasText: 'Manual' }) }).first();
  await expect(newest).toBeVisible();
  expect((await page.request.delete(`/api/links/${linkId}`)).ok()).toBe(true);
  const { links } = (await (await page.request.get('/api/links')).json()) as { links: { id: string }[] };
  expect(links.map((link) => link.id)).not.toContain(linkId);

  await newest.getByRole('button', { name: 'Restore' }).click();
  const apply = page.locator('#backupApplyModal');
  await expect(apply.getByLabel('Schedules')).toBeChecked();
  await expect(apply.getByLabel('Queue presets')).toBeChecked();
  await apply.getByRole('button', { name: 'Preview' }).click();
  await expect(apply.getByRole('heading', { name: 'Restore selected sections?' })).toBeVisible();
  await expect(apply.getByTestId('backup-preview').locator('[data-section="links"] dd')).toHaveText('1 link');
  await apply.getByRole('button', { name: 'Restore' }).click();

  await expect(page.getByTestId('header-links').getByRole('link', { name: NAME })).toBeVisible({ timeout: 15_000 });
  expect(await (await page.request.get('/api/calendar/interval')).json()).toEqual({ hours: 3 });
});

test('Back keeps selected sections and requires a fresh confirmation to clear them', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await page.locator('#settingsModal').getByRole('button', { name: 'Clear data...' }).click();
  const dialog = page.locator('#backupApplyModal');
  await page.setViewportSize({ width: 360, height: 720 });
  const preview = dialog.getByRole('button', { name: 'Preview' });
  await dialog.getByRole('button', { name: 'Deselect all' }).click();
  await expect(preview).toBeDisabled();
  await dialog.getByText('Schedules', { exact: true }).click();
  await expect(dialog.getByRole('status')).toHaveText('1 of 9 selected');
  await preview.click();
  await expect(dialog.getByRole('heading')).toHaveText('Clear selected data?');
  await expect(dialog.locator('dd')).toHaveText(['Remove all schedules']);
  const clear = dialog.getByRole('button', { name: 'Clear selected' });
  const input = dialog.getByLabel('Type yes to confirm');
  await input.fill('no');
  await expect(clear).toBeDisabled();
  await input.fill('yes');
  await expect(clear).toBeEnabled();
  await dialog.getByRole('button', { name: 'Back' }).click();
  await expect(dialog.getByLabel('Schedules')).toBeChecked();
  await expect(dialog.getByRole('status')).toHaveText('1 of 9 selected');
  await preview.click();
  await expect(input).toHaveValue('');
  await expect(clear).toBeDisabled();
  await dialog.getByRole('button', { name: 'Cancel' }).click();
});

test('restore only selects available sections and keeps server warnings visible', async ({ page }) => {
  await page.route('**/api/backups/restore', (route) => route.fulfill({
    json: { counts: { links: { set: 0 } }, warnings: ['One link was skipped.'] },
  }));
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await page.getByTestId('backup-file').setInputFiles({
    name: 'older.json', mimeType: 'application/json', buffer: Buffer.from('{"sections":{}}'),
  });
  const dialog = page.locator('#backupApplyModal');
  await expect(dialog.getByLabel('Queue presets')).toHaveCount(0);
  await dialog.getByRole('button', { name: 'Deselect all' }).click();
  await dialog.getByRole('button', { name: 'Select all', exact: true }).click();
  await expect(dialog.getByRole('status')).toHaveText('8 of 8 selected');
  const request = page.waitForRequest('**/api/backups/restore');
  await dialog.getByRole('button', { name: 'Preview' }).click();
  expect((await request).postDataJSON().sections).not.toContain('queuePresets');
  await expect(dialog.getByText('One link was skipped.')).toBeVisible();
  await dialog.getByRole('button', { name: 'Back' }).click();
  await expect(dialog.getByRole('status')).toHaveText('8 of 8 selected');
});

test('A backups folder that cannot be read offers Retry, and an empty one says what to do', async ({ page }) => {
  let reads = 0;
  await page.route('**/api/backups', (route) => {
    reads += 1;
    return (reads === 1) ? route.fulfill({ status: 500 }) : route.fulfill({ json: { backups: [] } });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await page.locator('#settingsModal').getByRole('button', { name: 'Restore', exact: true }).click();
  const list = page.locator('#backupsModal');
  await expect(list.getByRole('alert')).toContainText("Couldn't read the backups folder.");

  await list.getByRole('button', { name: 'Retry' }).press('Enter');
  await expect(list).toContainText('Use "Restore from file" below, or "Back up now" in Settings.');
  await expect(list.getByRole('button', { name: 'Close', exact: true })).toBeFocused();
});

test('General saves the run timeouts, and a refused one says why', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.locator('#settingsModal');
  const maxRunTime = settings.getByLabel('Max run time (min)');
  await expect(maxRunTime).toHaveValue('30');
  await expect(settings.getByLabel('Stall timeout (min)')).toHaveValue('10');
  await expect(settings).toContainText('0 disables that limit.');
  await maxRunTime.fill('1500');
  await settings.getByRole('button', { name: 'Save' }).click();
  await expect(settings.getByRole('alert')).toHaveText('Failed: Max run time must be a whole number of minutes from 0 to 1440');

  await maxRunTime.fill('15');
  await settings.getByLabel('Stall timeout (min)').fill('0');
  await settings.getByRole('button', { name: 'Save' }).click();
  await expect(settings).toHaveCount(0);
  expect(await (await page.request.get('/api/run_timeouts')).json()).toEqual({ launchTimeout: 900, stallTimeout: 0 });
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await expect(maxRunTime).toHaveValue('15');
});
