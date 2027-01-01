import { expect, test, type Page } from './test';

// The bar under the header while the manager does not answer.

test.use({ serviceWorkers: 'block' });

async function loseManager(page: Page): Promise<void> {
  await page.goto('/');
  await expect(page.locator('body.booted:not(.stale)')).toBeVisible({ timeout: 15_000 });
  await expect(page.locator('.dot.on').first()).toBeVisible({ timeout: 15_000 });
  await page.route('**/api/**', (route) => route.abort());
  await expect(page.locator('#staleBar')).toBeVisible({ timeout: 15_000 });
}

test('on a desktop the header names the fault and the bar says the rest in one row', async ({ page }) => {
  await loseManager(page);
  const bar = page.locator('#staleBar');
  await expect(page.locator('.status-pill')).toContainText('Manager unreachable');
  await expect(bar.locator('.stale-fault')).toHaveCSS('width', '1px');
  await expect(bar).toContainText('Retrying automatically');
  await expect(bar).toContainText(/Last update \d{2}:\d{2}/);
  expect((await bar.boundingBox())?.height).toBeLessThan(44);
});

test('Retry now waits for its answer, and the page reloads once the manager is back', async ({ page }) => {
  await loseManager(page);
  await page.unroute('**/api/**');
  let release: () => void = () => {};
  const released = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route('**/api/**', async (route) => {
    await released;
    await route.continue();
  });
  await page.locator('#staleBar').getByRole('button', { name: 'Retry now' }).click();
  await expect(page.locator('#staleBar').getByRole('button', { name: 'Retrying...' })).toBeDisabled();
  const reloaded = page.waitForEvent('load');
  release();
  await reloaded;
  await expect(page.locator('#staleBar')).toBeHidden();
});

test.describe('on a 320px phone', () => {
  test.use({ viewport: { width: 320, height: 700 }, isMobile: true, hasTouch: true });

  test('the bar names the fault itself and fits', async ({ page }) => {
    await loseManager(page);
    const bar = page.locator('#staleBar');
    await expect(bar.locator('.stale-fault')).toHaveText('Automaton Manager unreachable');
    expect((await bar.locator('.stale-fault').boundingBox())?.width).toBeGreaterThan(100);
    await expect(bar.getByRole('button', { name: 'Retry now' })).toBeInViewport({ ratio: 1 });
    expect(await bar.evaluate((element) => element.scrollWidth <= element.clientWidth)).toBe(true);
  });
});
