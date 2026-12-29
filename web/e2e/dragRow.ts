import type { Locator, Page } from '@playwright/test';

/** Drags a row by its handle to the middle of another row, and lets go. */
export async function dragRow(page: Page, handle: Locator, target: Locator): Promise<void> {
  // hover waits for the row to hold still: one dropped just before is still sliding to its place
  await handle.hover();
  const from = (await handle.boundingBox())!;
  const to = (await target.boundingBox())!;
  const x = from.x + (from.width / 2);
  await page.mouse.down();
  await page.mouse.move(x, to.y + (to.height / 2), { steps: 8 });
  await page.mouse.up();
}
