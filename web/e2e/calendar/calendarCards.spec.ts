import { expect, test, type Page } from '../test';
import { makePayload, makeRow } from '../../src/lib/calendar/calendarFixture';

// The banner cards and the event rows' layout, with the calendar mocked: names long enough to force wrapping.

const LONG_EVENT = 'An invented event whose name is far too long to share one line with its countdown';

async function open(page: Page, withGenshin = false): Promise<void> {
  const now = Math.floor(Date.now() / 1000);
  const rows = [makeRow({ name: LONG_EVENT, startTime: now - 100, endTime: now + 200_000 })];
  const payload = makePayload(rows, {
    zzz: {
      version: '2.5',
      endTime: now + 500_000,
      characters: { five: ['Invented Agent'], four: ['First Helper', 'Second Helper', 'Third Helper'] },
      weapons: { five: [] },
      special: null,
      calendar: [],
      next: { version: '2.6', startTime: now + 600_000, characters: { five: ['Next Agent'], four: ['Next Helper'] }, weapons: { five: ['Next Engine'] } },
      redH: 24,
      amberH: 72,
    },
  });
  if (withGenshin) {
    payload.games.push({ ...payload.games[0]!, key: 'genshin', label: 'Genshin Impact', shortLabel: 'GI', order: 2 });
    payload.banners.genshin = { ...payload.banners.zzz!, characters: { five: ['Layla'], four: [] }, next: null };
  }
  await page.route('**/api/calendar', (route) =>
    route.fulfill({ json: { ...payload, now, accounts: { zzz: [{ id: '', name: '', nickname: '' }] } } }),
  );
  await page.goto('/');
  await expect(page.getByTestId('cal-row')).toBeVisible({ timeout: 15_000 });
}

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('a banner card shows its version, ranks and countdown', async ({ page }) => {
  await open(page);
  const card = page.getByTestId('banner-card');
  await expect(card.locator('.banner-ver')).toHaveText('v2.5');
  await expect(card.getByRole('img', { name: 'S-Rank' })).toHaveText('S');
  await expect(card.getByRole('img', { name: 'A-Rank' })).toHaveText('A');
  await expect(card.locator('.banner-timer')).toHaveCSS('font-size', '13px');
  await expect(card.locator('.banner-row.tier-4 .banner-sep')).toHaveCount(2);
});

test('each game switches banners independently without showing start times', async ({ page }) => {
  await open(page, true);
  const cards = page.getByTestId('banner-card');
  const zzz = cards.filter({ hasText: 'Zenless Zone Zero' });
  const genshin = cards.filter({ hasText: 'Genshin Impact' });
  await zzz.getByRole('button', { name: 'Show next' }).click();
  await expect(zzz.locator('.banner-name')).toHaveText(['Next Agent', 'Next Helper', 'Next Engine']);
  await expect(zzz.locator('.banner-ver')).toHaveText('v2.6');
  await expect(zzz.locator('.cal-section').first()).toHaveText('Exclusive Channel');
  await expect(genshin.locator('.banner-name')).toHaveText('Layla');
  await expect(genshin.locator('.banner-timer')).toBeVisible();
  await genshin.getByRole('button', { name: 'Show next' }).click();
  await expect(genshin.getByText('No banners announced yet')).toBeVisible();
  await zzz.getByRole('button', { name: 'Show current' }).click();
  await expect(zzz.locator('.banner-name').first()).toHaveText('Invented Agent');
  await expect(genshin.getByText('No banners announced yet')).toBeVisible();
});

test('a pull tracker with a page for the game shows on its banner card, and on a phone only in the menu', async ({ page }) => {
  const tracker = {
    id: 'trk', name: 'Test Tracker', url: '', favicon: '', icon: '/icon-192.png', type: 'pull_tracker',
    gameLinks: { zzz: 'https://tracker.example.invalid/zzz' },
  };
  const wiki = { ...tracker, id: 'wiki', name: 'Test Wiki', type: 'information' };
  await page.route('**/api/links', (route) =>
    route.fulfill({ json: { links: [tracker, wiki], types: { pull_tracker: 'Pull tracker', information: 'Information' }, defaultType: 'information' } }),
  );
  await open(page);
  const links = page.getByTestId('banner-card').getByTestId('banner-links').getByRole('link');
  await expect(links).toHaveCount(1);
  await expect(links).toHaveAccessibleName('Test Tracker');
  await expect(links).toHaveAttribute('href', 'https://tracker.example.invalid/zzz');
  await expect(page.getByTestId('note-links').getByRole('link', { name: 'Test Tracker' })).toHaveCount(0);

  await page.setViewportSize({ width: 390, height: 800 });
  await expect(page.getByTestId('banner-links')).toHaveCount(0);
  await page.getByRole('button', { name: 'Menu' }).click();
  await expect(page.getByTestId('phone-drawer').getByRole('button', { name: 'Test Tracker' })).toBeVisible();
});

test('a narrow banner card keeps each separator on the line of its name', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await open(page);
  await page.getByRole('button', { name: 'Menu' }).click();
  await page.getByTestId('phone-drawer').getByRole('button', { name: 'Banners', exact: true }).click();
  const items = page.locator('.banner-row.tier-4 .banner-item');
  for (const item of [items.nth(0), items.nth(1)]) {
    const name = await item.locator('.banner-name').boundingBox();
    const separator = await item.locator('.banner-sep').boundingBox();
    expect(separator!.y).toBeLessThan(name!.y + name!.height);
    expect(separator!.x).toBeGreaterThan(name!.x);
  }
});

test('the next cycle of a done item shows its buttons disabled, with no tooltip', async ({ page }) => {
  const now = Math.floor(Date.now() / 1000);
  const next = makeRow({ key: 'zzz:shop:next', fileKey: 'zzz:shop', preview: true, pending: true, startTime: now + 3000, endTime: now + 90_000 });
  await page.route('**/api/calendar', (route) => route.fulfill({ json: { ...makePayload([next]), now } }));
  await page.goto('/');
  const row = page.getByTestId('cal-row');
  await expect(row).toBeVisible({ timeout: 15_000 });
  for (const name of ['Mark completed', 'Snooze']) {
    const button = row.getByRole('button', { name });
    await expect(button).toBeVisible();
    await expect(button).toBeDisabled();
    await expect(button).not.toHaveAttribute('title');
  }
  await expect(row.getByRole('button', { name: 'Edit item' })).toBeEnabled();
});

test('a long event name wraps whole, beside its bordered buttons', async ({ page }) => {
  await open(page);
  const row = page.getByTestId('cal-row');
  const name = row.locator('.lbl');
  expect(await name.evaluate((element) => element.scrollWidth <= element.clientWidth)).toBe(true);
  await expect(name).toHaveText(LONG_EVENT);
  for (const button of ['Mark completed', 'Snooze', 'Edit item']) {
    await expect(row.getByRole('button', { name: button })).toHaveCSS('border-top-style', 'solid');
  }
});
