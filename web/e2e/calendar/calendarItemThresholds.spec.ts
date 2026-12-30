import { expect, test, type Locator, type Page } from '@playwright/test';

// The item modal's Alert thresholds tab against the real manager.

const DAY = 86400;
const HOUR = 3600;

interface SentThresholds {
  redH: number | null;
  amberH: number | null;
  leadH: number | null;
}

function zzzCard(page: Page) {
  return page.locator('[data-testid="event-card"][data-game="zzz"]');
}

function rowNamed(page: Page, name: string) {
  return zzzCard(page).locator('[data-testid="cal-row"]', { hasText: name });
}

function itemDialog(page: Page) {
  return page.locator('#reminderModal');
}

function thresholdFields(page: Page) {
  const dialog = itemDialog(page);
  return {
    lead: dialog.getByLabel('Show before start', { exact: true }),
    warning: dialog.getByLabel('Warning', { exact: true }),
    urgent: dialog.getByLabel('Urgent', { exact: true }),
    skipped: dialog.getByText('Warning skipped. Set Warning higher than Urgent.'),
    reset: dialog.getByRole('button', { name: 'Use game defaults' }),
    save: dialog.getByRole('button', { name: 'Save' }),
  };
}

function stepButton(page: Page, direction: 'Decrease' | 'Increase', label: string) {
  return itemDialog(page).getByRole('button', { name: `${direction} ${label} by 12 hours`, exact: true });
}

async function openNewItem(page: Page): Promise<void> {
  await page.goto('/');
  await expect(zzzCard(page)).toBeVisible({ timeout: 15_000 });
  await zzzCard(page).getByRole('button', { name: 'Add a new item' }).click();
}

async function openThresholds(page: Page): Promise<void> {
  await itemDialog(page).getByRole('tab', { name: 'Alert thresholds' }).click();
}

/** A new item with a window of that many seconds, on its Alert thresholds tab. */
async function openItemLasting(page: Page, seconds: number): Promise<void> {
  await openNewItem(page);
  const start = Math.floor(Date.now() / 1000) + DAY;
  await itemDialog(page).getByRole('button', { name: 'Import from JSON' }).click();
  const popup = page.locator('#jsonModal');
  await popup.locator('textarea').fill(JSON.stringify({ game: 'zzz', category: 'event', name: 'Imported', start_time: start, end_time: start + seconds }));
  await popup.getByRole('button', { name: 'Save' }).click();
  await openThresholds(page);
}

/** What Save sends, refused so that nothing is stored and the dialog stays. */
async function captureSaves(page: Page): Promise<SentThresholds[]> {
  const sent: SentThresholds[] = [];
  await page.route('**/api/calendar/items', (route) => {
    sent.push(route.request().postDataJSON());
    return route.fulfill({ status: 500, json: { error: 'Not stored' } });
  });
  return sent;
}

async function saveAndWait(page: Page): Promise<{ changed?: boolean }> {
  const response = page.waitForResponse((answer) => answer.url().endsWith('/api/calendar/items'));
  await thresholdFields(page).save.click();
  const answer = await response;
  expect(answer.ok()).toBeTruthy();
  return (await answer.json()) as { changed?: boolean };
}

async function expectInherited(field: Locator, duration: string): Promise<void> {
  await expect(field).toHaveValue('');
  await expect(field).toHaveAttribute('placeholder', duration);
}

test('typed thresholds are saved, warn of an overlap and go back to the defaults', async ({ page }) => {
  const sent = await captureSaves(page);
  await openItemLasting(page, 10 * HOUR);
  const { lead, warning, urgent, skipped, reset, save } = thresholdFields(page);
  await expectInherited(lead, '2d');
  await expectInherited(warning, '4h');
  await expectInherited(urgent, '2h');
  await expect(reset).toBeDisabled();
  await expect(skipped).toHaveCount(0);

  await lead.fill('1.5');
  await urgent.fill('12h');
  await expect(skipped).toBeVisible();
  await warning.fill('2d 12h');
  await expect(skipped).toHaveCount(0);
  await warning.fill('0.5');
  await expect(skipped).toBeVisible();
  await save.click();
  await expect.poll(() => sent.length).toBe(1);
  expect(sent[0]).toMatchObject({ redH: 12, amberH: 12, leadH: 36 });

  await urgent.fill('');
  await expectInherited(urgent, '2h');
  await reset.click();
  await expectInherited(lead, '2d');
  await expectInherited(warning, '4h');
  await expect(reset).toBeDisabled();
  await expect(save).toBeEnabled();
  await save.click();
  await expect.poll(() => sent.length).toBe(2);
  expect(sent[1]).toMatchObject({ redH: null, amberH: null, leadH: null });
});

test('inherited thresholds are whole days from a week on and follow a changed window', async ({ page }) => {
  await openItemLasting(page, (14 * DAY) - 60);
  const { warning, urgent } = thresholdFields(page);
  await expectInherited(warning, '6d');
  await expectInherited(urgent, '3d');
  // the default interval is a week, and its derived end is a second short of it
  await itemDialog(page).getByRole('tab', { name: 'Recurrence' }).click();
  await itemDialog(page).locator('#remRecurring + .track').click();
  await openThresholds(page);
  await expectInherited(warning, '3d');
  await expectInherited(urgent, '2d');
});

test('text that is no duration stays, says why and is refused from any tab', async ({ page }) => {
  const sent = await captureSaves(page);
  await openItemLasting(page, DAY);
  const { warning, reset, save } = thresholdFields(page);
  await warning.fill('2 days');
  await expect(warning).toHaveAttribute('aria-invalid', 'false');
  await expect(stepButton(page, 'Decrease', 'Warning')).toBeDisabled();
  await expect(stepButton(page, 'Increase', 'Warning')).toBeDisabled();
  await warning.blur();
  await expect(warning).toHaveAccessibleDescription('Enter a time like 2d 12h or 36h.');

  await itemDialog(page).getByRole('tab', { name: 'General' }).click();
  await save.click();
  await expect(warning).toBeFocused();
  await expect(warning).toHaveValue('2 days');
  await expect(warning).toHaveAttribute('aria-invalid', 'true');
  expect(sent).toHaveLength(0);

  await warning.fill('1000');
  await save.click();
  await expect(warning).toHaveAccessibleDescription('Enter 999d or less.');
  expect(sent).toHaveLength(0);
  await reset.click();
  await expectInherited(warning, '10h');
  await expect(warning).toHaveAttribute('aria-invalid', 'false');
});

test('the buttons of every field step 12 hours from what is in effect, within the limits', async ({ page }) => {
  const sent = await captureSaves(page);
  await openItemLasting(page, 14 * DAY);
  const { lead, warning, urgent, save } = thresholdFields(page);
  for (const [label, field, less, more] of [
    ['Show before start', lead, '1d 12h', '2d 12h'],
    ['Warning', warning, '5d 12h', '6d 12h'],
    ['Urgent', urgent, '2d 12h', '3d 12h'],
  ] as const) {
    const minus = stepButton(page, 'Decrease', label);
    const plus = stepButton(page, 'Increase', label);
    await expect(minus).toHaveAttribute('title', `Decrease ${label} by 12 hours`);
    await expect(plus).toHaveAttribute('title', `Increase ${label} by 12 hours`);
    await minus.click();
    await expect(field).toHaveValue(less);
    await field.fill('');
    await plus.click();
    await expect(field).toHaveValue(more);
  }

  await urgent.fill('10.56h');
  await stepButton(page, 'Increase', 'Urgent').click();
  await expect(urgent).toHaveValue('22.56h');
  await lead.fill('4h');
  await stepButton(page, 'Decrease', 'Show before start').click();
  await expect(lead).toHaveValue('0h');
  await expect(stepButton(page, 'Decrease', 'Show before start')).toBeDisabled();
  await warning.fill('998d 20h');
  await stepButton(page, 'Increase', 'Warning').click();
  await expect(warning).toHaveValue('999d');
  await expect(stepButton(page, 'Increase', 'Warning')).toBeDisabled();
  await save.click();
  await expect.poll(() => sent.length).toBe(1);
  expect(sent[0]).toMatchObject({ redH: 22.56, amberH: 999 * 24, leadH: 0 });
});

test('a custom threshold opens exactly as stored and an unchanged save keeps it', async ({ page }) => {
  const name = `E2E threshold ${Date.now()}`;
  await openNewItem(page);
  const dialog = itemDialog(page);
  const { urgent } = thresholdFields(page);
  await dialog.getByLabel('Message').fill(name);
  await openThresholds(page);
  await urgent.fill('0.44');
  await saveAndWait(page);
  await expect(dialog).toHaveCount(0);

  await rowNamed(page, name).getByRole('button', { name: 'Edit item' }).click();
  await openThresholds(page);
  await expect(urgent).toHaveValue('10.56h');
  expect((await saveAndWait(page)).changed).toBe(false);
  await expect(dialog).toHaveCount(0);

  await rowNamed(page, name).getByRole('button', { name: 'Edit item' }).click();
  await dialog.getByRole('button', { name: 'Delete' }).click();
  await page.getByRole('dialog', { name: 'Delete?' }).getByRole('button', { name: 'Delete' }).click();
  await expect(rowNamed(page, name)).toHaveCount(0);
});

for (const [label, width] of [['desktop', 1280], ['phone', 360], ['narrow phone', 320]] as const) {
  test(`the threshold rows keep their fields on the right and fit on ${label}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await openNewItem(page);
    const dialog = itemDialog(page);
    await openThresholds(page);
    const { lead, warning, urgent, skipped } = thresholdFields(page);
    await lead.fill('998d 12h');
    await warning.fill('998d 12h');
    await urgent.fill('999d');
    await expect(skipped).toBeVisible();

    const rights: number[] = [];
    for (const row of await dialog.locator('.rem-th-row').all()) {
      const text = (await row.locator('label').boundingBox())!;
      const box = (await row.locator('.num-wrap').boundingBox())!;
      expect(box.x).toBeGreaterThanOrEqual(text.x + text.width);
      expect(box.height).toBeGreaterThanOrEqual(42);
      for (const button of await row.getByRole('button').all()) {
        expect((await button.boundingBox())!.width).toBeGreaterThanOrEqual(40);
      }
      expect(await row.getByRole('textbox').evaluate((input) => input.scrollWidth - input.clientWidth)).toBeLessThanOrEqual(0);
      rights.push(Math.round(box.x + box.width));
    }
    expect(rights).toHaveLength(3);
    expect(new Set(rights).size).toBe(1);
    const body = dialog.locator('.modal-body');
    expect(await body.evaluate((element) => element.scrollWidth - element.clientWidth)).toBeLessThanOrEqual(0);
    expect(await body.evaluate((element) => element.scrollHeight - element.clientHeight)).toBeLessThanOrEqual(0);
  });
}
