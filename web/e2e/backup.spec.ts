import { expect, test } from '@playwright/test';

// Settings > General against the real manager: the saved fields, then Back up now and Restore. Whatever happens here,
// every section a backup holds goes back to its defaults (Clear does exactly that) and so does the schedule.

const NAME = 'E2E Backup Wiki';

test.afterEach(async ({ page }) => {
  await page.request.post('/api/backups/clear', { data: {} });
  await page.request.put('/api/backups/settings', { data: { auto: true, intervalHours: 12, keep: 14 } });
});

test('General saves its fields, and a backup restores a link deleted after it', async ({ page, baseURL }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.locator('#settingsModal');
  await expect(settings.getByLabel('Game notes refresh interval')).toBeEnabled();
  await expect(settings.getByRole('button', { name: 'MJPEG' })).toHaveCount(0);
  await settings.getByLabel('Event calendar refresh interval').fill('3');
  await settings.getByLabel('Keep', { exact: true }).fill('7');
  await expect(settings.getByTestId('backup-coverage')).toHaveText('7 x 12h is about 4 days of history.');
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
  await settings.getByRole('button', { name: 'Restore', exact: true }).click();
  const list = page.locator('#backupsModal');
  // turning automatic backups on makes one at once, in the same second as this one: pick the manual row by name
  const newest = list.locator('.sched-row').filter({ has: page.locator('.link-name', { hasText: 'Manual' }) }).first();
  await expect(newest).toBeVisible();
  await page.request.delete(`/api/links/${linkId}`);

  await newest.getByRole('button', { name: 'Restore' }).click();
  const apply = page.locator('#backupApplyModal');
  await expect(apply.getByLabel('Schedules')).toBeChecked();
  await apply.getByRole('button', { name: 'Preview' }).click();
  await expect(apply.getByTestId('backup-preview')).toContainText('Header links: set 1');
  await apply.getByRole('button', { name: 'Restore' }).click();

  await expect(page.getByTestId('header-links').getByRole('link', { name: NAME })).toBeVisible({ timeout: 15_000 });
  expect(await (await page.request.get('/api/calendar/interval')).json()).toEqual({ hours: 3 });
});

test('General saves the run timeouts, and a refused one says why', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.locator('#settingsModal');
  const maxWait = settings.getByLabel('Max wait per game (s)');
  await expect(maxWait).toHaveValue('1800');
  await expect(settings.getByLabel('Stall timeout (s)')).toHaveValue('600');
  await expect(settings).toContainText('0 disables the watchdog.');
  await maxWait.fill('90000');
  await settings.getByRole('button', { name: 'Save' }).click();
  await expect(settings.getByRole('alert')).toHaveText('Failed: launchTimeout must be a whole number of seconds from 0 to 86400');

  await maxWait.fill('900');
  await settings.getByLabel('Stall timeout (s)').fill('0');
  await settings.getByRole('button', { name: 'Save' }).click();
  await expect(settings).toHaveCount(0);
  expect(await (await page.request.get('/api/run_timeouts')).json()).toEqual({ launchTimeout: 900, stallTimeout: 0 });
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await expect(maxWait).toHaveValue('900');
});
