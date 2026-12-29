import { expect, test, type Locator, type Page, type Route } from '@playwright/test';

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
    return { ok: true, locks: [dailies], modes: [], macros: [] };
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

  const modal = page.getByRole('dialog', { name: /^Farm mats: Zed-Automaton @ / });
  await modal.getByRole('option', { name: 'Basic Material' }).click();
  await expect(modal.locator('.zzz-img-wrap')).toHaveCount(0);
  await modal.getByRole('option', { name: 'Beta' }).click();
  await expect(modal.locator('.zzz-img-wrap img')).toHaveAttribute('src', '/api/zzz/stage-image/Basic-002');
  await expect(modal.getByText('Coffee selection')).toHaveCount(0);

  await modal.getByLabel('Battery').fill('160');
  await expect(modal.locator('.zzz-preview')).toContainText('Battery spent160');
  await expect(modal.getByRole('button', { name: 'Start Combat', exact: true })).toBeEnabled();
  await modal.getByRole('button', { name: 'Start Combat', exact: true }).click();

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

  const modal = page.getByRole('dialog', { name: /^Farm mats:/ });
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

  const modal = page.getByRole('dialog', { name: /^Farm mats:/ });
  await modal.getByLabel('Battery').fill('7');
  await expect(modal.getByRole('alert')).toHaveText('Not enough battery for a run.');
  await modal.getByRole('button', { name: 'Start Combat Anyway' }).click();

  await expect(modal).toHaveCount(0);
  expect(writesAndRuns(seen)[0]).toMatchObject({ kind: 'run', data: { pick: { amount: 7 } } });
});

test('interactive: the coffee rides in the pick, and Optimize saves the cards before the run', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  const card = await openCard(page, seen, [ZZZ]);
  await run(card, 'Dailies and energy');

  const modal = page.getByRole('dialog', { name: /^Dailies and energy:/ });
  await modal.getByRole('option', { name: 'Basic Material' }).click();
  await modal.getByLabel('Battery').fill('160');
  await expect(modal.getByText('Special (+80)')).toBeVisible();

  await modal.getByRole('option', { name: 'Area Patrol' }).click();
  await expect(modal.getByText('Special only')).toBeVisible();
  await modal.getByRole('option', { name: 'Notorious Hunt' }).click();
  await expect(modal.getByText('Coffee selection')).toHaveCount(0);
  await expect(modal.getByRole('button', { name: 'Optimize runs' })).toBeDisabled();
  await expect(modal.getByLabel('Runs')).toBeVisible();

  await modal.getByRole('option', { name: 'Basic Material' }).click();
  await modal.getByRole('button', { name: 'Optimize runs' }).click();
  await expect(modal.getByText('Espresso (+60)')).toBeVisible();
  await modal.getByRole('button', { name: 'Start Combat', exact: true }).click();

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

  const modal = page.getByRole('dialog', { name: /^Dailies and energy:/ });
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
  await expect(modal.getByText('Coffee selection')).toHaveCount(0);
  expect(seen.commands.filter((command) => command.data.request?.op === 'locks')).toHaveLength(1);
});

test('preset: the launch mode goes out carrying the stage, with no pick and no write of its own', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  const card = await openCard(page, seen, [ZZZ]);
  await run(card, 'Do dailies and battery');

  const modal = page.getByRole('dialog', { name: /^Do dailies and battery: Zed-Automaton/ });
  // the saved preset stage is where the picker starts; Expert Challenge and Notorious Hunt cannot be a preset
  await expect(modal.getByRole('option', { name: 'Alpha' })).toHaveAttribute('aria-selected', 'true');
  await expect(modal.getByRole('option', { name: 'Notorious Hunt' })).toHaveCount(0);
  await expect(modal.getByRole('option', { name: 'Expert Challenge' })).toHaveCount(0);
  await expect(modal.getByText('Spends all available battery.')).toBeVisible();
  await expect(modal.getByLabel('Battery')).toHaveCount(0);

  await modal.getByRole('option', { name: 'Beta' }).click();
  await modal.getByRole('button', { name: 'Start Combat', exact: true }).click();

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

test('Escape closes the stage modal without sending anything', async ({ page }) => {
  const seen: Seen = { commands: [], previews: [] };
  const card = await openCard(page, seen, [ZZZ]);
  await run(card, 'Farm mats');
  const modal = page.getByRole('dialog', { name: /^Farm mats:/ });
  await expect(modal).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(modal).toHaveCount(0);
  expect(writesAndRuns(seen)).toEqual([]);
});
