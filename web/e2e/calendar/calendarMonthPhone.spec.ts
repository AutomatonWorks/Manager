import { expect, test, type Locator, type Page } from '../test';

// The month view on a phone: dots by default, with the whole week in sight, and the names behind a checkbox. The
// calendar answer is the real one with its items replaced, so today holds one of each thing a dot can say.

const KEY = 'zzz:file:manual:UserE2eMonthDots';
const DAY = 86400;

function noonToday(): number {
  const now = new Date();
  return Math.floor(new Date(now.getFullYear(), now.getMonth(), now.getDate(), 12).getTime() / 1000);
}

function todaysItems(template: Record<string, unknown>): Record<string, unknown>[] {
  const noon = noonToday();
  const item = (name: string, category: string, startTime: number, endTime: number) => {
    const key = `zzz:file:manual:${name}`;
    return { ...template, key, fileKey: key, name, category, startTime, endTime, baseStart: startTime, baseEnd: endTime };
  };
  return [
    item('Dots event', 'event', noon, noon + (40 * DAY)),
    item('Dots reminder ending', 'reminder', noon - (40 * DAY), noon),
    // known to come back every 28 days, so its next cycle is projected onto today
    item('Shiyu Defense', 'challenge', noon - (28 * DAY), noon - (14 * DAY)),
    item('Dots fourth', 'reminder', noon, noon + (40 * DAY)),
    item('Dots fifth', 'reminder', noon, noon + (40 * DAY)),
  ];
}

async function openMonth(page: Page): Promise<{ dialog: Locator; cell: Locator }> {
  const calendar = page.getByRole('button', { name: 'Calendar', exact: true });
  await expect(calendar).toBeEnabled({ timeout: 15_000 });
  await calendar.click();
  const dialog = page.getByRole('dialog', { name: 'Calendar' });
  const cell = dialog.locator(`[data-testid="cal-day"][data-day="${new Date().getDate()}"]`);
  await expect(cell).toBeVisible();
  return { dialog, cell };
}

const overflows = (target: Locator): Promise<boolean> => target.evaluate((node) => node.scrollWidth > node.clientWidth);

test.beforeEach(async ({ page }) => {
  const response = await page.request.post('/api/calendar/items', {
    data: { game: 'zzz', key: KEY, category: 'reminder', name: 'Dots template', startTime: noonToday(), endTime: noonToday() + DAY },
  });
  expect(response.ok()).toBeTruthy();
  await page.route('**/api/calendar', async (route) => {
    const answer = await route.fetch();
    const payload = await answer.json();
    const template = payload.items.zzz.find((row: { key: string }) => row.key === KEY);
    await route.fulfill({ response: answer, json: { ...payload, items: { zzz: todaysItems(template) }, banners: {} } });
  });
  await page.goto('/');
});

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
  await page.request.delete('/api/calendar/items', { data: { key: KEY, account: '' } });
});

for (const width of [320, 390]) {
  test.describe(`at ${width}px`, () => {
    test.use({ viewport: { width, height: 780 }, isMobile: true, hasTouch: true });

    test('the whole week and the controls fit without scrolling sideways', async ({ page }) => {
      const { dialog, cell } = await openMonth(page);
      expect(await overflows(dialog.locator('.modal-body'))).toBe(false);
      for (const weekday of ['Mon', 'Sun']) {
        await expect(dialog.getByText(weekday, { exact: true })).toBeInViewport({ ratio: 1 });
      }
      await expect(cell.locator('.dnum')).toHaveCSS('font-size', '13px');
      for (const name of ['Previous month', 'Next month', 'Today', 'Close', 'All games', 'All types', 'Notice']) {
        await expect(dialog.getByRole('button', { name, exact: true })).toBeInViewport({ ratio: 1 });
      }
      for (const name of ['End dates', 'Projected', 'Names']) {
        await expect(dialog.getByRole('checkbox', { name, exact: true })).toBeInViewport({ ratio: 1 });
      }
      for (let month = 0; month < 12; month++) {
        expect(await overflows(dialog.getByTestId('cal-month'))).toBe(false);
        await dialog.getByRole('button', { name: 'Next month' }).click();
      }
    });

    test('a day shows up to three dots, and the checkboxes change what it counts', async ({ page }) => {
      const { dialog, cell } = await openMonth(page);
      const dots = cell.locator('.cal-dot');
      await expect(dots).toHaveCount(3);
      await expect(dots.nth(0)).toHaveClass(/k-ev/);
      await expect(dots.nth(0)).not.toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
      await expect(dots.nth(1)).toHaveClass(/k-rm/);
      await expect(dots.nth(1)).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
      await expect(dots.nth(2)).toHaveClass(/k-ch/);
      await expect(dots.nth(2)).toHaveCSS('opacity', '0.5');
      await expect(cell.getByText('+2', { exact: true })).toBeVisible();
      await expect(cell).toHaveAccessibleName(/, 5 items$/);

      await dialog.getByRole('checkbox', { name: 'End dates' }).uncheck();
      await expect(cell).toHaveAccessibleName(/, 4 items$/);
      await dialog.getByRole('checkbox', { name: 'Projected' }).uncheck();
      await expect(cell).toHaveAccessibleName(/, 3 items$/);
      await expect(cell.getByText(/^\+/)).toHaveCount(0);
    });

    test('Names switches to the full names, which pan sideways, and back', async ({ page }) => {
      const { dialog, cell } = await openMonth(page);
      const names = dialog.getByRole('checkbox', { name: 'Names' });
      await expect(names).not.toBeChecked();
      await names.check();
      await expect(cell.getByText('Dots fifth')).toBeAttached();
      await expect(dialog.locator('.cal-dot')).toHaveCount(0);
      expect(await overflows(dialog.locator('.modal-body'))).toBe(true);
      await names.uncheck();
      await expect(cell.locator('.cal-dot')).toHaveCount(3);
      expect(await overflows(dialog.locator('.modal-body'))).toBe(false);
    });

    test('a tap on a compact day opens it with every item', async ({ page }) => {
      const { cell } = await openMonth(page);
      await cell.tap();
      const panel = page.getByTestId('cal-day-panel');
      await expect(panel.getByText('Dots event', { exact: true })).toBeVisible();
      await expect(panel.getByText('Dots fifth', { exact: true })).toBeVisible();
    });
  });
}
