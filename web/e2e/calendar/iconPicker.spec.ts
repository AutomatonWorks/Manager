import { expect, test, type Locator, type Page, type Route } from '../test';

// The icon picker over a mocked library: a new server has no icons of its own (e2e/iconLibrary.ts).
// The service worker fetches SVGs itself, bypassing page.route and hitting the empty server.
test.use({ serviceWorkers: 'block' });

test.afterEach(async ({ page }) => {
  // The result count appears before the grid's SVG requests finish. Let Chromium finish those before closing the context.
  await expect(page.locator('.icon-grid button:not(:has(svg))')).toHaveCount(0);
  await page.unrouteAll({ behavior: 'wait' });
});

const names = (count: number): string[] => Array.from({ length: count }, (_, index) => `icon-${index}`);

const PACKS: Record<string, string[]> = {
  large: names(170),
  small: names(80),
  single: names(1),
  'streamline-color': ['warning-triangle-flat', 'gift'],
  ...Object.fromEntries(['a', 'b', 'c', 'd', 'e', 'f'].map((prefix) => [prefix, names(200)])),
};

const SEARCHES: Record<string, string[]> = {
  sword: names(8).map((name) => `large:${name}`),
  lonely: ['large:icon-1'],
};

interface Library {
  /** the routes that answer 503 for now */
  broken: Set<'packs' | 'pack' | 'search'>;
  /** the query string of every search made */
  searches: URLSearchParams[];
}

async function mockLibrary(page: Page): Promise<Library> {
  const library: Library = { broken: new Set(), searches: [] };
  const answer = (route: Route, kind: 'packs' | 'pack' | 'search', json: unknown): Promise<void> =>
    library.broken.has(kind) ? route.fulfill({ status: 503, json: { detail: `${kind} unavailable` } }) : route.fulfill({ json });
  await page.route('**/api/icons/**', (route) => {
    const url = new URL(route.request().url());
    const [kind, prefix] = url.pathname.replace('/api/icons/', '').split('/');
    if (kind === 'packs') {
      const packs = Object.entries(PACKS).map(([key, icons]) => [key, { name: `Pack ${key}`, total: icons.length }]);
      return answer(route, 'packs', Object.fromEntries(packs));
    }
    if (kind === 'pack') {
      return answer(route, 'pack', { prefix, names: PACKS[prefix] ?? [] });
    }
    if (kind === 'search') {
      library.searches.push(url.searchParams);
      return answer(route, 'search', { icons: SEARCHES[url.searchParams.get('query') ?? ''] ?? [] });
    }
    return route.fulfill({ contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"/>' });
  });
  return library;
}

async function openPicker(page: Page, category = 'Event'): Promise<Locator> {
  await page.goto('/');
  const card = page.locator('[data-testid="event-card"][data-game="zzz"]');
  await expect(card).toBeVisible({ timeout: 15_000 });
  await card.getByRole('button', { name: 'Add a new item' }).click();
  const item = page.locator('#reminderModal');
  await item.getByRole('button', { name: category, exact: true }).click();
  await item.getByRole('button', { name: 'Choose an icon' }).click();
  const picker = page.getByRole('dialog', { name: 'Choose an icon' });
  await expect(picker).toBeVisible();
  return picker;
}

const count = (picker: Locator): Locator => picker.locator('.modal-head').getByRole('status');
const search = (picker: Locator): Locator => picker.getByRole('textbox', { name: 'Search icons' });
const packSelect = (picker: Locator): Locator => picker.getByTitle('Browse a single icon pack');
const pageSize = (picker: Locator): Locator => picker.getByTitle('Icons per page');
const button = (picker: Locator, name: string): Locator => picker.getByRole('button', { name, exact: true });
const tiles = (picker: Locator): Locator => picker.locator('.icon-grid button');

test('the header counts random icons, packs and results', async ({ page }) => {
  await mockLibrary(page);
  const picker = await openPicker(page);
  await expect(count(picker)).toHaveText('1,000 icons');
  await expect(search(picker)).toHaveAttribute('placeholder', 'Search icons');

  await search(picker).fill('sword');
  await expect(count(picker)).toHaveText('8 results');
  await search(picker).fill('lonely');
  await expect(count(picker)).toHaveText('1 result');

  await button(picker, 'Shuffle').click();
  await expect(count(picker)).toHaveText('1,000 icons');
  await expect(search(picker)).toHaveValue('');
  await packSelect(picker).selectOption('single');
  await expect(count(picker)).toHaveText('1 icon');
});

test('paging shows only when there is something to page', async ({ page }) => {
  await mockLibrary(page);
  const picker = await openPicker(page);
  await packSelect(picker).selectOption('small');
  await expect(count(picker)).toHaveText('80 icons');
  await expect(tiles(picker)).toHaveCount(80);
  await expect(pageSize(picker)).toHaveCount(0);
  await expect(button(picker, 'Next')).toHaveCount(0);

  await packSelect(picker).selectOption('large');
  await expect(picker.getByText('1 / 3', { exact: true })).toBeVisible();
  await expect(pageSize(picker)).toHaveCSS('font-size', '13px');
  await expect(button(picker, 'Next')).toHaveCSS('font-size', '13px');
  await button(picker, 'Next').click();
  await button(picker, 'Next').click();
  await expect(tiles(picker)).toHaveCount(10);
  await expect(button(picker, 'Next')).toBeDisabled();

  await pageSize(picker).selectOption('500');
  await expect(tiles(picker)).toHaveCount(170);
  await expect(button(picker, 'Next')).toHaveCount(0);
  await pageSize(picker).selectOption('80');
  await expect(picker.getByText('1 / 3', { exact: true })).toBeVisible();
});

test('no matches offers to clear the search and keeps the pack', async ({ page }) => {
  const library = await mockLibrary(page);
  const picker = await openPicker(page);
  await packSelect(picker).selectOption('small');
  await search(picker).fill('nothing');
  await expect(picker.getByText('No matches', { exact: true })).toBeVisible();
  await expect(count(picker)).toHaveText('0 results');
  expect(library.searches.at(-1)?.get('prefix')).toBe('small');

  await button(picker, 'Clear search').click();
  await expect(search(picker)).toBeFocused();
  await expect(search(picker)).toHaveValue('');
  await expect(packSelect(picker)).toHaveValue('small');
  await expect(count(picker)).toHaveText('80 icons');
});

test('the page size outlives a search without matches', async ({ page }) => {
  await mockLibrary(page);
  const picker = await openPicker(page);
  await packSelect(picker).selectOption('large');
  await pageSize(picker).selectOption('160');
  await search(picker).fill('nothing');
  await button(picker, 'Clear search').click();
  await expect(pageSize(picker)).toHaveValue('160');
  await expect(tiles(picker)).toHaveCount(160);
});

test('a failed search is retried with the same words and pack', async ({ page }) => {
  const library = await mockLibrary(page);
  const picker = await openPicker(page);
  await packSelect(picker).selectOption('large');
  await expect(count(picker)).toHaveText('170 icons');
  library.broken.add('search');
  await search(picker).fill('sword');
  await expect(picker.getByRole('alert')).toContainText("Couldn't load icons: search unavailable");
  await expect(count(picker)).toHaveText('');

  library.broken.clear();
  await button(picker, 'Retry').click();
  await expect(count(picker)).toHaveText('8 results');
  await expect(picker.getByRole('alert')).toHaveCount(0);
  await expect(search(picker)).toHaveValue('sword');
  await expect(packSelect(picker)).toHaveValue('large');
  expect(library.searches.at(-1)?.toString()).toBe(library.searches.at(-2)?.toString());
});

test('Retry fetches the packs when they are what failed, and keeps the pack of the current icon', async ({ page }) => {
  const library = await mockLibrary(page);
  library.broken.add('packs');
  const picker = await openPicker(page, 'Notice');
  await expect(picker.getByRole('alert')).toContainText('packs unavailable');
  await expect(packSelect(picker)).toHaveValue('streamline-color');

  library.broken.clear();
  await button(picker, 'Retry').click();
  await expect(count(picker)).toHaveText('2 icons');
  await expect(packSelect(picker)).toHaveValue('streamline-color');
  await expect(packSelect(picker).locator('option')).toHaveCount(Object.keys(PACKS).length + 1);
  await expect(picker.locator('.icon-grid .sel')).toHaveAttribute('title', 'streamline-color:warning-triangle-flat');
});

test('a random selection with no pack to draw from is a failure, not an empty list', async ({ page }) => {
  const library = await mockLibrary(page);
  library.broken.add('pack');
  const picker = await openPicker(page);
  await expect(picker.getByRole('alert')).toContainText('pack unavailable');
  library.broken.clear();
  await button(picker, 'Retry').click();
  await expect(count(picker)).toHaveText('1,000 icons');
});

test('an icon is picked at once, and a notice resets to its default', async ({ page }) => {
  await mockLibrary(page);
  const picker = await openPicker(page, 'Notice');
  const current = page.locator('#reminderModal').getByRole('button', { name: 'Choose an icon' });
  await button(picker, 'streamline-color:gift').click();
  await expect(picker).toHaveCount(0);
  await expect(current).toHaveAttribute('title', /streamline-color:gift/);

  await current.click();
  await button(picker, 'Reset to default').click();
  await expect(picker).toHaveCount(0);
  await expect(current).toHaveAttribute('title', /warning-triangle-flat/);
});

for (const width of [320, 390, 1280]) {
  test(`at ${width}px the actions are bordered and nothing overflows`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    await mockLibrary(page);
    const picker = await openPicker(page);
    await expect(count(picker)).toHaveText('1,000 icons');
    for (const name of ['Shuffle', 'No icon', 'Cancel']) {
      await expect(button(picker, name)).not.toHaveCSS('border-top-color', 'rgba(0, 0, 0, 0)');
    }
    await expect(button(picker, 'Close')).toHaveCSS('border-top-color', 'rgba(0, 0, 0, 0)');

    const lefts = await picker.locator('.modal-foot button').evaluateAll((all) => all.map((one) => one.getBoundingClientRect().left));
    expect(lefts[1] - lefts[0]).toBeGreaterThan(width / 3);
    const overflow = await picker.locator('.modal-head, .modal-body, .modal-foot').evaluateAll(
      (all) => all.some((one) => one.scrollWidth > one.clientWidth),
    );
    expect(overflow).toBe(false);
  });
}
