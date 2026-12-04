import { expect, test, type Page, type Request } from '@playwright/test';

// The Game notes panel with the notes routes mocked: the data is invented, the manager's own calendar and clients
// stay real. Every PUT / POST the panel makes is recorded.

interface RawGame {
  key: string;
  label: string;
  header: string;
  error: string | null;
  lines: { text: string; level: string }[];
  stale?: string;
}

interface Mock {
  games: RawGame[];
  accounts: number;
  ageSeconds: number | null;
  /** a POST /api/refresh makes the snapshot fresh */
  refreshRenews: boolean;
  columns: number;
  hidden: Record<string, string[]>;
  pollSeconds: number;
  writes: { method: string; path: string; body: unknown }[];
}

function game(key: string, label: string, lines: [string, string][]): RawGame {
  return { key, label, header: `${label} - Test Pilot - UID 100000001`, error: null, lines: lines.map(([text, level]) => ({ text, level })) };
}

function freshMock(): Mock {
  return {
    games: [
      game('genshin', 'Genshin Impact', [
        ['Resin: 60/200 (9h 20m - Tue 14:30)', 'normal'],
        ['Weekly boss discounts: 1/3', 'warn'],
        ['Daily commissions: done', 'done'],
      ]),
      game('zzz', 'Zenless Zone Zero', [
        ['Battery: 180/240 (1h 00m - Tue 05:10)', 'urgent'],
        ['Vitality: 400/400', 'done'],
      ]),
    ],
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
  await page.route('**/api/notes', (route) =>
    route.fulfill({
      json: { games: mock.games, accounts: mock.accounts, missing: [], updated: 1, age_seconds: mock.ageSeconds, last_error: null },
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
    for (const entry of mock.games) {
      labels[entry.key] = entry.lines.map((line) => line.text.split(': ')[0]);
      gameLabels[entry.key] = entry.label;
    }
    return route.fulfill({ json: { labels, hidden: mock.hidden, game_labels: gameLabels } });
  });
  await page.route('**/api/refresh', (route) => {
    record(mock, route.request());
    if (mock.refreshRenews) {
      mock.ageSeconds = 1;
    }
    return route.fulfill({ json: { ok: true, games: mock.games.length } });
  });
  await page.route('**/api/poll_interval', (route) => {
    if (route.request().method() === 'PUT') {
      record(mock, route.request());
      mock.pollSeconds = (route.request().postDataJSON() as { seconds: number }).seconds;
    }
    return route.fulfill({ json: { ok: true, seconds: mock.pollSeconds } });
  });
}

async function open(page: Page, mock: Mock): Promise<void> {
  await mockNotes(page, mock);
  await page.goto('/');
  await expect(page.getByTestId('note-card').first()).toBeVisible({ timeout: 15_000 });
}

let mock: Mock;

test.beforeEach(() => {
  mock = freshMock();
});

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('one card per game with its header, lines, meters and the snapshot age', async ({ page }) => {
  mock.games[1].stale = 'Tue 03:10';
  await open(page, mock);
  const cards = page.getByTestId('note-card');
  await expect(cards).toHaveCount(2);
  await expect(cards.nth(0)).toHaveAttribute('data-game', 'genshin');
  await expect(cards.nth(0).locator('.note-title')).toHaveText('Genshin Impact');
  await expect(cards.nth(0).locator('.sub')).toHaveText('Genshin Impact - Test Pilot - UID 100000001');
  const resin = cards.nth(0).getByTestId('note-line').first();
  await expect(resin.locator('.lbl')).toHaveText('Resin');
  await expect(resin.locator('.val')).toHaveText('60/200 (9h 20m - Tue 14:30)');
  await expect(resin.locator('.meter i')).toHaveCSS('width', /^\d/);
  await expect(resin).toHaveClass(/normal/);
  await expect(cards.nth(0).getByTestId('note-line').nth(1)).toHaveClass(/warn/);
  await expect(cards.nth(0).getByTestId('note-line').nth(2).locator('.meter')).toHaveCount(0);
  await expect(cards.nth(1).locator('h3 .meta')).toHaveText('as of Tue 03:10');
  await expect(page.getByTestId('notes-age')).toHaveText('updated just now');
});

test('a failed game shows its reason, and no account says so', async ({ page }) => {
  mock.games[0].error = 'timeout';
  mock.games[0].lines = [];
  await open(page, mock);
  const line = page.locator('[data-testid="note-card"][data-game="genshin"] [data-testid="note-line"]');
  await expect(line).toHaveClass(/error/);
  await expect(line.locator('.lbl')).toHaveText('unavailable');
  await expect(line.locator('.val')).toHaveText('timeout');

  mock.games = [];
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

  await page.getByRole('button', { name: 'Manage' }).click();
  const dialog = page.getByRole('dialog', { name: 'Note lines' });
  await dialog.getByRole('button', { name: '1', exact: true }).click();
  await expect(notes).toHaveAttribute('data-cols', '1');
  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);
  await expect(notes).toHaveAttribute('data-cols', '2');
  expect(mock.writes).toHaveLength(0);

  await page.getByRole('button', { name: 'Manage' }).click();
  await expect(dialog.getByTestId('line-group')).toHaveCount(2);
  await dialog.getByRole('button', { name: '1', exact: true }).click();
  // the switch's checkbox is visually hidden, so the click goes to its track
  await dialog.locator('[data-game="genshin"]').getByText('Resin').locator('xpath=following-sibling::label').click();
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toHaveCount(0);
  expect(mock.writes.filter((write) => write.method === 'PUT')).toEqual([
    { method: 'PUT', path: '/api/hidden_lines', body: { game: 'genshin', label: 'Resin', hidden: true } },
    { method: 'PUT', path: '/api/notes_columns', body: { columns: 1 } },
  ]);
  await expect(notes).toHaveAttribute('data-cols', '1');
});

test('dragging a card edge freezes the widths, and Reset layout puts the grid back', async ({ page }) => {
  await open(page, mock);
  const first = page.getByTestId('note-card').first();
  const grip = page.getByTestId('note-grip').first();
  await expect(grip).toBeVisible();
  await expect(page.getByTestId('note-grip')).toHaveCount(2);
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
  expect(await page.evaluate(() => localStorage.getItem('ua_note_widths_2'))).not.toBeNull();

  await page.getByRole('button', { name: 'Manage' }).click();
  await page.getByRole('button', { name: 'Reset layout' }).click();
  await expect(page.locator('#notes .note-row')).toHaveCount(0);
  expect(await page.evaluate(() => localStorage.getItem('ua_note_widths_2'))).toBeNull();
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

test('Settings > General edits the notes refresh interval in minutes', async ({ page }) => {
  await open(page, mock);
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const dialog = page.locator('#settingsModal');
  const input = dialog.getByLabel('Game notes refresh interval');
  await expect(input).toHaveValue('5');
  await input.fill('7');
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toHaveCount(0);
  expect(mock.pollSeconds).toBe(420);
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
