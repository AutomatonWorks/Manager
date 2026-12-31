import { expect, test, type Locator, type Page, type Route } from '../test';
import { dragRow } from '../dragRow';
import { expectMoveButtons } from '../moveButtons';

// Events & Reminders per HoYoLAB account. The test manager has no HoYoLAB login, so /api/calendar, the accounts
// routes and the done route are answered by page.route: two accounts on the ZZZ card, each with its own copy of
// one invented item.

const KEY = 'zzz:file:manual:UserE2eAccounts';
const NAME = 'E2E per-account chore';
const HOUR = 3600;
const DAY = 86400;
const MAIN = { id: 'acc-main', name: 'Main', nickname: 'Pilot' };
const ALT = { id: 'acc-alt', name: 'Alt', nickname: 'Alt' };

interface Mock {
  tracked: string[];
  /** the ZZZ accounts' order, as Manage's arrows set it */
  order: string[];
  /** some game has two accounts; false is the one-account-per-game manager */
  multiAccount: boolean;
  tracking: string;
  done: Record<string, boolean>;
  sent: { path: string; method: string; body: unknown }[];
}

function row(account: string, done: boolean, now: number) {
  const start = now - HOUR;
  const end = now + (2 * DAY);
  return {
    key: KEY, fileKey: KEY, game: 'zzz', origin: 'user', category: 'reminder', name: NAME, startTime: start, endTime: end,
    baseStart: start, baseEnd: end, done, doneOccurrence: null, redH: null, amberH: null, leadH: null,
    repeatDays: 0, repeatMonthlyDay: 0, daysPerWeek: 0, doneCount: 0, doneWeek: null, remindAt: null,
    reminderDueAt: null, snoozedUntil: null, icon: '', userEdited: true, multiplier: 0, upstream: null,
    serverFields: [], supersededBy: null, forAccount: null, account, level: 'normal', soon: true, preview: false,
    pending: false, snoozed: false, snoozeMax: end, recurring: false, reminderDue: false, editedFields: [],
    revertable: false, hidden: false, muted: false, twin: null,
  };
}

function accountsReport(mock: Mock) {
  const open = (id: string): number => (mock.done[id] ? 0 : 1);
  return {
    games: [{
      key: 'zzz',
      label: 'Zenless Zone Zero',
      accounts: [
        { ...MAIN, level: 58, open: open(MAIN.id), tracked: mock.tracked.includes(MAIN.id) },
        { ...ALT, nickname: null, level: null, open: open(ALT.id), tracked: mock.tracked.includes(ALT.id) },
      ].sort((a, b) => mock.order.indexOf(a.id) - mock.order.indexOf(b.id)),
    }],
    tracking: mock.tracking,
  };
}

async function mockServer(page: Page, mock: Mock): Promise<void> {
  await page.route('**/api/calendar', async (route: Route) => {
    const answer = await route.fetch();
    const payload = await answer.json();
    const now = Math.floor(Date.now() / 1000);
    const tracked = [MAIN, ALT].filter((account) => mock.tracked.includes(account.id))
      .sort((a, b) => mock.order.indexOf(a.id) - mock.order.indexOf(b.id));
    payload.accounts = { ...payload.accounts, zzz: tracked };
    payload.tracking = mock.tracking;
    payload.multiAccount = mock.multiAccount;
    payload.items = { ...payload.items, zzz: tracked.map((account) => row(account.id, mock.done[account.id] ?? false, now)) };
    await route.fulfill({ response: answer, json: payload });
  });
  await page.route('**/api/calendar/accounts', async (route: Route) => {
    if (route.request().method() === 'PUT') {
      const body = route.request().postDataJSON() as { account: string; tracked: boolean };
      mock.sent.push({ path: 'accounts', method: 'PUT', body });
      mock.tracked = body.tracked ? [...mock.tracked, body.account] : mock.tracked.filter((id) => id !== body.account);
    }
    await route.fulfill({ json: accountsReport(mock) });
  });
  await page.route('**/api/calendar/accounts/order', async (route: Route) => {
    const body = route.request().postDataJSON() as { game: string; accounts: string[] };
    mock.sent.push({ path: 'order', method: 'PUT', body });
    mock.order = body.accounts;
    await route.fulfill({ json: accountsReport(mock) });
  });
  await page.route('**/api/calendar/tracking', async (route: Route) => {
    const body = route.request().postDataJSON() as { account: string };
    mock.sent.push({ path: 'tracking', method: 'PUT', body });
    mock.tracking = body.account;
    await route.fulfill({ json: { tracking: body.account } });
  });
  await page.route('**/api/calendar/done', async (route: Route) => {
    const body = route.request().postDataJSON() as { account: string; done: boolean };
    mock.sent.push({ path: 'done', method: 'POST', body });
    mock.done[body.account] = body.done;
    await route.fulfill({ json: { ok: true } });
  });
}

function zzzCard(page: Page) {
  return page.locator('[data-testid="event-card"][data-game="zzz"]');
}

function newMock(tracked: string[]): Mock {
  return { tracked, order: [MAIN.id, ALT.id], multiAccount: true, tracking: '', done: {}, sent: [] };
}

test('account headings appear only after Manage enables a second account for this game', async ({ page }) => {
  const mock = newMock([MAIN.id]);
  await mockServer(page, mock);
  await page.goto('/');
  const sections = zzzCard(page).getByTestId('cal-account');
  await expect(sections).toHaveCount(1);
  await expect(sections.getByTestId('cal-account-head')).toHaveCount(0);
  await expect(page.getByRole('button', { name: /^Account:/ })).toHaveCount(0);

  await zzzCard(page).getByRole('button', { name: 'Manage' }).click();
  const dialog = page.getByRole('dialog', { name: 'Zenless Zone Zero - tracked accounts' });
  const choices = dialog.getByTestId('cal-account-choice');
  await expect(choices).toHaveCount(2);
  await expect(choices.nth(0)).toContainText('Pilot Lv58 1 open');
  await expect(choices.nth(1)).toContainText('1 open');
  await expect(dialog).toContainText('Progress is kept when tracking is off.');
  await expect(dialog.getByLabel('Zenless Zone Zero: Main')).toBeChecked();
  await expect(dialog.getByLabel('Zenless Zone Zero: Alt')).not.toBeChecked();

  // the switch's checkbox is visually hidden, so the click goes to its track
  await choices.nth(1).locator('.track').click();
  await expect(dialog.getByLabel('Zenless Zone Zero: Alt')).toBeChecked();
  await expect.poll(() => mock.sent[0]).toEqual({ path: 'accounts', method: 'PUT', body: { game: 'zzz', account: ALT.id, tracked: true } });
  await dialog.getByRole('button', { name: 'Done' }).click();
  await expect(dialog).toHaveCount(0);
  await expect(sections).toHaveCount(2);
  await expect(sections.getByTestId('cal-account-head')).toHaveText([/Main\s*Pilot/, 'Alt']);
  await expect(page.getByRole('button', { name: 'Account: All accounts' })).toBeVisible();
});

test('each account ticks the item off on its own, and the Tracking filter narrows the card', async ({ page }) => {
  const mock = newMock([MAIN.id, ALT.id]);
  await mockServer(page, mock);
  await page.goto('/');
  const sections = zzzCard(page).getByTestId('cal-account');
  await expect(sections).toHaveCount(2);

  await sections.nth(1).getByRole('button', { name: 'Mark completed' }).click();
  await expect.poll(() => mock.sent[0]).toMatchObject({ path: 'done', body: { account: ALT.id, done: true } });
  await expect(sections.nth(1).getByTestId('cal-row')).toHaveCount(0);
  await expect(sections.nth(0).getByTestId('cal-row')).toHaveCount(1);

  await page.getByRole('button', { name: 'Account: All accounts' }).click();
  const list = page.getByRole('listbox', { name: 'Account' });
  await expect(list.getByRole('option')).toHaveText([/All accounts\s*\d+ open/, /Main\s*1 open\s*ZZZ/, /Alt\s*0 open\s*ZZZ/]);
  await list.getByRole('option', { name: /^Main/ }).click();
  await expect.poll(() => mock.sent[1]).toEqual({ path: 'tracking', method: 'PUT', body: { account: ALT.id } });
  await expect(sections).toHaveCount(1);
  await expect(sections.first().getByTestId('cal-account-head')).toContainText('Alt');
});

test('Manage arrows reorder the accounts at once, and the card follows', async ({ page }) => {
  const mock = newMock([MAIN.id, ALT.id]);
  await mockServer(page, mock);
  await page.goto('/');
  await zzzCard(page).getByRole('button', { name: 'Manage' }).click();
  const dialog = page.getByRole('dialog', { name: 'Zenless Zone Zero - tracked accounts' });
  const choices = dialog.getByTestId('cal-account-choice');
  await expect(dialog.getByRole('button', { name: 'Move Main up' })).toBeDisabled();
  await dialog.getByRole('button', { name: 'Move Alt up' }).click();
  await expect(choices.first()).toHaveAttribute('data-account', ALT.id);
  await expect.poll(() => mock.sent.at(-1)).toEqual({ path: 'order', method: 'PUT', body: { game: 'zzz', accounts: [ALT.id, MAIN.id] } });
  await dialog.getByRole('button', { name: 'Done' }).click();
  await expect(zzzCard(page).getByTestId('cal-account-head').first()).toContainText('Alt');
});

test('Manage drags an account by its name, and puts it back when the order cannot be saved', async ({ page }) => {
  const mock = newMock([MAIN.id, ALT.id]);
  await mockServer(page, mock);
  await page.goto('/');
  await zzzCard(page).getByRole('button', { name: 'Manage' }).click();
  const dialog = page.getByRole('dialog', { name: 'Zenless Zone Zero - tracked accounts' });
  const choices = dialog.getByTestId('cal-account-choice');
  await dragRow(page, choices.nth(0).getByTestId('drag-grip'), choices.nth(1));
  await expect(choices.first()).toHaveAttribute('data-account', ALT.id);
  await expect.poll(() => mock.sent.at(-1)).toEqual({ path: 'order', method: 'PUT', body: { game: 'zzz', accounts: [ALT.id, MAIN.id] } });

  await page.route('**/api/calendar/accounts/order', (route: Route) => route.fulfill({ status: 500, json: { detail: 'disk full' } }));
  await dragRow(page, choices.nth(0).getByTestId('drag-grip'), choices.nth(1));
  await expect(dialog.getByRole('alert')).toContainText("Couldn't save: disk full");
  await expect(choices.first()).toHaveAttribute('data-account', ALT.id);
});

async function openManage(page: Page) {
  await page.goto('/');
  await zzzCard(page).getByRole('button', { name: 'Manage' }).click();
  return page.getByRole('dialog', { name: 'Zenless Zone Zero - tracked accounts' });
}

/** The account routes of a game where only Main is allowed. */
async function mockOneAccount(page: Page): Promise<void> {
  const report = accountsReport(newMock([MAIN.id]));
  report.games[0].accounts = report.games[0].accounts.slice(0, 1);
  await page.route('**/api/calendar/accounts', (route: Route) => route.fulfill({ json: report }));
}

test('a switch that cannot be saved goes back and names the account', async ({ page }) => {
  await mockServer(page, newMock([MAIN.id]));
  const dialog = await openManage(page);
  const choices = dialog.getByTestId('cal-account-choice');
  await expect(choices).toHaveCount(2);
  await expect(dialog.getByRole('alert')).toHaveCount(0);
  await page.route('**/api/calendar/accounts', (route: Route) => route.fulfill({ status: 500, json: { detail: 'disk full' } }));

  await choices.nth(1).locator('.track').click();
  await expect(dialog.getByRole('alert')).toHaveText("Couldn't save Alt: disk full. Tracking is still off.");
  await expect(dialog.getByLabel('Zenless Zone Zero: Alt')).not.toBeChecked();

  await choices.nth(0).locator('.track').click();
  await expect(dialog.getByRole('alert')).toHaveText("Couldn't save Main: disk full. Tracking is still on.");
  await expect(dialog.getByLabel('Zenless Zone Zero: Main')).toBeChecked();
});

test('accounts that fail to load can be retried in place', async ({ page }) => {
  await mockServer(page, newMock([MAIN.id]));
  let failing = true;
  await page.route('**/api/calendar/accounts', (route: Route) =>
    failing ? route.fulfill({ status: 500, json: { detail: 'disk busy' } }) : route.fallback());
  const dialog = await openManage(page);
  await expect(dialog.getByRole('alert')).toHaveText("Couldn't load the accounts: disk busy");
  failing = false;
  await dialog.getByRole('button', { name: 'Retry' }).click();
  await expect(dialog.getByTestId('cal-account-choice')).toHaveCount(2);
  await expect(dialog.getByRole('alert')).toHaveCount(0);
});

test('the accounts have the shared move buttons', async ({ page }) => {
  await mockServer(page, newMock([MAIN.id]));
  const dialog = await openManage(page);
  await expectMoveButtons(page, dialog.getByTestId('cal-account-choice').first());
});

test('a single account has nothing to reorder', async ({ page }) => {
  await mockServer(page, newMock([MAIN.id]));
  await mockOneAccount(page);
  const dialog = await openManage(page);
  await expect(dialog.getByTestId('cal-account-choice')).toHaveCount(1);
  await expect(dialog.getByTestId('drag-grip')).toHaveCount(0);
  await expect(dialog.getByRole('button', { name: /^Move / })).toHaveCount(0);
  await expect(dialog.getByTitle('Drag to reorder')).toHaveCount(0);
  await expect(dialog.getByLabel('Zenless Zone Zero: Main')).toBeChecked();
});

test('on a narrow phone each account and the footer stay on one row', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await mockServer(page, newMock([MAIN.id]));
  const dialog = await openManage(page);
  const first = dialog.getByTestId('cal-account-choice').first();
  const apart = async (one: Locator, other: Locator): Promise<number> => {
    const [a, b] = [(await one.boundingBox())!, (await other.boundingBox())!];
    return Math.abs((a.y + (a.height / 2)) - (b.y + (b.height / 2)));
  };
  // polled: the sheet is still sliding in when it first shows
  await expect.poll(() => apart(first.getByTestId('drag-grip'), first.locator('.track'))).toBeLessThan(2);
  await expect.poll(() => apart(dialog.getByText('Progress is kept'), dialog.getByRole('button', { name: 'Done' }))).toBeLessThan(2);
  expect(await dialog.locator('.modal-body').evaluate((body) => body.scrollWidth <= body.clientWidth)).toBe(true);
});

test('with no game on two accounts, the cards say nothing about accounts', async ({ page }) => {
  const mock = { ...newMock([MAIN.id]), multiAccount: false };
  await mockServer(page, mock);
  await page.goto('/');
  await expect(zzzCard(page).getByTestId('cal-row')).toHaveCount(1);
  await expect(zzzCard(page).getByTestId('cal-account-head')).toHaveCount(0);
  await expect(zzzCard(page).getByRole('button', { name: 'Manage' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: /^Account:/ })).toHaveCount(0);
});

test('a card with no account on says so', async ({ page }) => {
  await mockServer(page, newMock([]));
  await page.goto('/');
  await expect(zzzCard(page)).toContainText('No accounts tracked.');
});

test('the item modal offers an account only where the game tracks several', async ({ page }) => {
  const mock = newMock([MAIN.id, ALT.id]);
  await mockServer(page, mock);
  await page.goto('/');
  await zzzCard(page).getByRole('button', { name: 'Add a new item' }).click();
  const item = page.locator('#reminderModal');
  const field = item.getByRole('button', { name: 'Accounts: All Zenless Zone Zero accounts' });
  await expect(field).toBeVisible();
  await field.click();
  await expect(page.getByRole('listbox', { name: 'Accounts' }).getByRole('option')).toHaveText([/All Zenless Zone Zero accounts/, /Main/, /Alt/]);
  await page.keyboard.press('Escape');
  await item.getByRole('button', { name: 'Close' }).click();

  mock.tracked = [MAIN.id];
  await page.reload();
  await zzzCard(page).getByRole('button', { name: 'Add a new item' }).click();
  await expect(page.locator('#reminderModal').getByRole('button', { name: /^Accounts:/ })).toHaveCount(0);
});

test('Completed has a tab per account only when the game tracks several', async ({ page }) => {
  const mock = newMock([MAIN.id, ALT.id]);
  mock.done[ALT.id] = true;
  await mockServer(page, mock);
  await page.goto('/');
  await zzzCard(page).getByRole('button', { name: 'Completed', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Completed: Zenless Zone Zero' });
  const tabs = dialog.getByRole('tab');
  await expect(tabs).toHaveText(['Main', 'Alt']);
  await expect(dialog.getByTestId('cal-modal-row')).toHaveCount(0);
  await tabs.nth(1).click();
  await expect(tabs.nth(1)).toHaveAttribute('aria-selected', 'true');
  await expect(dialog.getByTestId('cal-modal-row')).toContainText(NAME);
  await page.keyboard.press('Escape');

  mock.tracked = [ALT.id];
  await page.reload();
  await zzzCard(page).getByRole('button', { name: 'Completed', exact: true }).click();
  await expect(dialog.getByRole('tab')).toHaveCount(0);
  await expect(dialog.getByTestId('cal-modal-row')).toContainText(NAME);
});
