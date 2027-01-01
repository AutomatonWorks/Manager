import { expect, test, type Page, type Route } from '../test';

// One PC on screen at a time and the picker between them. The standalone manager has one client, so the second PC
// is invented by page.route.

interface Laptop {
  name?: string;
  online: boolean;
  hostReachable?: boolean;
  run: Record<string, unknown> | null;
}

async function withLaptop(page: Page, laptop: Laptop): Promise<void> {
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.clients[0].name = 'DESKTOP';
    body.clients.push({ ...body.clients[0], clientId: 'laptop', name: 'LAPTOP', runAge: null, ...laptop });
    await route.fulfill({ response, json: body });
  });
}

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

test('one PC shows at a time, and the pick survives a reload', async ({ page }) => {
  await withLaptop(page, { online: false, run: null });
  await page.goto('/');
  const card = page.getByTestId('client-card');
  await expect(card).toHaveCount(1, { timeout: 15_000 });
  await expect(page.getByTestId('clients-count')).toHaveText('1/2 online');
  await expect(card.locator('.client-name .hostname')).toHaveText('DESKTOP');

  await card.getByRole('button', { name: 'Client: DESKTOP' }).click();
  await expect(card.locator('.client-option')).toHaveCount(2);
  await expect(card.locator('.client-option-tick')).toHaveCount(1);
  await expect(card.getByRole('option', { selected: true }).locator('.client-option-tick')).toBeVisible();
  await card.getByRole('listbox').getByRole('option', { name: /LAPTOP/ }).click();
  await expect(card.getByRole('listbox')).toHaveCount(0);
  await expect(card.locator('.client-name .hostname')).toHaveText('LAPTOP');
  await expect(card.locator('.state-pill')).toHaveText(/^offline/);

  await page.reload();
  await expect(card.locator('.client-name .hostname')).toHaveText('LAPTOP', { timeout: 15_000 });
  await card.getByRole('button', { name: 'Client: LAPTOP' }).press('ArrowDown');
  await page.keyboard.press('Home');
  await page.keyboard.press('Enter');
  await expect(card.locator('.client-name .hostname')).toHaveText('DESKTOP');
});

test('the list opening under a still mouse leaves the highlight to the keyboard', async ({ page }) => {
  await withLaptop(page, { online: true, run: null });
  await page.goto('/');
  const card = page.getByTestId('client-card');
  const button = card.getByRole('button', { name: 'Client: DESKTOP' });
  const laptop = card.getByRole('option', { name: /LAPTOP/ });
  const underMouse = () => laptop.evaluate((option) => option.matches(':hover'));
  await button.click({ timeout: 15_000 });
  await laptop.hover();
  await expect(laptop).toHaveClass(/hover/);
  await page.keyboard.press('Escape');
  await expect(laptop).toHaveCount(0);

  await button.press('ArrowDown');
  await expect.poll(underMouse).toBe(true);
  await expect(card.getByRole('option', { name: /DESKTOP/ })).toHaveClass(/hover/);
  await page.keyboard.press('Enter');
  await expect(card.locator('.client-name .hostname')).toHaveText('DESKTOP');
});

test('a run that failed on the other PC marks the picker until that PC is opened', async ({ page }) => {
  await withLaptop(page, { online: true, run: { state: 'idle', outcome: 'failed', reason: 'GI-Automaton: exited', endedAt: 5 } });
  await page.goto('/');
  const card = page.getByTestId('client-card');
  const picker = card.locator('button.client-name');
  const mark = picker.locator('.client-name-failed');
  await expect(mark).toHaveText('1', { timeout: 15_000 });
  await expect(picker).toHaveAttribute('title', 'Run failed on LAPTOP');
  await expect(picker).toHaveAccessibleName('Client: DESKTOP. Run failed on LAPTOP');

  await picker.click();
  const laptop = card.getByRole('listbox').getByRole('option', { name: /LAPTOP/ });
  await expect(laptop.locator('.client-option-state')).toHaveText('Online');
  await expect(laptop.locator('.client-option-failed')).toHaveText('Run failed');
  await laptop.click();
  await expect(card.getByTestId('run-facts')).toContainText('failed (GI-Automaton: exited)');
  await picker.click();
  await card.getByRole('listbox').getByRole('option', { name: /DESKTOP/ }).click();
  await expect(mark).toHaveCount(0);
  await page.reload();
  await expect(picker).toBeVisible({ timeout: 15_000 });
  await expect(mark).toHaveCount(0);
});

test('on a 320px phone a long name and state stay on one line inside the screen', async ({ page }) => {
  const name = 'LAPTOP-WITH-A-VERY-LONG-HOST-NAME';
  await page.setViewportSize({ width: 320, height: 700 });
  await page.addInitScript(() => localStorage.setItem('ua_phone_view', 'control'));
  await withLaptop(page, {
    name,
    online: false,
    hostReachable: true,
    run: { state: 'idle', outcome: 'failed', reason: 'GI-Automaton: exited', endedAt: 5 },
  });
  await page.goto('/');
  const card = page.getByTestId('client-card');
  await card.locator('button.client-name').click({ timeout: 15_000 });
  const laptop = card.getByRole('option', { name: new RegExp(name) });
  await expect(laptop.locator('.client-option-name')).toHaveAttribute('title', name);
  await expect(laptop.locator('.client-option-state')).toHaveAttribute('title', 'PC on - client not running');
  await expect(laptop.locator('.client-option-failed')).toBeVisible();

  const layout = await card.locator('.client-menu').evaluate((menu: HTMLElement) => {
    const line = menu.querySelectorAll<HTMLElement>('.client-option-line')[1];
    return {
      right: (menu.parentElement?.getBoundingClientRect().left ?? 0) + menu.offsetWidth,
      menuOverflow: menu.scrollWidth - menu.clientWidth,
      pageOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
      lineHeight: line.offsetHeight,
    };
  });
  expect(layout.right).toBeLessThanOrEqual(320);
  expect(layout.menuOverflow).toBeLessThanOrEqual(0);
  expect(layout.pageOverflow).toBeLessThanOrEqual(0);
  expect(layout.lineHeight).toBeLessThan(30);
});
