import { expect, test, type Locator, type Page, type Route } from './test';

// The stage modals, end to end with real CDP clicks. The manager runs standalone with no automatons, so the
// automatons here are invented and put into the client list by page.route, like clients.spec.ts does; the
// agent's replies and the stage routes are invented too (the Python tests cover the real ones).

const ZZZ_CATALOG = {
  types: [
    { id: 1, name: 'Area Patrol', stages: [{ id: 1, name: 'Zone A' }] },
    { id: 2, name: 'Basic Material', stages: [{ id: 1, name: 'Alpha' }, { id: 2, name: 'Beta', image: 'Basic-002' }] },
    { id: 6, name: 'Notorious Hunt', stages: [{ id: 1, name: 'Hunt X' }] },
    { id: 7, name: 'Expert Challenge', stages: [{ id: 1, name: 'Trial' }] },
  ],
};

const ZZZ_RULES = [
  { id: 1, unit: 'battery', coffee: 'off', cardsAdjustable: false, presetAllowed: true },
  { id: 2, unit: 'battery', coffee: 'choose', cardsAdjustable: true, presetAllowed: true },
  { id: 6, unit: 'runs', coffee: 'hidden', cardsAdjustable: false, presetAllowed: false },
  { id: 7, unit: 'battery', coffee: 'choose', cardsAdjustable: false, presetAllowed: false },
];

const HSR_CATALOG = {
  types: [{ id: 1, name: 'Calyx', stages: [{ id: 1, name: 'Bud of Memories' }, { id: 2, name: 'Bud of Aether' }] }],
};

const REMOTE_OPS = ['accounts', 'schema', 'read', 'write', 'status', 'launch', 'macro'];

function automaton(id: string, catalog: unknown, macros: unknown[]): Record<string, unknown> {
  return {
    id,
    status: { state: 'idle', macro: '', step: '', run: null, lastEnd: null },
    manifest: {
      app: id,
      appVersion: '1.0.0',
      commonsVersion: '2.0.0',
      launchModes: [
        { key: 'launch_menu', label: 'Launch menu', needsStage: false, endsInGame: true },
        { key: 'preset_dailies', label: 'Do dailies and battery', needsStage: true, endsInGame: false },
      ],
      macros,
      remoteOps: REMOTE_OPS,
      remoteSettings: {
        version: 1,
        groups: [
          {
            title: 'Account',
            fields: [
              { key: 'max_cards_per_run', type: 'number', label: 'Max cards per run', default: 5, min: 1, max: 5 },
              { key: 'PresetStage', type: 'stage', label: 'Preset stage', default: null },
            ],
          },
        ],
        stages: catalog,
      },
    },
  };
}

const ZZZ = automaton('Zed-Automaton', ZZZ_CATALOG, [
  { id: 'claim', label: 'Claim', section: 'Daily', needsGui: false, stagePicker: null },
  { id: 'farm', label: 'Farm mats', section: 'Combat', needsGui: true, stagePicker: 'combat' },
  { id: 'auto', label: 'Dailies and energy', section: 'Combat', needsGui: false, stagePicker: 'interactive' },
  { id: 'watch', label: 'Watch', section: 'Fun', needsGui: true, stagePicker: null },
]);
const HSR = automaton('Rail-Automaton', HSR_CATALOG, [
  { id: 'claim', label: 'Claim', section: 'Daily', needsGui: false, stagePicker: null },
]);

// HSR has macros with a stage picker too, but its own power rules
const STAR_RAIL = automaton('HSR-Automaton', {
  types: [
    { id: 2, name: 'Calyx (Golden)', stages: [{ id: 1, name: 'Bud of Memories', image: 'CalyxGold-001' }, { id: 2, name: 'Bud of Aether' }], quick_farm: true },
    { id: 6, name: 'Echo of War', stages: [{ id: 4, name: 'Borehole Planet' }], preset_allowed: false },
  ],
}, [
  { id: 'energy', label: 'Dailies and power', section: 'Combat', needsGui: true, stagePicker: 'interactive' },
]);

interface Command {
  action: string;
  data: { request?: { op?: string }; steps?: Record<string, unknown>[]; [key: string]: unknown };
}

interface StageBody {
  amount: number;
  [key: string]: unknown;
}

interface Seen {
  commands: Command[];
  previews: StageBody[];
}

function stageReply(url: URL, body: StageBody | null): Record<string, unknown> {
  if (url.pathname.endsWith('/stages')) {
    return {
      types: ZZZ_CATALOG.types.map((type) => ({
        ...type,
        ...ZZZ_RULES.find((rules) => rules.id === type.id),
        stages: type.stages.map((stage) => ({ image: '', ...stage, burnout: false })),
      })),
    };
  }
  if (url.pathname.endsWith('/optimize')) {
    return { applies: true, espresso: true, cards: 3, cardsApply: true, batterySpent: 160, runs: [80, 80] };
  }
  const spent = body === null ? 0 : body.amount - (body.amount % 20);
  return { batterySpent: spent, runs: spent > 0 ? [spent] : [] };
}

function agentReply(request: Command): Record<string, unknown> {
  const op = request.data.request?.op;
  if (op === 'accounts') {
    return { ok: true, accounts: [{ id: '0', name: 'Main' }] };
  }
  if (op === 'read') {
    return { ok: true, values: { max_cards_per_run: 5, PresetStage: { type: 2, stage: 1 } }, pending: false };
  }
  if (op === 'locks') {
    const dailies = { id: 'Dailies', held: true, ignored: false, blocks: true, unlocksAt: null, count: 0, countMax: 0 };
    return { ok: true, locks: [dailies], modes: [], macros: [{ id: 'energy', lock: 'Dailies', blocks: true }] };
  }
  return { ok: true, applied: 'now' };
}

async function withAutomatons(page: Page, seen: Seen, automatons: Record<string, unknown>[]): Promise<void> {
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.clients[0].automatons = automatons;
    await route.fulfill({ response, json: body });
  });
  await page.route('**/api/clients/*/command', async (route: Route) => {
    const request = route.request().postDataJSON();
    seen.commands.push(request);
    await route.fulfill({ json: { ok: true, result: agentReply(request) } });
  });
  await page.route('**/api/clients/*/zzz/**', async (route: Route) => {
    const body = route.request().postDataJSON();
    if (body !== null) {
      seen.previews.push(body);
    }
    await route.fulfill({ json: stageReply(new URL(route.request().url()), body) });
  });
}

function writesAndRuns(seen: Seen): { kind: string; data: Record<string, unknown> }[] {
  return seen.commands
    .filter((command) => (command.action === 'run') || (command.data.request?.op === 'write'))
    .map((command) => (command.action === 'run' ? { kind: 'run', data: command.data.steps?.[0] ?? {} } : { kind: 'write', data: { ...command.data.request } }));
}

// The dashboard keeps polling /api/clients, so a route.fetch can still be in flight when the test ends and
// the closing page rejects it; ignoreErrors drops those callbacks instead of reporting them as failures.
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
  // a queue save still waiting in the page would land after the reset
  await page.goto('about:blank');
  const clients = (await (await page.request.get('/api/clients')).json()).clients as { clientId: string }[];
  for (const client of clients) {
    await page.request.put(`/api/dashboard_state/${client.clientId}`, { data: { selection: {}, queue: [] } });
  }
});

async function openCard(page: Page, seen: Seen, automatons: Record<string, unknown>[]): Promise<Locator> {
  await withAutomatons(page, seen, automatons);
  await page.goto('/');
  const card = page.getByTestId('client-card');
  await expect(card.locator('select.sel-mode')).toBeEnabled({ timeout: 15_000 });
  return card;
}

async function run(card: Locator, label: string): Promise<void> {
  await card.locator('select.sel-mode').selectOption({ label });
  await card.getByRole('button', { name: 'Run', exact: true }).click();
}

test('combat: pick a stage, see the preview, and Run sends the macro with the pick', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  const card = await openCard(page, seen, [ZZZ]);
  const picker = card.locator('select.sel-mode');

  // a needs-GUI macro with a stage picker is offered; one without is not listed
  await expect(picker.locator('option', { hasText: 'Farm mats' })).not.toHaveAttribute('disabled', '');
  await expect(picker.locator('option', { hasText: 'Watch' })).toHaveCount(0);
  await run(card, 'Farm mats');

  const modal = page.getByRole('dialog', { name: /^Farm mats Zed-Automaton / });
  await modal.getByRole('option', { name: 'Basic Material' }).click();
  await expect(modal.locator('.zzz-img-wrap')).toHaveCount(0);
  await modal.getByRole('option', { name: 'Beta' }).click();
  await expect(modal.locator('.zzz-img-wrap img')).toHaveAttribute('src', '/api/zzz/stage-image/Basic-002');
  await expect(modal.getByRole('group', { name: 'Coffee' })).toHaveCount(0);

  await modal.getByLabel('Battery').fill('160');
  await expect(modal.locator('.zzz-preview')).toContainText('Battery spent160');
  await expect(modal.getByRole('button', { name: 'Start combat', exact: true })).toBeEnabled();
  await modal.getByRole('button', { name: 'Start combat', exact: true }).click();

  await expect(modal).toHaveCount(0);
  expect(writesAndRuns(seen)).toEqual([
    {
      kind: 'run',
      data: { automaton: 'Zed-Automaton', macro: 'farm', pick: { typeId: 2, stageId: 2, amount: 160, espresso: 0 }, onFinish: 'none' },
    },
  ]);
  expect(seen.previews.at(-1)).toMatchObject({ flow: 'combat', typeId: 2, stageId: 2, amount: 160 });
});

test('keyboard: each list is one Tab stop and the arrows pick inside it', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  const card = await openCard(page, seen, [ZZZ]);
  await run(card, 'Farm mats');

  const modal = page.getByRole('dialog', { name: /^Farm mats / });
  const option = (name: string) => modal.getByRole('option', { name, exact: true });
  await option('Area Patrol').click();
  await page.keyboard.press('ArrowDown');
  await expect(option('Basic Material')).toHaveAttribute('aria-selected', 'true');
  await expect(option('Basic Material')).toBeFocused();

  await page.keyboard.press('Tab');
  await expect(option('Alpha')).toBeFocused();
  await page.keyboard.press('End');
  await expect(option('Beta')).toHaveAttribute('aria-selected', 'true');
  await expect(option('Beta')).toBeFocused();

  await page.keyboard.press('Shift+Tab');
  await expect(option('Basic Material')).toBeFocused();
});

test('combat: below one battery step the preview says so and the amount still goes out raw', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  const card = await openCard(page, seen, [ZZZ]);
  await run(card, 'Farm mats');

  const modal = page.getByRole('dialog', { name: /^Farm mats / });
  await modal.getByLabel('Battery').fill('7');
  await expect(modal.getByRole('alert')).toHaveText('Not enough battery for a run.');
  await modal.getByRole('button', { name: 'Start combat anyway' }).click();

  await expect(modal).toHaveCount(0);
  expect(writesAndRuns(seen)[0]).toMatchObject({ kind: 'run', data: { pick: { amount: 7 } } });
});

test('interactive: the coffee rides in the pick, and Optimize saves the cards before the run', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  const card = await openCard(page, seen, [ZZZ]);
  await run(card, 'Dailies and energy');

  const modal = page.getByRole('dialog', { name: /^Dailies and energy / });
  await modal.getByRole('option', { name: 'Basic Material' }).click();
  await modal.getByLabel('Battery').fill('160');
  const special = modal.getByRole('button', { name: 'Special +80' });
  const espresso = modal.getByRole('button', { name: 'Espresso +60' });
  await expect(special).toHaveAttribute('aria-pressed', 'true');
  await espresso.click();
  await expect(espresso).toHaveAttribute('aria-pressed', 'true');
  await expect(special).toHaveAttribute('aria-pressed', 'false');
  await special.click();
  await expect(special).toHaveAttribute('aria-pressed', 'true');

  await modal.getByRole('option', { name: 'Area Patrol' }).click();
  await expect(modal.getByText('Special only')).toBeVisible();
  await modal.getByRole('option', { name: 'Notorious Hunt' }).click();
  await expect(modal.getByRole('group', { name: 'Coffee' })).toHaveCount(0);
  await expect(modal.getByRole('button', { name: 'Optimize runs' })).toBeDisabled();
  await expect(modal.getByLabel('Runs')).toBeVisible();

  await modal.getByRole('option', { name: 'Basic Material' }).click();
  await modal.getByRole('button', { name: 'Optimize runs' }).click();
  await expect(espresso).toHaveAttribute('aria-pressed', 'true');
  await modal.getByRole('button', { name: 'Start combat', exact: true }).click();

  await expect(modal).toHaveCount(0);
  const [cards, started] = writesAndRuns(seen);
  expect(cards).toEqual({ kind: 'write', data: { op: 'write', account: '0', values: { max_cards_per_run: 3 }, source: 'dashboard' } });
  expect(started.data.pick).toEqual({ typeId: 2, stageId: 1, amount: 160, espresso: 1 });
});

test('interactive: the Dailies lock keeps the coffee claimed while the client list keeps polling', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  const withLocks = { ...ZZZ, manifest: { ...(ZZZ.manifest as Record<string, unknown>), remoteOps: [...REMOTE_OPS, 'locks'] } };
  await page.clock.install();
  const card = await openCard(page, seen, [withLocks]);
  await run(card, 'Dailies and energy');

  const modal = page.getByRole('dialog', { name: /^Dailies and energy / });
  await modal.getByRole('option', { name: 'Basic Material' }).click();
  await expect(modal.getByText('Coffee already claimed')).toBeVisible();

  // every poll hands the modal a new automaton entry; that alone must not ask for the locks again
  // The requests use real time. Advancing past their deadline mid-poll would simulate an outage.
  for (let poll = 0; poll < 3; poll++) {
    const clients = page.waitForResponse('**/api/clients');
    await page.clock.runFor(8_000);
    const response = await clients;
    expect(response.ok()).toBe(true);
    await response.finished();
  }
  await expect(modal.getByText('Coffee already claimed')).toBeVisible();
  await expect(modal.getByRole('group', { name: 'Coffee' })).toHaveCount(0);
  expect(seen.commands.filter((command) => command.data.request?.op === 'locks')).toHaveLength(1);
});

test('preset: the launch mode goes out carrying the stage, with no pick and no write of its own', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  const card = await openCard(page, seen, [ZZZ]);
  await run(card, 'Do dailies and battery');

  const modal = page.getByRole('dialog', { name: /^Do dailies and battery Zed-Automaton/ });
  // the saved preset stage is where the picker starts; Expert Challenge and Notorious Hunt cannot be a preset
  await expect(modal.getByRole('option', { name: 'Alpha' })).toHaveAttribute('aria-selected', 'true');
  await expect(modal.getByRole('option', { name: 'Notorious Hunt' })).toHaveCount(0);
  await expect(modal.getByRole('option', { name: 'Expert Challenge' })).toHaveCount(0);
  await expect(modal.getByText('Spends all available battery.')).toBeVisible();
  await expect(modal.getByLabel('Battery')).toHaveCount(0);

  await modal.getByRole('option', { name: 'Beta' }).click();
  await modal.getByRole('button', { name: 'Start combat', exact: true }).click();

  await expect(modal).toHaveCount(0);
  expect(writesAndRuns(seen)).toEqual([
    { kind: 'run', data: { automaton: 'Zed-Automaton', mode: 'preset_dailies', onFinish: 'none',
                           preset: { account: '0', values: { PresetStage: { type: 2, stage: 2 } } } } },
  ]);
  expect(seen.previews).toEqual([]);
});

test('an automaton with no stage macros gets the preset picker from its own catalog', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  const card = await openCard(page, seen, [HSR]);
  await run(card, 'Do dailies and battery');

  const modal = page.getByRole('dialog', { name: /^Do dailies and battery: Rail-Automaton/ });
  await expect(modal.getByLabel('Stage type')).toBeVisible();
  // the saved stage is not in this catalog, so nothing is chosen and Run waits
  await expect(modal.getByRole('button', { name: 'Run', exact: true })).toBeDisabled();
  await modal.getByLabel('Stage type').selectOption({ label: 'Calyx' });
  await modal.getByLabel('Stage', { exact: true }).selectOption({ label: 'Bud of Aether' });
  await modal.getByRole('button', { name: 'Run', exact: true }).click();

  await expect(modal).toHaveCount(0);
  expect(writesAndRuns(seen)).toEqual([
    { kind: 'run', data: { automaton: 'Rail-Automaton', mode: 'preset_dailies', onFinish: 'none',
                           preset: { account: '0', values: { PresetStage: { type: 1, stage: 2 } } } } },
  ]);
});

async function withPower(page: Page): Promise<void> {
  await page.route('**/api/hsr/prefill', (route: Route) =>
    route.fulfill({ json: { available: true, powerCurrent: 200, powerMax: 300, echoLeft: 2, stale: null } }));
}

test('HSR macro: the pick carries the Trailblaze Power, previewed with the rules of HSR', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  await withPower(page);
  const card = await openCard(page, seen, [STAR_RAIL]);
  await run(card, 'Dailies and power');

  const modal = page.getByRole('dialog', { name: /^Dailies and power HSR-Automaton/ });
  await expect(modal.getByLabel('Trailblaze Power')).toHaveValue('200');
  await expect(modal.getByText('Coffee')).toHaveCount(0);
  await expect(modal.locator('.zzz-img-wrap img')).toHaveAttribute('src', '/api/hsr/stage-image/CalyxGold-001');
  await expect(modal.locator('.zzz-preview-line')).toContainText(['Runs1', 'Power per run200']);
  const weekly = modal.getByRole('button', { name: 'Weekly rules' });
  const override = modal.getByRole('button', { name: 'Ignore limits' });
  const warning = modal.getByText('May spend reserved coupons.');
  await expect(weekly).toHaveAttribute('aria-pressed', 'true');
  await expect(warning).toHaveCount(0);
  await override.click();
  await expect(warning).toBeVisible();
  await weekly.click();
  await expect(warning).toHaveCount(0);
  await expect(modal.locator('.zzz-preview')).toContainText('Power per run200');
  await override.click();
  await expect(override).toHaveAttribute('aria-pressed', 'true');
  await expect(modal.locator('.zzz-preview')).not.toContainText('Runs');
  await modal.getByRole('option', { name: 'Echo of War' }).click();
  await expect(modal.getByText('Quick Farm')).toHaveCount(0);
  await expect(warning).toHaveCount(0);
  await expect(modal.locator('.zzz-preview')).toContainText('Attempts2');
  await modal.getByLabel('Trailblaze Power').fill('30');
  await expect(modal.locator('.zzz-preview')).toContainText('Attempts1');
  await modal.getByRole('button', { name: 'Start combat', exact: true }).click();

  await expect(modal).toHaveCount(0);
  expect(writesAndRuns(seen)).toEqual([
    { kind: 'run', data: { automaton: 'HSR-Automaton', macro: 'energy', pick: { typeId: 6, stageId: 4, amount: 30 }, onFinish: 'none' } },
  ]);
  expect(seen.previews).toEqual([]);
});

test('HSR launch mode: the preset stage is never Echo of War', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  await withPower(page);
  const card = await openCard(page, seen, [STAR_RAIL]);
  await run(card, 'Do dailies and battery');

  const modal = page.getByRole('dialog', { name: /^Do dailies and battery HSR-Automaton/ });
  await expect(modal.getByRole('option', { name: 'Bud of Memories' })).toHaveAttribute('aria-selected', 'true');
  await expect(modal.getByLabel('Trailblaze Power')).toHaveCount(0);
  await expect(modal.getByRole('listbox', { name: 'Stage type' }).getByRole('option')).toHaveText(['Calyx (Golden)']);
  await expect(modal.locator('.zzz-preview')).toContainText('Trailblaze Power spent200');

  await modal.getByRole('option', { name: 'Bud of Aether' }).click();
  await modal.getByRole('button', { name: 'Start combat', exact: true }).click();
  await expect(modal).toHaveCount(0);
  expect(writesAndRuns(seen)).toEqual([
    { kind: 'run', data: { automaton: 'HSR-Automaton', mode: 'preset_dailies', onFinish: 'none',
                           preset: { account: '0', values: { PresetStage: { type: 2, stage: 2 } } } } },
  ]);
});

test('HSR macro: a held lock asks first, and too little power still starts', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  await withPower(page);
  const withLocks = { ...STAR_RAIL, manifest: {
    ...(STAR_RAIL.manifest as Record<string, unknown>), remoteOps: [...REMOTE_OPS, 'locks'], locks: [{ id: 'Dailies', reset: 'daily' }],
  } };
  const card = await openCard(page, seen, [withLocks]);
  await run(card, 'Dailies and power');

  const modal = page.getByRole('dialog', { name: /^Dailies and power HSR-Automaton/ });
  await modal.getByLabel('Trailblaze Power').fill('5');
  await expect(modal.getByText('Not enough Trailblaze Power for a run.')).toBeVisible();
  await modal.getByRole('button', { name: 'Start combat anyway' }).click();
  await page.getByRole('button', { name: 'Run anyway' }).click();
  await expect(modal).toHaveCount(0);
  expect(writesAndRuns(seen)[0].data).toMatchObject({ pick: { typeId: 2, stageId: 1, amount: 5 }, ignoreLocks: true });
});

test("HSR launch mode: each account previews its own power, with the weekly boss first", async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  const uids = ['800000001', '800000002'];
  const card = await openCard(page, seen, [STAR_RAIL]);
  await page.route('**/api/hsr/prefill', (route: Route) => {
    const isMain = route.request().postDataJSON().uid === uids[0];
    return route.fulfill({ json: { available: true, powerCurrent: isMain ? 200 : 70, powerMax: 300, echoLeft: isMain ? 0 : 2, stale: null } });
  });
  await page.route('**/api/clients/*/command', async (route: Route) => {
    const request = (route.request().postDataJSON() as Command).data.request as { op?: string } | undefined;
    if (request?.op === 'accounts') {
      const accounts = [{ id: '0', name: 'Main', uid: uids[0] }, { id: '1', name: 'Alt', uid: uids[1] }];
      return route.fulfill({ json: { ok: true, result: { ok: true, accounts, active: '0' } } });
    }
    if (request?.op === 'read') {
      const values = { PresetStage: { type: 2, stage: 1 }, WeeklyEcho: true, WeeklyEchoStageID: 1 };
      return route.fulfill({ json: { ok: true, result: { ok: true, values, pending: false } } });
    }
    return route.fallback();
  });
  await page.reload();
  await expect(card.locator('select.sel-mode')).toBeEnabled({ timeout: 15_000 });
  await run(card, 'Do dailies and battery');

  const modal = page.getByRole('dialog', { name: /^Do dailies and battery HSR-Automaton/ });
  const preview = modal.locator('.zzz-preview');
  await expect(preview).toContainText('Trailblaze Power spent200');
  await expect(preview).not.toContainText('Weekly Echo of War');
  await modal.getByLabel('Account').selectOption({ label: 'Alt' });
  await expect(preview).toContainText('Weekly Echo of War60 (2x)');
  await expect(preview).toContainText('Preset stage10 (1x)');
  expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toContain(uids[0]);
});

test('HSR macro: failed account settings leave the power to the user, never the first account', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  const uids: string[] = [];
  let isListed = true;
  await page.route('**/api/hsr/prefill', (route: Route) => {
    const { uid } = route.request().postDataJSON() as { uid: string };
    uids.push(uid);
    return route.fulfill({ json: { available: true, powerCurrent: uid === '800000002' ? 70 : 200, powerMax: 300, echoLeft: 2, stale: null } });
  });
  const card = await openCard(page, seen, [STAR_RAIL]);
  await page.route('**/api/clients/*/command', async (route: Route) => {
    const op = ((route.request().postDataJSON() as Command).data.request as { op?: string } | undefined)?.op;
    if ((op === 'read') || ((op === 'accounts') && !isListed)) {
      return route.fulfill({ json: { ok: true, result: { ok: false, error: 'bad_request', detail: 'no settings' } } });
    }
    if (op === 'accounts') {
      const accounts = [{ id: '0', name: 'Main', uid: '800000001' }, { id: '1', name: 'Alt', uid: '800000002' }];
      return route.fulfill({ json: { ok: true, result: { ok: true, accounts, active: '1' } } });
    }
    return route.fallback();
  });
  const modal = page.getByRole('dialog', { name: /^Dailies and power HSR-Automaton/ });
  const power = modal.getByLabel('Trailblaze Power');

  await page.reload();
  await expect(card.locator('select.sel-mode')).toBeEnabled({ timeout: 15_000 });
  await run(card, 'Dailies and power');
  await expect(modal.getByRole('option', { name: 'Bud of Memories' })).toBeVisible();
  await expect(power).toHaveValue('70');

  isListed = false;
  uids.length = 0;
  await page.reload();
  await expect(card.locator('select.sel-mode')).toBeEnabled({ timeout: 15_000 });
  await run(card, 'Dailies and power');
  await expect(modal.getByRole('option', { name: 'Bud of Memories' })).toBeVisible();
  await expect(modal.getByText('No HoYoLAB reading. Enter power manually.')).toBeVisible();
  await expect(power).toHaveValue('0');
  expect(uids).toEqual([]);
});

test('HSR: a held Echo of War lock beats the attempts HoYoLAB still shows', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  await withPower(page);
  const withLocks = { ...STAR_RAIL, manifest: { ...(STAR_RAIL.manifest as Record<string, unknown>), remoteOps: [...REMOTE_OPS, 'locks'] } };
  const card = await openCard(page, seen, [withLocks]);
  await page.route('**/api/clients/*/command', async (route: Route) => {
    const op = ((route.request().postDataJSON() as Command).data.request as { op?: string } | undefined)?.op;
    const echo = { id: 'EchoOfWar', held: true, ignored: false, blocks: true, unlocksAt: null, count: 3, countMax: 3 };
    const answers: Record<string, unknown> = {
      locks: { locks: [echo], modes: [], macros: [] },
      read: { values: { PresetStage: { type: 2, stage: 1 }, WeeklyEcho: true, WeeklyEchoStageID: 1 }, pending: false },
    };
    const answer = answers[op ?? ''] as Record<string, unknown> | undefined;
    return answer === undefined ? route.fallback() : route.fulfill({ json: { ok: true, result: { ok: true, ...answer } } });
  });
  await page.reload();
  await expect(card.locator('select.sel-mode')).toBeEnabled({ timeout: 15_000 });

  await run(card, 'Do dailies and battery');
  const preset = page.getByRole('dialog', { name: /^Do dailies and battery HSR-Automaton/ });
  await expect(preset.locator('.zzz-preview')).toContainText('Trailblaze Power spent200');
  await expect(preset.locator('.zzz-preview')).not.toContainText('Weekly Echo of War');
  await preset.getByRole('button', { name: 'Cancel' }).click();

  await run(card, 'Dailies and power');
  const macro = page.getByRole('dialog', { name: /^Dailies and power HSR-Automaton/ });
  await macro.getByRole('option', { name: 'Echo of War' }).click();
  await expect(macro.getByText('Weekly Limit Reached')).toBeVisible();
  await expect(macro.getByRole('button', { name: 'Start combat', exact: true })).toBeDisabled();
});

test('HSR macro: another stage cannot start on the preview of the one before', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  await withPower(page);
  let release = (): void => undefined;
  const held = new Promise<void>((resolve) => (release = resolve));
  await page.route('**/api/hsr/preview', async (route: Route) => {
    if ((route.request().postDataJSON() as { typeId: number }).typeId === 6) {
      await held;
      return route.fulfill({ json: { unavailable: 'Weekly Limit Reached' } });
    }
    return route.fallback();
  });
  const card = await openCard(page, seen, [STAR_RAIL]);
  await run(card, 'Dailies and power');

  const modal = page.getByRole('dialog', { name: /^Dailies and power HSR-Automaton/ });
  const start = modal.getByRole('button', { name: 'Start combat', exact: true });
  await expect(start).toBeEnabled();
  await modal.getByRole('option', { name: 'Echo of War' }).click();
  await expect(start).toBeDisabled();
  // the numbers stay until the new ones arrive
  await expect(modal.locator('.zzz-preview-line')).toContainText(['Runs1', 'Power per run200']);
  release();
  await expect(modal.getByText('Weekly Limit Reached')).toBeVisible();
  await expect(start).toBeDisabled();
  await modal.getByRole('option', { name: 'Calyx (Golden)' }).click();
  await expect(start).toBeEnabled();
});

test('HSR: Immersifiers and coupons show the last count the PC read, as approximate', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  await withPower(page);
  const manifest = STAR_RAIL.manifest as Record<string, unknown>;
  const settings = manifest.remoteSettings as { stages: { types: unknown[] } };
  const ornament = { id: 1, name: 'Ornament Extraction', stages: [{ id: 1, name: 'Untoppled Walls' }] };
  const remoteSettings = { ...settings, stages: { types: [ornament, ...settings.stages.types] } };
  const card = await openCard(page, seen, [{ ...STAR_RAIL, manifest: { ...manifest, remoteSettings } }]);
  await page.route('**/api/clients/*/command', async (route: Route) => {
    const request = (route.request().postDataJSON() as Command).data.request as { op?: string } | undefined;
    if (request?.op !== 'read') {
      return route.fallback();
    }
    const counts = { immersifiers: { count: 3, at: 1767000000 }, coupons: { count: 850, at: 1767000000 } };
    return route.fulfill({ json: { ok: true, result: { ok: true, values: { PresetStage: { type: 2, stage: 1 } }, counts, pending: false } } });
  });
  await page.reload();
  await expect(card.locator('select.sel-mode')).toBeEnabled({ timeout: 15_000 });
  await run(card, 'Dailies and power');

  const modal = page.getByRole('dialog', { name: /^Dailies and power HSR-Automaton/ });
  const preview = modal.locator('.zzz-preview');
  await modal.getByRole('option', { name: 'Calyx (Golden)' }).click();
  await expect(modal.getByLabel('Trailblaze Power')).toHaveValue('200');
  await expect(preview).toContainText('Coupons~850');
  await modal.getByRole('button', { name: 'Ignore limits' }).click();
  await expect(preview).toContainText('Coupons used20 of ~850');
  await modal.getByRole('option', { name: 'Ornament Extraction' }).click();
  // 200 power and 3 Immersifiers worth 40 each
  await expect(modal.getByLabel('Trailblaze Power')).toHaveValue('320');
  await expect(preview).toContainText('Immersifiers~3');
  await expect(preview).toContainText('Attempts~8');
  await expect(preview.locator('.zzz-preview-line')).toContainText(['Runs~2', 'Power per run~40 + 160']);
  await modal.getByLabel('Trailblaze Power').fill('80');
  await expect(preview).toContainText('Trailblaze Power spent~0');
  await modal.getByRole('button', { name: 'Start combat', exact: true }).click();
  await expect(modal).toHaveCount(0);
  expect(writesAndRuns(seen)[0].data).toMatchObject({ pick: { typeId: 1, stageId: 1, amount: 80 } });
});

// the two games share one picker: what belongs to it is checked on both
for (const [game, entry, stages] of [
  ['ZZZ', ZZZ, ['Alpha', 'Beta']],
  ['HSR', STAR_RAIL, ['Bud of Memories', 'Bud of Aether']],
] as const) {
  test(`${game}: the queue keeps the account and stage picked, and opens on them again`, async ({ page }) => {
    const seen: Seen = { commands: [], previews: [] };
    const card = await openCard(page, seen, [entry]);
    await page.route('**/api/clients/*/command', async (route: Route) => {
      const request = (route.request().postDataJSON() as Command).data.request as { op?: string; account?: string } | undefined;
      const answers: Record<string, unknown> = {
        accounts: { accounts: [{ id: '0', name: 'Main' }, { id: '1', name: 'Alt' }], active: '0' },
        read: { values: { PresetStage: { type: 2, stage: request?.account === '1' ? 2 : 1 } }, pending: false },
      };
      const answer = answers[request?.op ?? ''] as Record<string, unknown> | undefined;
      return answer === undefined ? route.fallback() : route.fulfill({ json: { ok: true, result: { ok: true, ...answer } } });
    });
    await page.reload();
    await expect(card.locator('select.sel-mode')).toBeEnabled({ timeout: 15_000 });
    await card.locator('select.sel-mode').selectOption({ label: 'Do dailies and battery' });

    const modal = page.getByRole('dialog', { name: /^Do dailies and battery[ :]/ });
    const picked = modal.getByRole('listbox', { name: 'Stage', exact: true }).getByRole('option', { selected: true });
    const add = card.getByRole('button', { name: '+ Queue' });
    // a cancel queues nothing
    await add.click();
    await modal.getByRole('button', { name: 'Cancel' }).click();
    await expect(card.getByTestId('queue-row')).toHaveCount(0);

    await add.click();
    await expect(picked).toHaveText(stages[0]);
    // the other account brings its own preset stage
    await modal.getByLabel('Account').selectOption({ label: 'Alt' });
    await expect(picked).toHaveText(stages[1]);
    await modal.getByRole('option', { name: stages[0] }).click();
    await modal.getByRole('button', { name: 'Add to queue', exact: true }).click();

    const row = card.getByTestId('queue-row');
    await expect(row).toHaveCount(1);
    await row.getByTitle(stages[0]).filter({ visible: true }).first().click();
    await expect(modal.getByLabel('Account')).toHaveValue('1');
    await expect(picked).toHaveText(stages[0]);
    await modal.getByRole('button', { name: 'Cancel' }).click();

    await card.getByRole('button', { name: /^Run queue/ }).click();
    await expect.poll(() => writesAndRuns(seen)).toHaveLength(1);
    expect(writesAndRuns(seen)[0].data).toMatchObject({ mode: 'preset_dailies', preset: { account: '1', values: { PresetStage: { type: 2, stage: 1 } } } });
    await card.getByRole('button', { name: 'Clear' }).click();
    await expect(row).toHaveCount(0);
  });
}

test('settings: a long stage name never covers the label of the preset stage', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  const long = automaton('Long-Automaton', {
    types: [{ id: 2, name: 'Cavern of Corrosion', stages: [{ id: 1, name: 'Bud of Memories ("Sanctum of Prophecy" Janusopolis)' }] }],
  }, []);
  const settings = (long.manifest as { remoteSettings: { groups: { title: string; fields: unknown[] }[] } }).remoteSettings;
  // a second group puts the groups in two narrow columns
  settings.groups.push({ title: 'Other', fields: [{ key: 'other', type: 'bool', label: 'Other', default: false }] });
  const card = await openCard(page, seen, [long]);
  await card.getByRole('button', { name: /settings/i }).first().click();

  const row = page.locator('.settings-row', { has: page.locator('.stage-pick') });
  await expect(row.getByLabel('Stage', { exact: true })).toBeVisible();
  const label = await row.locator('label').boundingBox();
  const picks = await row.locator('.stage-pick').boundingBox();
  const whole = await row.boundingBox();
  expect(label!.x + label!.width).toBeLessThanOrEqual(picks!.x);
  expect(picks!.x + picks!.width).toBeLessThanOrEqual(whole!.x + whole!.width + 1);
});

test('Escape closes the stage modal without sending anything', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  const card = await openCard(page, seen, [ZZZ]);
  await run(card, 'Farm mats');
  const modal = page.getByRole('dialog', { name: /^Farm mats / });
  await expect(modal).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(modal).toHaveCount(0);
  expect(writesAndRuns(seen)).toEqual([]);
});
