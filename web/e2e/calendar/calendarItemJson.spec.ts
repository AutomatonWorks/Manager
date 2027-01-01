import { expect, test, type Locator, type Page } from '../test';

// The item modal's Import from JSON and Share (JSON) against the real manager.

const DAY = 86400;

function zzzCard(page: Page) {
  return page.locator('[data-testid="event-card"][data-game="zzz"]');
}

function itemDialog(page: Page) {
  return page.locator('#reminderModal');
}

function jsonDialog(page: Page) {
  const popup = page.locator('#jsonModal');
  return { popup, box: popup.locator('textarea'), foot: popup.locator('.modal-foot'), error: popup.getByRole('alert') };
}

function eventJson(fields: Record<string, unknown> = {}): string {
  const start = Math.floor(Date.now() / 1000) + DAY;
  return JSON.stringify({ game: 'zzz', category: 'event', name: 'Imported', start_time: start, end_time: start + DAY, ...fields });
}

async function openNewItem(page: Page): Promise<void> {
  await page.goto('/');
  await expect(zzzCard(page)).toBeVisible({ timeout: 15_000 });
  await zzzCard(page).getByRole('button', { name: 'Add a new item' }).click();
}

async function openImport(page: Page): Promise<void> {
  await openNewItem(page);
  await itemDialog(page).getByRole('button', { name: 'Import from JSON' }).click();
}

/** Opens Share on an item of its own, which the returned function deletes. */
async function openShare(page: Page, name: string): Promise<() => Promise<void>> {
  await openNewItem(page);
  await itemDialog(page).getByLabel('Message').fill(name);
  await itemDialog(page).getByRole('button', { name: 'Save' }).click();
  await expect(itemDialog(page)).toHaveCount(0);
  const row = zzzCard(page).locator('[data-testid="cal-row"]', { hasText: name });
  await row.getByRole('button', { name: 'Edit item' }).click();
  await itemDialog(page).getByRole('button', { name: 'Share (JSON)' }).click();
  return async () => {
    await itemDialog(page).getByRole('button', { name: 'Delete' }).click();
    await page.getByRole('dialog', { name: 'Delete?' }).getByRole('button', { name: 'Delete' }).click();
    await expect(row).toHaveCount(0);
  };
}

async function heightOf(target: Locator): Promise<number> {
  return (await target.boundingBox())!.height;
}

test('Fill form prefills the new item and stores nothing', async ({ page }) => {
  let writes = 0;
  await page.route('**/api/calendar/items', (route) => {
    writes += 1;
    return route.fulfill({ status: 500, json: { error: 'Not stored' } });
  });
  await openImport(page);
  const { popup, box, foot } = jsonDialog(page);
  await expect(popup.getByRole('heading', { name: 'Import event JSON' })).toBeVisible();
  await expect(popup.locator('.modal-head')).toContainText('Zenless Zone Zero');
  await expect(foot.getByRole('button', { name: 'Cancel' })).toBeVisible();
  await box.fill(eventJson());
  await foot.getByRole('button', { name: 'Fill form' }).click();
  await expect(popup).toHaveCount(0);
  await expect(itemDialog(page).getByLabel('Message')).toHaveValue('Imported');
  await expect(itemDialog(page).getByRole('button', { name: 'Event' })).toHaveAttribute('aria-pressed', 'true');
  expect(writes).toBe(0);
});

test('Fill form needs text, and a refused one keeps it and says why until it is edited', async ({ page }) => {
  await openImport(page);
  const { box, foot, error } = jsonDialog(page);
  const fill = foot.getByRole('button', { name: 'Fill form' });
  await expect(box).toHaveAttribute('placeholder', 'Paste event JSON here');
  await expect(fill).toBeDisabled();
  await box.fill(' \n ');
  await expect(fill).toBeDisabled();

  const otherGame = eventJson({ game: 'hsr' });
  await box.fill(otherGame);
  await fill.click();
  await expect(error).toHaveText('Open New item in Honkai: Star Rail to import this event.');
  await expect(box).toHaveAttribute('aria-invalid', 'true');
  await expect(box).toHaveAccessibleDescription('Open New item in Honkai: Star Rail to import this event.');
  await expect(box).toHaveValue(otherGame);
  await expect(box).toBeFocused();

  await box.press('End');
  await box.press('Space');
  await expect(error).toHaveCount(0);
  await expect(box).toHaveAttribute('aria-invalid', 'false');

  await box.fill('{');
  await fill.click();
  await expect(error).toContainText('Invalid JSON');
});

for (const [label, width, fontSize] of [['desktop', 1280, '12.5px'], ['phone', 360, '16px']] as const) {
  test(`the import box follows its text up to a limit and fits on ${label}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await openImport(page);
    const { popup, box } = jsonDialog(page);
    await expect(box).toHaveCSS('font-size', fontSize);
    await expect.poll(() => heightOf(box)).toBeCloseTo(110, 0);
    await box.fill('{\n'.repeat(8));
    const middle = await heightOf(box);
    expect(middle).toBeGreaterThan(110);
    expect(middle).toBeLessThan(300);
    await box.fill('{\n'.repeat(60));
    expect(await heightOf(box)).toBeCloseTo(300, 0);
    expect(await box.evaluate((node) => node.scrollHeight - node.clientHeight)).toBeGreaterThan(0);
    for (const part of ['.modal-head', '.modal-body', '.modal-foot']) {
      expect(await popup.locator(part).evaluate((node) => node.scrollWidth - node.clientWidth)).toBeLessThanOrEqual(0);
    }
  });
}

test('Share copies the JSON, says so and closes by itself', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  const name = `E2E share ${Date.now()}`;
  const remove = await openShare(page, name);
  const { popup, box, foot } = jsonDialog(page);
  await expect(popup.getByRole('heading', { name: 'Share event JSON' })).toBeVisible();
  await expect(popup.locator('.modal-head')).toContainText('Zenless Zone Zero');
  await expect(box).not.toBeEditable();
  await expect(foot.getByRole('button', { name: 'Close' })).toBeVisible();
  await foot.getByRole('button', { name: 'Copy JSON' }).click();
  await expect(foot.getByRole('button', { name: 'Copied' })).toBeVisible();
  await expect(popup).toHaveCount(0);
  const copied = JSON.parse(await page.evaluate(() => navigator.clipboard.readText()));
  expect(copied).toMatchObject({ game: 'zzz', name });
  await remove();
});

test('a failed copy leaves the JSON to copy by hand', async ({ page }) => {
  await page.addInitScript(() => Object.defineProperty(navigator, 'clipboard', { value: undefined }));
  const remove = await openShare(page, `E2E no copy ${Date.now()}`);
  const { popup, box, foot, error } = jsonDialog(page);
  await foot.getByRole('button', { name: 'Copy JSON' }).click();
  await expect(error).toHaveText("Couldn't copy. Select the JSON and copy it manually.");
  await expect(box).toHaveAttribute('aria-invalid', 'false');
  await foot.getByRole('button', { name: 'Close' }).click();
  await expect(popup).toHaveCount(0);
  await remove();
});
