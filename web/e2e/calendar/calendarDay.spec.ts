import { expect, test, type Locator, type Page } from '../test';

// The month view's expanded day. The calendar answer is the real one with its items replaced, so today holds one item
// of each kind of time in ZZZ, one item in Genshin, and nothing else.

const KEY = 'zzz:file:manual:UserE2eDayPanel';
const DAY = 86400;
const HOUR = 3600;

type Json = Record<string, unknown>;

function todayAt(hour: number): number {
  const now = new Date();
  return Math.floor(new Date(now.getFullYear(), now.getMonth(), now.getDate(), hour).getTime() / 1000);
}

function item(template: Json, game: string, name: string, category: string, startTime: number, endTime: number): Json {
  const key = `${game}:file:manual:${name}`;
  return { ...template, game, key, fileKey: key, name, category, startTime, endTime, baseStart: startTime, baseEnd: endTime };
}

function zzzItems(template: Json): Json[] {
  const noon = todayAt(12);
  return [
    item(template, 'zzz', 'Day starting event with a name long enough to need a second line', 'event', noon, noon + (40 * DAY)),
    item(template, 'zzz', 'Day ending reminder', 'reminder', noon - (40 * DAY), noon),
    item(template, 'zzz', 'Day short reminder', 'reminder', noon - (2 * HOUR), noon + (8 * HOUR)),
    // known to come back every 28 days, so its next cycle is projected onto today
    item(template, 'zzz', 'Shiyu Defense', 'challenge', noon - (28 * DAY), noon - (14 * DAY)),
  ];
}

async function serveDay(page: Page, gameCount: number): Promise<void> {
  await page.route('**/api/calendar', async (route) => {
    const answer = await route.fetch();
    const payload = await answer.json();
    const template = payload.items.zzz.find((row: { key: string }) => row.key === KEY);
    const zzz = payload.games.find((game: { key: string }) => game.key === 'zzz');
    const genshin = { ...zzz, key: 'genshin', label: 'Genshin Impact', shortLabel: 'GI' };
    const noon = todayAt(12);
    const games = [zzz, genshin].slice(0, gameCount);
    const items = {
      zzz: zzzItems(template),
      genshin: [item(template, 'genshin', 'Day Genshin event', 'event', noon, noon + (40 * DAY))],
    };
    const accounts = { zzz: payload.accounts.zzz, genshin: payload.accounts.zzz };
    await route.fulfill({ response: answer, json: { ...payload, games, items, accounts, banners: {} } });
  });
}

async function openMonth(page: Page): Promise<Locator> {
  await page.goto('/');
  const calendar = page.getByRole('button', { name: 'Calendar', exact: true });
  await expect(calendar).toBeEnabled({ timeout: 15_000 });
  await calendar.click();
  return page.getByRole('dialog', { name: 'Calendar' });
}

async function openToday(month: Locator): Promise<Locator> {
  await month.locator(`[data-testid="cal-day"][data-day="${new Date().getDate()}"]`).click();
  return month.getByTestId('cal-day-panel');
}

const itemOf = (panel: Locator, name: string): Locator => panel.getByTestId('cal-day-item').filter({ hasText: name });

async function rightEdge(target: Locator): Promise<number> {
  return target.evaluate((node) => Math.round(node.getBoundingClientRect().right));
}

test.beforeEach(async ({ page }) => {
  const response = await page.request.post('/api/calendar/items', {
    data: { game: 'zzz', key: KEY, category: 'reminder', name: 'Day template', startTime: todayAt(12), endTime: todayAt(12) + DAY },
  });
  expect(response.ok()).toBeTruthy();
});

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
  await page.request.delete('/api/calendar/items', { data: { key: KEY, account: '' } });
});

test('each item says what happens and when, with the times in one column', async ({ page }) => {
  await serveDay(page, 2);
  const panel = await openToday(await openMonth(page));
  await expect(panel.getByTestId('cal-day-count')).toHaveText('5 items');
  await expect(itemOf(panel, 'Day starting event').locator('.cal-day-when')).toHaveText(/^\s*Starts\s*12:00\s*$/);
  await expect(itemOf(panel, 'Day ending reminder').locator('.cal-day-when')).toHaveText(/^\s*Ends\s*12:00\s*$/);
  await expect(itemOf(panel, 'Day short reminder').locator('.cal-day-when')).toHaveText(/^\s*10:00 - 20:00\s*$/);

  const projected = itemOf(panel, 'Shiyu Defense');
  await expect(projected.getByText('Projected', { exact: true })).toBeVisible();
  await expect(projected).toHaveCSS('opacity', '1');
  await expect(projected.getByRole('button', { name: 'Mark completed' })).toHaveCount(0);
  await expect(itemOf(panel, 'Day short reminder').getByRole('button', { name: 'Mark completed' })).toBeVisible();
  const edges = await Promise.all(
    ['Day starting event', 'Day ending reminder', 'Day short reminder', 'Shiyu Defense']
      .map((name) => rightEdge(itemOf(panel, name).locator('.cal-day-time'))),
  );
  expect(new Set(edges).size).toBe(1);
});

test('a game picked in the day stays picked across days and back in the month', async ({ page }) => {
  await serveDay(page, 2);
  const month = await openMonth(page);
  const panel = await openToday(month);
  const games = panel.getByRole('group', { name: 'Filter by game' });
  await expect(games.getByRole('button', { name: 'All games' })).toHaveAttribute('aria-pressed', 'true');
  await games.getByRole('button', { name: 'GI', exact: true }).click();
  await expect(panel.getByTestId('cal-day-item')).toHaveCount(1);
  await expect(panel.getByText('Day Genshin event', { exact: true })).toBeVisible();
  await expect(panel.getByTestId('cal-day-active')).toHaveCount(0);

  await panel.getByRole('button', { name: 'Next day' }).click();
  await expect(games.getByRole('button', { name: 'GI', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await panel.getByRole('button', { name: 'Close day' }).click();
  await expect(month.getByRole('group', { name: 'Filter by game' }).getByRole('button', { name: 'GI', exact: true }))
    .toHaveAttribute('aria-pressed', 'true');
});

test('the day names the filters in force, and tells a filtered day from an empty one', async ({ page }) => {
  await serveDay(page, 2);
  const month = await openMonth(page);
  await month.getByRole('button', { name: 'Notice', exact: true }).click();
  await month.getByRole('checkbox', { name: 'End dates' }).uncheck();
  await month.getByRole('checkbox', { name: 'Projected' }).uncheck();
  const panel = await openToday(month);
  await expect(panel.getByTestId('cal-day-active').locator('span')).toHaveText(['Notice only', 'End dates hidden', 'Projected hidden']);
  await expect(panel.getByText('No items match your filters.')).toBeVisible();
  await panel.getByRole('button', { name: 'Next day' }).click();
  await expect(panel.getByText('Nothing on this day.')).toBeVisible();
});

test('with a single game there is no game filter, nor an empty row for it', async ({ page }) => {
  await serveDay(page, 1);
  const panel = await openToday(await openMonth(page));
  await expect(panel.getByTestId('cal-day-item')).toHaveCount(4);
  await expect(panel.getByRole('group', { name: 'Filter by game' })).toHaveCount(0);
  await expect(panel.locator('.cal-day-filters')).toHaveCount(0);
});

for (const width of [320, 390]) {
  for (const theme of ['dark', 'light'] as const) {
    test.describe(`at ${width}px, ${theme}`, () => {
      test.use({ viewport: { width, height: 780 }, isMobile: true, hasTouch: true, colorScheme: theme });

      test('the head, the filters and every time fit the phone', async ({ page }) => {
        await serveDay(page, 2);
        const panel = await openToday(await openMonth(page));
        await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
        for (const name of ['Previous day', 'Next day', 'Close day', 'All games', 'GI']) {
          await expect(panel.getByRole('button', { name, exact: true })).toBeInViewport({ ratio: 1 });
        }
        await expect(panel.getByTestId('cal-day-count')).toBeInViewport({ ratio: 1 });
        for (const selector of ['.cal-day-head', '.cal-day-body']) {
          expect(await panel.locator(selector).evaluate((node) => node.scrollWidth > node.clientWidth)).toBe(false);
        }
        const range = itemOf(panel, 'Day short reminder').locator('.cal-day-time');
        expect(await range.evaluate((node) => node.getClientRects().length)).toBe(1);
      });
    });
  }
}
