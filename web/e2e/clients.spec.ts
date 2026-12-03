import { expect, test } from '@playwright/test';

// Playwright drives Chromium through CDP Input.dispatchMouseEvent: trusted pointer events with real hit
// testing, not element.click(). A button hidden under another element fails here like it would for a user.

test('the local agent shows up and its details open with a real click', async ({ page }) => {
  await page.goto('/');
  const clientButton = page.getByRole('list').getByRole('button');
  await expect(clientButton).toHaveCount(1, { timeout: 15_000 });
  await expect(clientButton).toHaveAttribute('aria-expanded', 'false');

  await clientButton.click();
  await expect(clientButton).toHaveAttribute('aria-expanded', 'true');
  await expect(page.getByTestId('client-details')).toContainText('Version');

  await clientButton.click();
  await expect(page.getByTestId('client-details')).toHaveCount(0);
});
