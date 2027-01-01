import { expect, test, type Page, type Route } from '../test';

// Playwright drives Chromium through CDP Input.dispatchMouseEvent: trusted pointer events with real hit
// testing, not element.click(). A button hidden under another element fails here like it would for a user.
// The manager runs in standalone mode with no automatons: the local PC is the one online client.

// Same teardown race as stage.spec.ts: a polled /api/clients route.fetch can outlive the page.
test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('the shell shows the manager and the local client', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByText('Manager online')).toBeVisible({ timeout: 15_000 });
  await expect(page.getByTestId('version')).toHaveText(/^v\d+\.\d+\.\d+$/);
  // the local agent may connect after the first poll; the next one comes 8 s later
  await expect(page.getByTestId('client-card')).toHaveCount(1, { timeout: 15_000 });
  await expect(page.getByTestId('clients-count')).toHaveText('1/1 online');

  const card = page.getByTestId('client-card');
  await expect(card.locator('.state-pill')).toHaveText('online');
  await expect(card.locator('select.sel-auto')).toContainText('(no automatons)');
  await expect(card.getByRole('button', { name: 'Run', exact: true })).toBeDisabled();
  await expect(card.getByRole('button', { name: 'Pick an automaton first' })).toBeDisabled();
});

test('removing a client asks first, and Escape or Cancel keep it', async ({ page }) => {
  await page.goto('/');
  const card = page.getByTestId('client-card');
  await expect(card).toHaveCount(1, { timeout: 15_000 });
  const remove = card.getByRole('button', { name: 'Force-remove from registry' });
  const client = (await (await page.request.get('/api/clients')).json()).clients[0] as { clientId: string; name: string };

  await remove.click();
  const dialog = page.getByRole('dialog', { name: `Remove ${client.name || client.clientId}?`, exact: true });
  await expect(dialog.locator('.confirm-desc')).toHaveText('This removes the PC and its data from Manager.');
  await expect(dialog.getByRole('button', { name: 'Remove client' })).toHaveClass(/danger-solid/);
  await expect(dialog.getByRole('button', { name: 'Cancel' })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);

  await remove.click();
  await dialog.getByRole('button', { name: 'Cancel' }).click();
  await expect(dialog).toHaveCount(0);
  await expect(card).toHaveCount(1);
});

test('the header actions are evenly spaced, with the refresh spinner slot before them', async ({ page }) => {
  await page.goto('/');
  const actions = page.locator('.hdr-actions');
  await expect(actions.getByRole('button')).toHaveCount(3);
  const [spinner, bell, theme, settings] = await actions.locator(':scope > *').evaluateAll((items) =>
    items.map((item) => {
      const { left, right, width } = item.getBoundingClientRect();
      return { left, right, width, busy: item.classList.contains('hdr-busy') };
    }),
  );
  expect(spinner.busy).toBe(true);
  // reserved while idle too, so a refresh moves nothing
  expect(spinner.width).toBeGreaterThan(0);
  expect(spinner.right).toBeLessThan(bell.left);
  expect(theme.left - bell.right).toBeCloseTo(settings.left - theme.right, 1);
});

test('the theme toggle flips light and dark', async ({ page }) => {
  await page.goto('/');
  const html = page.locator('html');
  const before = await html.getAttribute('data-theme');
  await page.getByRole('button', { name: 'Toggle light / dark' }).click();
  await expect(html).toHaveAttribute('data-theme', before === 'light' ? 'dark' : 'light');
});

// ---- an automaton on the local PC, invented here: the real agent has none in this setup ----

const AUTOMATON = {
  id: 'Test-Automaton',
  status: { state: 'idle', macro: '', step: '', run: null, lastEnd: null },
  manifest: {
    app: 'Test-Automaton',
    appVersion: '1.2.3',
    commonsVersion: '4.5.6',
    launchModes: [
      { key: 'launch_menu', label: 'Launch menu', needsStage: false, endsInGame: true },
      { key: 'dailies', label: 'Do dailies', needsStage: false, endsInGame: false },
    ],
    macros: [
      { id: 'claim_mail', label: 'Claim Mail', section: 'Individual macros', needsGui: false, stagePicker: null },
      { id: 'farm', label: 'Farm', section: 'Individual macros', needsGui: true, stagePicker: 'combat' },
      { id: 'watch', label: 'Watch', section: 'Individual macros', needsGui: true, stagePicker: null },
    ],
    remoteOps: ['accounts', 'schema', 'read', 'write', 'status', 'launch', 'macro'],
    remoteSettings: {
      version: 1,
      groups: [
        {
          title: 'Dailies',
          fields: [
            { key: 'Area', type: 'choice', label: 'Area', default: 1, choices: [{ value: 1, label: 'North' }, { value: 2, label: 'South' }] },
            { key: 'Temple', type: 'bool', label: 'Temple', default: false, shown_when: ['Area', 2] },
            { key: 'PerRun', type: 'number', label: 'Per run', default: 5, min: 0, max: 99 },
          ],
        },
      ],
    },
  },
};

function agentReply(request: { action: string; data: { request?: { op: string } } }): Record<string, unknown> {
  if (request.action === 'run') {
    return { ok: false, error: 'busy', detail: 'Test-Automaton runs Do dailies' };
  }
  const op = request.data.request?.op;
  if (op === 'accounts') {
    return { ok: true, accounts: [{ id: '0', name: 'Main' }] };
  }
  if (op === 'read') {
    return { ok: true, values: { Area: 1, Temple: false, PerRun: 5 }, pending: false };
  }
  return { ok: true, applied: 'next_run' };
}

async function withInventedAutomaton(page: Page, writes: unknown[]): Promise<void> {
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.clients[0].automatons = [AUTOMATON];
    await route.fulfill({ response, json: body });
  });
  await page.route('**/api/clients/*/command', async (route: Route) => {
    const request = route.request().postDataJSON();
    if (request.data.request?.op === 'write') {
      writes.push(request.data.request);
    }
    await route.fulfill({ json: { ok: true, result: agentReply(request) } });
  });
}

test('a run refusal shows the automaton reason', async ({ page }) => {
  await withInventedAutomaton(page, []);
  await page.goto('/');
  const card = page.getByTestId('client-card');
  const picker = card.getByLabel('Launch mode');
  await expect(picker).toBeEnabled({ timeout: 15_000 });

  await expect(picker.locator('option', { hasText: 'Launch menu' })).toHaveCount(0);
  await expect(picker.locator('option', { hasText: 'Watch' })).toHaveCount(0);
  await expect(picker.locator('option', { hasText: 'Farm' })).not.toHaveAttribute('disabled', '');
  await picker.selectOption({ label: 'Do dailies' });
  await card.getByRole('button', { name: 'Run', exact: true }).click();

  const dialog = page.getByRole('dialog', { name: 'run failed' });
  await expect(dialog).toContainText('busy: Test-Automaton runs Do dailies');
  await dialog.getByRole('button', { name: 'OK' }).click();
  await expect(dialog).toHaveCount(0);
});

test('the settings editor writes only the changed values', async ({ page }) => {
  const writes: unknown[] = [];
  await withInventedAutomaton(page, writes);
  await page.goto('/');
  const cog = page.getByRole('button', { name: 'Settings for Test-Automaton' });
  await expect(cog).toBeEnabled({ timeout: 15_000 });

  await cog.click();
  const modal = page.getByRole('dialog', { name: 'Test-Automaton settings' });
  await expect(modal).toContainText('v1.2.3 - commons 4.5.6');
  // a single group stays in one column, so the dialog keeps its narrow width
  expect((await modal.boundingBox())?.width).toBeLessThanOrEqual(620);
  await expect(modal.getByLabel('Area')).toBeVisible();
  await expect(modal.getByText('Temple')).toHaveCount(0);

  await modal.getByLabel('Area').selectOption({ label: 'South' });
  await modal.locator('.settings-row', { hasText: 'Temple' }).locator('.track').click();
  await modal.locator('.settings-row', { hasText: 'Per run' }).getByText('+').click();
  await modal.getByRole('button', { name: 'Save' }).click();

  const notice = page.getByRole('dialog', { name: 'Settings saved' });
  await expect(notice).toContainText('takes effect on the next run');
  await notice.getByRole('button', { name: 'OK' }).click();
  expect(writes).toEqual([{ op: 'write', account: '0', values: { Area: 2, Temple: true, PerRun: 6 }, source: 'dashboard' }]);

  await cog.click();
  await expect(modal).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(modal).toHaveCount(0);
});
