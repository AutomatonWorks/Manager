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
  await expect(itemDialog(page).getByRole('alert')).toHaveText('Message is required.');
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
