import { expect, test, type Locator, type Page, type Request } from './test';
import { dragRow } from './dragRow';
import { expectMoveButtons } from './moveButtons';

// The Game notes panel with the notes routes mocked: the data is invented, the manager's own calendar and clients
// stay real. Every PUT / POST the panel makes is recorded.

interface RawCard {
  key: string;
  game: string;
  label: string;
  account: string;
  accountName: string;
  header: string;
  error: string | null;
  lines: { text: string; level: string }[];
  stale?: string;
}

interface CardChoice {
  key: string;
  account: string;
  accountName: string;
  nickname: string | null;
  level: number | null;
  uid: string;
  shown: boolean;
  notify: boolean;
}

interface Mock {
  cards: RawCard[];
  choices: { key: string; label: string; cards: CardChoice[] }[];
  accounts: number;
  ageSeconds: number | null;
  /** a POST /api/refresh makes the snapshot fresh */
  refreshRenews: boolean;
  columns: number;
  hidden: Record<string, string[]>;
  pollSeconds: number;
  writes: { method: string; path: string; body: unknown }[];
}

function card(game: string, label: string, lines: [string, string][], account = 'a1', accountName = 'Pilot'): RawCard {
  return {
    key: `${game}:${account}`,
    game,
    label,
    account,
    accountName,
    header: `${label} - Test Pilot - UID 100000001`,
    error: null,
    lines: lines.map(([text, level]) => ({ text, level })),
  };
}

function freshMock(): Mock {
  return {
    cards: [
      card('genshin', 'Genshin Impact', [
        ['Resin: 60/200 (9h 20m - Tue 14:30)', 'normal'],
        ['Weekly boss discounts: 1/3', 'warn'],
        ['Daily commissions: done', 'done'],
      ]),
      card('zzz', 'Zenless Zone Zero', [
        ['Battery: 180/240 (1h 00m - Tue 05:10)', 'urgent'],
        ['Vitality: 400/400', 'done'],
      ]),
    ],
    choices: [],
    accounts: 1,
    ageSeconds: 5,
    refreshRenews: true,
    columns: 2,
    hidden: {},
    pollSeconds: 300,
    writes: [],
  };
}

function record(mock: Mock, request: Request): void {
  const url = new URL(request.url());
  const body = request.postData() === null ? null : (request.postDataJSON() as unknown);
  mock.writes.push({ method: request.method(), path: url.pathname, body });
}

async function mockNotes(page: Page, mock: Mock): Promise<void> {
  // the manager's word for the account filters: some game has two accounts, here as the mocked cards say
  await page.route('**/api/calendar', async (route) => {
    const answer = await route.fetch();
    const multiAccount = new Set(mock.cards.map((entry) => entry.game)).size < mock.cards.length;
    await route.fulfill({ response: answer, json: { ...(await answer.json()), multiAccount } });
  });
  await page.route('**/api/notes', (route) =>
    route.fulfill({
      json: { cards: mock.cards, accounts: mock.accounts, updated: 1, age_seconds: mock.ageSeconds, last_error: null },
    }),
  );
  await page.route('**/api/notes_columns', (route) => {
    if (route.request().method() === 'PUT') {
      record(mock, route.request());
      mock.columns = (route.request().postDataJSON() as { columns: number }).columns;
    }
    return route.fulfill({ json: { columns: mock.columns } });
  });
  await page.route('**/api/hidden_lines', (route) => {
    if (route.request().method() === 'PUT') {
      record(mock, route.request());
      return route.fulfill({ json: { ok: true, hidden: mock.hidden } });
    }
    const labels: Record<string, string[]> = {};
    const gameLabels: Record<string, string> = {};
    for (const entry of mock.cards) {
      labels[entry.game] = entry.lines.map((line) => line.text.split(': ')[0]);
      gameLabels[entry.game] = entry.label;
    }
    return route.fulfill({ json: { labels, hidden: mock.hidden, game_labels: gameLabels } });
  });
  await page.route('**/api/refresh', (route) => {
    record(mock, route.request());
    if (mock.refreshRenews) {
      mock.ageSeconds = 1;
    }
    return route.fulfill({ json: { ok: true, cards: mock.cards.length } });
  });
  await page.route('**/api/note_cards', (route) => {
    if (route.request().method() === 'PUT') {
      record(mock, route.request());
      return route.fulfill({ json: { ok: true, cards: {} } });
    }
    // the manager's answer lists the cards in the notes' order; the mock's choices already are
    const order = mock.choices.flatMap((game) => game.cards.map((card) => card.key));
    return route.fulfill({ json: { games: mock.choices, order } });
  });
  await page.route('**/api/poll_interval', (route) => {
    if (route.request().method() === 'PUT') {
      record(mock, route.request());
      mock.pollSeconds = (route.request().postDataJSON() as { seconds: number }).seconds;
    }
    return route.fulfill({ json: { ok: true, seconds: mock.pollSeconds } });
  });
  await page.route('**/api/notes_order', (route) => {
    record(mock, route.request());
    const keys = (route.request().postDataJSON() as { keys: string[] }).keys;
    mock.cards = keys.map((key) => mock.cards.find((entry) => entry.key === key)).filter((entry) => entry !== undefined);
    return route.fulfill({ json: { ok: true, order: keys } });
  });
}

async function open(page: Page, mock: Mock): Promise<void> {
  await mockNotes(page, mock);
  await page.goto('/');
  await expect(page.getByTestId('note-card').first()).toBeVisible({ timeout: 15_000 });
  // the skeletons are gone and nothing moves any more
  await expect(page.locator('body.booted')).toBeVisible();
  await expect(page.getByTestId('skeleton-card')).toHaveCount(0);
}

let mock: Mock;

test.beforeEach(() => {
  mock = freshMock();
});

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('a link with game pages shows on those game cards, and only its general URL stays in the header', async ({ page, baseURL }) => {
  const favicon = new URL('/icon-192.png', baseURL).href;
  const created = await page.request.post('/api/links', {
    data: { name: 'E2E Planner', url: 'https://planner.example/', favicon, type: '', gameLinks: { zzz: 'https://planner.example/zzz' } },
  });
  expect(created.ok()).toBeTruthy();
  const { id } = (await created.json()) as { id: string };
  try {
    await open(page, mock);
    const zzz = page.locator('[data-testid="note-card"][data-game="zzz"]');
    await expect(zzz.getByTestId('note-links').getByRole('link', { name: 'E2E Planner' })).toHaveAttribute('href', 'https://planner.example/zzz');
    await expect(page.locator('[data-testid="note-card"][data-game="genshin"]').getByTestId('note-links')).toHaveCount(0);
    const header = page.getByTestId('header-links').getByRole('link', { name: 'E2E Planner' });
    await expect(header).toHaveAttribute('href', 'https://planner.example/');
  } finally {
    await page.request.delete(`/api/links/${id}`);
  }
});

test('one card per game with its account, header, lines, meters and the snapshot age', async ({ page }) => {
  mock.cards[1].stale = 'Tue 03:10';
  await open(page, mock);
  const cards = page.getByTestId('note-card');
  await expect(cards).toHaveCount(2);
  await expect(cards.nth(0)).toHaveAttribute('data-game', 'genshin');
  await expect(cards.nth(0).locator('.note-title')).toHaveText('Genshin Impact');
  await expect(cards.nth(0).locator('h3')).toHaveText('Genshin Impact');
  await expect(cards.nth(0).locator('.sub')).toHaveText('Genshin Impact - Test Pilot - UID 100000001');
  const resin = cards.nth(0).getByTestId('note-line').first();
  await expect(resin.locator('.lbl')).toHaveText('Resin');
  await expect(resin.locator('.val')).toHaveText('60/200 (9h 20m - Tue 14:30)');
  await expect(resin.locator('.val-time')).toHaveText('(9h 20m - Tue 14:30)');
  await expect(resin.locator('.meter i')).toHaveCSS('width', /^\d/);
  await expect(resin).toHaveClass(/normal/);
  await expect(cards.nth(0).getByTestId('note-line').nth(1)).toHaveClass(/warn/);
  await expect(cards.nth(0).getByTestId('note-line').nth(2).locator('.meter')).toHaveCount(0);
  await expect(cards.nth(1).locator('h3 .meta')).toHaveText('as of Tue 03:10');
  await expect(page.getByTestId('notes-age')).toHaveText('updated just now');
});

test('a failed game shows its reason, and no account says so', async ({ page }) => {
  mock.cards[0].error = 'timeout';
  mock.cards[0].lines = [];
  await open(page, mock);
  const line = page.locator('[data-testid="note-card"][data-game="genshin"] [data-testid="note-line"]');
  await expect(line).toHaveClass(/error/);
  await expect(line.locator('.lbl')).toHaveText('unavailable');
  await expect(line.locator('.val')).toHaveText('timeout');

  mock.cards = [];
  mock.accounts = 0;
  await page.reload();
  await expect(page.locator('#notes')).toContainText('No HoYoLAB account. Log in from the client.');
  await expect(page.getByTestId('notes-age')).toHaveText('');
});

test('a snapshot older than ten minutes shows a spinner and asks for a poll once', async ({ page }) => {
  mock.ageSeconds = 700;
  mock.refreshRenews = false;
  await open(page, mock);
  await expect(page.locator('#notes .note-stale').first()).toContainText('Refreshing...');
  await expect(page.getByTestId('notes-age')).toHaveText('updated 11m ago');
  await expect.poll(() => mock.writes.filter((write) => write.path === '/api/refresh').length).toBe(1);
  // the manager polled: the next fetch shows the numbers
  mock.ageSeconds = 1;
  await page.getByRole('button', { name: 'Refresh' }).first().click();
  await expect(page.locator('#notes .note-stale')).toHaveCount(0);
  await expect(page.getByTestId('note-line').first()).toBeVisible();
});

test('the Refresh button asks the manager for a poll', async ({ page }) => {
  await open(page, mock);
  await page.getByRole('button', { name: 'Refresh' }).first().click();
  await expect.poll(() => mock.writes.some((write) => write.path === '/api/refresh' && write.method === 'POST')).toBe(true);
});

test('Cards per row previews at once, snaps back unsaved, and Save sends it with the hidden lines', async ({ page }) => {
  await open(page, mock);
  const notes = page.locator('#notes');
  await expect(notes).toHaveAttribute('data-cols', '2');

  await page.getByTitle('Choose which cards and trackers show').click();
  const dialog = page.getByRole('dialog', { name: 'Game notes' });
  await dialog.getByRole('tab', { name: 'Layout' }).click();
  await dialog.getByRole('button', { name: '1', exact: true }).click();
  await expect(notes).toHaveAttribute('data-cols', '1');
  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);
  await expect(notes).toHaveAttribute('data-cols', '2');
  expect(mock.writes).toHaveLength(0);

  await page.getByTitle('Choose which cards and trackers show').click();
  await dialog.getByRole('tab', { name: 'Layout' }).click();
  await dialog.getByRole('button', { name: '1', exact: true }).click();
  await dialog.getByRole('tab', { name: 'Trackers' }).click();
  await expect(dialog.getByTestId('line-group')).toHaveCount(2);
  await dialog.locator('[data-game="genshin"]').getByText('Resin').click();
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toHaveCount(0);
  expect(mock.writes.filter((write) => write.method === 'PUT')).toEqual([
    { method: 'PUT', path: '/api/hidden_lines', body: { game: 'genshin', label: 'Resin', hidden: true } },
    { method: 'PUT', path: '/api/notes_columns', body: { columns: 1 } },
  ]);
  await expect(notes).toHaveAttribute('data-cols', '1');
});

test('closing unsaved restores Cards per row while the server is not answering', async ({ page }) => {
  await open(page, mock);
  const notes = page.locator('#notes');
  // never answered: the dialog's own load and anything asked on close
  await page.route('**/api/notes_columns', () => {});
  await page.getByTitle('Choose which cards and trackers show').click();
  const dialog = page.getByRole('dialog', { name: 'Game notes' });
  await dialog.getByRole('tab', { name: 'Layout' }).click();
  await dialog.getByRole('button', { name: '1', exact: true }).click();
  await expect(notes).toHaveAttribute('data-cols', '1');
  await page.keyboard.press('Escape');
  await expect(notes).toHaveAttribute('data-cols', '2');
});

test('Cards per row stays saved when a later write of the same Save fails', async ({ page }) => {
  await page.route('**/api/thresholds', (route) =>
    (route.request().method() === 'GET')
      ? route.fulfill({ json: { games: ['genshin'], thresholds: { genshin: { weekly_boss: { target: 3 } } }, fields: {} } })
      : route.fulfill({ status: 500, json: { error: 'disk full' } }),
  );
  await open(page, mock);
  await page.getByTitle('Choose which cards and trackers show').click();
  const dialog = page.getByRole('dialog', { name: 'Game notes' });
  await dialog.getByRole('tab', { name: 'Trackers' }).click();
  await dialog.getByRole('group', { name: 'Bosses farmed per week' }).getByRole('button', { name: '2' }).click();
  await dialog.getByRole('tab', { name: 'Layout' }).click();
  await dialog.getByRole('button', { name: '1', exact: true }).click();
  await dialog.getByRole('button', { name: 'Save' }).click();
  await page.getByRole('button', { name: 'OK' }).click();
  await dialog.getByRole('button', { name: 'Close' }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page.locator('#notes')).toHaveAttribute('data-cols', '1');
});

test('unsaved trackers and boss count survive a tab switch and a failed save', async ({ page }) => {
  mock.hidden = { genshin: ['Expeditions'] };
  await page.route('**/api/thresholds', (route) =>
    route.fulfill({ json: { games: ['genshin'], thresholds: { genshin: { weekly_boss: { target: 3 } } }, fields: {} } }),
  );
  await open(page, mock);
  await page.route('**/api/hidden_lines', (route) =>
    (route.request().method() === 'PUT') ? route.fulfill({ status: 500, json: { error: 'disk full' } }) : route.fallback(),
  );
  await page.getByTitle('Choose which cards and trackers show').click();
  const dialog = page.getByRole('dialog', { name: 'Game notes' });
  await dialog.getByRole('tab', { name: 'Trackers' }).click();
  const genshin = dialog.locator('[data-game="genshin"]');
  const rows = genshin.locator('.tracker-row');
  const resin = genshin.getByRole('checkbox', { name: 'Resin' });
  const expeditions = genshin.getByRole('checkbox', { name: 'Expeditions' });
  const bosses = genshin.getByRole('group', { name: 'Bosses farmed per week' });
  const order = await rows.allTextContents();

  await genshin.getByText('Resin').click();
  await expeditions.press('Space');
  await bosses.getByRole('button', { name: '2' }).click();

  const expectDraft = async (): Promise<void> => {
    await expect(resin).not.toBeChecked();
    await expect(expeditions).toBeChecked();
    await expect(bosses.getByRole('button', { name: '2' })).toHaveAttribute('aria-pressed', 'true');
    await expect(bosses.getByRole('button', { name: '3' })).toHaveAttribute('aria-pressed', 'false');
    expect(await rows.allTextContents()).toEqual(order);
  };
  await dialog.getByRole('tab', { name: 'Layout' }).click();
  await dialog.getByRole('tab', { name: 'Trackers' }).click();
  await expectDraft();

  await dialog.getByRole('button', { name: 'Save' }).click();
  await page.getByRole('button', { name: 'OK' }).click();
  await dialog.getByRole('tab', { name: 'Layout' }).click();
  await dialog.getByRole('tab', { name: 'Trackers' }).click();
  await expectDraft();
});

test('dragging a card by its title onto another moves it there and saves the order', async ({ page }) => {
  await open(page, mock);
  const cards = page.getByTestId('note-card');
  await expect(cards).toHaveCount(2);
  const title = await cards.nth(1).locator('h3').boundingBox();
  const target = await cards.nth(0).boundingBox();
  const slot = await cards.nth(1).boundingBox();
  expect(title).not.toBeNull();
  expect(target).not.toBeNull();
  expect(slot).not.toBeNull();
  if ((title === null) || (target === null) || (slot === null)) {
    return;
  }
  await page.mouse.move(title.x + 20, title.y + (title.height / 2));
  await page.mouse.down();
  await page.mouse.move(target.x + 30, target.y + 40, { steps: 8 });
  // the other card has moved out of the way, into the dragged one's place
  await expect.poll(async () => Math.abs(((await cards.nth(0).boundingBox())?.x ?? 0) - slot.x)).toBeLessThan(1);
  await page.mouse.up();

  await expect(cards.nth(0)).toHaveAttribute('data-key', 'zzz:a1');
  await expect(cards.nth(1)).toHaveAttribute('data-key', 'genshin:a1');
  await expect(page.locator('#notes .making-room, #notes .dragging')).toHaveCount(0);
  expect(mock.writes.filter((write) => write.path === '/api/notes_order').map((write) => write.body)).toEqual([
    { keys: ['zzz:a1', 'genshin:a1'] },
  ]);
});

test('dragging a card edge freezes the widths, and Reset sizes puts the grid back', async ({ page }) => {
  await open(page, mock);
  const first = page.getByTestId('note-card').first();
  const grip = page.getByTestId('note-grip').first();
  await expect(grip).toBeVisible();
  await expect(page.getByTestId('note-grip')).toHaveCount(1);
  const before = await first.boundingBox();
  const handle = await grip.boundingBox();
  expect(before).not.toBeNull();
  expect(handle).not.toBeNull();
  if ((before === null) || (handle === null)) {
    return;
  }
  const y = handle.y + (handle.height / 2);
  await page.mouse.move(handle.x + (handle.width / 2), y);
  await page.mouse.down();
  await page.mouse.move(handle.x + (handle.width / 2) + 40, y, { steps: 4 });
  await page.mouse.move(handle.x + (handle.width / 2) + 80, y, { steps: 4 });
  await page.mouse.up();

  await expect(page.locator('#notes .note-row')).toHaveCount(1);
  const after = await first.boundingBox();
  expect(after?.width ?? 0).toBeGreaterThan(before.width + 40);
  const saved = await page.evaluate(() => localStorage.getItem('ua_note_card_widths_2'));
  expect(Object.keys(JSON.parse(saved ?? '{}') as object)).toEqual(['genshin:a1', 'zzz:a1']);

  await page.getByTitle('Choose which cards and trackers show').click();
  await page.getByRole('tab', { name: 'Layout' }).click();
  await page.getByRole('button', { name: 'Reset sizes' }).click();
  await expect(page.locator('#notes .note-row')).toHaveCount(0);
  expect(await page.evaluate(() => localStorage.getItem('ua_note_card_widths_2'))).toBeNull();
});

test('the bottom edge of the row is a handle that adds height and is saved', async ({ page }) => {
  await open(page, mock);
  const grip = page.locator('#notesSection').getByTestId('row-grip');
  await expect(grip).toBeVisible();
  const box = await grip.boundingBox();
  expect(box).not.toBeNull();
  if (box === null) {
    return;
  }
  const x = box.x + (box.width / 2);
  const y = box.y + (box.height / 2);
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x, y + 60, { steps: 6 });
  await page.mouse.up();
  const height = await page.evaluate(() => document.documentElement.style.getPropertyValue('--row-top-h'));
  expect(height).toMatch(/^\d+px$/);
  expect(await page.evaluate(() => localStorage.getItem('ua_rowh_top'))).not.toBeNull();
});

test('the events grip makes the cards taller or shorter, and Reset sizes puts every row back', async ({ page }) => {
  await open(page, mock);
  const grip = page.locator('#eventsSection').getByTestId('row-grip');
  const card = page.getByTestId('event-card').first();
  await expect(card).toBeVisible();
  const before = await card.boundingBox();
  expect(before).not.toBeNull();
  if (before === null) {
    return;
  }
  const drag = async (dy: number): Promise<void> => {
    await grip.scrollIntoViewIfNeeded();
    const handle = await grip.boundingBox();
    expect(handle).not.toBeNull();
    const x = (handle?.x ?? 0) + ((handle?.width ?? 0) / 2);
    const y = (handle?.y ?? 0) + ((handle?.height ?? 0) / 2);
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x, y + dy, { steps: 6 });
    await page.mouse.up();
  };
  const cardHeight = async (): Promise<number> => (await card.boundingBox())?.height ?? 0;

  await drag(90);
  await expect.poll(cardHeight).toBeGreaterThan(before.height + 60);
  expect(await page.evaluate(() => localStorage.getItem('ua_rowh_events'))).not.toBeNull();
  await drag(-400);
  await expect.poll(cardHeight).toBeLessThan(before.height - 200);
  const body = card.locator('.note-body');
  await expect(body).toHaveCSS('overflow-y', 'auto');
  // the row's tallest card no longer fits: its items scroll under its title
  const scrolling = await page.locator('#events .note-body').evaluateAll(
    (bodies) => bodies.filter((element) => element.scrollHeight > (element.clientHeight + 1)).length,
  );
  expect(scrolling).toBeGreaterThan(0);

  await page.getByTitle('Choose which cards and trackers show').click();
  await page.getByRole('tab', { name: 'Layout' }).click();
  await page.getByRole('button', { name: 'Reset sizes' }).click();
  await expect(body).toHaveCSS('overflow-y', 'visible');
  expect(await page.evaluate(() => localStorage.getItem('ua_rowh_events'))).toBeNull();
  expect(Math.abs((await cardHeight()) - before.height)).toBeLessThan(2);
});

test('Settings > General edits the notes refresh interval in minutes', async ({ page }) => {
  await open(page, mock);
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  const input = dialog.getByLabel('Game notes (HoYoLAB)');
  await expect(input).toHaveValue('5');
  await input.fill('7');
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toHaveCount(0);
  expect(mock.pollSeconds).toBe(420);
});

function twoAccounts(target: Mock): void {
  target.cards.push(card('genshin', 'Genshin Impact', [['Resin: 112/200 (5h 00m - Tue 15:40)', 'normal']], 'a2', 'Reroll 2'));
}

test('the Account filter narrows the cards to one account and is remembered', async ({ page }) => {
  await open(page, mock);
  await expect(page.getByRole('button', { name: /^Account:/ })).toHaveCount(0);

  twoAccounts(mock);
  await page.reload();
  const filter = page.getByRole('button', { name: 'Account: All accounts' });
  await expect(filter).toContainText('3 cards');
  const width = await filter.evaluate((button) => button.getBoundingClientRect().width);
  await filter.click();
  const list = page.getByRole('listbox', { name: 'Account' });
  const menuWidth = await list.evaluate((menu) => (menu as HTMLElement).offsetWidth);
  await expect(list.getByRole('option')).toHaveText([/All accounts\s*3 cards/, /Pilot\s*2 cards\s*GI\s*ZZZ/, /Reroll 2\s*1 card\s*GI/]);
  await page.keyboard.press('Home');
  await page.keyboard.press('ArrowDown');
  await page.keyboard.press('Enter');
  await expect(list.getByRole('option', { name: /^Pilot/ })).toHaveAttribute('aria-selected', 'false');
  await expect(list.getByRole('option', { name: /^Reroll/ })).toHaveAttribute('aria-selected', 'true');
  expect(await list.evaluate((menu) => (menu as HTMLElement).offsetWidth)).toBe(menuWidth);
  expect(await page.getByRole('button', { name: 'Account: Reroll 2' }).evaluate((button) => button.getBoundingClientRect().width)).toBe(width);
  await page.keyboard.press('Escape');
  await expect(page.getByRole('button', { name: 'Account: Reroll 2' })).toBeFocused();
  await expect(page.getByTestId('note-card')).toHaveCount(1);
  await expect(page.getByTestId('note-card')).toHaveAttribute('data-key', 'genshin:a2');

  await page.reload();
  await expect(page.getByTestId('note-card')).toHaveCount(1);
  await page.getByRole('button', { name: 'Account: Reroll 2' }).click();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('listbox')).toHaveCount(0);
  await page.getByRole('button', { name: 'Account: Reroll 2' }).click();
  await page.locator('#notesSection h2').click();
  await expect(page.getByRole('listbox')).toHaveCount(0);
});

test('the Account filter shows a checkbox per account and counts a partial selection', async ({ page }) => {
  twoAccounts(mock);
  mock.cards.push(card('hsr', 'Honkai: Star Rail', [['Power: 100/300', 'normal']], 'a3', 'Third'));
  await open(page, mock);
  const trigger = page.getByRole('button', { name: /^Account:/ });
  const width = await trigger.evaluate((button) => button.getBoundingClientRect().width);
  await trigger.click();
  const list = page.getByRole('listbox', { name: 'Account' });
  const all = list.getByRole('option', { name: /^All accounts/ });
  const pilot = list.getByRole('option', { name: /^Pilot/ });
  await expect(all.locator('[data-check]')).toHaveAttribute('data-check', 'all');

  await pilot.click();
  await expect(trigger).toHaveAccessibleName('Account: 2 of 3 accounts');
  expect(await trigger.evaluate((button) => button.getBoundingClientRect().width)).toBe(width);
  await expect(pilot.locator('[data-check]')).toHaveAttribute('data-check', 'none');
  await expect(all.locator('[data-check]')).toHaveAttribute('data-check', 'some');
  await expect(all).toHaveAttribute('aria-selected', 'false');
  await expect(pilot).not.toHaveCSS('outline-style', 'solid');

  await page.keyboard.press('ArrowDown');
  const reroll = list.getByRole('option', { name: /^Reroll/ });
  await expect(reroll).toHaveAttribute('aria-selected', 'true');
  await expect(reroll).toHaveCSS('outline-style', 'solid');

  await all.click();
  await all.click();
  await expect(trigger).toHaveAccessibleName('Account: No accounts');
  await expect(all.locator('[data-check]')).toHaveAttribute('data-check', 'none');
});

for (const viewport of [{ width: 1280, height: 600 }, { width: 390, height: 600 }]) {
  test(`a long Account menu scrolls inside the screen at ${viewport.width}px`, async ({ page }) => {
    for (let index = 1; index <= 30; index += 1) {
      mock.cards.push(card('genshin', 'Genshin Impact', [['Resin: 1/200', 'normal']], `b${index}`, `Extra ${index}`));
    }
    await page.setViewportSize(viewport);
    await open(page, mock);
    await page.getByRole('button', { name: 'Account: All accounts' }).press('ArrowDown');
    const list = page.getByRole('listbox', { name: 'Account' });
    await expect(list).toBeFocused();
    await expect(list).toBeInViewport({ ratio: 0.99 });

    await page.keyboard.press('End');
    await expect(list.getByRole('option', { name: /^Extra 30/ })).toBeInViewport({ ratio: 0.95 });
    await expect(list.getByRole('option', { name: /^All accounts/ })).toBeInViewport({ ratio: 0.95 });
    await expect(list.getByRole('separator')).toBeInViewport();

    await page.keyboard.press('Home');
    await page.keyboard.press('ArrowDown');
    await expect(list.getByRole('option', { name: /^Pilot/ })).toBeInViewport({ ratio: 0.95 });
  });
}

test('at phone width the Account filter has its own line', async ({ page }) => {
  twoAccounts(mock);
  await page.setViewportSize({ width: 390, height: 800 });
  await open(page, mock);
  const filter = page.getByRole('button', { name: 'Account: All accounts' });
  await expect(page.locator('.notes-account-line')).toContainText('All accounts');
  const head = await page.locator('#notesSection .section-head').boundingBox();
  const box = await filter.boundingBox();
  expect((box?.y ?? 0)).toBeGreaterThan((head?.y ?? 0) + ((head?.height ?? 0) / 2));
  expect(box?.width ?? 0).toBeGreaterThan((head?.width ?? 0) - 8);
});

async function openTwoCards(page: Page, second: { shown: boolean; notify: boolean }): Promise<Locator> {
  mock.choices = [{
    key: 'zzz',
    label: 'Zenless Zone Zero',
    cards: [
      { key: 'zzz:1500000003', account: 'a1', accountName: 'Pilot', nickname: 'Zelda', level: 42, uid: '1500000003', shown: true, notify: true },
      { key: 'zzz:1500000077', account: 'a2', accountName: 'Reroll 2', nickname: null, level: null, uid: '1500000077', ...second },
    ],
  }];
  await open(page, mock);
  await page.getByTitle('Choose which cards and trackers show').click();
  return page.getByRole('dialog', { name: 'Game notes' });
}

test('Manage > Games & accounts switches a card per account and asks for a poll on Save', async ({ page }) => {
  const dialog = await openTwoCards(page, { shown: false, notify: false });
  const group = dialog.getByTestId('card-group');
  await expect(group).toContainText('Zelda Lv42 - UID 1500000003');
  await expect(group).toContainText('UID 1500000077');
  await expect(dialog.getByLabel('Zenless Zone Zero: show Reroll 2')).not.toBeChecked();
  await dialog.getByLabel('Zenless Zone Zero: show Reroll 2').locator('+ .track').click();
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toHaveCount(0);
  expect(mock.writes.filter((write) => write.path !== '/api/refresh')).toEqual([
    { method: 'PUT', path: '/api/note_cards', body: { key: 'zzz:1500000077', shown: true } },
  ]);
  expect(mock.writes.some((write) => write.path === '/api/refresh')).toBe(true);
});

test('Manage > Games & accounts arrows move a card within its game and Save sends the new card order', async ({ page }) => {
  const dialog = await openTwoCards(page, { shown: true, notify: true });
  const rows = dialog.locator('[data-testid="card-group"] .settings-row');
  await expect(dialog.getByRole('button', { name: 'Move Pilot up' })).toBeDisabled();
  await dialog.getByRole('button', { name: 'Move Reroll 2 up' }).click();
  await expect(rows.first()).toHaveAttribute('data-key', 'zzz:1500000077');
  await expect(dialog.getByRole('button', { name: 'Move Reroll 2 up' })).toBeDisabled();
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toHaveCount(0);
  expect(mock.writes.filter((write) => write.path === '/api/notes_order').map((write) => write.body)).toEqual([
    { keys: ['zzz:1500000077', 'zzz:1500000003'] },
  ]);
});

test('Manage > Games & accounts has the shared move buttons', async ({ page }) => {
  const dialog = await openTwoCards(page, { shown: true, notify: true });
  await expectMoveButtons(page, dialog.locator('[data-testid="card-group"] .settings-row').first());
});

test('Manage > Games & accounts drags a card by its account name, and Save sends the new card order', async ({ page }) => {
  const dialog = await openTwoCards(page, { shown: true, notify: true });
  const rows = dialog.locator('[data-testid="card-group"] .settings-row');
  await dragRow(page, rows.nth(0).getByTestId('drag-grip'), rows.nth(1));
  await expect(rows.first()).toHaveAttribute('data-key', 'zzz:1500000077');
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toHaveCount(0);
  expect(mock.writes.filter((write) => write.path === '/api/notes_order').map((write) => write.body)).toEqual([
    { keys: ['zzz:1500000077', 'zzz:1500000003'] },
  ]);
});

test('Manage > Games & accounts sends Show and Notify apart', async ({ page }) => {
  const dialog = await openTwoCards(page, { shown: false, notify: false });
  await dialog.getByLabel('Zenless Zone Zero: notify Reroll 2').locator('+ .track').click();
  await expect(dialog.getByLabel('Zenless Zone Zero: show Reroll 2')).not.toBeChecked();
  await dialog.getByLabel('Zenless Zone Zero: show Pilot').locator('+ .track').click();
  await expect(dialog.getByLabel('Zenless Zone Zero: notify Pilot')).toBeChecked();
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toHaveCount(0);
  expect(mock.writes.filter((write) => write.path === '/api/note_cards').map((write) => write.body)).toEqual([
    { key: 'zzz:1500000077', notify: true },
    { key: 'zzz:1500000003', shown: false },
  ]);
});

test('the notifications button in Manage says what it does and moves the header bell with it', async ({ page }) => {
  // Chromium under test has no push service: the browser's side is a stand-in
  await page.addInitScript(() => {
    const subscription = {
      endpoint: 'https://push.example/invented',
      toJSON: () => ({ endpoint: 'https://push.example/invented', keys: {} }),
      unsubscribe: () => {
        current = null;
        return Promise.resolve(true);
      },
    };
    let current: typeof subscription | null = null;
    Notification.requestPermission = () => Promise.resolve('granted');
    Object.assign(PushManager.prototype, {
      getSubscription: () => Promise.resolve(current),
      subscribe: () => {
        current = subscription;
        return Promise.resolve(current);
      },
    });
  });
  await page.route('**/api/push/*', (route) => route.fulfill({ json: { ok: true, key: 'AAAA' } }));
  await open(page, mock);
  const bell = page.getByTestId('push-bell').first();
  await page.getByTitle('Choose which cards and trackers show').click();
  const row = page.getByRole('dialog', { name: 'Game notes' }).getByTestId('push-row');
  await expect(row).toContainText('Browser notifications are off');
  await row.getByRole('button', { name: 'Enable now' }).click();
  await expect(row.getByRole('button', { name: 'Disable now' })).toBeVisible();
  await expect(row).toContainText('Browser notifications are on');
  await expect(bell).toHaveAttribute('aria-pressed', 'true');
  await row.getByRole('button', { name: 'Disable now' }).click();
  await expect(row.getByRole('button', { name: 'Enable now' })).toBeVisible();
  await expect(row).toContainText('Browser notifications are off');
  await expect(bell).toHaveAttribute('aria-pressed', 'false');
});

test('the notifications row claims neither state until the browser has answered', async ({ page }) => {
  await page.addInitScript(() => {
    const answered = new Promise<null>((resolve) => Object.assign(window, { answerSubscription: () => resolve(null) }));
    Object.assign(PushManager.prototype, { getSubscription: () => answered });
  });
  await open(page, mock);
  await page.getByTitle('Choose which cards and trackers show').click();
  const row = page.getByRole('dialog', { name: 'Game notes' }).getByTestId('push-row');
  await expect(row).toContainText('Checking browser notifications');
  await expect(row.getByRole('button')).toBeDisabled();
  await expect(row).not.toContainText('notifications are off');
  await page.evaluate(() => (window as unknown as { answerSubscription: () => void }).answerSubscription());
  await expect(row).toContainText('Browser notifications are off');
  await expect(row.getByRole('button', { name: 'Enable now' })).toBeEnabled();
});

test('Manage > Games & accounts offers no reordering to a game with one account', async ({ page }) => {
  mock.choices = [{
    key: 'zzz',
    label: 'Zenless Zone Zero',
    cards: [{ key: 'zzz:1500000003', account: 'a1', accountName: 'Pilot', nickname: 'Pilot', level: 42, uid: '1500000003', shown: true, notify: true }],
  }];
  await open(page, mock);
  await page.getByTitle('Choose which cards and trackers show').click();
  const group = page.getByRole('dialog', { name: 'Game notes' }).getByTestId('card-group');
  await expect(group.getByText('Pilot', { exact: true })).toBeVisible();
  await expect(group).toContainText('Pilot Lv42 - UID 1500000003');
  await expect(group.getByTestId('drag-grip')).toHaveCount(0);
  await expect(group.getByTitle('Drag to reorder')).toHaveCount(0);
  await expect(group.getByRole('button', { name: /^Move / })).toHaveCount(0);
  await expect(group.getByRole('checkbox')).toHaveCount(2);
});

test('Settings > Debug downloads the HoYoLAB export as a JSON file', async ({ page }) => {
  await page.route('**/api/debug/hoyo_export', (route) => route.fulfill({ json: { zzz: { retcode: 0 } } }));
  await open(page, mock);
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  await dialog.getByRole('tab', { name: 'Debug' }).click();
  const download = page.waitForEvent('download');
  await dialog.getByTestId('export-hoyo').click();
  expect((await download).suggestedFilename()).toBe('hoyolab_export.json');
});
