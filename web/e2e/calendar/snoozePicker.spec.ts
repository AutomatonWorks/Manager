import { expect, test, type Locator, type Page } from '../test';
import { makePayload, makeRow } from '../../src/lib/calendar/calendarFixture';

// Fix both the browser clock and the calendar's region so reset boundaries are deterministic.

const KEY = 'zzz:file:manual:UserE2eSnoozePicker';
const HOUR = 3600;
const DAY = 86400;
const NAV = ['Earliest time', 'Earlier', 'Later', 'Latest time'];

const NOW = Date.UTC(2027, 0, 1, 12) / 1000;

async function openPicker(page: Page, duration = 3 * DAY): Promise<Locator> {
  await page.clock.setFixedTime(new Date(NOW * 1000));
  const rowData = makeRow({ key: KEY, name: 'E2E snooze picker', startTime: NOW - HOUR, endTime: NOW + duration });
  const payload = { ...makePayload([rowData]), now: NOW };
  await page.route('**/api/calendar', (route) => route.fulfill({ json: payload }));
  await page.goto('/');
  const row = page.locator(`[data-testid="event-card"][data-game="zzz"] [data-testid="cal-row"][data-key="${KEY}"]`);
  await expect(row).toBeVisible({ timeout: 15_000 });
  await row.getByRole('button', { name: 'Snooze' }).click();
  const picker = page.getByTestId('snooze-picker');
  await expect(picker).toBeVisible();
  await picker.evaluate((element) => Promise.all(element.getAnimations().map((animation) => animation.finished)));
  return picker;
}

async function boxOf(locator: Locator) {
  const box = await locator.boundingBox();
  if (box === null) {
    throw new Error('not on screen');
  }
  return box;
}

async function expectInside(page: Page, picker: Locator): Promise<void> {
  const box = await boxOf(picker);
  const width = await page.evaluate(() => document.documentElement.clientWidth);
  expect(box.x).toBeGreaterThanOrEqual(0);
  expect(box.x + box.width).toBeLessThanOrEqual(width);
  expect(await picker.evaluate((element) => element.scrollWidth <= element.clientWidth)).toBe(true);
}

test('the chevrons walk the stops, and the date shows over the time left', async ({ page }) => {
  const picker = await openPicker(page);
  const button = (name: string): Locator => picker.getByRole('button', { name, exact: true });
  const date = picker.locator('.snooze-date');
  const left = picker.locator('.snooze-in');

  await expect(button('Snooze')).toBeFocused();
  await expect(date).toHaveText(/^[A-Z][a-z]{2}, \d{1,2} [A-Z][a-z]+ \S \d\d:\d\d$/);
  await expect(left).toHaveText(/^in (\d+d|\d+h|\d+d \d+h)$/);
  await expect(button('Earliest time')).toBeDisabled();
  await expect(button('Earlier')).toBeDisabled();
  const first = await date.innerText();

  await button('Later').click();
  await expect(date).not.toHaveText(first);
  await button('Earlier').click();
  await expect(date).toHaveText(first);

  await button('Latest time').click();
  await expect(left).toHaveText('in 3d');
  await expect(button('Later')).toBeDisabled();
  await expect(button('Latest time')).toBeDisabled();
  await button('Earliest time').click();
  await expect(date).toHaveText(first);
});

test('a wide screen keeps one row with equal chevron buttons', async ({ page }) => {
  const picker = await openPicker(page);
  const go = await boxOf(picker.getByRole('button', { name: 'Snooze', exact: true }));
  for (const name of NAV) {
    const button = picker.getByRole('button', { name, exact: true });
    await expect(button.locator('svg')).toHaveCount(1);
    const box = await boxOf(button);
    expect([box.width, box.height]).toEqual([32, 34]);
    expect(box.x).toBeGreaterThan(go.x + go.width);
    expect(Math.abs((box.y + (box.height / 2)) - (go.y + (go.height / 2)))).toBeLessThanOrEqual(1);
  }
  await expectInside(page, picker);
});

test('a single stop has no chevrons', async ({ page }) => {
  const picker = await openPicker(page, 10 * 60);
  await expect(picker.getByRole('button')).toHaveCount(1);
  await expect(picker.locator('.snooze-in')).toHaveText('in 1h');
  await expect(picker.getByRole('button', { name: 'Snooze', exact: true })).toBeFocused();
  await expectInside(page, picker);
});

for (const width of [320, 390]) {
  test(`a ${width}px phone puts Snooze under the chevrons`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    const picker = await openPicker(page);
    const go = await boxOf(picker.getByRole('button', { name: 'Snooze', exact: true }));
    for (const name of NAV) {
      const box = await boxOf(picker.getByRole('button', { name, exact: true }));
      expect(box.y + box.height).toBeLessThanOrEqual(go.y);
    }
    await expectInside(page, picker);
  });
}
