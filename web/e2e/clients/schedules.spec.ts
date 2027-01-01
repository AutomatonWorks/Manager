import { expect, test, type Locator, type Page, type Route } from '../test';

// Schedules and Wake-on-LAN with real clicks: the Schedules tab, the schedule dialog, Disable / delete, the MAC set
// from the hostname and Wake PC. The manager runs standalone with no automatons, so the automaton and the PC's
// online state are invented by page.route; the schedules and the MAC go to the real manager. The wake itself is
// answered by page.route too: a test never sends a magic packet.

const MAC = 'AA:BB:CC:00:11:22';

const MANIFEST = {
  app: 'Test-Automaton',
  appVersion: '1.2.3',
  commonsVersion: '4.5.6',
  launchModes: [{ key: 'dailies', label: 'Do dailies', needsStage: false, endsInGame: false }],
  macros: [{ id: 'claim_mail', label: 'Claim Mail', section: 'Individual macros', needsGui: false, stagePicker: null }],
  remoteOps: ['status', 'launch', 'macro'],
  remoteSettings: {},
};

const AUTOMATON = {
  id: 'Test-Automaton',
  status: { state: 'idle', macro: '', step: '', run: null, lastEnd: null },
  manifest: MANIFEST,
  game: { state: 'closed', exe: 'D:/Games/Test/TestGame.exe', image: 'TestGame.exe' },
  missing: false,
};

interface Scene {
  online: boolean;
  /** offline, the PC answers the manager's ping */
  hostReachable?: boolean;
}

async function openCard(page: Page, scene: Scene): Promise<Locator> {
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    const hostReachable = scene.online ? null : (scene.hostReachable ?? false);
    Object.assign(body.clients[0], { automatons: [AUTOMATON], online: scene.online, hostReachable, run: null, runAge: null });
    await route.fulfill({ response, json: body });
  });
  await page.goto('/');
  const card = page.getByTestId('client-card');
  await expect(card.locator('select.sel-mode')).toBeEnabled({ timeout: 15_000 });
  return card;
}

async function clientId(page: Page): Promise<string> {
  return ((await (await page.request.get('/api/clients')).json()).clients as { clientId: string }[])[0].clientId;
}

// every spec shares the manager: each test leaves no schedule, pick, queue or MAC behind
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
  // a pick or queue save still waiting in the page would land after the reset
  await page.goto('about:blank');
  const id = await clientId(page);
  for (const schedule of (await (await page.request.get('/api/schedules')).json()).schedules as { id: string }[]) {
    await page.request.delete(`/api/schedules/${schedule.id}`);
  }
  await page.request.put(`/api/dashboard_state/${id}`, { data: { selection: {}, queue: [] } });
  await page.request.put(`/api/clients/${id}/wol_mac`, { data: { mac: '' } });
});

test('the current pick is scheduled from the Schedules tab, then disabled and deleted', async ({ page }) => {
  const card = await openCard(page, { online: true });
  await card.getByRole('tab', { name: 'Schedules' }).click();
  const pane = card.getByTestId('client-schedules');
  await expect(pane).toHaveText('Nothing scheduled.');
  await expect(card.getByRole('button', { name: 'Schedule queue' })).toBeDisabled();

  await card.getByRole('tab', { name: 'Run', exact: true }).click();
  await card.locator('select.sel-mode').selectOption({ label: 'Do dailies' });
  await card.getByRole('tab', { name: 'Schedules' }).click();
  await card.getByRole('button', { name: 'Schedule run' }).click();

  const modal = page.locator('#schedModal');
  await expect(modal.getByRole('heading')).toHaveText(/^Schedule: /);
  await expect(modal.getByTestId('queue-row')).toHaveCount(1);
  await expect(modal.getByLabel('Time', { exact: true })).toHaveValue('05:00');
  await expect(modal.getByLabel('Time', { exact: true })).toHaveAccessibleDescription('Manager clock');
  await expect(modal.getByRole('group', { name: 'What runs' }).getByTestId('queue-row')).toHaveCount(1);
  const everyDay = modal.getByRole('button', { name: 'Every day' });
  await expect(everyDay).toHaveAttribute('aria-pressed', 'true');
  for (const day of ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']) {
    await modal.getByRole('button', { name: day, exact: true }).press('Space');
  }
  await expect(everyDay).toHaveAttribute('aria-pressed', 'true');
  await everyDay.click();
  await expect(modal.locator('#schedModalDays [aria-pressed="true"]')).toHaveCount(0);
  await modal.locator('#schedModalAt').fill('06:30');
  await modal.locator('.daychip', { hasText: 'Mon' }).click();
  await modal.locator('.daychip', { hasText: 'Fri' }).click();
  await expect(modal.locator('.daychip.on')).toHaveCount(2);
  await expect(everyDay).toHaveAttribute('aria-pressed', 'false');
  await modal.getByRole('button', { name: 'Schedule', exact: true }).click();
  await expect(modal).toBeHidden();

  const stored = (await (await page.request.get('/api/schedules')).json()).schedules;
  expect(stored).toMatchObject([{ at: '06:30', days: [0, 4], wake: true, enabled: true,
    steps: [{ automaton: 'Test-Automaton', mode: 'dailies', onFinish: 'none' }] }]);
  const row = pane.getByTestId('schedule-row');
  await expect(pane.locator('.queue-head .qs-txt')).toHaveText(['Time', 'Days', 'Run']);
  await expect(row.locator('.qs-time')).toHaveText('06:30');
  await expect(row.locator('.qs-days')).toHaveText('Mon Fri');
  await expect(row.locator('.qs-run')).toHaveText('Test-Automaton - wake first');
  await expect(card.getByRole('tab', { name: /Schedules/ })).toContainText('1');
  await expect(card.locator('.auto-badges .tag')).toHaveAttribute('data-tip', /next .+ \(manager clock\)/);

  const enabled = row.getByRole('checkbox');
  await expect(enabled).toBeChecked();
  await row.locator('.switch').click();
  await expect(row).toHaveClass(/off/);
  await expect(enabled).not.toBeChecked();
  await row.locator('.switch').click();
  await expect(row).not.toHaveClass(/off/);
  await expect(enabled).toBeChecked();
  await row.getByRole('button', { name: 'Delete this schedule' }).click();
  await page.locator('#confirmModal').getByRole('button', { name: 'Delete schedule' }).click();
  await expect(pane).toHaveText('Nothing scheduled.');
});

/** One invented schedule on the card's Schedules tab; nothing about it reaches the manager. */
async function openInventedSchedule(page: Page, pcName: string, answer: { status: number; json: object }) {
  const card = await openCard(page, { online: true });
  const id = await clientId(page);
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    Object.assign(body.clients[0], { name: pcName, automatons: [AUTOMATON], online: true, run: null, runAge: null });
    await route.fulfill({ response, json: body });
  });
  const deleted: string[] = [];
  const steps = [{ automaton: 'Test-Automaton', accountName: 'Main', mode: 'dailies', onFinish: 'none' }];
  const schedule = { id: 'invented', clientId: id, steps, at: '06:30', days: [0, 4], wake: true, enabled: true };
  await page.route('**/api/schedules', async (route: Route) => {
    const gone = (deleted.length > 0) && (answer.status === 200);
    await route.fulfill({ json: { schedules: gone ? [] : [schedule], now: '2026-01-01T00:00:00' } });
  });
  await page.route('**/api/schedules/*', async (route: Route) => {
    deleted.push(`${route.request().method()} ${new URL(route.request().url()).pathname}`);
    await route.fulfill(answer);
  });
  await page.reload();
  await card.getByRole('tab', { name: /Schedules/ }).click();
  const row = card.getByTestId('schedule-row');
  await expect(row).toHaveCount(1);
  return { id, row, deleted, dialog: page.getByRole('dialog', { name: 'Delete this schedule?' }) };
}

test('deleting a schedule asks first, and Cancel, Escape and X keep it', async ({ page }) => {
  const { row, deleted, dialog } = await openInventedSchedule(page, 'Test PC', { status: 200, json: { ok: true } });
  const remove = row.getByRole('button', { name: 'Delete this schedule' });
  const cancel = dialog.getByRole('button', { name: 'Cancel' });
  const ways = [() => cancel.click(), () => page.keyboard.press('Escape'), () => dialog.getByRole('button', { name: 'Close' }).click()];
  for (const leave of ways) {
    await remove.click();
    await expect(dialog.locator('.confirm-desc')).toHaveText('Test PC\n06:30, Mon Fri\nTest-Automaton (Main) - wake first');
    await expect(cancel).toBeFocused();
    await expect(cancel).toHaveCSS('border-top-width', '1px');
    await expect(dialog.getByRole('button', { name: 'Delete schedule' })).toHaveClass(/danger-solid/);
    await leave();
    await expect(dialog).toHaveCount(0);
    await expect(row).toHaveCount(1);
  }
  expect(deleted).toEqual([]);

  await remove.click();
  await dialog.getByRole('button', { name: 'Delete schedule' }).click();
  await expect(row).toHaveCount(0);
  expect(deleted).toEqual(['DELETE /api/schedules/invented']);
});

test('a PC without a name is asked about by its ID, and a failed delete keeps the schedule', async ({ page }) => {
  const { id, row, dialog } = await openInventedSchedule(page, '', { status: 500, json: { detail: 'the disk is full' } });
  await row.getByRole('button', { name: 'Delete this schedule' }).click();
  await expect(dialog.locator('.confirm-desc')).toContainText(id);
  await dialog.getByRole('button', { name: 'Delete schedule' }).click();
  const problem = page.getByRole('dialog', { name: "Couldn't delete the schedule" });
  await expect(problem).toContainText('the disk is full');
  await problem.getByRole('button', { name: 'OK' }).click();
  await expect(row).toHaveCount(1);
});

test('a macro is Run-only: Schedule run is greyed out and says why', async ({ page }) => {
  const card = await openCard(page, { online: true });
  // the game is closed, so the picker offers launch modes; a saved macro pick is put in place through the manager
  await page.request.put(`/api/dashboard_state/${await clientId(page)}`, {
    data: { selection: { automaton: 'Test-Automaton', mode: 'macro:claim_mail', onFinish: 'none' } },
  });
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    const open = { ...AUTOMATON, game: { ...AUTOMATON.game, state: 'open' } };
    Object.assign(body.clients[0], { automatons: [open], online: true, run: null, runAge: null });
    await route.fulfill({ response, json: body });
  });
  await page.reload();
  await card.getByRole('tab', { name: 'Schedules' }).click();
  const scheduleRun = card.getByRole('button', { name: 'Schedule run' });
  await expect(scheduleRun).toBeDisabled({ timeout: 15_000 });
  await expect(scheduleRun).toHaveAttribute('title', 'Macros need the game already open, so they can only be run now');
});

test('a save that fails says why in the dialog and keeps the draft for a retry', async ({ page }) => {
  const card = await openCard(page, { online: true });
  await card.locator('select.sel-mode').selectOption({ label: 'Do dailies' });
  await card.getByRole('tab', { name: 'Schedules' }).click();
  await card.getByRole('button', { name: 'Schedule run' }).click();
  let failing = true;
  await page.route('**/api/schedules', async (route: Route) => {
    if (failing && (route.request().method() === 'POST')) {
      await route.fulfill({ status: 400, json: { detail: 'the schedule was refused' } });
    } else {
      await route.fallback();
    }
  });

  const modal = page.locator('#schedModal');
  await modal.getByLabel('Time', { exact: true }).fill('07:45');
  await modal.getByRole('button', { name: 'Tue', exact: true }).click();
  await modal.locator('.sched-wake .switch').click();
  await modal.getByRole('button', { name: 'Schedule', exact: true }).click();
  await expect(modal.getByRole('alert')).toHaveText("Couldn't save the schedule: the schedule was refused");
  await expect(page.locator('#confirmModal')).toBeHidden();
  await expect(modal.getByLabel('Time', { exact: true })).toHaveValue('07:45');
  await expect(modal.getByRole('button', { name: 'Tue', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await expect(modal.getByRole('checkbox', { name: 'Wake the PC first' })).not.toBeChecked();
  await expect(modal.getByTestId('queue-row')).toHaveCount(1);

  failing = false;
  await modal.getByRole('button', { name: 'Schedule', exact: true }).click();
  await expect(modal).toBeHidden();
  const stored = (await (await page.request.get('/api/schedules')).json()).schedules;
  expect(stored).toMatchObject([{ at: '07:45', days: [1], wake: false }]);
});

test('the schedule dialog keeps its days and wake switch on one line at 320px', async ({ page }) => {
  const card = await openCard(page, { online: true });
  await card.locator('select.sel-mode').selectOption({ label: 'Do dailies' });
  await card.getByRole('tab', { name: 'Schedules' }).click();
  await card.getByRole('button', { name: 'Schedule run' }).click();
  await page.setViewportSize({ width: 320, height: 700 });

  const modal = page.locator('#schedModal');
  const boxes = await modal.locator('#schedModalDays button').evaluateAll((buttons) =>
    buttons.map((button) => {
      const box = button.getBoundingClientRect();
      return { top: box.top, width: Math.round(box.width), height: box.height, clipped: button.scrollWidth > button.clientWidth };
    }),
  );
  expect(boxes).toHaveLength(7);
  expect(new Set(boxes.map((box) => box.top)).size).toBe(1);
  expect(new Set(boxes.map((box) => box.width)).size).toBe(1);
  expect(boxes.every((box) => (box.height === 36) && !box.clipped)).toBe(true);

  const text = (await modal.getByText('Use Wake-on-LAN if the PC is offline.').boundingBox())!;
  const toggle = (await modal.locator('.sched-wake .switch').boundingBox())!;
  expect(toggle.x).toBeGreaterThan(text.x + text.width - 1);
});

test('the staged queue is scheduled as one run, with no wake', async ({ page }) => {
  const card = await openCard(page, { online: false });
  await card.locator('select.sel-mode').selectOption({ label: 'Do dailies' });
  await card.getByRole('button', { name: '+ Queue' }).click();
  await card.getByRole('tab', { name: 'Run', exact: true }).click();
  await card.getByRole('button', { name: '+ Queue' }).click();
  await card.getByRole('tab', { name: /Schedules/ }).click();
  await card.getByRole('button', { name: 'Schedule queue' }).click();

  const modal = page.locator('#schedModal');
  await expect(modal.getByTestId('queue-row')).toHaveCount(2);
  // the switch's checkbox is visually hidden, so the click goes to its track
  await modal.locator('.sched-wake .switch').click();
  await expect(modal.getByRole('checkbox', { name: 'Wake the PC first' })).not.toBeChecked();
  await modal.getByRole('button', { name: 'Schedule', exact: true }).click();
  await expect(card.getByTestId('schedule-row').locator('.qs-days')).toHaveText('Every day');
  await expect(card.getByTestId('schedule-row').locator('.qs-run')).toHaveText('2 steps');
  const stored = (await (await page.request.get('/api/schedules')).json()).schedules;
  expect(stored).toMatchObject([{ at: '05:00', days: [], wake: false }]);
  expect(stored[0].steps).toHaveLength(2);
});

test('the MAC button sets the MAC, and Wake PC wakes an offline PC and watches it come back', async ({ page }) => {
  const scene: Scene = { online: false };
  const card = await openCard(page, scene);
  // the standalone agent reports a MAC of its own, so Wake PC is there before one is set
  await card.getByRole('button', { name: 'Wake-on-LAN MAC' }).click();
  const input = page.locator('#inputModal');
  await expect(input.getByRole('heading')).toHaveText('Wake-on-LAN');
  await input.locator('input').fill('aa-bb-cc-00-11-22');
  await expect(input.locator('input')).toHaveValue(MAC);
  await input.getByRole('button', { name: 'Save' }).click();
  const wakeButton = card.getByRole('button', { name: 'Wake PC' });
  await expect(wakeButton).toHaveAttribute('title', `Send a WoL magic packet to ${MAC}`);

  let woken = false;
  await page.route('**/api/clients/*/wake', async (route: Route) => {
    woken = true;
    await route.fulfill({ json: { ok: true, mac: MAC } });
  });
  await wakeButton.click();
  const dialog = page.locator('#confirmModal');
  await expect(dialog.getByRole('heading')).toHaveText(/^Waking /);
  await expect(dialog.locator('.spinner')).toBeVisible();
  await expect(dialog.getByRole('button', { name: 'OK' })).toHaveCount(0);
  await expect(dialog.locator('.confirm-desc')).toHaveText('Waiting for PC');
  await expect(dialog.locator('.confirm-timing span')).toHaveText('Elapsed');
  await expect(dialog.locator('.confirm-timing strong')).toHaveText(/^\d\dm \d\ds$/);
  // the PC answers the ping before its agent connects: on and booting
  scene.hostReachable = true;
  await expect(dialog.locator('.confirm-desc')).toHaveText('Waiting for client', { timeout: 10_000 });
  scene.online = true;
  await expect(dialog.getByRole('heading')).toHaveText(/ is up$/, { timeout: 10_000 });
  await expect(dialog.locator('.confirm-timing span')).toHaveText('Woke in');
  await expect(dialog.locator('.confirm-mac')).toHaveCount(0);
  expect(woken).toBe(true);
  await dialog.getByRole('button', { name: 'OK' }).click();
  await expect(wakeButton).toHaveCount(0);
});

test('a PC that is on without its agent says so, with no Wake PC', async ({ page }) => {
  const card = await openCard(page, { online: false, hostReachable: true });
  await expect(card.locator('.state-pill')).toHaveText('PC on - client not running');
  await expect(card.locator('.state-pill')).toHaveClass(/pc-on/);
  await expect(card.getByRole('button', { name: 'Wake PC' })).toHaveCount(0);
});

test('a wake that fails says why in the same dialog', async ({ page }) => {
  const card = await openCard(page, { online: false });
  const name = await card.locator('.hostname').textContent();
  await page.route('**/api/clients/*/wake', (route: Route) =>
    route.fulfill({ status: 400, json: { detail: 'no MAC known for this client (set wolMacs, or has it connected?)' } }),
  );
  await card.getByRole('button', { name: 'Wake PC' }).click();
  const dialog = page.locator('#confirmModal');
  await expect(dialog.getByRole('heading')).toHaveText(`Couldn't wake ${name}`);
  await expect(dialog.locator('.confirm-desc')).toHaveText('no MAC known for this client (set wolMacs, or has it connected?)');
  await expect(dialog.getByRole('button', { name: 'OK' })).toBeVisible();
});
