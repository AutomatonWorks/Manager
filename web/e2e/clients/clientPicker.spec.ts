import { expect, test, type Page, type Route } from '@playwright/test';

// One PC on screen at a time and the picker between them. The standalone manager has one client, so the second PC
// is invented by page.route.

interface Laptop {
  online: boolean;
  run: Record<string, unknown> | null;
}

async function withLaptop(page: Page, laptop: Laptop): Promise<void> {
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.clients[0].name = 'DESKTOP';
    body.clients.push({ ...body.clients[0], clientId: 'laptop', name: 'LAPTOP', online: laptop.online, run: laptop.run, runAge: null });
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
  await expect(picker).toHaveClass(/failed/, { timeout: 15_000 });
  await expect(picker).toHaveAttribute('title', 'Run failed on LAPTOP');

  await picker.click();
  await card.getByRole('listbox').getByRole('option', { name: 'LAPTOP failed' }).click();
  await expect(card.getByTestId('run-facts')).toContainText('failed (GI-Automaton: exited)');
  await picker.click();
  await card.getByRole('listbox').getByRole('option', { name: /DESKTOP/ }).click();
  await expect(picker).not.toHaveClass(/failed/);
  await page.reload();
  await expect(picker).toBeVisible({ timeout: 15_000 });
  await expect(picker).not.toHaveClass(/failed/);
});
