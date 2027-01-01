import { expect, test, type Locator, type Page, type Route } from '../test';

// The power menu with real CDP clicks. The manager runs standalone, so the local PC is the one client; its power list,
// name, state and run are invented by page.route, and EVERY /command is answered here: a power order never reaches
// the real manager, and so never a real PC.

interface Command {
  action: string;
  data: Record<string, unknown>;
}

interface Scene {
  power: string[];
  online: boolean;
  hostReachable: boolean | null;
  run: Record<string, unknown> | null;
  automatons: Record<string, unknown>[];
  reply: Record<string, unknown>;
}

const ALL_POWER = ['sleep', 'hibernate', 'shutdown', 'restart'];
const ACCEPTED = { ok: true, action: 'sleep' };

function scene(overrides: Partial<Scene> = {}): Scene {
  return { power: ALL_POWER, online: true, hostReachable: null, run: null, automatons: [], reply: ACCEPTED, ...overrides };
}

function automaton(id: string): Record<string, unknown> {
  return { id, status: { state: 'idle', macro: '', step: '', run: null, lastEnd: null }, manifest: { app: id, appVersion: '1.0.0', commonsVersion: '1.0.0', launchModes: [], macros: [], remoteOps: ['status'], remoteSettings: {} } };
}

const BADGE_AUTOMATONS = ['ZZZ-Automaton', 'Genshin-Automaton', 'HSR-Automaton', 'SilverPalace-Automaton'].map(automaton);

async function withScene(page: Page, current: Scene, commands: Command[]): Promise<void> {
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    Object.assign(body.clients[0], {
      name: 'GAMING-PC',
      online: current.online,
      hostReachable: current.hostReachable,
      power: current.online ? current.power : [],
      run: current.online ? current.run : null,
      runAge: current.run === null ? null : 125,
      automatons: current.automatons,
    });
    await route.fulfill({ response, json: body });
  });
  await page.route('**/api/clients/*/command', async (route: Route) => {
    const request = route.request().postDataJSON() as Command;
    // hovering the card reads the automaton's accounts ahead of a click; only what the power menu sends is recorded
    if (request.action === 'power') {
      commands.push(request);
    }
    await route.fulfill({ json: { ok: true, result: request.action === 'power' ? current.reply : { ok: true } } });
  });
}

async function openCard(page: Page, current: Scene, commands: Command[]): Promise<Locator> {
  await withScene(page, current, commands);
  await page.goto('/');
  // on a phone the clients are one view of the dashboard, picked in the drawer
  if ((page.viewportSize()?.width ?? 1400) <= 640) {
    await page.getByRole('button', { name: 'Menu' }).click();
    await page.getByTestId('phone-drawer').getByRole('button', { name: 'Control', exact: true }).click();
  }
  const card = page.getByTestId('client-card');
  await expect(card).toHaveCount(1, { timeout: 15_000 });
  await expect(card.locator('.hostname')).toHaveText('GAMING-PC', { timeout: 15_000 });
  return card;
}

interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

async function boxOf(locator: Locator): Promise<Box> {
  const box = await locator.boundingBox();
  if (box === null) {
    throw new Error('element has no box');
  }
  return box;
}

function overlaps(a: Box, b: Box): boolean {
  return (a.x < (b.x + b.width)) && (b.x < (a.x + a.width)) && (a.y < (b.y + b.height)) && (b.y < (a.y + a.height));
}

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('the power button shows only for an online PC with something to offer', async ({ page }) => {
  await page.clock.install();
  const current = scene({ power: [] });
  const card = await openCard(page, current, []);
  await expect(card.locator('.state-pill')).toHaveText('online');
  await expect(card.getByRole('button', { name: 'Power' })).toHaveCount(0);

  current.power = ['sleep'];
  await page.clock.runFor(8_000);
  await expect(card.getByRole('button', { name: 'Power' })).toBeVisible({ timeout: 15_000 });

  current.online = false;
  await page.clock.runFor(8_000);
  await expect(card.locator('.state-pill')).toHaveText(/^offline/, { timeout: 15_000 });
  await expect(card.getByRole('button', { name: 'Power' })).toHaveCount(0);
});

test('the menu lists exactly what the PC can do, in order, and closes on Escape and outside clicks', async ({ page }) => {
  const card = await openCard(page, scene({ power: ['sleep', 'shutdown', 'restart'] }), []);
  const button = card.getByRole('button', { name: 'Power' });
  const menu = card.getByRole('menu');

  await button.click();
  await expect(menu.getByRole('menuitem')).toHaveText(['Sleep', 'Shut down', 'Restart']);
  await expect(menu.locator('.power-host')).toHaveText('GAMING-PC');
  await expect(menu.getByRole('menuitem', { name: 'Sleep' })).toHaveCSS('font-size', '14px');
  await expect(menu.getByRole('separator')).toHaveCount(1);
  await expect(menu.getByRole('menuitem', { name: 'Shut down' })).toHaveClass(/danger/);
  await expect(menu.getByRole('menuitem', { name: 'Restart' })).not.toHaveClass(/danger/);
  await page.keyboard.press('Escape');
  await expect(menu).toHaveCount(0);

  await button.click();
  await expect(menu).toBeVisible();
  await page.getByRole('heading', { level: 3 }).first().click({ position: { x: 4, y: 4 } });
  await expect(menu).toHaveCount(0);

  await button.click();
  await menu.getByRole('menuitem', { name: 'Sleep' }).click();
  await expect(menu).toHaveCount(0);
});

test('one group of actions has no divider', async ({ page }) => {
  const card = await openCard(page, scene({ power: ['shutdown', 'restart'] }), []);
  await card.getByRole('button', { name: 'Power' }).click();
  await expect(card.getByRole('menuitem')).toHaveText(['Shut down', 'Restart']);
  await expect(card.getByRole('menu').getByRole('separator')).toHaveCount(0);
});

test('cancelling the question sends nothing, confirming sends the order', async ({ page }) => {
  const commands: Command[] = [];
  const card = await openCard(page, scene(), commands);
  const question = page.getByRole('dialog', { name: 'Hibernate GAMING-PC?' });

  await card.getByRole('button', { name: 'Power' }).click();
  await card.getByRole('menuitem', { name: 'Hibernate' }).click();
  await expect(question.locator('.confirm-desc')).toHaveText('Your session will be saved to disk.');
  await expect(question.locator('.confirm-notice')).toHaveCount(0);
  await question.getByRole('button', { name: 'Cancel' }).click();
  await expect(question).toHaveCount(0);
  expect(commands).toEqual([]);

  await card.getByRole('button', { name: 'Power' }).click();
  await card.getByRole('menuitem', { name: 'Hibernate' }).click();
  await question.getByRole('button', { name: 'Hibernate', exact: true }).click();
  await expect(page.getByRole('dialog', { name: 'Hibernating GAMING-PC' })).toBeVisible();
  expect(commands).toEqual([{ action: 'power', data: { action: 'hibernate' } }]);
});

test('the watch dialog ends when the PC goes quiet', async ({ page }) => {
  const current = scene();
  const card = await openCard(page, current, []);
  await card.getByRole('button', { name: 'Power' }).click();
  await card.getByRole('menuitem', { name: 'Sleep' }).click();
  await page.getByRole('dialog', { name: 'Put GAMING-PC to sleep?' }).getByRole('button', { name: 'Sleep', exact: true }).click();
  const watching = page.getByRole('dialog', { name: 'Putting GAMING-PC to sleep' });
  await expect(watching.locator('.confirm-desc')).toHaveText('Waiting for the PC to go to sleep');
  await expect(watching.locator('.confirm-timing span')).toHaveText('Elapsed');
  await expect(watching.locator('.confirm-timing strong')).toHaveText(/^\d\dm \d\ds$/);
  const label = await boxOf(watching.locator('.confirm-timing span'));
  const time = await boxOf(watching.locator('.confirm-timing strong'));
  expect(time.x).toBeGreaterThan(label.x + label.width);

  current.online = false;
  const done = page.getByRole('dialog', { name: 'GAMING-PC is asleep' });
  await expect(done.locator('.confirm-timing span')).toHaveText('Went to sleep in', { timeout: 15_000 });
  await expect(done.locator('.confirm-timing strong')).toHaveText(/^\d\dm \d\ds$/);
  await done.getByRole('button', { name: 'OK' }).click();
  await expect(done).toHaveCount(0);
});

test('a refusal from the PC says so', async ({ page }) => {
  const current = scene({ reply: { ok: false, error: 'refused', detail: 'this PC cannot hibernate' } });
  const card = await openCard(page, current, []);
  await card.getByRole('button', { name: 'Power' }).click();
  await card.getByRole('menuitem', { name: 'Hibernate' }).click();
  await page.getByRole('dialog', { name: 'Hibernate GAMING-PC?' }).getByRole('button', { name: 'Hibernate', exact: true }).click();
  const failed = page.getByRole('dialog', { name: "Couldn't hibernate GAMING-PC" });
  await expect(failed).toContainText('this PC cannot hibernate');
  await expect(failed.locator('.confirm-timing')).toHaveCount(0);
});

test('a running PC asks a second time, and Cancel there sends nothing', async ({ page }) => {
  const commands: Command[] = [];
  const run = { state: 'running', automaton: 'ZZZ-Automaton', step: 3, total: 7 };
  const card = await openCard(page, scene({ run }), commands);

  await card.getByRole('button', { name: 'Power' }).click();
  await card.getByRole('menuitem', { name: 'Shut down' }).click();
  const first = page.getByRole('dialog', { name: 'Shut down GAMING-PC?' });
  await expect(first.locator('.confirm-notice')).toHaveText('ZZZ-Automaton is running (step 3 of 7).');
  await first.getByRole('button', { name: 'Shut down', exact: true }).click();

  const second = page.getByRole('dialog', { name: 'Interrupt the run?' });
  await expect(second).toContainText('This will interrupt ZZZ-Automaton on GAMING-PC during step 3 of 7.');
  await expect(second.getByRole('button', { name: 'Shut down anyway' })).toHaveClass(/danger-solid/);
  await second.getByRole('button', { name: 'Cancel' }).click();
  await expect(second).toHaveCount(0);
  expect(commands).toEqual([]);

  await card.getByRole('button', { name: 'Power' }).click();
  await card.getByRole('menuitem', { name: 'Shut down' }).click();
  await page.getByRole('dialog', { name: 'Shut down GAMING-PC?' }).getByRole('button', { name: 'Shut down', exact: true }).click();
  await second.getByRole('button', { name: 'Shut down anyway' }).click();
  await expect(page.getByRole('dialog', { name: 'Shutting down GAMING-PC' })).toBeVisible();
  expect(commands).toEqual([{ action: 'power', data: { action: 'shutdown' } }]);
});

async function expectNoOverlap(card: Locator): Promise<void> {
  const button = await boxOf(card.getByRole('button', { name: 'Power' }));
  const pill = await boxOf(card.locator('.state-pill'));
  expect(overlaps(button, pill)).toBe(false);
  const badges = card.locator('.auto-badges');
  expect(overlaps(button, await boxOf(badges))).toBe(false);
  const tags = await badges.locator('> *').all();
  expect(tags.length).toBeGreaterThan(0);
  for (const tag of tags) {
    expect(overlaps(button, await boxOf(tag))).toBe(false);
  }
}

test('the power button never overlaps the badges on a narrow card', async ({ page }) => {
  await page.setViewportSize({ width: 1400, height: 900 });
  const card = await openCard(page, scene({ automatons: BADGE_AUTOMATONS }), []);
  await expect(card.locator('.auto-badges > *')).toHaveCount(BADGE_AUTOMATONS.length);
  await expectNoOverlap(card);

  await card.evaluate((element) => {
    (element as HTMLElement).style.width = '470px';
  });
  expect(Math.round((await boxOf(card)).width)).toBe(470);
  await expectNoOverlap(card);
  // the badges moved to a row of their own, under the button
  const button = await boxOf(card.getByRole('button', { name: 'Power' }));
  const badges = await boxOf(card.locator('.auto-badges'));
  expect(badges.y).toBeGreaterThanOrEqual(button.y + button.height);
});

test('the power button never overlaps the badges at phone width', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 });
  const card = await openCard(page, scene({ automatons: BADGE_AUTOMATONS }), []);
  await expect(card.locator('.auto-badges > *')).toHaveCount(BADGE_AUTOMATONS.length);
  await expectNoOverlap(card);
  const button = await boxOf(card.getByRole('button', { name: 'Power' }));
  const pill = await boxOf(card.locator('.state-pill'));
  expect(pill.x).toBeGreaterThan(button.x);
  await card.getByRole('button', { name: 'Power' }).click();
  const menu = await boxOf(card.getByRole('menu'));
  expect(menu.x).toBeGreaterThanOrEqual(0);
  expect(menu.x + menu.width).toBeLessThanOrEqual(390);
});
