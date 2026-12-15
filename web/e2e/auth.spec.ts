import { expect, test, type Page } from '@playwright/test';
import { EMAIL, PASSWORD, renewSharedState } from './authState';

// These start logged out: no shared session cookie.
test.use({ storageState: { cookies: [], origins: [] } });

const OTHER_PASSWORD = 'e2e-changed-password';

async function logIn(page: Page, password: string): Promise<void> {
  await page.getByPlaceholder('Email').fill(EMAIL);
  await page.getByPlaceholder('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Unlock' }).click();
}

async function openLoginScreen(page: Page): Promise<void> {
  await page.goto('/');
  // the screen focuses the email field a moment after it shows: a fill before that lands the text in it
  await expect(page.getByPlaceholder('Email')).toBeFocused();
}

async function openAccessTab(page: Page): Promise<void> {
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await page.locator('#settingsModal').getByRole('tab', { name: 'Access' }).click();
}

test('the login screen refuses a wrong password, lets the right one in and logs out', async ({ page }) => {
  await openLoginScreen(page);
  await expect(page.locator('#loginScreen')).toBeVisible();
  await expect(page.locator('main')).toHaveCount(0);

  await logIn(page, 'not-the-password');
  await expect(page.locator('.login-error')).toHaveText('Wrong email or password.');
  await page.getByRole('button', { name: 'Forgot password?' }).click();
  await expect(page.locator('.login-help')).toContainText('automaton-manager reset-password');

  await logIn(page, PASSWORD);
  await expect(page.getByText('Manager online')).toBeVisible({ timeout: 15_000 });
  await expect(page.locator('#loginScreen')).toHaveCount(0);

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await page.getByRole('button', { name: 'Log out' }).click();
  await expect(page.locator('#loginScreen')).toBeVisible();
  await page.reload();
  await expect(page.locator('#loginScreen')).toBeVisible();
});

test('Settings > Access changes the password and this browser stays in', async ({ page, baseURL }) => {
  await openLoginScreen(page);
  await logIn(page, PASSWORD);
  await expect(page.getByText('Manager online')).toBeVisible({ timeout: 15_000 });
  // The change ends every session, the shared one the other specs use too. Whatever happens here, the finally puts
  // the setup password back and logs the shared state in again, so the specs after this one still run logged in.
  try {
    await openAccessTab(page);
    await page.locator('#settingsModal').getByRole('button', { name: 'Change password' }).click();
    const dialog = page.locator('#passwordModal');
    await dialog.getByLabel('Current password').fill(PASSWORD);
    await dialog.getByLabel('New password', { exact: true }).fill(OTHER_PASSWORD);
    await dialog.getByLabel('Confirm new password').fill(OTHER_PASSWORD);
    await dialog.getByRole('button', { name: 'Change password' }).click();
    await expect(dialog).toHaveCount(0);
    await expect(page.getByRole('status').filter({ hasText: 'password changed' })).toBeVisible();

    await page.reload();
    await expect(page.getByText('Manager online')).toBeVisible({ timeout: 15_000 });
    await expect(page.locator('#loginScreen')).toHaveCount(0);
  } finally {
    // a 401 here means the change never landed: the setup password is still the one
    await page.request.put('/api/auth/password', { data: { current: OTHER_PASSWORD, password: PASSWORD } });
    await renewSharedState(baseURL ?? '');
  }
});
