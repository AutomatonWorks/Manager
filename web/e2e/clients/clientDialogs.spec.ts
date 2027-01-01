import { expect, test, type Locator, type Page, type Route } from '../test';

// The dialogs the client card opens: "Close which game?", "Start which automaton?" and the Wake-on-LAN MAC. The PC and
// its automatons are invented by page.route, and so are the commands and the saved MAC.

const HOST = 'Yamato';
const LONG_HOST = 'A-very-long-computer-name-that-never-seems-to-end-0123456789';
const PC_MAC = '02:00:00:44:55:66';
const OVERRIDE = 'AA:BB:CC:00:11:22';

interface Command {
  action: string;
  data: Record<string, unknown>;
}

interface Scene {
  host?: string;
  mac?: string;
  override?: string;
  automatons?: Record<string, unknown>[];
}

function automaton(id: string, state: 'open' | 'stuck', missing = false): Record<string, unknown> {
  return {
    id,
    status: missing ? { state: 'closed' } : { state: 'idle', macro: '', step: '', run: null, lastEnd: null },
    manifest: { app: id, appVersion: '1.2.3', commonsVersion: '4.5.6', launchModes: [], macros: [], remoteOps: [], remoteSettings: {} },
    game: { state, exe: 'D:/Games/Test/TestGame.exe', image: 'TestGame.exe' },
    missing,
  };
}

async function openCard(page: Page, scene: Scene, commands: Command[] = [], savedMacs: string[] = []): Promise<Locator> {
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    Object.assign(body.clients[0], {
      name: scene.host ?? HOST,
      mac: scene.mac ?? PC_MAC,
      automatons: scene.automatons ?? [],
      online: true,
      run: null,
      runAge: null,
    });
    await route.fulfill({ response, json: body });
  });
  await page.route('**/api/wol_macs', async (route: Route) => {
    const clients = (await (await page.request.get('/api/clients')).json()).clients as { clientId: string }[];
    await route.fulfill({ json: { wolMacs: scene.override ? { [clients[0].clientId]: scene.override } : {} } });
  });
  await page.route('**/api/clients/*/wol_mac', async (route: Route) => {
    savedMacs.push((route.request().postDataJSON() as { mac: string }).mac);
    await route.fulfill({ json: { ok: true, wolMacs: {} } });
  });
  await page.route('**/api/clients/*/command', async (route: Route) => {
    const request = route.request().postDataJSON() as Command;
    if (request.action !== 'settings') {
      commands.push(request);
    }
    await route.fulfill({ json: { ok: true, result: { ok: true, accepted: request.action } } });
  });
  await page.goto('/');
  const card = page.getByTestId('client-card');
  await expect(card).toContainText(scene.host ?? HOST, { timeout: 15_000 });
  return card;
}

async function openMac(page: Page, scene: Scene, savedMacs: string[] = []): Promise<Locator> {
  const card = await openCard(page, scene, [], savedMacs);
  await card.getByRole('button', { name: 'Wake-on-LAN MAC' }).click();
  const dialog = page.getByRole('dialog', { name: 'Wake-on-LAN' });
  // the dialog selects the field's text shortly after opening
  await expect(dialog.getByLabel('MAC override')).toBeFocused();
  return dialog;
}

async function expectInsideViewport(page: Page, dialog: Locator): Promise<void> {
  const width = page.viewportSize()!.width;
  for (const part of [dialog, ...(await dialog.getByRole('button').all())]) {
    const box = (await part.boundingBox())!;
    expect(box.x).toBeGreaterThanOrEqual(0);
    expect(box.x + box.width).toBeLessThanOrEqual(width);
  }
  expect(await dialog.locator('.modal-body').evaluate((body) => body.scrollWidth - body.clientWidth)).toBe(0);
}

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('Close game lists the open games by name, and one press closes the one picked', async ({ page }) => {
  const commands: Command[] = [];
  const automatons = [automaton('Genshin-Automaton', 'open'), automaton('HSR-Automaton', 'stuck')];
  const card = await openCard(page, { automatons }, commands);
  const close = card.getByRole('button', { name: 'Close game' });

  await close.click();
  const dialog = page.getByRole('dialog', { name: 'Close which game?' });
  await expect(dialog.locator('.modal-head')).toContainText(HOST);
  const rows = dialog.locator('.pick-list button');
  await expect(rows).toHaveText([/^\s*Genshin Impact\s+Close\s*$/, /^\s*Honkai: Star Rail \(stuck\)\s+Kill process\s*$/]);
  const danger = await dialog.evaluate((node) => {
    const probe = document.createElement('span');
    probe.style.color = 'var(--danger)';
    node.append(probe);
    const color = getComputedStyle(probe).color;
    probe.remove();
    return color;
  });
  await expect(rows.nth(1).locator('.pick-action')).toHaveCSS('color', danger);
  await expect(rows.nth(0).locator('.pick-action')).not.toHaveCSS('color', danger);

  await dialog.getByRole('button', { name: 'Cancel' }).click();
  await expect(dialog).toHaveCount(0);
  expect(commands).toEqual([]);

  await close.click();
  await rows.nth(1).click();
  await expect.poll(() => commands).toEqual([{ action: 'close_game', data: { automaton: 'HSR-Automaton' } }]);
  await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('Start missing automaton lists the automatons, and one press starts the one picked', async ({ page }) => {
  const commands: Command[] = [];
  const automatons = [automaton('Genshin-Automaton', 'open', true), automaton('HSR-Automaton', 'open', true)];
  const card = await openCard(page, { automatons }, commands);

  await card.getByRole('button', { name: 'Start missing automaton' }).click();
  const rows = page.getByRole('dialog', { name: 'Start which automaton?' }).locator('.pick-list button');
  await expect(rows).toHaveText([/^\s*Genshin-Automaton\s+Start\s*$/, /^\s*HSR-Automaton\s+Start\s*$/]);
  await rows.nth(0).click();
  await expect.poll(() => commands).toEqual([{ action: 'start_automaton', data: { automaton: 'Genshin-Automaton' } }]);
});

test('the MAC dialog shows the address the PC reports, not the override, and goes back to it', async ({ page }) => {
  const savedMacs: string[] = [];
  const dialog = await openMac(page, { override: OVERRIDE }, savedMacs);
  const field = dialog.getByLabel('MAC override');
  await expect(dialog.locator('.mac-current')).toHaveText(`${HOST}'s current MAC: ${PC_MAC}`);
  await expect(field).toHaveValue(OVERRIDE);
  await expect(field).toHaveAttribute('placeholder', PC_MAC);
  const label = (await dialog.getByText('MAC override', { exact: true }).boundingBox())!;
  expect((await dialog.locator('.mac-current').boundingBox())!.y).toBeLessThan(label.y + label.height);

  await dialog.getByRole('button', { name: 'Use PC address' }).click();
  await expect(field).toHaveValue('');
  // only the draft changes until Save
  expect(savedMacs).toEqual([]);
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toHaveCount(0);
  expect(savedMacs).toEqual(['']);
});

test('an incomplete MAC is explained and cannot be saved', async ({ page }) => {
  const savedMacs: string[] = [];
  const dialog = await openMac(page, {}, savedMacs);
  const field = dialog.getByLabel('MAC override');
  const save = dialog.getByRole('button', { name: 'Save' });
  const saveTop = (await save.boundingBox())!.y;

  await field.fill('aabbcc0011');
  await expect(field).toHaveValue('AA:BB:CC:00:11');
  await expect(field).toHaveAttribute('aria-invalid', 'true');
  await expect(dialog.getByText('Enter all 12 hexadecimal digits.')).toBeVisible();
  await expect(save).toBeDisabled();
  expect((await save.boundingBox())!.y).toBe(saveTop);
  await field.press('Enter');
  await expect(dialog).toBeVisible();
  expect(savedMacs).toEqual([]);

  await field.fill('aabbcc001122');
  await expect(dialog.getByText('Enter all 12 hexadecimal digits.')).toHaveCount(0);
  await field.press('Enter');
  await expect(dialog).toHaveCount(0);
  expect(savedMacs).toEqual([OVERRIDE]);
});

test('a PC that reported no MAC says so', async ({ page }) => {
  const dialog = await openMac(page, { mac: '' });
  await expect(dialog.locator('.mac-current')).toHaveText(`${HOST} has not reported a MAC`);
  await expect(dialog.getByRole('button', { name: 'Use PC address' })).toBeDisabled();
  await expect(dialog.getByRole('button', { name: 'Save' })).toBeEnabled();
});

test.describe('on a small phone', () => {
  test.use({ viewport: { width: 320, height: 640 } });

  test('a long PC name keeps every dialog inside the screen', async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem('ua_phone_view', 'control'));
    const automatons = [automaton('Genshin-Automaton', 'open'), automaton('HSR-Automaton', 'stuck')];
    const card = await openCard(page, { host: LONG_HOST, automatons });

    await card.getByRole('button', { name: 'Close game' }).click();
    await expectInsideViewport(page, page.getByRole('dialog', { name: 'Close which game?' }));
    await page.keyboard.press('Escape');

    await card.getByRole('button', { name: 'Force-remove from registry' }).click();
    await expectInsideViewport(page, page.getByRole('dialog', { name: `Remove ${LONG_HOST}?` }));
    await page.keyboard.press('Escape');

    await card.getByRole('button', { name: 'Wake-on-LAN MAC' }).click();
    const mac = page.getByRole('dialog', { name: 'Wake-on-LAN' });
    await expectInsideViewport(page, mac);
    const cancel = (await mac.getByRole('button', { name: 'Cancel' }).boundingBox())!;
    expect((await mac.getByRole('button', { name: 'Save' }).boundingBox())!.y).toBe(cancel.y);
  });

  test('a short PC name is never cut by the title', async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem('ua_phone_view', 'control'));
    const automatons = [automaton('Genshin-Automaton', 'open', true), automaton('HSR-Automaton', 'open', true)];
    const card = await openCard(page, { automatons });
    await card.getByRole('button', { name: 'Start missing automaton' }).click();
    const host = page.getByRole('dialog', { name: 'Start which automaton?' }).locator('.modal-host');
    expect(await host.evaluate((node) => node.scrollWidth - node.clientWidth)).toBe(0);
  });
});
