import { expect, test } from './test';

test('pages draw their text in the bundled font', async ({ page }) => {
  await page.goto('/');
  const width = await page.evaluate(() => {
    const sample = document.createElement('span');
    sample.textContent = '998d 12h';
    sample.style.cssText = 'position: absolute; font-size: 100px; white-space: nowrap';
    document.body.append(sample);
    return sample.getBoundingClientRect().width;
  });
  // DejaVu Sans; Segoe UI and Arial stay under 440
  expect(width).toBeGreaterThan(460);
  expect(width).toBeLessThan(490);
});
