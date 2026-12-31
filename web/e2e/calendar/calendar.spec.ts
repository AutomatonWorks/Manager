import { expect, test, type Page } from '../test';

// The calendar against the real manager. A user item is seeded through the API: whatever Ennead or the
// AutomatonWorks API add (if the network is up) is left alone, the test only looks at its own item.

const KEY = 'zzz:file:manual:UserE2eChore';
const NAME = 'E2E chore';
const HOUR = 3600;
const DAY = 86400;

async function seed(page: Page): Promise<void> {
  const now = Math.floor(Date.now() / 1000);
  const response = await page.request.post('/api/calendar/items', {
    data: { game: 'zzz', key: KEY, category: 'reminder', name: NAME, startTime: now - HOUR, endTime: now + (3 * DAY) },
  });
  expect(response.ok()).toBeTruthy();
  // a rerun against the same data folder starts from the same state
  await page.request.post('/api/calendar/done', { data: { key: KEY, account: '', done: false } });
  await page.request.post('/api/calendar/snooze', { data: { key: KEY, account: '', until: null } });
}

function zzzCard(page: Page) {
  return page.locator('[data-testid="event-card"][data-game="zzz"]');
}

function cardRow(page: Page) {
  return zzzCard(page).locator(`[data-testid="cal-row"][data-key="${KEY}"]`);
}

test.beforeEach(async ({ page }) => {
  await seed(page);
  await page.goto('/');
  await expect(cardRow(page)).toBeVisible({ timeout: 15_000 });
});

test('a seeded item shows on its game card with its countdown and window', async ({ page }) => {
  const row = cardRow(page);
  await expect(row).toContainText(NAME);
  await expect(row.locator('.val')).toHaveText(/^ends in 2d 23h$/);
  await expect(row.locator('.val')).toHaveAttribute('data-tip', /^Starts .+ {2}- {2}Ends .+$/);
  await expect(page.getByRole('heading', { name: 'Current Banners' })).toBeVisible();
  await expect(page.getByTestId('banner-card')).toHaveCount(3);
});

test('marking it done moves it to Completed, and Restore brings it back', async ({ page }) => {
  await cardRow(page).getByRole('button', { name: 'Mark completed' }).click();
  await expect(cardRow(page)).toHaveCount(0);

  await zzzCard(page).getByRole('button', { name: 'Completed', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Completed: Zenless Zone Zero' });
  const row = dialog.locator(`[data-testid="cal-modal-row"][data-key="${KEY}"]`);
  await expect(row).toContainText(NAME);
  await expect(dialog.getByText('Reminders', { exact: true })).toHaveCSS('text-transform', 'none');
  await expect(row.getByRole('note').filter({ hasText: /\d{2}\/\d{2}\/\d{4}/ })).toHaveAttribute('data-tip', /^Starts .+ {2}- {2}Ends .+$/);
  await row.getByRole('button', { name: 'Restore' }).click();
  await expect(row).toHaveCount(0);
  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);
  await expect(cardRow(page)).toBeVisible();
});

test('snoozing moves it to Upcoming, and Unsnooze brings it back', async ({ page }) => {
  await cardRow(page).getByRole('button', { name: 'Snooze' }).click();
  const picker = page.getByTestId('snooze-picker');
  await expect(picker).toBeVisible();
  await picker.getByRole('button', { name: 'Snooze' }).click();
  await expect(picker).toHaveCount(0);
  await expect(cardRow(page)).toHaveCount(0);

  await zzzCard(page).getByRole('button', { name: 'Upcoming', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Upcoming: Zenless Zone Zero' });
  const row = dialog.locator(`[data-testid="cal-modal-row"][data-key="${KEY}"]`);
  await expect(row.getByText(/snoozed/)).toHaveCount(1);
  const countdown = row.getByText(/^snoozed for /);
  await expect(countdown).toHaveAttribute('data-tip', /^back in .+ [a-z]{3}$/);
  await expect(countdown).toHaveCSS('white-space', 'nowrap');
  await expect(row.getByText(/^ends in /)).toHaveCSS('white-space', 'nowrap');
  await row.getByRole('button', { name: 'Unsnooze' }).click();
  await expect(row).toHaveCount(0);
  await page.keyboard.press('Escape');
  await expect(cardRow(page)).toBeVisible();
});

test('marking it done shows before the server answers, and a refusal brings it back', async ({ page }) => {
  let refuse: () => void = () => {};
  const refused = new Promise<void>((resolve) => {
    refuse = resolve;
  });
  await page.route('**/api/calendar/done', async (route) => {
    await refused;
    await route.fulfill({ status: 500, json: { detail: 'refused' } });
  });
  await cardRow(page).getByRole('button', { name: 'Mark completed' }).click();
  await expect(cardRow(page)).toHaveCount(0);
  refuse();
  await expect(page.locator('#confirmModal')).toContainText('refused');
  await expect(cardRow(page)).toBeVisible();
});

test('a Restore right after a slow done is the one that counts', async ({ page }) => {
  const pending = Promise.withResolvers<void>();
  await page.route('**/api/calendar/done', async (route) => {
    if (route.request().postDataJSON().done) {
      await pending.promise;
    }
    await route.continue();
  });
  await cardRow(page).getByRole('button', { name: 'Mark completed' }).click();
  await zzzCard(page).getByRole('button', { name: 'Completed', exact: true }).click();
  const row = page.locator(`#completedModal [data-testid="cal-modal-row"][data-key="${KEY}"]`);
  const restored = page.waitForResponse((response) => response.url().endsWith('/api/calendar/done')
    && !response.request().postDataJSON().done);
  const completed = page.waitForResponse((response) => response.url().endsWith('/api/calendar/done')
    && response.request().postDataJSON().done);
  await row.getByRole('button', { name: 'Restore' }).click();
  pending.resolve();
  await Promise.all([restored, completed]);
  await page.reload();
  await expect(cardRow(page)).toBeVisible();
});

test('a question over the item modal dims the modal, and the page only once', async ({ page }) => {
  const scrim = page.locator('.modal-scrim');
  const item = page.locator('#reminderModal .modal');
  await expect(scrim).toBeHidden();
  await cardRow(page).getByRole('button', { name: 'Edit item' }).click();
  await expect(scrim).toBeVisible();
  await expect(item).not.toHaveClass(/covered/);
  await item.getByRole('button', { name: 'Delete' }).click();
  await expect(item).toHaveClass(/covered/);
  await expect(page.locator('#confirmModal')).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
  await page.keyboard.press('Escape');
  await expect(item).not.toHaveClass(/covered/);
  await page.keyboard.press('Escape');
  await expect(scrim).toBeHidden();
});

test('Escape closes the snooze picker before anything under it', async ({ page }) => {
  await cardRow(page).getByRole('button', { name: 'Snooze' }).click();
  await expect(page.getByTestId('snooze-picker')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByTestId('snooze-picker')).toHaveCount(0);
  await expect(cardRow(page)).toBeVisible();
});

test('the snooze picker stays while content loading above scrolls the page, and closes once its button moves', async ({ page }) => {
  const button = cardRow(page).getByRole('button', { name: 'Snooze' });
  await button.evaluate((element) => element.scrollIntoView({ block: 'center' }));
  await button.click();
  const picker = page.getByTestId('snooze-picker');
  await expect(picker).toBeVisible();

  // the browser scrolls by itself to keep what is on screen in place, and that sends a scroll event
  const scrolled = await page.evaluate(async () => {
    const before = window.scrollY;
    const event = new Promise<void>((resolve) => window.addEventListener('scroll', () => resolve(), { once: true }));
    const late = document.createElement('div');
    late.style.height = '60px';
    // the top of the page: with few events the section itself is on screen, and nothing would scroll
    document.querySelector('main')?.before(late);
    await event;
    return window.scrollY - before;
  });
  expect(scrolled).toBe(60);
  await expect(picker).toBeVisible();

  await page.evaluate(() => window.scrollBy(0, -40));
  await expect(picker).toHaveCount(0);
});

test('the month view opens on this month and filters by game', async ({ page }) => {
  await page.getByRole('button', { name: 'Calendar', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Calendar' });
  const month = new Date().toLocaleString('en-GB', { month: 'long', year: 'numeric' });
  await expect(dialog.getByTestId('cal-month')).toHaveText(month);
  const zzz = dialog.getByRole('group', { name: 'Filter by game' }).getByRole('button', { name: 'ZZZ' });
  await zzz.click();
  await expect(zzz).toHaveAttribute('aria-pressed', 'true');
  await expect(dialog.locator('.cal-chip.g-genshin')).toHaveCount(0);
});
