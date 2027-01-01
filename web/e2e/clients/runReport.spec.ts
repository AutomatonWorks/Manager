import { expect, test, type Locator, type Page, type Route } from '../test';

// The Report button of the Run and Queue tabs. The run and its reports are invented by page.route.

const MODES = [{ key: 'dailies', label: 'Do dailies', needsStage: false, endsInGame: false }];
const AUTOMATON = {
  id: 'ZZZ-Automaton',
  status: { state: 'closed' },
  manifest: {
    app: 'ZZZ-Automaton', appVersion: '1.2.3', commonsVersion: '4.5.6', launchModes: MODES, macros: [],
    remoteOps: ['status', 'launch', 'report'], remoteSettings: {}, locks: [],
  },
  game: { state: 'closed', exe: 'D:/Games/Test/TestGame.exe', image: 'TestGame.exe' },
};

const today = new Date();
const at = (hour: number, minute: number): number =>
  new Date(today.getFullYear(), today.getMonth(), today.getDate(), hour, minute).getTime() / 1000;

const ZZZ = {
  step: 1, automaton: 'ZZZ-Automaton', mode: 'Do dailies and battery', account: 'Main', finishedAt: at(18, 6), error: null,
  header: { heading: 'Expert Challenge', subheading: 'Drive discs', rows: [{ label: 'Battery Charge', value: '300' }] },
  items: [
    { status: 'done', name: 'Coffee', detail: '60 Battery Charge restored' },
    { status: 'done', name: 'Combat', detail: '5 runs, 300 Battery Charge spent' },
    { status: 'nothing', name: 'Mail', detail: 'Nothing to claim' },
    { status: 'locked', name: 'Battle Pass', detail: 'Already claimed' },
  ],
};
const HSR = {
  step: 2, automaton: 'HSR-Automaton', mode: 'Do dailies and Trailblaze Power', account: 'Alt 1', finishedAt: at(18, 14),
  header: null,
  items: [
    { status: 'done', name: 'Assignments', detail: '' },
    { status: 'failed', name: 'Mail', detail: 'Mailbox did not open' },
  ],
  error: { summary: 'The guide did not open', text: 'The guide did not open\nTraceback: line 1' },
};

interface Reply {
  report: Record<string, unknown> | null;
  active: boolean;
  supported: boolean;
}

function reply(entries: unknown[], active: boolean, total = 3): Reply {
  const report = { runId: 'r1', total, startedAt: at(18, 0), endedAt: active ? null : at(18, 16), entries };
  return { report, active, supported: true };
}

async function clientName(page: Page): Promise<string> {
  return (await (await page.request.get('/api/clients')).json()).clients[0].name;
}

/** The card with one staged step, and the report the manager would answer with. */
async function openCard(page: Page, answer: { reply: Reply | null }): Promise<Locator> {
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    Object.assign(body.clients[0], { automatons: [AUTOMATON], run: null, runAge: null });
    await route.fulfill({ response, json: body });
  });
  await page.route('**/api/clients/*/run_report', (route: Route) =>
    answer.reply === null ? route.fulfill({ status: 500, json: { detail: 'disk full' } }) : route.fulfill({ json: answer.reply }));
  await page.goto('/');
  const card = page.getByTestId('client-card');
  await expect(card.locator('select.sel-mode')).toBeEnabled({ timeout: 15_000 });
  return card;
}

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
  await page.goto('about:blank');
  const clients = (await (await page.request.get('/api/clients')).json()).clients as { clientId: string }[];
  for (const client of clients) {
    await page.request.put(`/api/dashboard_state/${client.clientId}`, { data: { selection: {}, queue: [] } });
  }
});

test('Run and Run queue open the same report, with a section per finished step', async ({ page }) => {
  const card = await openCard(page, { reply: reply([ZZZ, HSR], false) });
  await expect(card.locator('.run-actions button')).toHaveText(['Run', 'Report', '+ Queue', 'Game settings']);
  await card.locator('.run-actions').getByRole('button', { name: 'Report', exact: true }).click();

  const dialog = page.getByRole('dialog', { name: 'Last queue report' });
  await expect(dialog.locator('.facts span')).toHaveText(['18:00 - 18:16', '2 reports', '1 failed task', '1 step with an error']);
  const entries = dialog.getByTestId('report-entry');
  await expect(entries).toHaveCount(2);
  await expect(entries.nth(0).locator('.game')).toHaveText('Zenless Zone Zero');
  await expect(entries.nth(0)).toContainText('Battery Charge 300');
  await expect(entries.nth(0).locator('.status')).toHaveText(['Done', 'Done', 'Skipped', 'Locked']);
  await expect(entries.nth(1).locator('summary').first()).toContainText('Alt 1');
  await expect(entries.nth(1)).toContainText('Mailbox did not open');
  await expect(entries.nth(1).locator('pre')).toBeHidden();
  await entries.nth(1).getByText('Error details').click();
  await expect(entries.nth(1).locator('pre')).toContainText('Traceback');
  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);

  await card.locator('select.sel-mode').selectOption({ label: 'Do dailies' });
  await card.getByRole('button', { name: '+ Queue' }).click();
  const queue = card.getByTestId('client-queue');
  await expect(queue.locator('.queue-actions button')).toHaveText(['Run queue (1)', 'Report', 'Presets', 'Clear']);
  await queue.getByRole('button', { name: 'Report', exact: true }).click();
  await expect(entries).toHaveCount(2);
  await dialog.getByRole('button', { name: 'Close' }).click();
  await expect(dialog).toHaveCount(0);
});

test('a step shows up when it finishes, and a closed section stays closed', async ({ page }) => {
  const answer: { reply: Reply | null } = { reply: reply([], true) };
  const card = await openCard(page, answer);
  await card.getByRole('button', { name: 'Report', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Current queue report' });
  await expect(dialog).toContainText('Started at 18:00');
  await expect(dialog).toContainText('No steps have finished yet.');

  answer.reply = reply([ZZZ], true);
  const entries = dialog.getByTestId('report-entry');
  await expect(entries).toHaveCount(1, { timeout: 10_000 });
  await entries.locator('summary').click();
  await expect(entries.getByText('Coffee')).toBeHidden();

  answer.reply = null;
  await expect(dialog.getByRole('status')).toContainText("Couldn't read the report: disk full", { timeout: 10_000 });
  await expect(entries).toHaveCount(1);
  answer.reply = reply([ZZZ, HSR], true);
  await expect(entries).toHaveCount(2, { timeout: 10_000 });
  await expect(dialog.getByRole('status')).toHaveCount(0);
  await expect(entries.nth(0).getByText('Coffee')).toBeHidden();
});

test('a run without task reports says so', async ({ page }) => {
  const card = await openCard(page, { reply: reply([], false, 1) });
  await card.getByRole('button', { name: 'Report', exact: true }).click();
  await expect(page.getByRole('dialog', { name: 'Last run report' })).toContainText('This run produced no task reports.');
});

test('the report opens by itself when a queue ends', async ({ page }) => {
  let run: Record<string, unknown> = { state: 'running', automaton: 'ZZZ-Automaton', step: 1, total: 2 };
  await page.route('**/api/clients/*/run_report', (route: Route) => route.fulfill({ json: reply([ZZZ, HSR], false, 2) }));
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    Object.assign(body.clients[0], { automatons: [AUTOMATON], run, runAge: null });
    await route.fulfill({ response, json: body });
  });
  await page.goto('/');
  await expect(page.getByTestId('client-card')).toContainText('step 1/2', { timeout: 15_000 });
  const dialog = page.getByRole('dialog', { name: 'Last queue report' });
  await expect(dialog).toHaveCount(0);

  run = { state: 'idle', outcome: 'completed', endedAt: 1 };
  await expect(dialog.getByTestId('report-entry')).toHaveCount(2, { timeout: 15_000 });
});

test('retry just two failures from a saved report without replacing the staged queue', async ({ page }) => {
  const steps = [1, 2, 3, 4, 5].map((step) => ({
    step, automaton: ZZZ.automaton, account: 'Alt ' + step, mode: 'Dailies', startedAt: at(17, step), endedAt: at(17, step + 1),
    failed: true, reason: 'Lost', request: { automaton: ZZZ.automaton, mode: 'dailies', account: String(step), onFinish: 'sleep' },
  }));
  const saved = { ...reply([], false, 5).report, runId: 'old', source: 'Manual', steps, entries: [] };
  await page.route('**/api/clients/*/run_history', (route) => route.fulfill({ json: { runs: [saved] } }));
  await page.route('**/api/clients/*/run_history/old', (route) => route.fulfill({ json: { report: saved, files: [], pinned: false } }));
  const card = await openCard(page, { reply: reply([ZZZ], false) });
  await card.locator('select.sel-mode').selectOption({ label: 'Do dailies' });
  await card.getByRole('button', { name: '+ Queue', exact: true }).click();
  const queue = card.getByTestId('client-queue');
  await queue.getByRole('button', { name: 'Report', exact: true }).click();
  await page.getByLabel('Report history').selectOption('old');
  const host = await clientName(page);
  await expect(page.locator('#reportModal .modal-host')).toHaveText(host);
  await page.getByRole('button', { name: 'Retry 5 steps...' }).click();
  const dialog = page.getByRole('dialog', { name: 'Retry failed steps' });
  await expect(dialog.locator('.modal-host')).toHaveText(host);
  await expect(dialog.locator('.facts')).toContainText('5 steps with an error');
  await expect(dialog.getByRole('button', { name: 'Retry selected (0)' })).toBeDisabled();
  await page.getByRole('checkbox', { name: /Alt 4/ }).check();
  await page.getByRole('checkbox', { name: /Alt 2/ }).check();
  await page.route('**/api/clients/*/command', (route) => route.fulfill({ json: { ok: true, result: { ok: true } } }));
  const sent = page.waitForRequest((req) => req.url().endsWith('/command') && req.postDataJSON().action === 'run');
  await page.getByRole('button', { name: 'Retry selected (2)' }).click();
  expect((await sent).postDataJSON().data).toEqual({ retry: true, steps: ['2', '4'].map((account) => ({
    automaton: ZZZ.automaton, mode: 'dailies', account, onFinish: 'none',
  })) });
  await expect(page.locator('#reportModal')).toHaveCount(0);
  await expect(queue.getByRole('button', { name: 'Run queue (1)' })).toBeVisible();
});

test('each step is named next to its mode, with or without reports', async ({ page }) => {
  const info = { automaton: ZZZ.automaton, account: 'Main', failed: false, outcome: 'completed', reason: '', version: '1.2.3', commonsVersion: '4.5.6' };
  const steps = [
    { ...info, step: 1, mode: 'Do dailies', startedAt: at(18, 0), endedAt: at(18, 2) },
    { ...info, step: 2, mode: 'Hollow Zero', startedAt: at(18, 2), endedAt: at(18, 5), failed: true, outcome: 'stalled', reason: 'Stalled',
      request: { automaton: ZZZ.automaton, mode: 'hollow', account: '1', onFinish: 'none' } },
  ];
  // a failed task is not a step to retry
  const failedTask = { ...ZZZ, mode: 'Mail', items: [{ status: 'failed', name: 'Mail', detail: '' }, { status: 'failed', name: 'Shop', detail: '' }] };
  const value = reply([ZZZ, failedTask], false, 2);
  Object.assign(value.report!, { steps });
  const card = await openCard(page, { reply: value });
  await card.getByRole('button', { name: 'Report', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Last queue report' });
  await expect(dialog.getByRole('heading', { level: 3 })).toHaveText(/Zenless Zone Zero Main\s*5m 0s/);
  await expect(dialog.getByTestId('report-entry').locator('.mode')).toHaveText(['Step 1 Do dailies and battery', 'Step 1 Mail']);
  await expect(dialog.locator('p.step')).toHaveText('Step 2 Hollow Zero');
  await expect(dialog.locator('.meta')).toHaveText([/Duration 2m 0s.*1\.2\.3/, /Duration 3m 0s.*1\.2\.3/]);
  await expect(dialog.getByRole('button', { name: 'Retry 1 step...' })).toBeVisible();
});

const LONG_REASON = 'could not write the preset stage (' + 'D:/Games/AnExtremelyLongFolderName/'.repeat(4) + ')';

/** Two saved runs: ZZZ with three failures of two kinds in four steps, and HSR without any. */
async function openWeekly(page: Page): Promise<Locator> {
  const now = Date.now() / 1000;
  const step = (number: number, automaton: string, reason = '') => ({
    step: number, automaton, account: 'Main', mode: 'Dailies', startedAt: now - 690, endedAt: now - 600,
    failed: reason !== '', outcome: reason ? 'stalled' : 'completed', reason, version: '', commonsVersion: '',
  });
  const run = (runId: string, steps: unknown[]) =>
    ({ runId, total: 2, startedAt: now - 700, endedAt: now - 600, source: 'Manual', steps, entries: [], pinned: false });
  const runs = [
    run('bad', [step(1, 'ZZZ-Automaton', LONG_REASON), step(2, 'ZZZ-Automaton', 'Stalled'), step(3, 'ZZZ-Automaton', 'Stalled')]),
    run('good', [step(1, 'ZZZ-Automaton'), step(2, 'HSR-Automaton')]),
  ];
  await page.route('**/api/clients/*/run_history', (route) => route.fulfill({ json: { runs } }));
  await page.route('**/api/clients/*/run_history/*', (route) => {
    const report = runs.find((item) => route.request().url().endsWith('/' + item.runId));
    return route.fulfill({ json: { report, files: [], pinned: false } });
  });
  await page.route('**/api/clients/*/run_report', (route) => route.fulfill({ json: { report: runs[1], active: false, supported: true } }));
  await page.getByRole('button', { name: 'Report', exact: true }).click();
  return page.locator('#reportModal');
}

test('weekly stats compare every game and come back to the same report', async ({ page }) => {
  await openCard(page, { reply: null });
  const modal = await openWeekly(page);
  const history = modal.getByLabel('Report history');
  await history.selectOption('bad');
  await modal.getByLabel('Errors only').check();
  await modal.getByRole('button', { name: 'Weekly stats' }).click();

  const dialog = page.getByRole('dialog', { name: 'Last 7 days' });
  await expect(dialog.getByRole('heading')).toHaveCount(1);
  await expect(dialog.locator('.facts')).toHaveCount(0);
  await expect(history).toHaveCount(0);
  await expect(dialog.getByLabel('Errors only')).toHaveCount(0);
  await expect(dialog.locator('.modal-host')).toHaveText(await clientName(page));
  await expect(dialog.getByRole('button', { name: 'Close' })).not.toHaveCSS('border-top-color', 'rgba(0, 0, 0, 0)');

  await expect(dialog.getByRole('columnheader')).toHaveText(['Game', 'Steps', 'Failed', 'Success', 'Avg. time']);
  // the errors filter does not reach the stats: the games without failures count too
  await expect(dialog.getByRole('rowheader')).toHaveText(['Zenless Zone Zero', 'Honkai: Star Rail']);
  const games = dialog.locator('tbody');
  await expect(games.nth(0).locator('td.number')).toHaveText(['4', '3', '25%', '1m 30s']);
  await expect(games.nth(1).locator('td.number')).toHaveText(['1', '0', '100%', '1m 30s']);
  const color = (locator: Locator) => locator.evaluate((element) => getComputedStyle(element).color);
  const steps = await color(games.nth(0).locator('td.number').nth(0));
  expect(await color(games.nth(0).locator('td.number').nth(1))).not.toBe(steps);
  expect(await color(games.nth(1).locator('td.number').nth(1))).toBe(steps);

  const reasons = games.nth(0).getByRole('listitem');
  await expect(reasons).toHaveText([/^2\u00d7\s*Stalled$/, /^1\u00d7\s*could not write/]);
  await expect(games.nth(1).locator('details')).toHaveCount(0);
  await dialog.getByText('Failure reasons').click();
  await expect(reasons.first()).toBeHidden();

  await dialog.getByRole('button', { name: 'Back to report' }).click();
  await expect(page.getByRole('dialog', { name: 'Saved report' })).toBeVisible();
  await expect(history).toHaveValue('bad');
  await expect(modal.getByLabel('Errors only')).toBeChecked();
  await expect(modal.getByRole('button', { name: 'Weekly stats' })).toBeFocused();
});

test('on a narrow phone each game sits above its labeled weekly figures', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto('/');
  await page.locator('.hdr-burger').click();
  await page.locator('.phone-drawer').getByRole('button', { name: 'Control' }).click();
  const modal = await openWeekly(page);
  await modal.getByRole('button', { name: 'Weekly stats' }).click();

  const game = modal.locator('tbody').first();
  const name = (await game.getByRole('rowheader').boundingBox())!;
  const figures = await game.locator('td.number').evaluateAll((cells) => cells.map((cell) => ({
    top: cell.getBoundingClientRect().top, right: cell.getBoundingClientRect().right, label: getComputedStyle(cell, '::before').content,
  })));
  expect(figures.map((figure) => figure.label)).toEqual(['"Steps"', '"Failed"', '"Success"', '"Avg. time"']);
  expect(new Set(figures.map((figure) => figure.top)).size).toBe(1);
  expect(figures[0].top).toBeGreaterThanOrEqual(name.y + name.height);
  const table = (await modal.locator('table').boundingBox())!;
  expect(Math.max(...figures.map((figure) => figure.right))).toBeLessThanOrEqual(table.x + table.width + 0.5);
  await expect(game.getByText('could not write')).toBeVisible();
  for (const part of ['.modal-head', '.modal-body']) {
    expect(await modal.locator(part).evaluate((element) => element.scrollWidth <= element.clientWidth)).toBe(true);
  }
  const title = (await modal.getByRole('heading').boundingBox())!;
  expect(title.height).toBeLessThan(40);
});

test('on a narrow phone nothing is wider than the screen', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  const long = { ...HSR, account: 'AnAccountNameWithoutASingleSpaceInItAtAll', mode: 'Do dailies and Trailblaze Power (saved stage)' };
  await page.route('**/api/clients/*/run_report', (route: Route) => route.fulfill({ json: reply([ZZZ, long], false) }));
  await page.goto('/');
  await page.locator('.hdr-burger').click();
  await page.locator('.phone-drawer').getByRole('button', { name: 'Control' }).click();
  await page.getByRole('button', { name: 'Report', exact: true }).click();
  const body = page.locator('#reportModal .modal-body');
  await expect(body.getByTestId('report-entry')).toHaveCount(2);
  expect(await body.evaluate((element) => element.scrollWidth <= element.clientWidth)).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});
