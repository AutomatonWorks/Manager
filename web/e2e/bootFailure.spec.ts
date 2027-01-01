import { expect, test, type Page } from './test';

// What index.html shows by itself when the app is slow to start or cannot start at all.

// no service worker: the assets have to come from the network, where the tests hold or break them
test.use({ serviceWorkers: 'block' });
test.describe.configure({ mode: 'parallel' });

const WATCHDOG_MS = 12_000;
const SLOW_TITLE = 'Dashboard is taking longer than usual';
const FAILED_TITLE = "Dashboard couldn't start";
const SCRIPTS = '**/assets/*.js';
const STYLES = '**/assets/*.css';

function bootPanel(page: Page) {
  const panel = page.locator('#bootFailure');
  return {
    panel,
    title: panel.getByRole('heading'),
    summary: panel.getByText('Technical details', { exact: true }),
    diagnostic: panel.locator('pre'),
    copy: panel.getByRole('button', { name: 'Copy details' }),
    status: panel.getByRole('status'),
    reload: panel.getByRole('button', { name: 'Reload' }),
    dismiss: panel.getByRole('button', { name: 'Dismiss' }),
  };
}

/** Opens the page with its script on hold past the watchdog; the result lets the script through or breaks it. */
async function openSlow(page: Page): Promise<(outcome: 'load' | 'fail') => void> {
  let settle: (outcome: 'load' | 'fail') => void = () => {};
  const settled = new Promise<'load' | 'fail'>((resolve) => {
    settle = resolve;
  });
  await page.clock.install();
  await page.route(SCRIPTS, async (route) => {
    if ((await settled) === 'load') {
      await route.continue();
    } else {
      await route.abort();
    }
  });
  await page.goto('/', { waitUntil: 'commit' });
  await page.locator('#app').waitFor({ state: 'attached' });
  await page.clock.fastForward(WATCHDOG_MS);
  await expect(bootPanel(page).title).toHaveText(SLOW_TITLE);
  return settle;
}

async function openBroken(page: Page): Promise<void> {
  await page.route(SCRIPTS, (route) => route.abort());
  await page.goto('/');
  await expect(bootPanel(page).title).toHaveText(FAILED_TITLE);
}

test('a slow start says so and goes away by itself once the app starts', async ({ page }) => {
  const settle = await openSlow(page);
  const { panel, diagnostic } = bootPanel(page);
  await expect(panel).toContainText('This message closes automatically when the dashboard is ready.');
  await expect(diagnostic).toContainText('Timed out');
  settle('load');
  await expect(page.locator('body.booted')).toBeVisible({ timeout: 10_000 });
  await expect(panel).toHaveCount(0);
});

test('a slow start that then fails turns into the failure', async ({ page }) => {
  const settle = await openSlow(page);
  const { panel, title, diagnostic } = bootPanel(page);
  settle('fail');
  await expect(title).toHaveText(FAILED_TITLE);
  await expect(panel).not.toContainText('closes automatically');
  await expect(diagnostic).toContainText('FAILED TO LOAD');
});

test('a failure after the slow message was dismissed is still shown', async ({ page }) => {
  const settle = await openSlow(page);
  const { panel, title, dismiss } = bootPanel(page);
  await dismiss.click();
  await expect(panel).toHaveCount(0);
  settle('fail');
  await expect(title).toHaveText(FAILED_TITLE);
});

test('without script or stylesheet it keeps its look, with the details collapsed', async ({ page }) => {
  await page.route(STYLES, (route) => route.abort());
  await openBroken(page);
  const { panel, title, summary, diagnostic, copy } = bootPanel(page);
  await expect(panel).toContainText('Try reloading the page.');
  await expect(panel).toHaveCSS('background-color', 'rgb(14, 15, 19)');
  await expect(title).toHaveCSS('color', 'rgb(208, 219, 242)');
  await expect(title).toHaveCSS('font-size', '19px');
  await expect(diagnostic).toBeHidden();
  await expect(copy).toBeHidden();
  await summary.click();
  await expect(diagnostic).toBeVisible();
  await expect(diagnostic).toContainText('FAILED TO LOAD');
  await expect(diagnostic).toContainText('STILL PENDING');
  await expect(diagnostic).toContainText('ua: ');
});

test('only Dismiss closes it, and the watchdog does not bring it back', async ({ page }) => {
  await page.clock.install();
  await openBroken(page);
  const { panel, title, dismiss } = bootPanel(page);
  await title.click();
  await panel.click({ position: { x: 5, y: 5 } });
  await expect(panel).toBeVisible();
  await dismiss.click();
  await expect(panel).toHaveCount(0);
  await page.clock.fastForward(WATCHDOG_MS);
  await expect(panel).toHaveCount(0);
});

test('Reload opens the dashboard once the problem is gone', async ({ page }) => {
  await openBroken(page);
  await page.unroute(SCRIPTS);
  await bootPanel(page).reload.click();
  await expect(page.getByText('Manager online')).toBeVisible({ timeout: 15_000 });
  await expect(bootPanel(page).panel).toHaveCount(0);
});

test('an error message is shown as text, never as markup', async ({ page }) => {
  const markup = '<img src=x onerror="window.injected = true">';
  await page.route(SCRIPTS, (route) => route.fulfill({
    contentType: 'text/javascript',
    body: `throw new Error(${JSON.stringify(markup)});`,
  }));
  await page.goto('/');
  const { panel, diagnostic } = bootPanel(page);
  await expect(diagnostic).toContainText(markup);
  await expect(panel.locator('img')).toHaveCount(0);
});

test('Copy details copies the whole diagnostic and says so', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await openBroken(page);
  const { summary, diagnostic, copy, status } = bootPanel(page);
  await summary.click();
  await copy.click();
  await expect(status).toHaveText('Copied');
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied.replaceAll('\r\n', '\n')).toBe(await diagnostic.textContent());
});

for (const clipboard of ['missing', 'refused']) {
  test(`with the clipboard ${clipboard} the diagnostic is left selected`, async ({ page }) => {
    await page.addInitScript((kind) => {
      const refusing = { writeText: () => Promise.reject(new Error('refused')) };
      Object.defineProperty(navigator, 'clipboard', { value: kind === 'refused' ? refusing : undefined });
    }, clipboard);
    await openBroken(page);
    const { summary, diagnostic, copy, status } = bootPanel(page);
    await summary.click();
    await copy.click();
    await expect(status).toHaveText("Couldn't copy. The details are selected, copy them manually.");
    expect(await page.evaluate(() => getSelection()!.toString().trim())).toBe((await diagnostic.textContent())!.trim());
  });
}

test('on a desktop it covers the page, its content centred and at most 480px wide', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('ua_theme', 'light'));
  await openBroken(page);
  // the app's own stylesheet is in, with the strip it reserves for the scrollbar
  await expect(page.locator('body')).toHaveCSS('background-color', 'rgb(238, 240, 244)');
  const { panel } = bootPanel(page);
  const viewport = page.viewportSize()!;
  expect(await panel.boundingBox()).toEqual({ x: 0, y: 0, ...viewport });
  const box = (await panel.locator('.boot-content').boundingBox())!;
  expect(box.width).toBe(480);
  expect(Math.abs((box.x + (box.width / 2)) - (viewport.width / 2))).toBeLessThanOrEqual(1);
  expect(Math.abs((box.y + (box.height / 2)) - (viewport.height / 2))).toBeLessThanOrEqual(1);
});

test('on a narrow screen it scrolls down to the copy button, never sideways', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 400 });
  await openBroken(page);
  const { panel, title, summary, copy } = bootPanel(page);
  await summary.click();
  expect(await panel.evaluate((element) => element.scrollWidth - element.clientWidth)).toBe(0);
  expect(await panel.evaluate((element) => element.scrollHeight - element.clientHeight)).toBeGreaterThan(0);
  await copy.scrollIntoViewIfNeeded();
  await expect(copy).toBeInViewport({ ratio: 1 });
  await title.scrollIntoViewIfNeeded();
  await expect(title).toBeInViewport({ ratio: 1 });
});
