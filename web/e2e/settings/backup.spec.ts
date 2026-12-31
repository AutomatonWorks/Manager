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
  await expect(apply.getByTestId('backup-preview')).toContainText('Header links: set 1');
  await apply.getByRole('button', { name: 'Restore' }).click();

  await expect(page.getByTestId('header-links').getByRole('link', { name: NAME })).toBeVisible({ timeout: 15_000 });
  expect(await (await page.request.get('/api/calendar/interval')).json()).toEqual({ hours: 3 });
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
