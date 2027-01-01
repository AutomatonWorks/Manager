import { expect, test, type Page } from './test';

// The "Desktop site is on" notice: a phone whose browser lays the page out 980px wide and shrinks it to the screen.

const LAYOUT_WIDTH = 980;
const MIN_TAP_PX = 44;
const BROWSER_TEXT = 'To use the mobile layout, turn off Desktop site in your browser menu.';
const APP_TEXT = 'Open Manager in your browser. Turn off Desktop site in the browser menu, then reopen the app.';

test.use({ viewport: { width: LAYOUT_WIDTH, height: 1800 }, isMobile: true, hasTouch: true });

async function openOnPhone(page: Page, screenWidth: number, theme = 'dark'): Promise<void> {
  // mobile emulation keeps screen.width equal to the viewport
  await page.addInitScript(({ width, savedTheme }) => {
    Object.defineProperty(screen, 'width', { get: () => width });
    localStorage.setItem('ua_theme', savedTheme);
  }, { width: screenWidth, savedTheme: theme });
  await page.goto('/');
}

async function pretendInstalled(page: Page): Promise<void> {
  await page.addInitScript(() => {
    const matchMedia = window.matchMedia.bind(window);
    window.matchMedia = (query) => matchMedia(query === '(display-mode: standalone)' ? 'all' : query);
  });
}

function notice(page: Page) {
  return page.getByTestId('desktop-site-banner');
}

test('in the browser it says to turn the mode off in the menu', async ({ page }) => {
  await openOnPhone(page, 390);
  await expect(notice(page).locator('p')).toHaveText([BROWSER_TEXT]);
  await expect(notice(page).locator('p strong')).toHaveText('Desktop site');
});

test('in the installed app it sends the user to the browser first', async ({ page }) => {
  await pretendInstalled(page);
  await openOnPhone(page, 390);
  await expect(notice(page).locator('p')).toHaveText([APP_TEXT]);
  await expect(notice(page).locator('p strong')).toHaveText('Desktop site');
});

for (const theme of ['dark', 'light']) {
  test(`at 320px in the ${theme} theme Dismiss sits right of the title, big enough to tap`, async ({ page }) => {
    await openOnPhone(page, 320, theme);
    await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
    const title = notice(page).getByText('Desktop site is on');
    const dismiss = notice(page).getByRole('button', { name: 'Dismiss' });
    await expect(dismiss).toBeInViewport({ ratio: 1 });
    const titleBox = (await title.boundingBox())!;
    const dismissBox = (await dismiss.boundingBox())!;
    expect(dismissBox.x).toBeGreaterThan(titleBox.x + titleBox.width);
    expect(dismissBox.y).toBeLessThan(titleBox.y + titleBox.height);
    expect(dismissBox.y + dismissBox.height).toBeGreaterThan(titleBox.y);
    const shrink = LAYOUT_WIDTH / 320;
    expect(dismissBox.height / shrink).toBeGreaterThanOrEqual(MIN_TAP_PX - 0.5);
    expect(await notice(page).evaluate((element) => element.scrollWidth - element.clientWidth)).toBeLessThanOrEqual(0);

    const text = notice(page).locator('p');
    const pageColor = await page.locator('body').evaluate((body) => getComputedStyle(body).color);
    await expect(text).toHaveCSS('color', pageColor);
    await expect(dismiss).toHaveCSS('color', pageColor);
    await expect(title).not.toHaveCSS('color', pageColor);
  });
}

test('Dismiss hides it until the page reloads', async ({ page }) => {
  await openOnPhone(page, 390);
  await notice(page).getByRole('button', { name: 'Dismiss' }).tap();
  await expect(notice(page)).toHaveCount(0);
  await page.reload();
  await expect(notice(page)).toBeVisible();
});

test('a wide touch screen that is not shrunk has no notice', async ({ page }) => {
  await openOnPhone(page, LAYOUT_WIDTH);
  await expect(page.locator('#eventsSection')).toBeVisible({ timeout: 15_000 });
  await expect(notice(page)).toHaveCount(0);
});
