import { expect, test, type Page } from './test';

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
  await expect(page.locator('.brand .ver')).toHaveCSS('font-size', '13px');
  await expect(page.locator('#notesSection')).toBeVisible();
  await expect(page.locator('#clientsSection')).toBeHidden();
  await expect(page.locator('#bannersSection')).toBeHidden();

  await pickView(page, 'Control');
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

test('the reload button in the drawer head loads the page again', async ({ page }) => {
  await page.getByRole('button', { name: 'Menu' }).click();
  const reload = drawer(page).getByRole('button', { name: 'Reload the app' });
  await expect(reload).toBeInViewport();
  await page.evaluate(() => {
    (window as unknown as { beforeReload: boolean }).beforeReload = true;
  });
  await Promise.all([page.waitForEvent('load'), reload.click()]);
  await expect(page.locator('#eventsSection')).toBeVisible({ timeout: 15_000 });
  expect(await page.evaluate(() => 'beforeReload' in window)).toBe(false);
});

test('a tap on a link with game pages opens its menu, and its entries open a new tab', async ({ page, baseURL }) => {
  const favicon = new URL('/icon-192.png', baseURL).href;
  const created = await page.request.post('/api/links', {
    data: { name: 'E2E Map', url: 'https://map.example/', favicon, type: '', gameLinks: { zzz: 'https://map.example/zzz' } },
  });
  expect(created.ok()).toBeTruthy();
  const { id } = (await created.json()) as { id: string };
  try {
    await page.reload();
    await page.getByRole('button', { name: 'Menu' }).tap();
    // a real tap sends a touch pointerenter before its click; that used to open the menu and the click shut it
    await drawer(page).locator('.hdr-link-group').dispatchEvent('pointerenter', { pointerType: 'touch' });
    await drawer(page).getByRole('button', { name: 'E2E Map' }).tap();
    const entry = drawer(page).getByRole('link', { name: 'Zenless Zone Zero' });
    await expect(entry).toBeVisible();
    await expect(entry).toHaveAttribute('target', '_blank');
  } finally {
    await page.request.delete(`/api/links/${id}`);
  }
});

test('without links the drawer offers one Add a link button, which opens the editor', async ({ page }) => {
  await page.route('**/api/links', (route) => route.fulfill({ json: { links: [], types: {}, defaultType: '' } }));
  await page.reload();
  await page.getByRole('button', { name: 'Menu' }).click();
  await expect(drawer(page).getByRole('button', { name: 'Add a link' })).toHaveCount(1);
  await expect(drawer(page).getByText('Links', { exact: true })).toHaveCount(0);
  await drawer(page).getByRole('button', { name: '+ Add a link', exact: true }).click();
  await expect(drawer(page)).not.toHaveClass(/open/);
  await expect(page.locator('#linkModal')).toBeVisible();
  await expect(page.locator('#linkModal').getByText('Save in Settings to apply.')).toHaveCount(0);
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('with links the drawer keeps its heading and the icon strip', async ({ page }) => {
  const link = { id: 'e2e', name: 'E2E Wiki', url: 'https://wiki.example/', favicon: '/icon-192.png', type: '', gameLinks: {} };
  await page.route('**/api/links', (route) => route.fulfill({ json: { links: [link], types: {}, defaultType: '' } }));
  await page.reload();
  await page.getByRole('button', { name: 'Menu' }).click();
  await expect(drawer(page).getByText('Links', { exact: true })).toBeVisible();
  await expect(drawer(page).getByRole('link', { name: 'E2E Wiki' })).toBeVisible();
  await expect(drawer(page).getByRole('button', { name: 'Add a link' })).toHaveCount(1);
  await expect(drawer(page).getByText('+ Add a link')).toHaveCount(0);
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('the drawer theme row is a switch, pressed anywhere on it or from the keyboard', async ({ page }) => {
  await page.getByRole('button', { name: 'Menu' }).click();
  const html = page.locator('html');
  const row = drawer(page).getByRole('switch', { name: 'Dark theme' });
  const wasDark = (await html.getAttribute('data-theme')) === 'dark';
  await expect(row).toBeChecked({ checked: wasDark });
  await row.getByText('Dark theme').click();
  await expect(row).toBeChecked({ checked: !wasDark });
  await expect(html).toHaveAttribute('data-theme', wasDark ? 'light' : 'dark');
  await row.press('Space');
  await expect(row).toBeChecked({ checked: wasDark });
  await expect(html).toHaveAttribute('data-theme', wasDark ? 'dark' : 'light');
});

test('the drawer notifications row is a switch that follows the subscription', async ({ page }) => {
  // Chromium under test has no push service: the browser's side is a stand-in
  await page.addInitScript(() => {
    const subscription = {
      endpoint: 'https://push.example/invented',
      toJSON: () => ({ endpoint: 'https://push.example/invented', keys: {} }),
      unsubscribe: () => {
        current = null;
        return Promise.resolve(true);
      },
    };
    let current: typeof subscription | null = null;
    Notification.requestPermission = () => Promise.resolve('granted');
    Object.assign(PushManager.prototype, {
      getSubscription: () => Promise.resolve(current),
      subscribe: () => {
        current = subscription;
        return Promise.resolve(current);
      },
    });
  });
  await page.route('**/api/push/*', (route) => route.fulfill({ json: { ok: true, key: 'AAAA' } }));
  await page.reload();
  await page.getByRole('button', { name: 'Menu' }).click();
  const row = drawer(page).getByRole('switch', { name: 'Notifications' });
  await expect(row).not.toBeChecked();
  await row.click();
  await expect(row).toBeChecked();
  await row.press('Enter');
  await expect(row).not.toBeChecked();
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('the drawer has no notifications row where push cannot work', async ({ page }) => {
  await page.addInitScript(() => {
    delete (window as unknown as { PushManager?: unknown }).PushManager;
  });
  await page.reload();
  await page.getByRole('button', { name: 'Menu' }).click();
  await expect(drawer(page).getByRole('switch', { name: 'Dark theme' })).toBeVisible();
  await expect(drawer(page).getByText('Notifications')).toHaveCount(0);
});
