import { expect, test, type Page, type Route } from '@playwright/test';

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
  fields: [
    { key: `${id}Enabled`, type: 'bool', label: 'Enable', default: false },
    number(`${id}Slot`, 'Squad preset slot', 10),
    number(`${id}Mindscape`, `${hero} mindscape`, 6),
  ],
});

const TEAM_SCHEMA = {
  version: 1,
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
  Area: 1, coffee: 80, promoter_column: 3, promoter_row: 1, trainingTarget_column: 2, trainingTarget_row: 1,
  max_cards_per_run: 5, end_screen: 1, OutpostMax: 0, OutpostLock: true, PresetSkip: false, DefaultTeam: 2,
  MiyabiEnabled: false, MiyabiSlot: 2, MiyabiMindscape: 1, YsgEnabled: true, YsgSlot: 3, YsgMindscape: 0,
};

async function withTeamAutomaton(page: Page, writes: unknown[]): Promise<void> {
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.clients[0].automatons = [{
      id: 'Zed-Automaton',
      status: { state: 'idle', macro: '', step: '', run: null, lastEnd: null },
      manifest: {
        app: 'Zed-Automaton', appVersion: '3.3.52', commonsVersion: '2.55.0', launchModes: [], macros: [],
        remoteOps: ['accounts', 'schema', 'read', 'write'], remoteSettings: TEAM_SCHEMA,
      },
    }];
    await route.fulfill({ response, json: body });
  });
  await page.route('**/api/clients/*/command', async (route: Route) => {
    const request = route.request().postDataJSON();
    const op = request.data.request?.op;
    let result: Record<string, unknown> = { ok: true, applied: 'now' };
    if (op === 'accounts') {
      result = { ok: true, accounts: [{ id: '0', name: 'Yamato' }] };
    } else if (op === 'read') {
      result = { ok: true, values: TEAM_VALUES, pending: false };
    } else if (op === 'write') {
      writes.push(request.data.request);
    }
    await route.fulfill({ json: { ok: true, result } });
  });
}

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('the teams sit on their own tab, each with its switch in the header', async ({ page }) => {
  const writes: unknown[] = [];
  await withTeamAutomaton(page, writes);
  await page.goto('/');
  const cog = page.getByRole('button', { name: 'Settings for Zed-Automaton' });
  await expect(cog).toBeEnabled({ timeout: 15_000 });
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
