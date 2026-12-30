import { expect, test, type Page } from '@playwright/test';

// The item modal against the real manager: create, edit, save unchanged, delete. The item's name is unique per run,
// so a rerun against the same data folder never finds a leftover from an earlier one.

function zzzCard(page: Page) {
  return page.locator('[data-testid="event-card"][data-game="zzz"]');
}

function rowNamed(page: Page, name: string) {
  return zzzCard(page).locator('[data-testid="cal-row"]', { hasText: name });
}

function itemDialog(page: Page) {
  return page.locator('#reminderModal');
}

async function saveAndWait(page: Page): Promise<{ changed?: boolean }> {
  const response = page.waitForResponse((answer) => answer.url().endsWith('/api/calendar/items'));
  await itemDialog(page).getByRole('button', { name: 'Save' }).click();
  const answer = await response;
  expect(answer.ok()).toBeTruthy();
  return (await answer.json()) as { changed?: boolean };
}

test('create, edit, save unchanged and delete an item', async ({ page }) => {
  const name = `E2E item ${Date.now()}`;
  const renamed = `${name} renamed`;
  await page.goto('/');
  await expect(zzzCard(page)).toBeVisible({ timeout: 15_000 });

  await zzzCard(page).getByRole('button', { name: 'Add a new item' }).click();
  await expect(itemDialog(page).getByRole('heading', { name: 'New item' })).toBeVisible();
  await itemDialog(page).getByRole('button', { name: 'Save' }).click();
  await expect(itemDialog(page).getByRole('alert').filter({ hasText: 'Message is required.' })).toBeVisible();
  await itemDialog(page).getByLabel('Message').fill(name);
  await saveAndWait(page);
  await expect(itemDialog(page)).toHaveCount(0);
  await expect(rowNamed(page, name)).toBeVisible();

  await rowNamed(page, name).getByRole('button', { name: 'Edit item' }).click();
  await expect(itemDialog(page).getByRole('tab', { name: 'Notify' })).toBeVisible();
  await itemDialog(page).getByLabel('Message').fill(renamed);
  expect((await saveAndWait(page)).changed).toBe(true);
  await expect(rowNamed(page, renamed)).toBeVisible();

  await rowNamed(page, renamed).getByRole('button', { name: 'Edit item' }).click();
  await itemDialog(page).getByRole('tab', { name: 'Alert thresholds' }).click();
  await itemDialog(page).getByRole('tab', { name: 'Recurrence' }).click();
  expect((await saveAndWait(page)).changed).toBe(false);
  await expect(rowNamed(page, renamed).locator('.cal-edited')).toHaveCount(0);

  await rowNamed(page, renamed).getByRole('button', { name: 'Edit item' }).click();
  await itemDialog(page).getByRole('button', { name: 'Delete' }).click();
  await page.getByRole('dialog', { name: 'Delete?' }).getByRole('button', { name: 'Delete' }).click();
  await expect(itemDialog(page)).toHaveCount(0);
  await expect(rowNamed(page, renamed)).toHaveCount(0);
});

async function openNewItem(page: Page): Promise<void> {
  await page.goto('/');
  await expect(zzzCard(page)).toBeVisible({ timeout: 15_000 });
  await zzzCard(page).getByRole('button', { name: 'Add a new item' }).click();
}

test('a refused Save shows the reason at its field and focuses it, until corrected', async ({ page }) => {
  await openNewItem(page);
  const dialog = itemDialog(page);
  const message = dialog.getByLabel('Message');
  const refusal = dialog.locator('[data-field="end"]').getByRole('alert');

  await dialog.getByRole('tab', { name: 'Recurrence' }).click();
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(message).toBeFocused();
  await expect(message).toHaveAccessibleDescription('Message is required.');
  await message.fill('Kept draft');
  await expect(message).toHaveAttribute('aria-invalid', 'false');
  await expect(dialog.getByText('Message is required.')).toHaveCount(0);

  const endDay = dialog.locator('[data-field="end"] [data-seg="d"]');
  const startYear = await dialog.locator('[data-field="start"] [data-seg="y"]').inputValue();
  const endYear = dialog.locator('[data-field="end"] [data-seg="y"]');
  await endYear.fill(String(Number(startYear) - 1));
  await dialog.getByRole('tab', { name: 'Alert thresholds' }).click();
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(endDay).toBeFocused();
  await expect(endDay).toHaveAccessibleDescription('End must be after start.');
  await expect(page.locator('.datefield-popup')).toHaveCount(0);
  await expect(message).toHaveValue('Kept draft');
  await endYear.fill(String(Number(startYear) + 1));
  await expect(refusal).toHaveCount(0);
});

test('a server failure stays visible and keeps the draft', async ({ page }) => {
  await page.route('**/api/calendar/items', (route) => route.fulfill({ status: 500, json: { error: 'Disk full' } }));
  await openNewItem(page);
  const dialog = itemDialog(page);
  await dialog.getByLabel('Message').fill('Unsaved');
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog.getByRole('alert')).toContainText('Failed:');
  await expect(dialog.getByLabel('Message')).toHaveValue('Unsaved');
});

for (const [label, width] of [['desktop', 1280], ['phone', 360]] as const) {
  test(`the date rows and their reset buttons fit on ${label}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await openNewItem(page);
    const dialog = itemDialog(page);
    await expect(dialog.getByText(/^Server time \(UTC[+-]\d+\)$/)).toHaveCount(1);
    await expect(dialog.getByRole('button', { name: 'Set 04:00' })).toBeVisible();
    await expect(dialog.getByRole('button', { name: 'Set 03:59' })).toBeVisible();
    for (const row of await dialog.locator('.datefield-row').all()) {
      expect(await row.evaluate((element) => element.scrollWidth - element.clientWidth)).toBeLessThanOrEqual(0);
    }

    await dialog.getByRole('tab', { name: 'Recurrence' }).click();
    await dialog.locator('#remRecurring + .track').click();
    await dialog.getByRole('tab', { name: 'General' }).click();
    await expect(dialog.getByText('Set by Recurrence')).toBeVisible();
    await expect(dialog.getByRole('button', { name: 'Set 03:59' })).toHaveCount(0);
    await expect(dialog.locator('[data-field="end"] [data-seg="d"]')).toBeDisabled();
  });
}

test("Import prefills a new item and refuses another game's", async ({ page }) => {
  await page.goto('/');
  await expect(zzzCard(page)).toBeVisible({ timeout: 15_000 });
  await zzzCard(page).getByRole('button', { name: 'Add a new item' }).click();
  await itemDialog(page).getByRole('button', { name: 'Import from JSON' }).click();
  const popup = page.locator('#jsonModal');
  const start = Math.floor(Date.now() / 1000) + 86400;
  await popup.locator('textarea').fill(JSON.stringify({ game: 'hsr', category: 'event', name: 'x', start_time: start, end_time: start + 60 }));
  await popup.getByRole('button', { name: 'Save' }).click();
  await expect(popup.getByRole('alert')).toContainText("can't import it here");
  await popup.locator('textarea').fill(JSON.stringify({ game: 'zzz', category: 'event', name: 'Imported', start_time: start, end_time: start + 60 }));
  await popup.getByRole('button', { name: 'Save' }).click();
  await expect(popup).toHaveCount(0);
  await expect(itemDialog(page).getByLabel('Message')).toHaveValue('Imported');
  await expect(itemDialog(page).getByRole('button', { name: 'Event' })).toHaveAttribute('aria-pressed', 'true');
});
