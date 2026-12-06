import { expect, test, type Page } from '@playwright/test';

// The multi-account tour: Game notes mocked with cards from invented accounts, /api/tours mocked as never seen and the
// calendar's multiAccount set from those cards; the rest of the calendar stays real and has no HoYoLAB account, so
// its Tracking filter is not on screen and the tour leaves that step out.

interface ToursMock {
  seen: string[];
  marked: string[];
}

function noteCard(game: string, label: string, account: string, accountName: string): object {
  return {
    key: `${game}:${account}`, game, label, account, accountName, header: `${label} - Test Pilot`, error: null,
    lines: [{ text: 'Daily commissions: done', level: 'done' }],
  };
}

const TWO_ACCOUNTS = [
  noteCard('genshin', 'Genshin Impact', 'a1', 'Pilot'),
  noteCard('zzz', 'Zenless Zone Zero', 'a1', 'Pilot'),
  noteCard('genshin', 'Genshin Impact', 'a2', 'Reroll 2'),
];

async function open(page: Page, tours: ToursMock, cards: object[] = TWO_ACCOUNTS): Promise<void> {
  const entries = cards as { account: string; game: string }[];
  const accounts = new Set(entries.map((entry) => entry.account)).size;
  // what the manager says from its accounts: some game has two of them
  const multiAccount = new Set(entries.map((entry) => entry.game)).size < entries.length;
  await page.route('**/api/calendar', async (route) => {
    const answer = await route.fetch();
    await route.fulfill({ response: answer, json: { ...(await answer.json()), multiAccount } });
  });
  await page.route('**/api/notes', (route) =>
    route.fulfill({ json: { cards, accounts, updated: 1, age_seconds: 5, last_error: null } }),
  );
  await page.route('**/api/tours**', (route) => {
    if (route.request().method() === 'PUT') {
      const tour = new URL(route.request().url()).pathname.split('/').pop() ?? '';
      tours.marked.push(tour);
      tours.seen.push(tour);
    }
    return route.fulfill({ json: { seen: tours.seen } });
  });
  await page.goto('/');
  await expect(page.getByTestId('note-card').first()).toBeVisible({ timeout: 15_000 });
}

function popover(page: Page) {
  return page.getByRole('dialog', { name: /./ }).filter({ has: page.locator('.tour-count') });
}

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('two accounts start the tour, which walks its steps and is marked seen when done', async ({ page }) => {
  const tours: ToursMock = { seen: [], marked: [] };
  await open(page, tours);
  const pop = popover(page);
  await expect(pop).toContainText('1 of 4');
  await expect(pop.getByRole('heading')).toHaveText('Pick an account');
  await expect(page.locator('.tour-ring')).toBeVisible();
  await pop.getByRole('button', { name: 'Next' }).click();
  await expect(pop.getByRole('heading')).toHaveText('Arrange the cards');
  await pop.getByRole('button', { name: 'Back' }).click();
  await expect(pop.getByRole('heading')).toHaveText('Pick an account');
  await expect(pop.getByRole('button', { name: 'Back' })).toHaveCount(0);
  await pop.getByRole('button', { name: 'Next' }).click();
  await pop.getByRole('button', { name: 'Next' }).click();
  await expect(pop.getByRole('heading')).toHaveText('Manage the cards');
  await pop.getByRole('button', { name: 'Next' }).click();
  await expect(pop).toContainText('4 of 4');
  await expect(pop.getByRole('heading')).toHaveText('Which accounts a game tracks');
  await pop.getByRole('button', { name: 'Done' }).click();
  await expect(pop).toHaveCount(0);
  await expect(page.locator('.tour-ring')).toHaveCount(0);
  expect(tours.marked).toEqual(['multiAccount']);
});

test('Escape skips the tour and it does not come back', async ({ page }) => {
  const tours: ToursMock = { seen: [], marked: [] };
  await open(page, tours);
  await expect(popover(page)).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(popover(page)).toHaveCount(0);
  expect(tours.marked).toEqual(['multiAccount']);
  await page.reload();
  await expect(page.getByTestId('note-card').first()).toBeVisible();
  await expect(page.getByRole('button', { name: 'Account: All accounts' })).toBeVisible();
  await expect(popover(page)).toHaveCount(0);
});

const ONE_GAME_EACH = [
  noteCard('genshin', 'Genshin Impact', 'a1', 'Pilot'),
  noteCard('zzz', 'Zenless Zone Zero', 'a2', 'Reroll 2'),
  noteCard('hsr', 'Honkai: Star Rail', 'a3', 'Reroll 3'),
];

test('accounts with one game each never start it, nor show the Account filter', async ({ page }) => {
  const tours: ToursMock = { seen: [], marked: [] };
  await open(page, tours, ONE_GAME_EACH);
  await expect(page.getByTestId('note-card')).toHaveCount(3);
  // the tour waits for the calendar too: once its cards are on screen, a tour would have started
  await expect(page.getByTestId('event-card').first()).toBeVisible();
  await expect(page.getByRole('button', { name: /^Account:/ })).toHaveCount(0);
  await expect(popover(page)).toHaveCount(0);
});
