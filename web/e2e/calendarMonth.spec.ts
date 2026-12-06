import { expect, test, type Page } from '@playwright/test';

// The month view against the real manager: a busy day is seeded through the API (more items than a desktop cell
// can show), and the expanded day must list every one of them. Whatever else the sources add is left alone.

const COUNT = 12;
const KEYS = Array.from({ length: COUNT }, (_, index) => `zzz:file:manual:UserE2eBusy${index}`);
const nameOf = (index: number): string => `E2E busy day item ${index}`;
const DAY = 86400;

function noonToday(): number {
  const now = new Date();
  return Math.floor(new Date(now.getFullYear(), now.getMonth(), now.getDate(), 12).getTime() / 1000);
}

function dayTitle(date: Date): string {
  return date.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' });
}

async function openToday(page: Page) {
  await page.getByRole('button', { name: 'Calendar', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Calendar' });
  const cell = dialog.locator(`[data-testid="cal-day"][data-day="${new Date().getDate()}"]`);
  await expect(cell).toBeVisible();
  return { dialog, cell };
}

test.beforeEach(async ({ page }) => {
  const start = noonToday();
  for (const [index, key] of KEYS.entries()) {
    const response = await page.request.post('/api/calendar/items', {
      data: { game: 'zzz', key, category: 'reminder', name: nameOf(index), startTime: start + (index * 60), endTime: start + (3 * DAY) },
    });
    expect(response.ok()).toBeTruthy();
  }
  await page.goto('/');
  await expect(page.getByRole('button', { name: 'Calendar', exact: true })).toBeEnabled({ timeout: 15_000 });
});

test.afterEach(async ({ page }) => {
  for (const key of KEYS) {
    await page.request.delete('/api/calendar/items', { data: { key, account: '' } });
  }
});

test('a busy day shows what fits and "+N more", with no scroll', async ({ page }) => {
  const { dialog, cell } = await openToday(page);
  await expect(cell.locator('.cal-more')).toHaveText(/^\+\d+ more$/);
  const body = dialog.locator('.modal-body');
  const scrolls = await body.evaluate((node) => node.scrollHeight > node.clientHeight);
  expect(scrolls).toBe(false);
});

test('clicking a day opens it with every item, and Escape closes only the day', async ({ page }) => {
  const { dialog, cell } = await openToday(page);
  await cell.locator('.cal-more').click();
  const panel = page.getByTestId('cal-day-panel');
  await expect(panel.getByRole('heading', { name: dayTitle(new Date()) })).toBeVisible();
  await expect(cell).toHaveAttribute('aria-pressed', 'true');
  for (let index = 0; index < COUNT; index++) {
    await expect(panel.getByText(nameOf(index), { exact: true })).toBeVisible();
  }
  await expect(panel.getByRole('region', { name: 'Zenless Zone Zero' })).toBeVisible();

  await page.keyboard.press('Escape');
  await expect(panel).toHaveCount(0);
  await expect(dialog).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);
});

test('a day opens from the keyboard and steps to the next and previous day', async ({ page }) => {
  const { cell } = await openToday(page);
  await cell.focus();
  await page.keyboard.press('Enter');
  const panel = page.getByTestId('cal-day-panel');
  const today = new Date();
  const tomorrow = new Date(today.getFullYear(), today.getMonth(), today.getDate() + 1);
  await expect(panel.getByRole('heading', { name: dayTitle(today) })).toBeVisible();

  await panel.getByRole('button', { name: 'Next day' }).click();
  await expect(panel.getByRole('heading', { name: dayTitle(tomorrow) })).toBeVisible();
  await expect(panel.getByText(nameOf(0), { exact: true })).toHaveCount(0);

  await panel.getByRole('button', { name: 'Previous day' }).click();
  await expect(panel.getByRole('heading', { name: dayTitle(today) })).toBeVisible();
  await expect(panel.getByText(nameOf(0), { exact: true })).toBeVisible();
});

test('a click outside the day closes it, and an item opens its editor over the month', async ({ page }) => {
  const { dialog, cell } = await openToday(page);
  await cell.click();
  const panel = page.getByTestId('cal-day-panel');
  await panel.getByText(nameOf(0), { exact: true }).click();
  const editor = page.getByRole('dialog').filter({ has: page.getByRole('button', { name: 'Month view' }) });
  await expect(editor).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(editor).toHaveCount(0);
  await expect(panel).toBeVisible();

  await page.locator('.cal-day-overlay').click({ position: { x: 4, y: 4 } });
  await expect(panel).toHaveCount(0);
  await expect(dialog).toBeVisible();
});
