import { expect, type Locator, type Page } from '@playwright/test';

export const ARROW_SCREENS = [
  { viewport: { width: 1280, height: 720 }, button: { width: 36, height: 32 } },
  { viewport: { width: 390, height: 844 }, button: { width: 38, height: 38 } },
  { viewport: { width: 320, height: 640 }, button: { width: 38, height: 38 } },
];
const GAP = 6;

/** Checks the look every up / down pair shares, and that the two sit side by side or one over the other. */
export async function expectArrowPair(buttons: Locator, size: { width: number; height: number }, vertical: boolean): Promise<void> {
  await expect(buttons).toHaveCount(2);
  // offsets, not boundingBox: a dialog still moving into place does not change them
  const [up, down] = await buttons.evaluateAll((nodes) => (nodes as HTMLElement[]).map((node) => {
    const style = getComputedStyle(node);
    const svg = node.querySelector('svg')!;
    const icon = getComputedStyle(svg);
    return {
      left: node.offsetLeft,
      top: node.offsetTop,
      width: node.offsetWidth,
      height: node.offsetHeight,
      border: `${style.borderTopWidth} ${style.borderTopStyle}`,
      filled: style.backgroundColor !== 'rgba(0, 0, 0, 0)',
      icon: `${icon.width} ${icon.height}`,
      path: svg.querySelector('path')!.getAttribute('d'),
    };
  }));
  const look = { ...size, border: '1px solid', filled: true, icon: '16px 16px' };
  expect(up).toMatchObject({ ...look, path: 'm6 15 6-6 6 6' });
  expect(down).toMatchObject({
    ...look,
    path: 'm6 9 6 6 6-6',
    left: vertical ? up.left : (up.left + size.width + GAP),
    top: vertical ? (up.top + size.height + GAP) : up.top,
  });
}

/** Checks a row's up / down pair on a desktop and on phones. */
export async function expectMoveButtons(page: Page, row: Locator): Promise<void> {
  const buttons = row.getByRole('button', { name: /^Move .+ (up|down)$/ });
  const before = page.viewportSize()!;
  for (const { viewport, button } of ARROW_SCREENS) {
    await page.setViewportSize(viewport);
    await expectArrowPair(buttons, button, false);
    await expect(buttons.nth(0)).toHaveAttribute('title', 'Move up');
    await expect(buttons.nth(1)).toHaveAttribute('title', 'Move down');
    expect(await row.evaluate((node) => node.scrollWidth > node.clientWidth)).toBe(false);
    // the name's column too: its text must not run under the buttons
    expect(await row.locator(':scope > :has(.drag-handle)').evaluate((node) => node.scrollWidth > node.clientWidth)).toBe(false);
  }
  await page.setViewportSize(before);
}
