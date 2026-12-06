import { expect, test, type Page } from '@playwright/test';

// The multi-account tour: Game notes mocked with cards from two invented accounts and /api/tours mocked as never
// seen; the manager's own calendar stays real and has no HoYoLAB account, so its Tracking filter is not on screen
// and the tour leaves that step out.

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
  const accounts = new Set(cards.map((entry) => (entry as { account: string }).account)).size;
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

test('one account never starts it', async ({ page }) => {
  const tours: ToursMock = { seen: [], marked: [] };
  await open(page, tours, TWO_ACCOUNTS.slice(0, 2));
  await expect(page.getByTestId('note-card')).toHaveCount(2);
  // the tour waits for the calendar too: once it is on screen, a tour would have started
  await expect(page.locator('[data-tour="events-manage"]').first()).toBeVisible();
  await expect(popover(page)).toHaveCount(0);
});
