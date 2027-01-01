import { expect, test, type Page } from './test';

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
  await expect(pop.getByRole('heading')).toHaveText('Game notes');
  await expect(page.locator('.tour-ring')).toBeVisible();
  await pop.getByRole('button', { name: 'Next' }).click();
  await expect(pop.getByRole('heading')).toHaveText('Arrange cards');
  await pop.getByRole('button', { name: 'Back' }).click();
  await expect(pop.getByRole('heading')).toHaveText('Game notes');
  await expect(pop.getByRole('button', { name: 'Back' })).toHaveCount(0);
  await pop.getByRole('button', { name: 'Next' }).click();
  await pop.getByRole('button', { name: 'Next' }).click();
  await expect(pop.getByRole('heading')).toHaveText('Manage cards');
  await pop.getByRole('button', { name: 'Next' }).click();
  await expect(pop).toContainText('4 of 4');
  await expect(pop.getByRole('heading')).toHaveText('Track accounts');
  await expect(pop.getByRole('button', { name: 'Skip tour' })).toHaveCount(0);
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

/** Hides or brings back what matches, as a layout change would. */
async function setHidden(page: Page, selector: string, hidden: boolean): Promise<void> {
  await page.locator(selector).evaluateAll((nodes, hide) => {
    for (const node of nodes as HTMLElement[]) {
      node.style.display = hide ? 'none' : '';
    }
  }, hidden);
}

test('a control that goes mid-tour takes its step with it, and the focus stays in the popover', async ({ page }) => {
  await open(page, { seen: [], marked: [] });
  const pop = popover(page);
  await expect(pop).toContainText('1 of 4');
  await setHidden(page, '#notesSection .dropdown', true);
  await expect(pop.getByRole('heading')).toHaveText('Arrange cards');
  await expect(pop).toContainText('1 of 3');
  await expect(pop.getByRole('button', { name: 'Back' })).toHaveCount(0);
  await setHidden(page, '[data-tour="notes-manage"]', true);
  await expect(pop).toContainText('1 of 2');
  await pop.getByRole('button', { name: 'Skip tour' }).focus();
  await setHidden(page, '[data-tour="events-manage"]', true);
  await expect(pop).toContainText('1 of 1');
  await expect(pop.getByRole('button', { name: 'Skip tour' })).toHaveCount(0);
  await expect(pop.getByRole('button', { name: 'Done' })).toBeFocused();
});

test('a step skipped by itself leaves the focus where the user has it', async ({ page }) => {
  await open(page, { seen: [], marked: [] });
  const pop = popover(page);
  await expect(pop.getByRole('button', { name: 'Next' })).toBeFocused();
  const refresh = page.locator('#notesSection .btn-refresh');
  await refresh.focus();
  await setHidden(page, '#notesSection .dropdown', true);
  await expect(pop.getByRole('heading')).toHaveText('Arrange cards');
  await expect(refresh).toBeFocused();
});

test('the popover stays on screen, off the ring, when its element scrolls away', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 500 });
  await open(page, { seen: [], marked: [] });
  const pop = popover(page);
  await expect(pop.getByRole('heading')).toHaveText('Game notes');
  await page.evaluate(() => {
    document.body.style.paddingBottom = '3000px';
    window.scrollTo({ top: 2000, behavior: 'instant' });
  });
  await expect(page.locator('.tour-ring')).not.toBeInViewport();
  await expect(pop).toBeInViewport({ ratio: 1 });
  await expect(pop.getByRole('heading')).toHaveText('Game notes');
});

for (const theme of ['dark', 'light'] as const) {
  test.describe(`on a 320px phone, ${theme}`, () => {
    test.use({ viewport: { width: 320, height: 640 }, isMobile: true, hasTouch: true, colorScheme: theme });

    test('the head is one row and every step fits', async ({ page }) => {
      await open(page, { seen: [], marked: [] });
      await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
      const pop = popover(page);
      for (const [index, title] of ['Game notes', 'Arrange cards', 'Manage cards', 'Track accounts'].entries()) {
        await expect(pop.getByRole('heading')).toHaveText(title);
        await expect(pop).toContainText(`${index + 1} of 4`);
        await expect(pop).toBeInViewport({ ratio: 1 });
        const boxes = await pop.locator('.tour-head > *').evaluateAll((nodes) => nodes.map((node) => {
          const { left, right, top, bottom } = node.getBoundingClientRect();
          return { left, right, middle: (top + bottom) / 2 };
        }));
        expect(boxes).toHaveLength(3);
        expect(boxes[0].right).toBeLessThanOrEqual(boxes[1].left);
        expect(boxes[1].right).toBeLessThanOrEqual(boxes[2].left);
        expect(Math.abs(boxes[0].middle - boxes[2].middle)).toBeLessThan(2);
        const tops = await pop.locator('.tour-actions button').evaluateAll((nodes) =>
          nodes.map((node) => Math.round(node.getBoundingClientRect().top)));
        expect(new Set(tops).size).toBe(1);
        expect(await pop.evaluate((node) => node.scrollWidth > node.clientWidth)).toBe(false);
        await pop.locator('button.primary').click();
      }
      await expect(pop).toHaveCount(0);
    });

    test('another view puts the tour on hold, unseen, until its cards are back', async ({ page }) => {
      const tours: ToursMock = { seen: [], marked: [] };
      await open(page, tours);
      const pop = popover(page);
      await pop.getByRole('button', { name: 'Next' }).click();
      await expect(pop.getByRole('heading')).toHaveText('Arrange cards');
      // the open popover can lie over the drawer's rows
      const row = (name: string) => page.locator('.drawer-row', { hasText: name });
      await row('Control').dispatchEvent('click');
      await expect(pop).toHaveCount(0);
      await expect(page.locator('.tour-ring')).toHaveCount(0);
      expect(tours.marked).toEqual([]);
      await row('Overview').dispatchEvent('click');
      await expect(pop.getByRole('heading')).toHaveText('Arrange cards');
      await expect(pop).toContainText('2 of 4');
    });
  });
}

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
