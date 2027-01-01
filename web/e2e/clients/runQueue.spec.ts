import { expect, test, type Locator, type Page, type Route } from '../test';

// The run engine's side of the dashboard with real CDP clicks: game presence, Start missing automaton, Close game,
// the End action, the staged queue (kept on the manager), Stop, the run log and the run facts. The manager runs standalone with
// no automatons, so the automaton, its game and the run state are invented by page.route; the staged queue and the
// picks go to the real manager.

function queueSaved(page: Page, disabled: boolean, waiting = false) {
  return page.waitForResponse((response) => {
    const request = response.request();
    if (!response.url().includes('/api/dashboard_state/') || (request.method() !== 'PUT')) {
      return false;
    }
    const { queue } = request.postDataJSON() as { queue: { disabled?: boolean; waitForUser?: boolean }[] };
    return (queue.length === 2) && (Boolean(queue[0].disabled) === disabled) && (Boolean(queue[0].waitForUser) === waiting);
  });
}

interface Command {
  action: string;
  data: Record<string, unknown>;
}

const MANIFEST = {
  app: 'Test-Automaton',
  appVersion: '1.2.3',
  commonsVersion: '4.5.6',
  launchModes: [
    { key: 'launch_menu', label: 'Launch menu', needsStage: false, endsInGame: true },
    { key: 'open_game', label: 'Open the game', needsStage: false, endsInGame: true },
    { key: 'dailies', label: 'Do dailies', needsStage: false, endsInGame: false },
  ],
  macros: [{ id: 'claim_mail', label: 'Claim Mail', section: 'Individual macros', needsGui: false, stagePicker: null }],
  remoteOps: ['status', 'launch', 'macro', 'queueWait'],
  remoteSettings: {},
};

function automaton(state: 'open' | 'stuck' | 'closed', missing: boolean): Record<string, unknown> {
  return {
    id: 'Test-Automaton',
    status: missing ? { state: 'closed' } : { state: 'idle', macro: '', step: '', run: null, lastEnd: null },
    manifest: MANIFEST,
    game: { state, exe: 'D:/Games/Test/TestGame.exe', image: 'TestGame.exe' },
    missing,
  };
}

interface Scene {
  automatons: Record<string, unknown>[];
  run: Record<string, unknown> | null;
  runAge: number | null;
}

async function withScene(page: Page, scene: Scene, commands: Command[]): Promise<void> {
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    Object.assign(body.clients[0], { automatons: scene.automatons, run: scene.run, runAge: scene.runAge });
    await route.fulfill({ response, json: body });
  });
  await page.route('**/api/clients/*/command', async (route: Route) => {
    const request = route.request().postDataJSON() as Command;
    // hovering the card reads the automaton's accounts ahead of the Run click; only what the card sends is recorded
    if (request.action !== 'settings') {
      commands.push(request);
    }
    await route.fulfill({ json: { ok: true, result: { ok: true, accepted: request.action } } });
  });
}

async function openCard(page: Page, scene: Scene, commands: Command[]): Promise<Locator> {
  await withScene(page, scene, commands);
  await page.goto('/');
  const card = page.getByTestId('client-card');
  await expect(card.locator('select.sel-mode')).toBeEnabled({ timeout: 15_000 });
  return card;
}

// the picks and the queue live on the manager and every spec shares it: each test leaves them empty
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
  // a queue save still waiting in the page would land after the reset
  await page.goto('about:blank');
  const clients = (await (await page.request.get('/api/clients')).json()).clients as { clientId: string }[];
  for (const client of clients) {
    await page.request.put(`/api/dashboard_state/${client.clientId}`, { data: { selection: {}, queue: [] } });
  }
});

test('a game open without its automaton lights the badge and offers to start it', async ({ page }) => {
  const commands: Command[] = [];
  const card = await openCard(page, { automatons: [automaton('open', true)], run: null, runAge: null }, commands);

  await expect(card.locator('.auto-badges .tag.open')).toHaveText('Test');
  await expect(card.locator('.auto-badges .tag.open')).toHaveAttribute('data-tip', /Game open\nD:\/Games\/Test\/TestGame\.exe/);
  await expect(card.locator('.tag.no-auto')).toHaveText('Test-Automaton not running');
  // the game is open: the picker offers the macros
  await expect(card.getByText('Macro', { exact: true })).toBeVisible();
  await expect(card.locator('select.sel-mode option', { hasText: 'Do dailies' })).toHaveCount(0);

  await card.getByRole('button', { name: 'Start missing automaton' }).click();
  await expect.poll(() => commands.map((command) => command.action)).toEqual(['start_automaton']);
  expect(commands[0].data).toEqual({ automaton: 'Test-Automaton' });
});

test('Close game asks first, and a stuck game is killed from its badge', async ({ page }) => {
  const commands: Command[] = [];
  const card = await openCard(page, { automatons: [automaton('stuck', false)], run: null, runAge: null }, commands);

  const close = card.getByRole('button', { name: 'Close game' });
  await expect(close).toHaveAttribute('title', "Kill Test-Automaton's stuck process");
  await card.locator('.auto-badges .tag.stuck').click();
  const dialog = page.getByRole('dialog', { name: 'Are you sure?' });
  await expect(dialog).toContainText("Kill Test-Automaton's stuck process on");
  await dialog.getByRole('button', { name: 'Cancel' }).click();
  expect(commands).toEqual([]);

  await close.click();
  await dialog.getByRole('button', { name: 'Kill process' }).click();
  await expect.poll(() => commands).toEqual([{ action: 'close_game', data: { automaton: 'Test-Automaton' } }]);
});

test('a run carries its End action, and closing the game afterwards asks first', async ({ page }) => {
  const commands: Command[] = [];
  const card = await openCard(page, { automatons: [automaton('closed', false)], run: null, runAge: null }, commands);

  // the game is closed: launch modes only, never the launch menu
  await expect(card.getByText('Launch mode', { exact: true })).toBeVisible();
  await expect(card.locator('select.sel-mode option', { hasText: 'Claim Mail' })).toHaveCount(0);
  await card.locator('select.sel-mode').selectOption({ label: 'Open the game' });
  // a mode that ends in the game leaves it alone: Close game is not on offer
  await expect(card.locator('select.sel-finish option', { hasText: 'Close game' })).toHaveCount(0);
  await card.locator('select.sel-mode').selectOption({ label: 'Do dailies' });
  await card.locator('select.sel-finish').selectOption({ label: 'Close game' });
  await card.getByRole('button', { name: 'Run', exact: true }).click();

  const dialog = page.getByRole('dialog', { name: 'Are you sure?' });
  await expect(dialog).toContainText('When this finishes it will close the game on');
  await dialog.getByRole('button', { name: 'Run anyway' }).click();
  await expect.poll(() => commands).toEqual([{ action: 'run', data: { steps: [{ automaton: 'Test-Automaton', mode: 'dailies', onFinish: 'close' }] } }]);
});

test('steps are staged with + Queue, kept on the manager, edited in place and run as one queue', async ({ page }) => {
  const commands: Command[] = [];
  const card = await openCard(page, { automatons: [automaton('closed', false)], run: null, runAge: null }, commands);

  await card.locator('select.sel-mode').selectOption({ label: 'Do dailies' });
  await card.getByRole('button', { name: '+ Queue' }).click();
  // the first step shows the Queue tab
  const queue = card.getByTestId('client-queue');
  await expect(queue).toBeVisible();
  await card.getByRole('tab', { name: 'Run', exact: true }).click();
  await card.locator('select.sel-mode').selectOption({ label: 'Open the game' });
  const saved = queueSaved(page, false);
  await card.getByRole('button', { name: '+ Queue' }).click();
  await expect(card.getByRole('tab', { name: /Queue/ })).toContainText('2');

  // the queue is the manager's: a reload keeps it
  expect((await saved).ok()).toBe(true);
  await page.reload();
  await card.getByRole('tab', { name: /Queue/ }).click();
  await expect(queue.getByTestId('queue-row')).toHaveCount(2);

  // two steps of one game share the end action, picked on the last of them
  await queue.getByTestId('queue-row').nth(1).locator('.qs-finish').click();
  await queue.locator('select.qs-sel').selectOption({ label: 'Minimize' });
  await expect(queue.getByTestId('queue-row').nth(1).locator('.qs-finish')).toHaveText('Minimize');
  await queue.getByRole('button', { name: 'Step 2. Drag, or Alt with the arrow keys, to reorder' }).press('Alt+ArrowUp');
  await expect(queue.getByTestId('queue-row').first().locator('.qs-mode')).toContainText('Open the game');

  const transition = queue.getByTestId('queue-row').first().locator('.qs-finish');
  await expect(transition).toHaveText('Continue');
  await transition.click();
  const waitSaved = queueSaved(page, false, true);
  await transition.locator('select').selectOption({ label: 'Wait for user' });
  expect((await waitSaved).ok()).toBe(true);
  await page.reload();
  await card.getByRole('tab', { name: /Queue/ }).click();
  await expect(transition).toHaveText('Wait for user');

  await queue.getByRole('button', { name: 'Run queue (2)' }).click();
  await expect.poll(() => commands.map((command) => command.action)).toEqual(['run']);
  expect(commands[0].data).toEqual({
    steps: [
      { automaton: 'Test-Automaton', mode: 'open_game', onFinish: 'none', waitForUser: true },
      { automaton: 'Test-Automaton', mode: 'dailies', onFinish: 'minimize' },
    ],
  });

  await queue.getByRole('button', { name: 'Clear' }).click();
  await expect(queue).toContainText('Nothing queued. Stage runs with + Queue.');
});

test('a saved preset loads into an empty queue and asks before replacing staged steps', async ({ page }) => {
  const commands: Command[] = [];
  const card = await openCard(page, { automatons: [automaton('closed', false)], run: null, runAge: null }, commands);
  await card.locator('select.sel-mode').selectOption({ label: 'Do dailies' });
  await card.getByRole('button', { name: '+ Queue' }).click();
  const queue = card.getByTestId('client-queue');
  const presets = queue.getByRole('button', { name: 'Presets' });
  const dialog = page.getByRole('dialog', { name: 'Queue presets' });
  await presets.click();
  await expect(dialog.locator('.host')).toHaveText(/\S/);
  await expect(dialog.getByText('1 step', { exact: true })).toBeVisible();
  await dialog.getByLabel('Save current queue').fill('Evening');
  await dialog.getByRole('button', { name: 'Save' }).click();
  const load = dialog.getByRole('button', { name: 'Load Evening' });
  await expect(load).toBeVisible();
  await page.keyboard.press('Escape');
  await queue.getByRole('button', { name: 'Clear' }).click();
  await presets.click();
  await load.click();
  await expect(queue.locator('.qs-mode').last()).toContainText('Do dailies');
  await card.getByRole('tab', { name: 'Run', exact: true }).click();
  await card.locator('select.sel-mode').selectOption({ label: 'Open the game' });
  await card.getByRole('button', { name: '+ Queue' }).click();
  await card.getByRole('tab', { name: /Queue/ }).click();
  await presets.click();
  await expect(dialog.getByText('2 steps', { exact: true })).toBeVisible();
  await load.click();
  await expect(dialog.getByRole('listitem')).toHaveText([/1\s*Test\s*Do dailies/]);
  await dialog.getByRole('button', { name: 'Cancel' }).click();
  await page.keyboard.press('Escape');
  await expect(queue.getByTestId('queue-row')).toHaveCount(2);
  await presets.click();
  await load.click();
  await dialog.getByRole('button', { name: 'Load queue' }).click();
  await expect(queue.getByTestId('queue-row')).toHaveCount(1);
  await presets.click();
  const remove = dialog.getByRole('button', { name: 'Delete Evening' });
  await expect(remove).toHaveText('\u00d7');
  await remove.click();
  await dialog.getByRole('button', { name: 'Delete preset' }).click();
  await expect(dialog.getByLabel('Save current queue')).toBeVisible();
  await expect(load).toHaveCount(0);
  expect(commands).toEqual([]);
});

test('queue dividers share the available width after dragging and fitting', async ({ page }) => {
  const card = await openCard(page, { automatons: [automaton('closed', false)], run: null, runAge: null }, []);
  await card.locator('select.sel-mode').selectOption({ label: 'Do dailies' });
  await card.getByRole('button', { name: '+ Queue' }).click();
  const queue = card.getByTestId('client-queue');
  await expect(queue).toBeVisible();
  const fits = () => queue.evaluate((grid) => grid.parentElement!.scrollWidth <= grid.parentElement!.clientWidth);
  const game = queue.locator('.queue-head .qs-auto');
  const divider = game.locator('.divider');
  await divider.dblclick();
  const initial = await game.evaluate((cell) => cell.clientWidth);
  const grip = (await divider.boundingBox())!;
  await page.mouse.move(grip.x + 4, grip.y + 4);
  await page.mouse.down();
  await page.mouse.move(grip.x + 900, grip.y + 4);
  await page.mouse.up();
  expect(await game.evaluate((cell) => cell.clientWidth)).toBeGreaterThan(initial);
  expect(await fits()).toBe(true);
  await divider.dblclick();
  expect(await game.evaluate((cell) => cell.clientWidth)).toBeLessThanOrEqual(initial + 1);
  expect(await fits()).toBe(true);
});

test('dragging a step by its number moves it there while the others make room, and the manager keeps the order', async ({ page }) => {
  const commands: Command[] = [];
  const card = await openCard(page, { automatons: [automaton('closed', false)], run: null, runAge: null }, commands);
  for (const label of ['Do dailies', 'Open the game', 'Open the game']) {
    await card.getByRole('tab', { name: 'Run', exact: true }).click();
    await card.locator('select.sel-mode').selectOption({ label });
    await card.getByRole('button', { name: '+ Queue' }).click();
  }
  await card.getByRole('tab', { name: /Queue/ }).click();
  const rows = card.getByTestId('queue-row');
  const modes = rows.locator('.qs-mode');
  await expect(modes).toContainText(['Do dailies', 'Open the game', 'Open the game']);

  // the rows are still opening, and one measured halfway is short and out of place
  await rows.evaluateAll((items) => Promise.all(items.flatMap((item) => item.getAnimations()).map((animation) => animation.finished)));
  const grip = (await rows.first().locator('.qs-num').boundingBox())!;
  const last = (await rows.last().boundingBox())!;
  await page.mouse.move(grip.x + (grip.width / 2), grip.y + (grip.height / 2));
  await page.mouse.down();
  await page.mouse.move(grip.x + (grip.width / 2), last.y + (last.height / 2), { steps: 8 });
  await expect(rows.first()).toHaveClass(/dragging/);
  // the other steps have moved up into the space it left
  await expect.poll(async () => Math.round((await rows.last().boundingBox())!.y)).toBeLessThan(Math.round(last.y));
  await page.mouse.up();

  await expect(modes).toContainText(['Open the game', 'Open the game', 'Do dailies']);
  await expect(rows.locator('.queue-num')).toHaveText(['1', '2', '3']);
  await expect(card.locator('.making-room, .dragging')).toHaveCount(0);
  await page.waitForTimeout(600);
  await page.reload();
  await card.getByRole('tab', { name: /Queue/ }).click();
  await expect(modes).toContainText(['Open the game', 'Open the game', 'Do dailies']);

  await rows.nth(1).getByRole('button', { name: 'Remove from the queue' }).click();
  await expect(modes).toHaveCount(2);
  await expect(modes).toContainText(['Open the game', 'Do dailies']);
});

test('a step switched off keeps its place and is left out of the run and of a schedule', async ({ page }) => {
  const commands: Command[] = [];
  const card = await openCard(page, { automatons: [automaton('closed', false)], run: null, runAge: null }, commands);
  for (const label of ['Do dailies', 'Open the game']) {
    await card.getByRole('tab', { name: 'Run', exact: true }).click();
    await card.locator('select.sel-mode').selectOption({ label });
    await card.getByRole('button', { name: '+ Queue' }).click();
  }
  await card.getByRole('tab', { name: /Queue/ }).click();
  const rows = card.getByTestId('queue-row');
  const saved = queueSaved(page, true);
  await rows.first().locator('.switch').click();
  await expect(rows).toHaveCount(2);
  await expect(rows.locator('.queue-num')).toHaveText(['-', '1']);
  await expect(card.getByRole('tab', { name: /Queue/ })).toContainText('1/2');

  // the switch is the manager's, like the rest of the queue
  expect((await saved).ok()).toBe(true);
  await page.reload();
  await card.getByRole('tab', { name: /Queue/ }).click();
  await expect(rows.first().getByRole('checkbox')).not.toBeChecked();
  await card.getByRole('button', { name: 'Run queue (1)' }).click();
  await expect.poll(() => commands).toEqual([{ action: 'run', data: { steps: [{ automaton: 'Test-Automaton', mode: 'open_game', onFinish: 'none' }] } }]);

  await card.getByRole('tab', { name: /Schedules/ }).click();
  await card.getByRole('button', { name: 'Schedule queue' }).click();
  await expect(page.locator('#schedModal').getByTestId('queue-row')).toHaveCount(1);
  await page.keyboard.press('Escape');

  await card.getByRole('tab', { name: /Queue/ }).click();
  await rows.nth(1).locator('.switch').click();
  await expect(card.getByRole('button', { name: 'Run queue (0)' })).toBeDisabled();
  await expect(card.getByTestId('client-queue')).toContainText('Every step is off');
});

test('Log keeps the last entries during an outage and recovers on the next poll', async ({ page }) => {
  const commands: Command[] = [];
  const scene: Scene = { automatons: [automaton('open', false)], run: { state: 'running', automaton: 'Test-Automaton', step: 1, total: 1 }, runAge: 5 };
  const card = await openCard(page, scene, commands);
  const at = new Date(2026, 0, 1, 9, 5, 3).getTime() / 1000;
  let reply: Record<string, unknown> | null = {
    ok: true,
    running: true,
    lines: [
      { t: at, level: 'INFO', msg: 'Starting run: 1 automaton(s) queued.' },
      { t: at + 60, level: 'WARNING', msg: 'Stop requested; finishing the current step...' },
    ],
  };
  let releaseLog!: () => void;
  const firstRead = new Promise<void>((resolve) => { releaseLog = resolve; });
  // registered last, so it answers before the scene's route
  await page.route('**/api/clients/*/command', async (route: Route) => {
    if (route.request().postDataJSON().action !== 'get_log') {
      await route.fallback();
      return;
    }
    await firstRead;
    if (reply === null) {
      await route.fulfill({ status: 504, json: { detail: 'client did not respond in time' } });
      return;
    }
    await route.fulfill({ json: { ok: true, result: reply } });
  });

  await card.getByRole('button', { name: 'Log', exact: true }).click();
  const modal = page.getByRole('dialog', { name: /^Run log: / });
  await expect(modal.locator('#logState')).toHaveText('loading');
  releaseLog();
  await expect(modal.locator('#logState')).toHaveText('running');
  await expect(modal.locator('.log-line')).toHaveCount(2);
  await expect(modal.locator('.log-line').first()).toContainText('09:05:03');
  await expect(modal.locator('.log-line.lvl-warning .log-msg')).toHaveText('Stop requested; finishing the current step...');

  reply = null;
  await modal.getByRole('button', { name: 'Refresh the log' }).click();
  await expect(modal.locator('#logState')).toHaveText('unreachable');
  await expect(modal.locator('#logState')).not.toHaveClass(/online/);
  await expect(modal).toContainText("Couldn't read the log:");
  await expect(modal).toContainText('Retrying automatically');
  await expect(modal.locator('.log-line')).toHaveCount(2);

  reply = { ok: false, detail: 'The client sent no reply' };
  await modal.getByRole('button', { name: 'Refresh the log' }).click();
  await expect(modal).toContainText('The client sent no reply');
  await expect(modal.locator('.log-line')).toHaveCount(2);

  reply = { ok: true, running: false, lines: [] };
  await expect(modal).toContainText('Nothing logged yet on this client.', { timeout: 10_000 });
  await expect(modal.locator('.log-failure')).toHaveCount(0);
  await expect(modal.locator('#logState')).toHaveText('idle');
  await modal.getByRole('button', { name: 'Close', exact: true }).click();
  await expect(modal).toHaveCount(0);
});

test('a run in progress shows its step and can be stopped; the last one says how it ended', async ({ page }) => {
  const commands: Command[] = [];
  const scene: Scene = {
    automatons: [automaton('open', false)],
    run: { state: 'running', automaton: 'Test-Automaton', step: 2, total: 3 },
    runAge: 65,
  };
  const card = await openCard(page, scene, commands);

  const facts = card.getByTestId('run-facts');
  await expect(facts).toContainText('Test-Automaton step 2/3');
  await expect(facts.locator('.run-elapsed')).toHaveText(/^1m 0[5-9]s$/);
  await expect(facts.locator('.meter i')).toHaveAttribute('style', /width: 67%/);
  await expect(card.locator('.tag.no-auto')).toHaveCount(0);

  await card.getByRole('button', { name: 'Stop', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Are you sure?' });
  await expect(dialog).toContainText('A fight already going finishes first.');
  await dialog.getByRole('button', { name: 'Stop' }).click();
  await expect.poll(() => commands).toEqual([{ action: 'stop', data: {} }]);
  await expect(card.getByRole('button', { name: 'Stopping...' })).toBeDisabled();

  scene.run = { state: 'idle', outcome: 'halted', reason: 'Test-Automaton: the automaton reported an error (status=error)' };
  scene.runAge = null;
  await page.reload();
  await expect(facts).toContainText('Last run');
  await expect(facts.locator('.run-halted')).toHaveText('halted (Test-Automaton: the automaton reported an error (status=error))');
  await expect(card.getByRole('button', { name: 'Stop', exact: true })).toBeDisabled();
});
