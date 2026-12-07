import { expect, test, type Page } from '@playwright/test';

// The phone layout: one view of the dashboard at a time, picked in the drawer that the burger or a swipe from the
// left edge opens.

test.use({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });

async function swipe(page: Page, fromX: number, toX: number): Promise<void> {
  const cdp = await page.context().newCDPSession(page);
  const y = 420;
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: fromX, y }] });
  for (let step = 1; step <= 10; step++) {
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: fromX + (((toX - fromX) * step) / 10), y }] });
  }
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
}

function drawer(page: Page) {
  return page.getByTestId('phone-drawer');
}

async function pickView(page: Page, name: string): Promise<void> {
  await page.getByRole('button', { name: 'Menu' }).click();
  await drawer(page).getByRole('button', { name, exact: true }).click();
  await expect(drawer(page)).not.toHaveClass(/open/);
}

test.beforeEach(async ({ page }) => {
  // once per test: a reload inside the test has to find the view it saved
  await page.addInitScript(() => {
    if (sessionStorage.getItem('phone-spec') === null) {
      sessionStorage.setItem('phone-spec', '1');
      localStorage.removeItem('ua_phone_view');
    }
  });
  await page.goto('/');
  await expect(page.locator('#eventsSection')).toBeVisible({ timeout: 15_000 });
});

test('the overview holds the notes and the events, and the drawer switches to the other views', async ({ page }) => {
  await expect(page.locator('#notesSection')).toBeVisible();
  await expect(page.locator('#clientsSection')).toBeHidden();
  await expect(page.locator('#bannersSection')).toBeHidden();

  await pickView(page, 'Clients');
  await expect(page.locator('#clientsSection')).toBeVisible();
  await expect(page.locator('#eventsSection')).toBeHidden();
  await expect(page.locator('#clientsSection').getByRole('button', { name: 'Run', exact: true })).toBeInViewport();

  await pickView(page, 'Banners');
  await expect(page.locator('#bannersSection')).toBeVisible();
  await expect(page.locator('#clientsSection')).toBeHidden();

  await page.reload();
  await expect(page.locator('#bannersSection')).toBeVisible({ timeout: 15_000 });
  await expect(page.locator('#notesSection')).toBeHidden();
});

test('a swipe from the left edge opens the drawer and a swipe back closes it', async ({ page }) => {
  await swipe(page, 6, 280);
  await expect(drawer(page)).toHaveClass(/open/);
  await swipe(page, 250, 20);
  await expect(drawer(page)).not.toHaveClass(/open/);
  // a swipe that starts away from the edge is the page's, not the drawer's
  await swipe(page, 120, 380);
  await expect(drawer(page)).not.toHaveClass(/open/);
});

test('Escape and a tap outside close the drawer', async ({ page }) => {
  await page.getByRole('button', { name: 'Menu' }).click();
  await expect(drawer(page)).toHaveClass(/open/);
  await page.keyboard.press('Escape');
  await expect(drawer(page)).not.toHaveClass(/open/);

  await page.getByRole('button', { name: 'Menu' }).click();
  await page.mouse.click(370, 400);
  await expect(drawer(page)).not.toHaveClass(/open/);
});
