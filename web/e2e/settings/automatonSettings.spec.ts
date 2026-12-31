import { expect, test, type Page, type Route } from '../test';

// The per-automaton settings modal with a team block: General and Teams tabs, the default team on top of the
// Teams tab and each team's switch in its group header. The automaton and its agent's replies are invented and
// put into the client list by page.route, like clients.spec.ts does.

const number = (key: string, label: string, max: number): Record<string, unknown> => (
  { key, type: 'number', label, default: 1, min: 0, max }
);

const team = (id: string, label: string, hero: string): Record<string, unknown> => ({
  title: label,
  tab: 'Teams',
  toggle: `${id}Enabled`,
  team: {
    id: id === 'Miyabi' ? 1 : 2, default_key: 'DefaultTeam', slot_key: `${id}Slot`, mindscape_key: `${id}Mindscape`,
    labels: id === 'Ysg' ? [label, 'Zhao, Sunna and Ye Shunguang'] : [],
  },
  fields: [
    { key: `${id}Enabled`, type: 'bool', label: 'Enable', default: false },
    number(`${id}Slot`, 'Squad preset slot', 10),
    number(`${id}Mindscape`, `${hero} mindscape`, 6),
  ],
});

const TEAM_SCHEMA = {
  version: 1,
  includeFirst: true,
  groups: [
    {
      title: 'Dailies',
      fields: [
        { key: 'Area', type: 'choice', label: 'Dailies area', default: 1, help: 'Where dailies run.',
          choices: [{ value: 1, label: 'Sixth Street' }, { value: 2, label: 'Waifei' }] },
        { key: 'coffee', type: 'choice', label: 'Daily coffee', default: 80, help: 'Coffee to drink daily.',
          choices: [{ value: 80, label: '80' }, { value: 60, label: '60' }] },
        { ...number('promoter_column', 'Promoter column', 8), help: 'Promoter grid column.' },
        { ...number('promoter_row', 'Promoter row', 3), help: 'Promoter grid row.' },
      ],
    },
    {
      title: 'Training target',
      fields: [
        { ...number('trainingTarget_column', 'Column', 6), help: 'Character to target. 0 = none.' },
        { ...number('trainingTarget_row', 'Row', 9), help: 'Character to target. 0 = none.' },
      ],
    },
    {
      title: 'Run options',
      fields: [
        { ...number('max_cards_per_run', 'Max cards per run', 5), help: 'Cards used per run.' },
        { key: 'end_screen', type: 'choice', label: 'End screen', default: 1, help: 'Screen to finish on.',
          choices: [{ value: 1, label: 'Events' }, { value: 0, label: 'Bag' }] },
      ],
    },
    {
      title: 'Outpost Commissions',
      fields: [
        { key: 'Agents', type: 'roster', fallback: 'multi_choice', label: 'Hollow Zero agents', default: [11],
          choices: [{ value: 11, label: 'Anby' }, { value: 22, label: 'Jane' }] },
        { ...number('OutpostMax', 'Commissions per run', 999), help: 'Commissions per run. 0 = no limit.', disabled_by: 'OutpostLock' },
        { key: 'OutpostLock', type: 'bool', label: 'Lock at weekly cap', default: false, help: 'Stop at 1000 weekly points.' },
      ],
    },
    {
      title: 'Preset stage',
      fields: [
        { key: 'PresetSkip', type: 'bool', label: 'Skip stage picker', default: false, help: 'Run saved stage, no picker.' },
      ],
    },
    {
      title: '',
      tab: 'Teams',
      fields: [{
        key: 'DefaultTeam', type: 'choice', label: 'Default team used', default: 0,
        choices: [{ value: 0, label: 'None' }, { value: 1, label: 'Yuzuha, Astra and Miyabi' }, { value: 2, label: 'Sunna, Zhao and Ye Shunguang' }],
      }],
    },
    team('Miyabi', 'Yuzuha, Astra and Miyabi', 'Miyabi'),
    team('Ysg', 'Sunna, Zhao and Ye Shunguang', 'Ye Shunguang'),
  ],
};

const TEAM_VALUES = {
  Agents: [11],
  Area: 1, coffee: 80, promoter_column: 3, promoter_row: 1, trainingTarget_column: 2, trainingTarget_row: 1,
  max_cards_per_run: 5, end_screen: 1, OutpostMax: 0, OutpostLock: true, PresetSkip: false, DefaultTeam: 2,
  MiyabiEnabled: false, MiyabiSlot: 2, MiyabiMindscape: 1, YsgEnabled: true, YsgSlot: 3, YsgMindscape: 0,
};

async function withTeamAutomaton(page: Page, writes: unknown[], pending = false): Promise<void> {
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.clients[0].name = 'Desktop-Yamato';
    body.clients[0].automatons = [{
      id: 'Zed-Automaton',
      status: { state: 'idle', macro: '', step: '', run: null, lastEnd: null },
      manifest: {
        app: 'Zed-Automaton', appVersion: '3.3.52', commonsVersion: '2.55.0', launchModes: [], macros: [],
        accountModes: ['daily'], remoteOps: ['accounts', 'schema', 'read', 'write'], remoteSettings: TEAM_SCHEMA,
      },
    }];
    await route.fulfill({ response, json: body });
  });
  await page.route('**/api/clients/*/command', async (route: Route) => {
    const request = route.request().postDataJSON();
    const op = request.data.request?.op;
    let result: Record<string, unknown> = { ok: true, applied: 'now' };
    if (op === 'accounts') {
      result = { ok: true, accounts: [{ id: '0', name: 'Yamato' }, { id: '7', name: 'Alt' }], active: '0' };
      if (request.data.request.includeFirst) {
        result.first = { values: TEAM_VALUES, pending };
      }
    } else if (op === 'read') {
      const values = request.data.request.account === '7' ? { ...TEAM_VALUES, Area: 2, Agents: [22], YsgMindscape: 1 } : TEAM_VALUES;
      result = { ok: true, values, pending: false };
    } else if (op === 'write') {
      writes.push(request.data.request);
    }
    await route.fulfill({ json: { ok: true, result } });
  });
}

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('switching accounts preserves edits until discard is confirmed', async ({ page }) => {
  const writes: unknown[] = [];
  await withTeamAutomaton(page, writes, true);
  await page.goto('/');
  await page.locator('#clients .run-account select').selectOption('0');
  await page.getByRole('button', { name: 'Settings for Zed-Automaton' }).click();
  const modal = page.getByRole('dialog', { name: 'Zed-Automaton settings', exact: true });
  const account = modal.getByRole('combobox', { name: 'Account', exact: true });
  const coffee = modal.getByLabel('Daily coffee');
  const unsaved = modal.getByText('Unsaved changes');
  await expect(modal.getByText('Desktop-Yamato')).toBeVisible();
  await expect(modal.getByText('v3.3.52 - commons 2.55.0')).toBeVisible();
  await expect(modal.getByText('Saved changes apply on the next run.')).toBeVisible();
  await expect(modal.getByText('Coffee to drink daily.')).toBeVisible();
  await coffee.selectOption({ label: '60' });
  await expect(unsaved).toBeVisible();
  await account.selectOption('7');
  await expect(account).toHaveValue('0');
  await expect(modal.getByText('Discard changes to Yamato and switch to Alt?')).toBeVisible();
  await page.setViewportSize({ width: 375, height: 720 });
  await expect(modal.getByRole('button', { name: 'Close' })).toBeInViewport();
  await modal.getByRole('button', { name: 'Stay' }).click();
  await expect(coffee.locator('option:checked')).toHaveText('60');
  await coffee.selectOption({ label: '80' });
  await expect(unsaved).toHaveCount(0);
  await account.selectOption('7');
  await expect(modal.getByLabel('Dailies area').locator('option:checked')).toHaveText('Waifei');
  await coffee.selectOption({ label: '60' });
  await account.selectOption('0');
  await modal.getByRole('button', { name: 'Discard and switch' }).click();
  await expect(coffee.locator('option:checked')).toHaveText('80');
  await expect(account).toHaveValue('0');
  await expect(unsaved).toHaveCount(0);
  await coffee.selectOption({ label: '60' });
  await account.selectOption('7');
  await modal.getByRole('button', { name: 'Save' }).click();
  await expect(modal).toHaveCount(0);
  expect(writes).toEqual([{ op: 'write', account: '0', values: { coffee: 60 }, source: 'dashboard' }]);
});

test('retry repeats the failed account list or individual settings read', async ({ page }) => {
  await withTeamAutomaton(page, []);
  await page.goto('/');
  await page.locator('#clients .run-account select').selectOption('0');
  const failures = new Set(['accounts', 'read']);
  await page.route('**/api/clients/*/command', async (route) => {
    const request = route.request().postDataJSON().data.request;
    if ((request?.includeFirst || request?.account === '7') && failures.delete(request.op)) {
      await route.fulfill({ json: { ok: true, result: { ok: false, error: 'Connection timed out.' } } });
      return;
    }
    await route.fallback();
  });
  await page.getByRole('button', { name: 'Settings for Zed-Automaton' }).click();
  const modal = page.getByRole('dialog', { name: 'Zed-Automaton settings' });
  const retry = modal.getByRole('button', { name: 'Retry' });
  await expect(modal.getByText('Could not load accounts. Connection timed out.')).toBeVisible();
  await retry.click();
  await expect(modal.getByLabel('Daily coffee')).toBeVisible();
  await modal.getByRole('combobox', { name: 'Account', exact: true }).selectOption('7');
  await expect(modal.getByText('Could not load Alt. Connection timed out.')).toBeVisible();
  await retry.click();
  await expect(modal.getByLabel('Dailies area').locator('option:checked')).toHaveText('Waifei');
  await expect(retry).toHaveCount(0);
});

test('game settings reads and saves the account picked on the card', async ({ page }) => {
  const writes: unknown[] = [];
  await withTeamAutomaton(page, writes);
  await page.goto('/');
  await page.locator('#clients .run-account select').selectOption('7');
  await page.getByRole('button', { name: 'Settings for Zed-Automaton' }).click();
  const modal = page.getByRole('dialog', { name: 'Zed-Automaton settings' });
  await expect(modal.getByRole('combobox', { name: 'Account', exact: true })).toHaveValue('7');
  await expect(modal.getByLabel('Dailies area').locator('option:checked')).toHaveText('Waifei');
  await modal.getByText('Hollow Zero agents', { exact: false }).click();
  await expect(modal.getByLabel('Jane')).toBeChecked();
  await expect(modal.getByLabel('Anby')).not.toBeChecked();
  await modal.getByLabel('Anby').check();
  await modal.getByRole('tab', { name: 'Teams' }).click();
  await expect(modal.locator('.line-group-head').getByText('Zhao, Sunna and Ye Shunguang')).toBeVisible();
  await expect(modal.getByLabel('Default team used').locator('option')).toHaveText(['Zhao, Sunna and Ye Shunguang']);
  await modal.getByRole('button', { name: 'Save' }).click();
  await expect(modal).toHaveCount(0);
  expect(writes).toEqual([{ op: 'write', account: '7', values: { Agents: [11, 22] }, source: 'dashboard' }]);
});

test('the teams sit on their own tab, each with its switch in the header', async ({ page }) => {
  const writes: unknown[] = [];
  await withTeamAutomaton(page, writes);
  await page.goto('/');
  const cog = page.getByRole('button', { name: 'Settings for Zed-Automaton' });
  await expect(cog).toBeEnabled({ timeout: 15_000 });
  // the manager remembers the account an earlier test picked
  await page.locator('#clients .run-account select').selectOption('0');
  await cog.click();
  const modal = page.getByRole('dialog', { name: 'Zed-Automaton settings' });

  await expect(modal.getByRole('tab', { name: 'General' })).toHaveAttribute('aria-selected', 'true');
  // two columns: the dialog grows past the 620px of a one-column form
  expect((await modal.boundingBox())?.width).toBeGreaterThan(900);
  await expect(modal.getByText('Dailies area')).toBeVisible();
  await expect(modal.getByText('Default team used')).toHaveCount(0);

  await modal.getByRole('tab', { name: 'Teams' }).click();
  await expect(modal.getByText('Dailies area')).toHaveCount(0);
  await expect(modal.getByLabel('Default team used')).toBeVisible();
  const miyabi = modal.locator('.line-group', { hasText: 'Yuzuha, Astra and Miyabi' });
  await expect(miyabi.locator('#setting-MiyabiSlot')).toBeDisabled();

  await miyabi.locator('.line-group-head .track').click();
  await expect(miyabi.locator('#setting-MiyabiSlot')).toBeEnabled();
  await modal.getByRole('button', { name: 'Save' }).click();
  await expect(modal).toHaveCount(0);
  expect(writes).toEqual([{ op: 'write', account: '0', values: { MiyabiEnabled: true }, source: 'dashboard' }]);
});
