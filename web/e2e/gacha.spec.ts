import { expect, test, type Page, type Route } from '@playwright/test';

// Export pull history on a banner card: the local PC is given an invented automaton whose game is Star Rail, and the
// agent's replies are mocked, since the real export runs stardb.gg's script in PowerShell on a Windows PC.

const URL_FOUND = 'https://example.invalid/getGachaLog?authkey=abc&game_biz=hkrpg_global';
const TRACKER = {
  id: 'trk', name: 'Test Tracker', url: 'https://tracker.example.invalid', favicon: '', icon: '/icon-192.png',
  type: 'pull_tracker', gameLinks: {},
};

interface Agent {
  sent: string[];
  result: Record<string, unknown>;
}

function automaton(state: 'open' | 'closed'): object {
  return {
    id: 'HSR-Automaton',
    status: { state: 'closed' },
    game: { state, exe: 'D:/Games/Star Rail/StarRail.exe', image: 'StarRail.exe' },
  };
}

/** The header links, as the mocked /api/links holds them: a POST (Add tracker) appends one. */
async function open(page: Page, agent: Agent, gameState: 'open' | 'closed' = 'open'): Promise<object[]> {
  const links: object[] = [TRACKER];
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.clients[0].automatons = [automaton(gameState)];
    await route.fulfill({ response, json: body });
  });
  await page.route('**/api/clients/*/command', async (route: Route) => {
    const { action } = route.request().postDataJSON();
    agent.sent.push(action);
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
  await editor.getByLabel('Name').fill('Star Rail Station');
  await editor.getByLabel('Honkai: Star Rail').fill('https://starrailstation.example.invalid/warps');
  await editor.getByRole('button', { name: 'Add', exact: true }).click();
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
  await expect(page.getByRole('dialog', { name: 'Game not running' })).toContainText('Honkai: Star Rail is not running.');
  expect(agent.sent).toEqual([]);
});
