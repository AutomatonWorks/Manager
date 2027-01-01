import { expect, test, type Locator, type Page } from './test';

// The bar index.html puts over a running dashboard when something in it throws.

test.use({ serviceWorkers: 'block' });

const FIRST_LINE = 'Uncaught TypeError: first is not a function';
const DIAGNOSTIC = `${FIRST_LINE}\n  at second line`;

function errorBar(page: Page) {
  const bar = page.locator('#errBanner');
  return {
    bar,
    message: bar.locator('.err-msg'),
    toggle: bar.locator('button[aria-controls="errPanel"]'),
    panel: bar.locator('#errPanel'),
    diagnostic: bar.locator('pre'),
    copy: bar.getByRole('button', { name: 'Copy details' }),
    status: bar.getByRole('status'),
    reload: bar.getByRole('button', { name: 'Reload' }),
    dismiss: bar.getByRole('button', { name: 'Dismiss' }),
  };
}

async function raise(page: Page, message: string): Promise<void> {
  await page.evaluate((text) => {
    window.dispatchEvent(new ErrorEvent('error', { message: text }));
  }, message);
}

async function openWithError(page: Page, message = DIAGNOSTIC): Promise<void> {
  await page.goto('/');
  await expect(page.locator('body.booted')).toBeVisible({ timeout: 15_000 });
  await raise(page, message);
  await expect(errorBar(page).bar).toBeVisible();
}

async function expectHeaderRightBelow(page: Page): Promise<void> {
  await expect.poll(async () => {
    const bar = (await errorBar(page).bar.boundingBox())!;
    const header = (await page.locator('header').first().boundingBox())!;
    return Math.abs(header.y - (bar.y + bar.height));
  }).toBeLessThanOrEqual(1);
}

test('it shows the first line, and the whole diagnostic under Details', async ({ page }) => {
  await openWithError(page);
  const { message, toggle, panel, diagnostic } = errorBar(page);
  await expect(message).toHaveText(FIRST_LINE);
  await expect(toggle).toHaveText('Details');
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');
  await expect(panel).toBeHidden();
  await toggle.click();
  await expect(message).toHaveText('Dashboard error');
  await expect(toggle).toHaveText('Hide details');
  await expect(toggle).toHaveAttribute('aria-expanded', 'true');
  await expect(diagnostic).toBeVisible();
  expect(await diagnostic.textContent()).toContain(DIAGNOSTIC);
  await expect(diagnostic).toContainText('STILL PENDING');
  await toggle.click();
  await expect(message).toHaveText(FIRST_LINE);
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');
  await expect(panel).toBeHidden();
});

test('markup in an error is shown as text', async ({ page }) => {
  const markup = '<img src=x onerror="window.injected = true">';
  await openWithError(page, markup);
  const { bar, message, toggle, diagnostic } = errorBar(page);
  await expect(message).toHaveText(markup);
  await toggle.click();
  await expect(diagnostic).toContainText(markup);
  await expect(bar.locator('img')).toHaveCount(0);
});

test('the header stays right below it, open, closed, resized and scrolled', async ({ page }) => {
  await openWithError(page);
  const { toggle } = errorBar(page);
  await expectHeaderRightBelow(page);
  await toggle.click();
  await expectHeaderRightBelow(page);
  await page.setViewportSize({ width: 700, height: 500 });
  await expectHeaderRightBelow(page);
  await page.evaluate(() => window.scrollTo(0, 200));
  await expectHeaderRightBelow(page);
  await toggle.click();
  await expectHeaderRightBelow(page);
});

test('another error replaces it, collapsed, and Dismiss gives the space back', async ({ page }) => {
  await openWithError(page);
  const { bar, message, toggle, panel, dismiss } = errorBar(page);
  await toggle.click();
  await raise(page, 'Another error');
  await expect(bar).toHaveCount(1);
  await expect(message).toHaveText('Another error');
  await expect(panel).toBeHidden();
  await expectHeaderRightBelow(page);
  await dismiss.click();
  await expect(bar).toHaveCount(0);
  await expect(page.locator('body')).toHaveCSS('padding-top', '0px');
  expect(await page.evaluate(() => document.documentElement.style.getPropertyValue('--err-h'))).toBe('');
});

test('the same error again neither closes the details nor reopens a dismissed bar', async ({ page }) => {
  await openWithError(page);
  const { bar, panel, toggle, dismiss } = errorBar(page);
  await toggle.click();
  await raise(page, DIAGNOSTIC);
  await expect(panel).toBeVisible();
  await dismiss.click();
  await raise(page, DIAGNOSTIC);
  await expect(bar).toHaveCount(0);
});

test('Reload loads the page again without it', async ({ page }) => {
  await openWithError(page);
  const { bar, reload } = errorBar(page);
  const reloaded = page.waitForEvent('load');
  await reload.click();
  await reloaded;
  await expect(page.locator('body.booted')).toBeVisible({ timeout: 15_000 });
  await expect(bar).toHaveCount(0);
});

test('Copy details copies the whole diagnostic and says so', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await openWithError(page);
  const { toggle, diagnostic, copy, status } = errorBar(page);
  await expect(copy).toBeHidden();
  await toggle.click();
  await expect(copy).toHaveCSS('border-top-width', '1px');
  await copy.click();
  await expect(status).toHaveText('Copied');
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied.replaceAll('\r\n', '\n')).toBe(await diagnostic.textContent());
});

test('without a clipboard the diagnostic is left selected', async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'clipboard', { value: undefined });
  });
  await openWithError(page);
  const { toggle, diagnostic, copy, status } = errorBar(page);
  await toggle.click();
  await copy.click();
  await expect(status).toHaveText("Couldn't copy. The details are selected, copy them manually.");
  expect(await page.evaluate(() => getSelection()!.toString().trim())).toBe((await diagnostic.textContent())!.trim());
});

test('on a narrow screen a long error scrolls inside it and the buttons stay in reach', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 400 });
  await openWithError(page, `${'long'.repeat(200)}\n${'line\n'.repeat(60)}`);
  const { bar, toggle, panel, reload, dismiss } = errorBar(page);
  await toggle.click();
  expect((await bar.boundingBox())!.height).toBeLessThanOrEqual(281);
  expect(await bar.evaluate((element) => element.scrollWidth - element.clientWidth)).toBe(0);
  expect(await panel.evaluate((element) => element.scrollHeight - element.clientHeight)).toBeGreaterThan(0);
  await panel.evaluate((element) => element.scrollTo(0, element.scrollHeight));
  for (const button of [toggle, reload, dismiss]) {
    await expect(button).toBeInViewport({ ratio: 1 });
  }
  await expectHeaderRightBelow(page);
});

const LONG_ERROR = `${FIRST_LINE}\n${'  at some line\n'.repeat(80)}`;

/** All of it between the bar and the bottom of the window. */
async function expectFitsBelow(page: Page, surface: Locator): Promise<void> {
  await expect.poll(async () => {
    const bar = (await errorBar(page).bar.boundingBox())!;
    const box = (await surface.boundingBox())!;
    const overlap = Math.max(0, (bar.y + bar.height) - box.y);
    const overflow = Math.max(0, (box.y + box.height) - page.viewportSize()!.height);
    return Math.max(overlap, overflow);
  }).toBeLessThanOrEqual(1);
}

async function openSettings(page: Page): Promise<Locator> {
  await page.goto('/');
  await expect(page.locator('body.booted')).toBeVisible({ timeout: 15_000 });
  const width = page.viewportSize()!.width;
  if (width <= 640) {
    await page.getByRole('button', { name: 'Menu' }).click();
    await page.getByTestId('phone-drawer').getByRole('button', { name: 'Settings', exact: true }).click();
  } else {
    await page.getByRole('button', { name: 'Settings', exact: true }).click();
  }
  const dialog = page.getByRole('dialog', { name: 'Settings' });
  await expect(dialog.getByRole('tab', { name: 'Access' })).toBeVisible();
  return dialog;
}

for (const size of [{ width: 1280, height: 720 }, { width: 390, height: 664 }, { width: 320, height: 400 }]) {
  test(`an open dialog stays usable below it at ${size.width}x${size.height}`, async ({ page }) => {
    await page.setViewportSize(size);
    const dialog = await openSettings(page);
    const close = dialog.getByRole('button', { name: 'Close settings' });
    const before = await dialog.boundingBox();

    await raise(page, LONG_ERROR);
    const { bar, toggle, dismiss } = errorBar(page);
    await expectFitsBelow(page, dialog);
    await toggle.click();
    await expectFitsBelow(page, dialog);
    await close.click({ trial: true });
    const save = dialog.getByRole('button', { name: 'Save', exact: true });
    await save.scrollIntoViewIfNeeded();
    await expect(save).toBeInViewport({ ratio: 1 });
    // the title stays while the rest scrolls
    await close.click({ trial: true });

    await page.setViewportSize({ width: size.width, height: size.height + 120 });
    await expectFitsBelow(page, dialog);
    await page.setViewportSize(size);
    await dismiss.click();
    await expect(bar).toHaveCount(0);
    await expect.poll(() => dialog.boundingBox()).toEqual(before);
    await close.click();
    await expect(dialog).toHaveCount(0);
  });
}

test('the phone drawer stays usable below it', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 664 });
  await openWithError(page, LONG_ERROR);
  const { toggle, dismiss } = errorBar(page);
  const drawer = page.getByTestId('phone-drawer');
  await page.getByRole('button', { name: 'Menu' }).click();
  await expect(drawer).toHaveClass(/open/);
  await expectFitsBelow(page, drawer);
  await toggle.click();
  await expectFitsBelow(page, drawer);
  await drawer.getByRole('button', { name: 'Reload the app' }).click({ trial: true });
  await drawer.getByRole('button', { name: 'Log out' }).click({ trial: true });
  await dismiss.click();
  await expect.poll(async () => (await drawer.boundingBox())!.y).toBe(0);
  // Aim inside the exposed backdrop, away from the viewport's scrollbar.
  const scrim = page.locator('#phoneDrawerScrim');
  const { width, height } = (await scrim.boundingBox())!;
  const drawerWidth = (await drawer.boundingBox())!.width;
  await scrim.click({ position: { x: (drawerWidth + width) / 2, y: height / 2 } });
  await expect(drawer).not.toHaveClass(/open/);
});

test.describe('logged out', () => {
  test.use({ storageState: { cookies: [], origins: [] } });

  test('the login form can be reached below it', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 664 });
    await page.goto('/');
    await expect(page.getByPlaceholder('Email')).toBeFocused();
    await raise(page, LONG_ERROR);
    await errorBar(page).toggle.click();
    await expectFitsBelow(page, page.locator('#loginScreen'));
    const unlock = page.getByRole('button', { name: 'Unlock' });
    await unlock.scrollIntoViewIfNeeded();
    await expect(unlock).toBeInViewport({ ratio: 1 });
  });
});
