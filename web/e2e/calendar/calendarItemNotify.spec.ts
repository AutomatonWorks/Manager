import { expect, test, type Page } from '../test';

// The item modal's Notify tab against the real manager. Only the stored reminder's moment is invented, so that it can
// be one no typed delay gives; what Save sends goes through and is read back.

const MINUTE = 60;
const HOUR = 3600;
const DAY = 86400;

interface SentReminder {
  key: string;
  account: string;
  days: number | null;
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

function notifyTab(page: Page) {
  const dialog = itemDialog(page);
  return {
    delay: dialog.getByLabel('Notify me in', { exact: true }),
    less: dialog.getByRole('button', { name: 'Decrease delay by 12 hours', exact: true }),
    more: dialog.getByRole('button', { name: 'Increase delay by 12 hours', exact: true }),
    when: dialog.locator('#rem-notify-when'),
    date: dialog.locator('.rem-notify-date'),
    clear: dialog.getByRole('button', { name: 'Clear', exact: true }),
    undo: dialog.getByRole('button', { name: 'Undo', exact: true }),
    save: dialog.getByRole('button', { name: 'Save', exact: true }),
  };
}

/** The date line of a moment, in the browser's own timezone and clock. */
function dateLine(page: Page, at: number): Promise<string> {
  return page.evaluate((seconds) => {
    const date = new Date(seconds * 1000);
    const part = (options: Intl.DateTimeFormatOptions): string => date.toLocaleString('en-GB', options);
    const year = (date.getFullYear() === new Date().getFullYear()) ? '' : ` ${date.getFullYear()}`;
    return `${part({ weekday: 'short' })} ${part({ day: 'numeric', month: 'short' })}${year}, ${part({ hour: '2-digit', minute: '2-digit' })}`;
  }, at);
}

async function createItem(page: Page, name: string): Promise<void> {
  await page.goto('/');
  await expect(zzzCard(page)).toBeVisible({ timeout: 15_000 });
  await zzzCard(page).getByRole('button', { name: 'Add a new item' }).click();
  await itemDialog(page).getByLabel('Message').fill(name);
  await notifyTab(page).save.click();
  await expect(itemDialog(page)).toHaveCount(0);
  await expect(rowNamed(page, name)).toBeVisible();
}

async function openNotify(page: Page, name: string): Promise<void> {
  await rowNamed(page, name).getByRole('button', { name: 'Edit item' }).click();
  await itemDialog(page).getByRole('tab', { name: 'Notify' }).click();
}

/** An item whose reminder the page is told fires at that moment. */
async function openReminder(page: Page, name: string, remindAt: number): Promise<void> {
  await page.route('**/api/calendar', async (route) => {
    const answer = await route.fetch();
    const payload = await answer.json();
    for (const row of payload.items.zzz) {
      if (row.name === name) {
        row.remindAt = remindAt;
      }
    }
    await route.fulfill({ response: answer, json: payload });
  });
  await createItem(page, name);
  await openNotify(page, name);
}

async function captureReminders(page: Page): Promise<SentReminder[]> {
  const sent: SentReminder[] = [];
  await page.route('**/api/calendar/reminder', (route) => {
    sent.push(route.request().postDataJSON());
    return route.continue();
  });
  return sent;
}

/** Until the calendar is read again too: it is after the dialog closes, and an item opened before shows its old data. */
async function save(page: Page): Promise<void> {
  const reloaded = page.waitForResponse((answer) => new URL(answer.url()).pathname === '/api/calendar');
  await notifyTab(page).save.click();
  await expect(itemDialog(page)).toHaveCount(0);
  await reloaded;
}

async function removeItem(page: Page, name: string): Promise<void> {
  await rowNamed(page, name).getByRole('button', { name: 'Edit item' }).click();
  await itemDialog(page).getByRole('button', { name: 'Delete' }).click();
  await page.getByRole('dialog', { name: 'Delete?' }).getByRole('button', { name: 'Delete' }).click();
  await expect(rowNamed(page, name)).toHaveCount(0);
}

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('an untouched reminder shows its exact moment and is not sent again', async ({ page }) => {
  const name = `E2E notify kept ${Date.now()}`;
  const remindAt = Math.floor(Date.now() / 1000) + (90 * MINUTE);
  const sent = await captureReminders(page);
  await openReminder(page, name, remindAt);
  const { delay, when, date, clear, undo } = notifyTab(page);
  await expect(delay).toHaveValue('2h');
  await expect(when).toContainText('Scheduled');
  await expect(when).toContainText('Local time');
  await expect(date).toHaveText(await dateLine(page, remindAt));

  await itemDialog(page).getByRole('tab', { name: 'General' }).click();
  await itemDialog(page).getByLabel('Message').fill(`${name} renamed`);
  await itemDialog(page).getByRole('tab', { name: 'Notify' }).click();
  await clear.click();
  await undo.click();
  await expect(date).toHaveText(await dateLine(page, remindAt));
  await save(page);
  expect(sent).toHaveLength(0);
  await removeItem(page, `${name} renamed`);
});

test('a delay is previewed, saved, and cleared again', async ({ page }) => {
  const name = `E2E notify edited ${Date.now()}`;
  const sent = await captureReminders(page);
  await createItem(page, name);
  await openNotify(page, name);
  const { delay, less, more, when, date, clear, undo } = notifyTab(page);
  await expect(delay).toHaveValue('');
  await expect(delay).toHaveAttribute('placeholder', 'Off');
  await expect(when).toHaveText('No reminder set');
  await expect(clear).toBeDisabled();
  await expect(less).toBeDisabled();

  await more.click();
  await expect(delay).toHaveValue('12h');
  await less.click();
  await expect(delay).toHaveValue('');
  await expect(when).toHaveText('No reminder set');

  await delay.fill('36h');
  await expect(when).toContainText('After saving');
  await expect(async () => {
    const expected = await dateLine(page, (Date.now() / 1000) + (36 * HOUR));
    await expect(date).toHaveText(expected, { timeout: 500 });
  }).toPass({ timeout: 10_000 });
  await clear.click();
  await expect(delay).toBeFocused();
  await expect(when).toHaveText('No reminder set');
  await expect(undo).toHaveCount(0);

  await delay.fill('2d 6h');
  await save(page);
  expect(sent.map((body) => body.days)).toEqual([2.25]);

  await openNotify(page, name);
  await expect(when).toContainText('Scheduled');
  await clear.click();
  await save(page);
  await expect.poll(() => sent.map((body) => body.days)).toEqual([2.25, null]);
  await openNotify(page, name);
  await expect(when).toHaveText('No reminder set');
  await itemDialog(page).getByRole('button', { name: 'Cancel' }).click();
  await removeItem(page, name);
});

test('Clear waits for Save and Undo puts back what was there, from the keyboard and after another tab', async ({ page }) => {
  const name = `E2E notify undo ${Date.now()}`;
  const sent = await captureReminders(page);
  await openReminder(page, name, Math.floor(Date.now() / 1000) + (3 * DAY));
  const { delay, when, clear, undo } = notifyTab(page);
  await clear.focus();
  await page.keyboard.press('Enter');
  await expect(when).toHaveText('Clears on save');
  await expect(delay).toHaveValue('');
  await expect(undo).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(delay).toHaveValue('3d');
  await expect(when).toContainText('Scheduled');
  await expect(clear).toBeFocused();

  await delay.fill('5d');
  await clear.click();
  await itemDialog(page).getByRole('tab', { name: 'General' }).click();
  await itemDialog(page).getByRole('tab', { name: 'Notify' }).click();
  await undo.click();
  await expect(delay).toHaveValue('5d');
  await expect(when).toContainText('After saving');

  await delay.fill('0');
  await expect(when).toHaveText('Clears on save');
  await undo.click();
  await expect(delay).toHaveValue('3d');
  await itemDialog(page).getByRole('button', { name: 'Cancel' }).click();
  expect(sent).toHaveLength(0);
  await removeItem(page, name);
});

test('text that is no delay is refused at its field and clears nothing', async ({ page }) => {
  const name = `E2E notify refused ${Date.now()}`;
  const sent = await captureReminders(page);
  await openReminder(page, name, Math.floor(Date.now() / 1000) + (3 * DAY));
  const { delay, when, save: saveButton } = notifyTab(page);
  await delay.fill('soon');
  await expect(delay).toHaveAttribute('aria-invalid', 'false');
  await itemDialog(page).getByRole('tab', { name: 'General' }).click();
  await saveButton.click();
  await expect(delay).toBeFocused();
  await expect(delay).toHaveValue('soon');
  await expect(delay).toHaveAttribute('aria-invalid', 'true');
  await expect(delay).toHaveAccessibleDescription('Enter a time like 2d 12h or 36h.');
  await expect(when).toContainText('Scheduled');

  await delay.fill('3651');
  await saveButton.click();
  await expect(delay).toHaveAccessibleDescription('Enter 3650d or less.');
  expect(sent).toHaveLength(0);
  await itemDialog(page).getByRole('button', { name: 'Cancel' }).click();
  await removeItem(page, name);
});

for (const [label, width] of [['desktop', 1280], ['phone', 360], ['narrow phone', 320]] as const) {
  test(`the Notify tab fits on ${label}`, async ({ page }) => {
    const name = `E2E notify ${width} ${Date.now()}`;
    await page.setViewportSize({ width, height: 800 });
    await createItem(page, name);
    await openNotify(page, name);
    const { delay, when, clear } = notifyTab(page);
    await delay.fill('3649d 12h');
    await expect(when).toContainText('After saving');

    const text = (await itemDialog(page).getByText('Notify me in', { exact: true }).boundingBox())!;
    const box = (await itemDialog(page).locator('.num-wrap').boundingBox())!;
    expect(box.x).toBeGreaterThanOrEqual(text.x + text.width);
    const whenBox = (await when.boundingBox())!;
    const clearBox = (await clear.boundingBox())!;
    expect(clearBox.x).toBeGreaterThanOrEqual(whenBox.x + whenBox.width);
    expect(Math.round(clearBox.x + clearBox.width)).toBe(Math.round(box.x + box.width));
    expect(await delay.evaluate((input) => input.scrollWidth - input.clientWidth)).toBeLessThanOrEqual(0);
    const body = itemDialog(page).locator('.modal-body');
    expect(await body.evaluate((element) => element.scrollWidth - element.clientWidth)).toBeLessThanOrEqual(0);
    await itemDialog(page).getByRole('button', { name: 'Cancel' }).click();
    await removeItem(page, name);
  });
}
