import { expect, test, type Locator, type Page, type Route } from './test';

// Export pull history on a banner card: the local PC is given an invented automaton whose game is Star Rail, and the
// agent's replies are mocked, since the real export runs stardb.gg's script in PowerShell on a Windows PC.

const URL_FOUND = 'https://example.invalid/getGachaLog?authkey=abc&game_biz=hkrpg_global';
const TRACKER = {
  id: 'trk', name: 'Test Tracker', url: 'https://tracker.example.invalid', favicon: '', icon: '/icon-192.png',
  type: 'pull_tracker', gameLinks: {},
};

const MANIFEST = {
  app: 'HSR-Automaton', appVersion: '1.0.0', commonsVersion: '1.0.0', macros: [], remoteOps: ['accounts'], remoteSettings: {}, locks: [],
  launchModes: [{ key: 'log_in', label: 'Log in', needsStage: false, endsInGame: true }],
};

const OTHER_PC = 'other-pc';
const MAIN = { id: '0', name: 'Main' };
const ALT = { id: '1', name: 'Alt' };

interface Agent {
  sent: string[];
  /** the PC each of those went to */
  targets?: string[];
  /** overrides the state the game was opened with */
  gameState?: 'open' | 'closed';
  /** another PC, online with the game open */
  otherPc?: boolean;
  runs?: unknown[];
  /** the automaton's account slots */
  accounts?: object[];
  /** how many times the accounts were read */
  reads?: number;
  /** the slot in use */
  active?: string;
  /** the accounts are refused, once this settles */
  answered?: Promise<void>;
  accountModes?: string[];
  /** the header links, one pull tracker unless given */
  links?: object[];
  result: Record<string, unknown>;
}

function automaton(state: 'open' | 'closed', accountModes = ['log_in']): object {
  return {
    id: 'HSR-Automaton',
    status: { state: 'closed' },
    manifest: { ...MANIFEST, accountModes },
    game: { state, exe: 'D:/Games/Star Rail/StarRail.exe', image: 'StarRail.exe' },
  };
}

/** The header links, as the mocked /api/links holds them: a POST (Add tracker) appends one. */
async function open(page: Page, agent: Agent, gameState: 'open' | 'closed' = 'open'): Promise<object[]> {
  const links: object[] = [...(agent.links ?? [TRACKER])];
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.clients[0].automatons = [automaton(agent.gameState ?? gameState, agent.accountModes)];
    if (agent.otherPc) {
      const other = { ...body.clients[0], clientId: OTHER_PC, name: OTHER_PC, automatons: [automaton('open', agent.accountModes)] };
      body.clients.push(other);
    }
    await route.fulfill({ response, json: body });
  });
  await page.route('**/api/clients/*/command', async (route: Route) => {
    const { action, data } = route.request().postDataJSON();
    // hovering the card reads the automaton's accounts ahead of a click
    if (action === 'settings') {
      agent.reads = (agent.reads ?? 0) + 1;
      await agent.answered;
      const reply = agent.answered ? { ok: false, error: 'failed', detail: 'no answer' }
        : { ok: true, accounts: agent.accounts ?? [], active: agent.active ?? '0' };
      await route.fulfill({ json: { ok: true, result: reply } });
      return;
    }
    agent.sent.push(action);
    agent.targets?.push(new URL(route.request().url()).pathname.split('/')[3]);
    if (action === 'run') {
      agent.runs?.push(data);
      await route.fulfill({ json: { ok: true, result: { ok: true } } });
      return;
    }
    const result = action === 'export_gacha' ? { ok: true, running: true, game: 'hsr' } : agent.result;
    await route.fulfill({ json: { ok: true, result } });
  });
  await page.route('**/api/links', async (route: Route) => {
    if (route.request().method() === 'POST') {
      const added = { ...route.request().postDataJSON(), id: `added${links.length}`, icon: '/icon-192.png' };
      links.push(added);
      await route.fulfill({ json: added });
      return;
    }
    const response = await route.fetch();
    const body = await response.json();
    await route.fulfill({ response, json: { ...body, links } });
  });
  await page.goto('/');
  await expect(page.getByTestId('client-card')).toHaveCount(1, { timeout: 15_000 });
  return links;
}

function exportButton(page: Page) {
  return page.getByTestId('banner-card').filter({ hasText: 'Honkai: Star Rail' })
    .getByRole('button', { name: 'Export pull history' });
}

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('the export runs on the PC with the game open and shows the URL to copy', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  const agent: Agent = { sent: [], result: { running: false, ok: true, url: URL_FOUND, output: '', error: '', hint: '', recognized: false } };
  await open(page, agent);
  await exportButton(page).click();
  const popup = page.getByRole('dialog', { name: 'Warp history', exact: true });
  await expect(popup.getByRole('textbox')).toHaveValue(URL_FOUND, { timeout: 10_000 });
  // the please-wait dialog gives way to the result, it does not stay on top of it
  await expect(page.locator('#confirmModal')).toHaveCount(0);
  expect(agent.sent).toEqual(['export_gacha', 'gacha_result']);
  await expect(popup.getByRole('button', { name: 'Copy and open Test Tracker' })).toBeVisible();
  await popup.getByRole('button', { name: 'Copy link' }).click();
  await expect(popup.getByRole('button', { name: 'Copied' })).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(URL_FOUND);
});

interface PopupFrame {
  width: number;
  scrolled: number;
}

/** The result popup on every frame it shows, from the first. */
async function recordFrames(page: Page): Promise<void> {
  await page.evaluate(() => {
    const frames: { width: number; scrolled: number }[] = [];
    Object.assign(window, { popupFrames: frames });
    const sample = (): void => {
      const modal = document.querySelector<HTMLElement>('#gachaModal .modal');
      if (modal !== null) {
        frames.push({ width: modal.offsetWidth, scrolled: modal.scrollTop + modal.scrollLeft });
      }
      requestAnimationFrame(sample);
    };
    sample();
  });
}

function popupFrames(page: Page): Promise<PopupFrame[]> {
  return page.evaluate(() => (window as unknown as { popupFrames: PopupFrame[] }).popupFrames);
}

for (const reducedMotion of ['no-preference', 'reduce'] as const) {
  test(`the result ${reducedMotion === 'reduce' ? 'shows at full size with reduced motion' : 'grows out of the waiting dialog'}`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion });
    const agent: Agent = { sent: [], result: { running: false, ok: true, url: URL_FOUND, output: '', error: '', hint: '', recognized: false } };
    await open(page, agent);
    await exportButton(page).click();
    const waiting = await page.locator('#confirmModal .modal').evaluate((modal: HTMLElement) => modal.offsetWidth);
    await recordFrames(page);
    const popup = page.getByRole('dialog', { name: 'Warp history', exact: true });
    await expect(popup).toHaveCSS('width', '650px', { timeout: 10_000 });
    await expect(popup.locator('.modal-ghost')).toHaveCount(0);
    const frames = await popupFrames(page);
    const first = frames[0].width;
    // focusing the box mid-growth must not scroll the title out of the window
    expect(frames.filter((frame) => frame.scrolled !== 0)).toEqual([]);
    if (reducedMotion === 'reduce') {
      expect(first).toBe(650);
    } else {
      expect(first).toBeGreaterThanOrEqual(waiting);
      expect(first).toBeLessThan(600);
    }
  });
}

test('pressing a button under the link brings up no scrollbar', async ({ page }) => {
  const agent: Agent = { sent: [], result: { running: false, ok: true, url: URL_FOUND, output: '', error: '', hint: '', recognized: false } };
  await open(page, agent);
  await exportButton(page).click();
  const copy = page.getByRole('dialog', { name: 'Warp history', exact: true }).getByRole('button', { name: 'Copy link' });
  await expect(copy).toBeVisible({ timeout: 10_000 });
  await copy.hover();
  await page.mouse.down();
  await expect(copy).toHaveCSS('transform', 'matrix(1, 0, 0, 1, 0, 1)');
  // the headless browser draws no scrollbars, so what is checked is that there is nothing to scroll
  const spare = await page.locator('#gachaModal .modal-body').evaluate((body) => body.scrollHeight - body.clientHeight);
  await page.mouse.up();
  expect(spare).toBe(0);
});

/** The result popup at its final size. */
async function showResult(page: Page, url: string, links?: object[]): Promise<Locator> {
  const agent: Agent = { sent: [], links, result: { running: false, ok: true, url, output: '', error: '', hint: '', recognized: false } };
  await open(page, agent);
  await exportButton(page).click();
  const popup = page.getByRole('dialog', { name: 'Warp history', exact: true });
  await expect(popup.getByRole('textbox')).toHaveValue(url, { timeout: 10_000 });
  await expect(popup).toHaveCSS('width', '650px');
  await expect(popup.locator('.modal-ghost')).toHaveCount(0);
  return popup;
}

async function boxOf(locator: Locator): Promise<{ x: number; y: number; width: number; height: number }> {
  const box = await locator.boundingBox();
  if (box === null) {
    throw new Error('not on screen');
  }
  return box;
}

function hiddenLines(box: Locator): Promise<number> {
  return box.evaluate((node) => node.scrollHeight - node.clientHeight);
}

function longUrl(length: number): string {
  return URL_FOUND.padEnd(length, 'x');
}

test('a tracker button copies the link, opens the tracker and keeps its size', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await context.route(`${TRACKER.url}/**`, (route) => route.fulfill({ contentType: 'text/html', body: 'tracker' }));
  const popup = await showResult(page, URL_FOUND);
  const heading = popup.getByRole('heading', { name: 'Copy link and open tracker' });
  const copy = popup.getByRole('button', { name: 'Copy link', exact: true });
  const tracker = popup.locator('.gacha-sites button');
  await expect(tracker).toHaveAccessibleName('Copy and open Test Tracker');
  await expect(tracker.locator('.idle')).toHaveText('Test Tracker');
  await expect(tracker).not.toHaveClass(/primary/);
  await expect(copy).toHaveClass(/primary/);

  const text = await boxOf(popup.getByRole('textbox'));
  const headingBox = await boxOf(heading);
  const copyBox = await boxOf(copy);
  const trackerBox = await boxOf(tracker);
  expect(copyBox.y - (text.y + text.height)).toBeCloseTo(12, 0);
  expect(copyBox.x + copyBox.width).toBeCloseTo(text.x + text.width, 0);
  expect(headingBox.x).toBeCloseTo(text.x, 0);
  expect(trackerBox.x).toBeCloseTo(text.x, 0);
  expect(trackerBox.y).toBeGreaterThan(copyBox.y + copyBox.height);

  const opened = context.waitForEvent('page');
  await tracker.click();
  await expect(tracker).toHaveAccessibleName('Copied');
  expect(await boxOf(tracker)).toEqual(trackerBox);
  const site = await opened;
  await expect(site).toHaveURL(`${TRACKER.url}/`);
  await site.close();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(URL_FOUND);
});

test('without trackers only Copy link shows, on the right', async ({ page }) => {
  const popup = await showResult(page, URL_FOUND, []);
  await expect(popup.locator('.gacha-copy button')).toHaveCount(1);
  await expect(popup.getByRole('heading')).toHaveText(['Warp history']);
  const text = await boxOf(popup.getByRole('textbox'));
  const copy = await boxOf(popup.getByRole('button', { name: 'Copy link' }));
  expect(copy.x + copy.width).toBeCloseTo(text.x + text.width, 0);
});

test('without a clipboard the link is left to copy by hand', async ({ page }) => {
  await page.addInitScript(() => Object.defineProperty(window, 'isSecureContext', { value: false }));
  const popup = await showResult(page, URL_FOUND);
  await expect(popup.getByText('Select the link and copy it manually.')).toBeVisible();
  await expect(popup.getByRole('button', { name: 'Add tracker' })).toBeVisible();
  await expect(popup.getByRole('button', { name: /copy/i })).toHaveCount(0);
  await expect(popup.getByRole('heading')).toHaveText(['Warp history']);
});

test('the link box is as tall as the link, also once the window narrows', async ({ page }) => {
  const name = 'Averylongtrackernamewithoutasinglespace'.repeat(3);
  const popup = await showResult(page, longUrl(220), [{ ...TRACKER, name }]);
  const box = popup.getByRole('textbox');
  const wide = await boxOf(box);
  expect(wide.height).toBeGreaterThan(50);
  expect(wide.height).toBeLessThan(166);
  expect(await hiddenLines(box)).toBe(0);

  await page.setViewportSize({ width: 660, height: 800 });
  await expect.poll(async () => (await boxOf(popup)).width).toBeLessThan(650);
  await expect.poll(() => hiddenLines(box)).toBe(0);

  await page.setViewportSize({ width: 360, height: 800 });
  await expect(box).toHaveCSS('font-size', '16px');
  await expect.poll(async () => (await boxOf(box)).height).toBeGreaterThan(wide.height);
  const body = popup.locator('.modal-body');
  expect(await body.evaluate((node) => node.scrollWidth - node.clientWidth)).toBe(0);
  const tracker = await boxOf(popup.locator('.gacha-sites button'));
  expect(tracker.x + tracker.width).toBeLessThanOrEqual(360);
});

test('a very long link scrolls inside its box', async ({ page }) => {
  const popup = await showResult(page, longUrl(3000));
  const box = popup.getByRole('textbox');
  expect((await boxOf(box)).height).toBe(166);
  expect(await hiddenLines(box)).toBeGreaterThan(0);
  await expect(box).toHaveCSS('overflow-y', 'auto');
});

test('Add tracker adds a pull tracker for this game and its button shows at once', async ({ page }) => {
  const agent: Agent = { sent: [], result: { running: false, ok: true, url: URL_FOUND, output: '', error: '', hint: '', recognized: false } };
  const links = await open(page, agent);
  await exportButton(page).click();
  const popup = page.getByRole('dialog', { name: 'Warp history', exact: true });
  await expect(popup.getByRole('textbox')).toHaveValue(URL_FOUND, { timeout: 10_000 });
  await popup.getByRole('button', { name: 'Add tracker' }).click();
  const editor = page.getByRole('dialog', { name: 'Add link' });
  await expect(editor.getByLabel('Type')).toHaveValue('pull_tracker');
  await expect(editor.getByTestId('tracker-games-note')).toBeVisible();
  await expect(editor.getByText('Save in Settings to apply.')).toHaveCount(0);
  await editor.getByLabel('Name').fill('Star Rail Station');
  await editor.getByLabel('Honkai: Star Rail').fill('https://starrailstation.example.invalid/warps');
  await editor.getByRole('button', { name: 'Add link', exact: true }).click();
  await expect(editor).toHaveCount(0);
  await expect(popup.getByRole('button', { name: 'Copy and open Star Rail Station' })).toBeVisible();
  expect(links.at(-1)).toMatchObject({ type: 'pull_tracker', gameLinks: { hsr: 'https://starrailstation.example.invalid/warps' } });
});

test('a known failure turns the waiting dialog into its explanation', async ({ page }) => {
  const agent: Agent = {
    sent: [],
    result: {
      running: false, ok: false, url: '', output: 'Could not locate signal URL.', recognized: true,
      error: 'No cached warp history request was found.', hint: 'Open the in-game warp history screen, then try again.',
    },
  };
  await open(page, agent);
  await exportButton(page).click();
  await expect(page.getByRole('dialog', { name: 'Honkai: Star Rail warp history' })).toContainText('please wait');
  const failed = page.getByRole('dialog', { name: 'The warp export failed' });
  await expect(failed).toContainText('No cached warp history request was found. Open the in-game', { timeout: 10_000 });
  // a recognised failure leaves the script's raw output out
  await expect(failed).not.toContainText('Could not locate');
  await failed.getByRole('button', { name: 'OK' }).click();
  await expect(failed).toHaveCount(0);
});

test('with the game closed nothing is sent to the PC', async ({ page }) => {
  const agent: Agent = { sent: [], result: {} };
  await open(page, agent, 'closed');
  await exportButton(page).click();
  await expect(page.getByRole('dialog', { name: 'Launch Honkai: Star Rail?' })).toBeVisible();
  await launchDialog(page).getByRole('button', { name: 'Cancel' }).click();
  await expect(launchDialog(page)).toHaveCount(0);
  expect(agent.sent).toEqual([]);
});

/** Game notes with a Star Rail card per account, and its Account filter on `selected` ('' for every account). */
async function mockNotes(page: Page, names: string[], selected: string): Promise<void> {
  const cards = names.map((name) => ({
    key: `hsr:${name}`, game: 'hsr', label: 'Honkai: Star Rail', account: name, accountName: name, header: '', error: null, lines: [],
  }));
  await page.addInitScript((account) => localStorage.setItem('ua_notes_account', account), selected);
  await page.route('**/api/notes', (route) =>
    route.fulfill({ json: { cards, accounts: names.length, updated: 1, age_seconds: 5, last_error: null } }));
  await page.route('**/api/calendar', async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...(await response.json()), multiAccount: names.length > 1 } });
  });
}

async function pressLaunch(page: Page, agent: Agent): Promise<void> {
  await open(page, agent, 'closed');
  await expect(page.locator('#notes')).toContainText('Honkai: Star Rail');
  await exportButton(page).click();
  await launchDialog(page).getByRole('button', { name: 'Launch', exact: true }).click();
}

function logIn(account: string): object {
  return { steps: [{ automaton: 'HSR-Automaton', mode: 'log_in', onFinish: 'none', account }] };
}

for (const [selected, slot] of [['Main', '0'], ['Alt', '1']]) {
  test(`Launch logs into the account Game notes has selected (${selected})`, async ({ page }) => {
    const agent: Agent = { sent: [], runs: [], accounts: [MAIN, ALT], result: {} };
    await mockNotes(page, ['Main', 'Alt'], selected);
    await pressLaunch(page, agent);
    await expect.poll(() => agent.runs).toEqual([logIn(slot)]);
  });
}

function launchDialog(page: Page) {
  return page.locator('#launchModal');
}

test('with every account shown the automaton account in use is preselected, and another can be picked', async ({ page }) => {
  const agent: Agent = { sent: [], runs: [], accounts: [MAIN, { ...ALT, canLogin: false }], active: '1', result: {} };
  await mockNotes(page, ['Main', 'Alt'], '');
  await open(page, agent, 'closed');
  await exportButton(page).click();
  const picker = launchDialog(page).getByLabel('Account');
  await expect(picker).toHaveValue('1');
  await expect(picker.locator('option')).toHaveText(['Main', 'Alt (check login or UID)']);
  await picker.selectOption('0');
  await launchDialog(page).getByRole('button', { name: 'Launch', exact: true }).click();
  await expect.poll(() => agent.runs).toEqual([logIn('0')]);
});

test('the accounts are read when the dashboard opens, before the dialog', async ({ page }) => {
  const agent: Agent = { sent: [], runs: [], accounts: [MAIN, ALT], result: {} };
  await open(page, agent, 'closed');
  await expect.poll(() => agent.reads).toBe(1);
  await exportButton(page).click();
  await expect(launchDialog(page).getByLabel('Account')).toHaveValue('0');
  expect(agent.reads).toBe(1);
});

test('on the next visit the accounts show at once, before the PC answers', async ({ page }) => {
  const agent: Agent = { sent: [], runs: [], accounts: [MAIN, ALT], result: {} };
  await open(page, agent, 'closed');
  await expect.poll(() => page.evaluate(() => localStorage.getItem('ua_automaton_accounts') ?? '')).toContain('Alt');
  agent.answered = new Promise<void>(() => {});
  await page.reload();
  await expect(page.getByTestId('client-card')).toHaveCount(1, { timeout: 15_000 });
  await exportButton(page).click();
  await expect(launchDialog(page).getByLabel('Account')).toBeEnabled();
  await launchDialog(page).getByLabel('Account').selectOption('1');
  await launchDialog(page).getByRole('button', { name: 'Launch', exact: true }).click();
  await expect.poll(() => agent.runs).toEqual([logIn('1')]);
});

test('Cancel has the focus, and Enter closes the dialog without launching', async ({ page }) => {
  const agent: Agent = { sent: [], runs: [], accounts: [MAIN, ALT], result: {} };
  await open(page, agent, 'closed');
  await exportButton(page).click();
  await expect(launchDialog(page).getByLabel('Account')).toBeEnabled();
  await expect(launchDialog(page).getByRole('button', { name: 'Cancel' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(launchDialog(page)).toHaveCount(0);
  expect(agent.runs).toEqual([]);
});

test('Launch waits for the accounts, and says why they could not be read', async ({ page }) => {
  let answer = (): void => {};
  const answered = new Promise<void>((resolve) => { answer = resolve; });
  const agent: Agent = { sent: [], runs: [], answered, result: {} };
  await open(page, agent, 'closed');
  await exportButton(page).click();
  const launch = launchDialog(page).getByRole('button', { name: 'Launch', exact: true });
  await expect(launchDialog(page).getByLabel('Account')).toBeDisabled();
  await expect(launch).toBeDisabled();
  answer();
  await expect(launchDialog(page).getByRole('alert')).toHaveText("Couldn't read the accounts: failed: no answer");
  await expect(launch).toBeDisabled();
  await expect(launchDialog(page).getByLabel('Account')).toHaveCount(0);

  agent.answered = undefined;
  agent.accounts = [MAIN, ALT];
  await launchDialog(page).getByRole('button', { name: 'Retry', exact: true }).click();
  await expect(launchDialog(page).getByLabel('Account')).toHaveValue('0');
  await expect(launchDialog(page).getByRole('alert')).toHaveCount(0);
  await expect(launch).toBeEnabled();
});

test('an automaton that cannot switch accounts offers none', async ({ page }) => {
  const agent: Agent = { sent: [], runs: [], accounts: [MAIN, ALT], accountModes: [], result: {} };
  await open(page, agent, 'closed');
  await exportButton(page).click();
  await expect(launchDialog(page).getByRole('button', { name: 'Launch', exact: true })).toBeEnabled();
  await expect(launchDialog(page).getByLabel('Account')).toHaveCount(0);
  await launchDialog(page).getByRole('button', { name: 'Launch', exact: true }).click();
  await expect.poll(() => agent.runs).toEqual([{ steps: [{ automaton: 'HSR-Automaton', mode: 'log_in', onFinish: 'none' }] }]);
});

test('Launch logs into the closed game through its automaton and keeps the dialog open', async ({ page }) => {
  const agent: Agent = { sent: [], runs: [], accounts: [MAIN, ALT], result: {} };
  await open(page, agent, 'closed');
  await exportButton(page).click();
  const dialog = launchDialog(page);
  const buttons = dialog.locator('.modal-foot button');
  await expect(dialog.locator('.host')).toHaveText(/\S/);
  await expect(dialog.getByRole('listitem')).toHaveText([
    'Open your Warp history in the game and wait for it to load.', 'Return here and click Retry export.',
  ]);
  await expect(buttons).toHaveText(['Cancel', 'Launch']);
  await expect(buttons.first()).not.toHaveClass(/primary/);
  await expect(buttons.last()).toHaveClass(/primary/);
  await buttons.last().click();
  await expect(buttons).toHaveText(['Close', 'Launching...']);
  await expect(buttons.last()).toBeDisabled();
  await expect(buttons.first()).toBeFocused();
  await expect(page.getByRole('dialog', { name: 'Honkai: Star Rail', exact: true })).toBeVisible();
  await expect(dialog.getByLabel('Account')).toHaveCount(0);
  await expect.poll(() => agent.runs).toEqual([logIn('0')]);
  expect(agent.sent).toEqual(['run']);
});

const NOT_CACHED = {
  running: false, ok: false, url: '', output: 'Could not locate warp URL.', recognized: true,
  error: 'No cached warp history request was found.', hint: 'Open the in-game warp history screen, then try again.',
};

test('after Launch the export is retried on the same PC until the history is found', async ({ page }) => {
  const agent: Agent = { sent: [], targets: [], accounts: [MAIN], result: NOT_CACHED };
  await open(page, agent, 'closed');
  await exportButton(page).click();
  const dialog = launchDialog(page);
  const status = dialog.getByRole('status');
  const retry = dialog.getByRole('button', { name: 'Retry export' });
  await dialog.getByRole('button', { name: 'Launch', exact: true }).click();
  await expect(status).toHaveText('Waiting for the game to open.');
  agent.otherPc = true;
  // Only the selected PC has a card. Let the watcher see the second PC in the client list.
  await page.waitForResponse('**/api/clients');
  await page.waitForResponse('**/api/clients');
  await expect(status).toHaveText('Waiting for the game to open.');

  agent.gameState = 'open';
  await expect(status).toHaveText('The game is open.', { timeout: 10_000 });
  await expect(retry).toBeEnabled();
  // the game being open is not enough: the export waits for the user
  expect(agent.sent).toEqual(['run']);

  await retry.click();
  await expect(dialog.getByRole('button', { name: 'Exporting...' })).toBeDisabled();
  await expect(status).toHaveText('No Warp history found.', { timeout: 10_000 });
  await expect(dialog.getByRole('listitem').first()).toHaveText('Reopen your Warp history in the game and wait for it to load.');

  agent.result = { running: false, ok: true, url: URL_FOUND, output: '', error: '', hint: '', recognized: false };
  await retry.click();
  const popup = page.getByRole('dialog', { name: 'Warp history', exact: true });
  await expect(popup.getByRole('textbox')).toHaveValue(URL_FOUND, { timeout: 10_000 });
  await expect(dialog).toHaveCount(0);
  expect(agent.sent).toEqual(['run', 'export_gacha', 'gacha_result', 'export_gacha', 'gacha_result']);
  expect(new Set(agent.targets).size).toBe(1);
  expect(agent.targets).not.toContain(OTHER_PC);
});

test('closing the dialog while the game launches stops watching it', async ({ page }) => {
  const agent: Agent = { sent: [], accounts: [MAIN], result: {} };
  await open(page, agent, 'closed');
  await exportButton(page).click();
  await launchDialog(page).getByRole('button', { name: 'Launch', exact: true }).click();
  await expect(launchDialog(page).getByRole('status')).toHaveText('Waiting for the game to open.');
  await launchDialog(page).locator('.modal-foot').getByRole('button', { name: 'Close' }).click();
  await expect(launchDialog(page)).toHaveCount(0);
  agent.gameState = 'open';
  // longer than the 2 s between checks
  await page.waitForTimeout(3000);
  await expect(launchDialog(page)).toHaveCount(0);
  expect(agent.sent).toEqual(['run']);
});
