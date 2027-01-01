import { expect, test, type Page, type Route } from '../test';

// Calendar filters against the real manager: "Hide events like this..." on a seeded user item opens Settings >
// Sources with the rule prefilled, the "N hidden" toggle, and the rule list there (a bad regex refused with the
// server's reason, delete). "Mark as duplicate" needs one item from each source, which a test cannot make the real feeds
// publish: there /api/calendar gets two invented source rows added by page.route, and the link routes are answered
// by page.route too.

const KEY = 'zzz:file:manual:UserE2eTcg';
const NAME = 'E2E Genius TCG: Heated Battle';
const ENNEAD_KEY = 'zzz:events:9001:E2E Card Clash';
const API_KEY = 'zzz:aw:events:e2e-tcg-heated-battle';
const HOUR = 3600;
const DAY = 86400;

async function clearRules(page: Page): Promise<void> {
  const rules = ((await (await page.request.get('/api/calendar/rules')).json()) as { rules: { id: string }[] }).rules;
  for (const rule of rules) {
    await page.request.delete(`/api/calendar/rules/${rule.id}`);
  }
}

function zzzCard(page: Page) {
  return page.locator('[data-testid="event-card"][data-game="zzz"]');
}

function cardRow(page: Page, key: string) {
  return zzzCard(page).locator(`[data-testid="cal-row"][data-key="${key}"]`);
}

test.afterEach(async ({ page }) => {
  await clearRules(page);
  await page.request.put('/api/calendar/sources/ennead', { data: { enabled: true } });
});

test('one switch per source for every game, saved with Settings', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.locator('#settingsModal');
  await settings.getByRole('tab', { name: 'Sources' }).click();
  await expect(settings.locator('.source-row')).toHaveCount(2);
  const ennead = settings.getByLabel('Ennead', { exact: true });
  await expect(ennead).toBeChecked();
  await settings.locator('.source-row[data-source="ennead"] .track').click();
  await expect(ennead).not.toBeChecked();
  await settings.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(settings).toHaveCount(0);
  const report = (await (await page.request.get('/api/calendar/sources')).json()).sources;
  expect([report.ennead.enabled, report.automatonworks.enabled]).toEqual([false, true]);

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await settings.getByRole('tab', { name: 'Sources' }).click();
  await expect(settings.locator('.source-row[data-source="ennead"] .source-count')).toHaveText('0 shown');
  await expect(ennead).not.toBeChecked();
});

test('Sources separates fetch status from counts and fits long rules on a narrow phone', async ({ page }) => {
  const sources = {
    ennead: { enabled: true, okAt: null, shown: 0, errors: [{ game: 'zzz', error: 'Timed out' }] },
    automatonworks: { enabled: true, okAt: 1767139200, shown: 123, errors: [] },
  };
  const rules = [{ id: 'example', game: 'any', category: 'any', source: 'any', action: 'mute', match: 'regex', text: '^' + 'x'.repeat(50) }];
  await page.route('**/api/calendar/sources', (route) => route.fulfill({ json: { sources } }));
  await page.route('**/api/calendar/rules', (route) => route.fulfill({ json: { rules } }));
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.locator('#settingsModal');
  await settings.getByRole('tab', { name: 'Sources' }).click();
  await expect(settings.locator('.source-count')).toHaveText(['0 shown', '123 shown']);
  await expect(settings.locator('.source-row .sub')).toHaveText(['Never fetched', /^Fetched /]);
  await expect(settings.locator('.source-error')).toHaveText('Zenless Zone Zero: Timed out');
  await expect(settings.locator('.rule-text')).toContainText('Mute if title matches /^x');
  await page.setViewportSize({ width: 320, height: 640 });
  for (const row of await settings.locator('.source-row, .rule-item, [data-clear-game]').all()) {
    expect(await row.evaluate((node) => node.scrollWidth > node.clientWidth)).toBe(false);
  }
});

test('Add rule keeps validation and help next to the controls and edits only the draft', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.locator('#settingsModal');
  await settings.getByRole('tab', { name: 'Sources' }).click();
  await settings.getByRole('button', { name: 'Add rule' }).click();
  const editor = page.getByRole('dialog', { name: 'New filter rule' });
  const title = editor.getByLabel('Title text');
  const add = editor.getByRole('button', { name: 'Add rule', exact: true });
  await expect(editor.getByText('Save in Settings to activate.')).toBeVisible();
  await expect(title).toHaveAccessibleDescription('Ignores case and punctuation.');
  await expect(editor.getByText('Hide from the calendar and silence notifications.')).toBeVisible();
  await add.click();
  await expect(title).toBeFocused();
  await expect(title).toHaveAccessibleDescription('Enter title text.');
  await title.fill('tcg');
  await expect(editor.getByRole('alert')).toHaveCount(0);
  await editor.getByRole('button', { name: 'Regex' }).click();
  await expect(title).toHaveAccessibleDescription('Python regex on the original title. Ignores case.');
  await editor.getByRole('button', { name: 'Mute' }).click();
  await expect(editor.getByText('Keep visible without notifications.')).toBeVisible();
  await expect(editor.getByText('Hide from the calendar and silence notifications.')).toHaveCount(0);
  await page.setViewportSize({ width: 320, height: 640 });
  await expect(title).toHaveValue('tcg');
  expect(await editor.locator('.modal-body').evaluate((node) => node.scrollWidth > node.clientWidth)).toBe(false);
  await add.click();
  await expect(settings.getByTestId('filter-rules')).toContainText('Mute if title matches /tcg/');
  await settings.getByRole('button', { name: 'Cancel', exact: true }).click();
  expect((await (await page.request.get('/api/calendar/rules')).json()).rules).toEqual([]);
});

test('Hide events like this, the hidden toggle, and the rule list in Sources', async ({ page }) => {
  await clearRules(page);
  const now = Math.floor(Date.now() / 1000);
  const seeded = await page.request.post('/api/calendar/items', {
    data: { game: 'zzz', key: KEY, category: 'event', name: NAME, startTime: now - HOUR, endTime: now + (3 * DAY) },
  });
  expect(seeded.ok()).toBeTruthy();
  await page.goto('/');
  await expect(cardRow(page, KEY)).toBeVisible({ timeout: 15_000 });

  await cardRow(page, KEY).getByRole('button', { name: 'Edit item' }).click();
  const item = page.locator('#reminderModal');
  await expect(item.getByTestId('origin-badge')).toHaveAttribute('data-tip', 'Custom, local only');
  await expect(item.getByTestId('item-source')).toHaveText('Custom');
  await item.getByRole('button', { name: 'Hide events like this...' }).click();
  await expect(item).toHaveCount(0);
  const settings = page.locator('#settingsModal');
  await expect(settings.getByRole('tab', { name: 'Sources' })).toHaveAttribute('aria-selected', 'true');
  const editor = page.locator('#ruleEditorModal');
  await expect(editor.getByLabel('Title text')).toHaveValue('e2e genius tcg heated battle');
  await expect(editor.getByLabel('Game')).toHaveValue('zzz');
  await expect(editor.getByLabel('Type')).toHaveValue('event');
  await expect(editor.getByRole('button', { name: 'Hide' })).toHaveAttribute('aria-pressed', 'true');
  await editor.getByLabel('Title text').fill('e2e genius tcg');
  await editor.getByRole('button', { name: 'Add rule', exact: true }).click();
  await expect(editor).toHaveCount(0);
  const rule = settings.getByTestId('filter-rules').locator('.rule-item');
  await expect(rule.getByText('Hide if title contains "e2e genius tcg"', { exact: true })).toBeVisible();
  await expect(rule.locator('.sub')).toHaveText('ZZZ, Events, Any source');
  await expect(settings.getByLabel('AutomatonWorks API', { exact: true })).toBeChecked();
  await settings.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(settings).toHaveCount(0);
  await expect(cardRow(page, KEY)).toHaveCount(0);

  const toggle = zzzCard(page).getByRole('button', { name: '1 hidden' });
  await toggle.click();
  await expect(cardRow(page, KEY)).toHaveClass(/is-hidden/);
  await expect(cardRow(page, KEY).locator('.cal-hidden')).toHaveText('hidden');
  await toggle.click();
  await expect(cardRow(page, KEY)).toHaveCount(0);

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await settings.getByRole('tab', { name: 'Sources' }).click();
  await rule.getByRole('button', { name: 'Edit' }).click();
  await editor.getByRole('button', { name: 'Regex' }).click();
  await editor.getByLabel('Title text').fill('e2e(');
  await editor.getByRole('button', { name: 'Apply' }).click();
  await settings.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(settings.getByRole('alert')).toContainText('invalid regex');
  await settings.getByRole('button', { name: 'Cancel' }).click();
  await expect(settings).toHaveCount(0);

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await settings.getByRole('tab', { name: 'Sources' }).click();
  await expect(rule).toHaveText(/contains "e2e genius tcg"/);
  await rule.getByRole('button', { name: 'Delete' }).click();
  await page.getByRole('dialog', { name: 'Delete the rule?' }).getByRole('button', { name: 'Delete' }).click();
  await expect(rule).toHaveCount(0);
  await settings.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(settings).toHaveCount(0);
  await expect(cardRow(page, KEY)).toBeVisible();
  await expect(zzzCard(page).getByRole('button', { name: /hidden$/ })).toHaveCount(0);
});

function sourceRow(key: string, origin: string, name: string, now: number) {
  const start = now - HOUR;
  const end = now + (2 * DAY);
  return {
    key, fileKey: key, game: 'zzz', origin, category: 'event', name, startTime: start, endTime: end,
    baseStart: start, baseEnd: end, done: false, doneOccurrence: null, redH: null, amberH: null, leadH: null,
    repeatDays: 0, repeatMonthlyDay: 0, daysPerWeek: 0, doneCount: 0, doneWeek: null, remindAt: null,
    reminderDueAt: null, snoozedUntil: null, icon: '', userEdited: false, multiplier: 0, upstream: null,
    serverFields: [], supersededBy: null, forAccount: null, account: '', level: 'normal', soon: true, preview: false, pending: false,
    snoozed: false, snoozeMax: end, recurring: false, reminderDue: false, editedFields: [], revertable: false,
    hidden: false, muted: false, twin: null,
  };
}

test('Mark as duplicate links an Ennead item with its AutomatonWorks API twin, and Unmark undoes it', async ({ page }) => {
  let linked = false;
  const sent: unknown[] = [];
  await page.route('**/api/calendar', async (route: Route) => {
    const answer = await route.fetch();
    const payload = await answer.json();
    const now = Math.floor(Date.now() / 1000);
    const ennead = sourceRow(ENNEAD_KEY, 'api', 'E2E Card Clash', now);
    const api = sourceRow(API_KEY, 'automatonworks', 'E2E "TCG" Heated Battle', now);
    payload.items.zzz = [
      ...(payload.items.zzz ?? []),
      linked ? { ...ennead, twin: { key: API_KEY, name: api.name, origin: 'automatonworks', linked: true } } : ennead,
      ...(linked ? [] : [api]),
    ];
    await route.fulfill({ response: answer, json: payload });
  });
  await page.route('**/api/calendar/links', async (route: Route) => {
    sent.push({ method: route.request().method(), body: route.request().postDataJSON() });
    linked = route.request().method() === 'POST';
    await route.fulfill({ json: linked ? { linked: true } : { ok: true } });
  });
  await page.goto('/');
  await expect(cardRow(page, API_KEY)).toBeVisible({ timeout: 15_000 });

  await cardRow(page, ENNEAD_KEY).getByRole('button', { name: 'Edit item' }).click();
  const item = page.locator('#reminderModal');
  await expect(item.getByTestId('origin-badge')).toHaveAttribute('data-tip', 'From Ennead (api.ennead.cc)');
  await expect(item.getByTestId('item-source')).toHaveText('Ennead API');
  await item.getByRole('button', { name: 'Mark as duplicate' }).click();
  const picker = page.locator('#linkPickerModal');
  await picker.getByLabel('Search').fill('tcg');
  await picker.getByRole('button', { name: /E2E "TCG" Heated Battle/ }).click();
  await expect(item).toHaveCount(0);
  expect(sent[0]).toEqual({ method: 'POST', body: { key: ENNEAD_KEY, otherKey: API_KEY } });
  await expect(cardRow(page, API_KEY)).toHaveCount(0);

  await cardRow(page, ENNEAD_KEY).getByRole('button', { name: 'Edit item' }).click();
  await expect(item.getByTestId('origin-badge')).toHaveAttribute(
    'data-tip', 'From Ennead (api.ennead.cc) and the AutomatonWorks API ("E2E "TCG" Heated Battle", linked by you)');
  await item.getByRole('button', { name: 'Unmark duplicate' }).click();
  await expect(item).toHaveCount(0);
  expect(sent[1]).toEqual({ method: 'DELETE', body: { key: ENNEAD_KEY } });
  await expect(cardRow(page, API_KEY)).toBeVisible();
});

/** The "Mark as duplicate" picker of the row `key`, on a ZZZ calendar holding only these rows. */
async function openPicker(page: Page, rows: ReturnType<typeof sourceRow>[], key: string) {
  await page.route('**/api/calendar', async (route: Route) => {
    const answer = await route.fetch();
    const payload = await answer.json();
    payload.items.zzz = rows;
    await route.fulfill({ response: answer, json: payload });
  });
  await page.goto('/');
  await cardRow(page, key).getByRole('button', { name: 'Edit item' }).click();
  await page.locator('#reminderModal').getByRole('button', { name: 'Mark as duplicate' }).click();
  return page.locator('#linkPickerModal');
}

test('the duplicate picker shows the event, groups the other source by dates and recovers from an empty search', async ({ page }) => {
  const now = Math.floor(Date.now() / 1000);
  const ennead = sourceRow(ENNEAD_KEY, 'api', `E2E Card Clash ${'x'.repeat(60)}`, now);
  const api = sourceRow(API_KEY, 'automatonworks', 'E2E "TCG" Heated Battle', now);
  const later = sourceRow(`${API_KEY}-later`, 'automatonworks', `E2E Later ${'y'.repeat(60)}`, now + (10 * DAY));
  const picker = await openPicker(page, [later, ennead, api], ENNEAD_KEY);
  const current = picker.getByTestId('link-current');
  await expect(current.locator('strong')).toHaveText(ennead.name);
  await expect(current.locator('.sub')).toHaveText(['Ennead', /.+ to .+/]);

  const search = picker.getByLabel('Search');
  await expect(search).toHaveAttribute('placeholder', 'Search AutomatonWorks API by title');
  await expect(picker.getByRole('heading', { level: 3 })).toHaveText(['Overlapping dates', 'Other dates']);
  await expect(picker.getByRole('region', { name: 'Overlapping dates' }).getByRole('button')).toHaveText(/Heated Battle.* to .*Link/);
  await expect(picker.getByRole('region', { name: 'Other dates' }).getByRole('button')).toHaveText(/E2E Later.* to .*Link/);

  await search.fill('later');
  await expect(picker.getByRole('heading', { level: 3 })).toHaveText(['Other dates']);
  await search.fill('nothing like it');
  await expect(picker.locator('.link-pick')).toHaveCount(0);
  await expect(picker.getByRole('status')).toHaveText('No matches');
  await picker.getByRole('button', { name: 'Clear search' }).click();
  await expect(search).toHaveValue('');
  await expect(search).toBeFocused();
  await expect(picker.locator('.link-pick')).toHaveCount(2);

  await page.setViewportSize({ width: 320, height: 640 });
  for (const part of await picker.locator('.modal-body, .link-list, .link-pick').all()) {
    expect(await part.evaluate((node) => node.scrollWidth > node.clientWidth)).toBe(false);
  }
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('the duplicate picker of an API item searches Ennead, and says so when there is nothing to link', async ({ page }) => {
  const api = sourceRow(API_KEY, 'automatonworks', 'E2E "TCG" Heated Battle', Math.floor(Date.now() / 1000));
  const picker = await openPicker(page, [api], API_KEY);
  await expect(picker.getByTestId('link-current').locator('.sub').first()).toHaveText('AutomatonWorks API');
  const search = picker.getByLabel('Search');
  await expect(search).toHaveAttribute('placeholder', 'Search Ennead by title');
  await expect(picker.getByText('No Ennead item to link with.')).toBeVisible();
  await search.fill('tcg');
  await expect(picker.getByText('No Ennead item to link with.')).toBeVisible();
  await expect(picker.getByRole('button', { name: 'Clear search' })).toHaveCount(0);
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('Reset explains what is lost, then resets only the chosen game and updates the source report', async ({ page }) => {
  const sent: unknown[] = [];
  await page.route('**/api/calendar/sources/clear', async (route: Route) => {
    sent.push(route.request().postDataJSON());
    const report = await (await page.request.get('/api/calendar/sources')).json();
    await route.fulfill({ json: { removed: 37, sources: report.sources } });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.locator('#settingsModal');
  await settings.getByRole('tab', { name: 'Sources' }).click();
  const zzz = settings.locator('[data-clear-game="zzz"]');
  await expect(settings.getByText('Delete and fetch imported events again. Custom events stay.')).toHaveCount(1);
  const reset = zzz.getByRole('button', { name: 'Reset...' });
  const dialog = page.getByRole('dialog', { name: 'Reset imported events for Zenless Zone Zero?' });
  await reset.click();
  await expect(dialog).toContainText('edits, reminders, snoozes, completion marks and duplicate links');
  await expect(dialog).toContainText('Custom events and filter rules stay.');
  await dialog.getByRole('button', { name: 'Cancel' }).click();
  expect(sent).toEqual([]);

  await reset.click();
  await dialog.getByRole('button', { name: 'Reset events' }).click();
  await expect(zzz.getByRole('status')).toHaveText('37 imported events removed.');
  expect(sent).toEqual([{ game: 'zzz' }]);
  await expect(settings).toBeVisible();
});
