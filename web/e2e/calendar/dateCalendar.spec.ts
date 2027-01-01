import { expect, test, type Locator, type Page } from '../test';

// The date field's calendar popup. At this moment it is Tue 12 Jan on every game server and already the 13th in the
// browser's zone, so a "today" read from the browser shows.
const NOW = new Date('2027-01-12T11:00:00Z');
const MIN_CONTRAST = 4.5;

test.use({ timezoneId: 'Pacific/Kiritimati' });

const popupOf = (page: Page): Locator => page.locator('.datefield-cal-popup');
const endField = (page: Page): Locator => page.locator('#reminderModal [data-field="end"]');
const segment = (page: Page, key: string): Locator => endField(page).locator(`[data-seg="${key}"]`);
const dayCell = (page: Page, day: number): Locator => popupOf(page).getByRole('button', { name: String(day), exact: true });

async function openNewItem(page: Page): Promise<void> {
  await page.clock.setFixedTime(NOW);
  await page.goto('/');
  const card = page.locator('[data-testid="event-card"][data-game="zzz"]');
  await expect(card).toBeVisible({ timeout: 15_000 });
  await card.getByRole('button', { name: 'Add a new item' }).click();
}

async function openCalendar(page: Page): Promise<void> {
  await endField(page).getByRole('button', { name: 'Pick a date' }).click();
  await expect(popupOf(page)).toHaveCount(1);
}

async function setEnd(page: Page, date: { y: string; m: string; d: string }): Promise<void> {
  for (const [key, value] of Object.entries({ ...date, h: '17', mi: '42' })) {
    await segment(page, key).fill(value);
  }
}

async function expectEnd(page: Page, date: { y: string; m: string; d: string }): Promise<void> {
  for (const [key, value] of Object.entries({ ...date, h: '17', mi: '42' })) {
    await expect(segment(page, key)).toHaveValue(value);
  }
}

/** WCAG contrast of an element's text on its own background. */
function textContrast(locator: Locator): Promise<number> {
  return locator.evaluate((node) => {
    const luminance = (color: string): number => {
      const [r, g, b] = color.match(/[\d.]+/g)!.slice(0, 3).map((part) => {
        const channel = Number(part) / 255;
        return (channel <= 0.04045) ? (channel / 12.92) : (((channel + 0.055) / 1.055) ** 2.4);
      });
      return (0.2126 * r) + (0.7152 * g) + (0.0722 * b);
    };
    const style = getComputedStyle(node);
    const [dark, light] = [luminance(style.color), luminance(style.backgroundColor)].sort((a, b) => a - b);
    return (light + 0.05) / (dark + 0.05);
  });
}

test('Today picks the date of the field\'s zone and keeps the time', async ({ page }) => {
  await openNewItem(page);
  await setEnd(page, { y: '2028', m: '03', d: '20' });
  await openCalendar(page);
  await expect(popupOf(page)).toContainText('March 2028');
  await expect(popupOf(page).locator('[aria-current="date"]')).toHaveCount(0);
  await expect(popupOf(page).getByText('Tue 12 Jan', { exact: true })).toBeVisible();

  await popupOf(page).getByRole('button', { name: 'Today' }).click();
  await expect(popupOf(page)).toHaveCount(0);
  await expectEnd(page, { y: '2027', m: '01', d: '12' });

  await openCalendar(page);
  await dayCell(page, 20).click();
  await expect(popupOf(page)).toHaveCount(0);
  await expectEnd(page, { y: '2027', m: '01', d: '20' });
});

test('the arrow keys walk the open calendar by days and weeks, and the segments by one', async ({ page }) => {
  await openNewItem(page);
  await setEnd(page, { y: '2027', m: '01', d: '01' });
  await openCalendar(page);
  const steps = [
    ['ArrowLeft', 'December 2026', { y: '2026', m: '12', d: '31' }],
    ['ArrowRight', 'January 2027', { y: '2027', m: '01', d: '01' }],
    ['ArrowUp', 'December 2026', { y: '2026', m: '12', d: '25' }],
    ['ArrowDown', 'January 2027', { y: '2027', m: '01', d: '01' }],
    ['ArrowDown', 'January 2027', { y: '2027', m: '01', d: '08' }],
  ] as const;
  for (const [key, month, date] of steps) {
    await page.keyboard.press(key);
    await expect(popupOf(page)).toContainText(month);
    await expectEnd(page, date);
    await expect(dayCell(page, Number(date.d))).toHaveAttribute('aria-pressed', 'true');
  }

  await page.keyboard.press('Escape');
  await expect(popupOf(page)).toHaveCount(0);
  await page.keyboard.press('ArrowDown');
  await expectEnd(page, { y: '2027', m: '01', d: '08' });

  await segment(page, 'd').click();
  await page.keyboard.press('ArrowDown');
  await expect(segment(page, 'd')).toHaveValue('09');
  await page.keyboard.press('ArrowUp');
  await expect(segment(page, 'd')).toHaveValue('08');
});

for (const theme of ['dark', 'light'] as const) {
  test.describe(theme, () => {
    test.use({ colorScheme: theme });

    test('today is outlined, the picked day filled, and both show on the same day', async ({ page }) => {
      await openNewItem(page);
      await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
      const accent = (theme === 'dark') ? 'rgb(122, 162, 247)' : 'rgb(59, 95, 217)';
      await setEnd(page, { y: '2027', m: '01', d: '20' });
      await openCalendar(page);
      const today = popupOf(page).locator('[aria-current="date"]');
      const picked = popupOf(page).locator('[aria-pressed="true"]');

      await expect(today).toHaveText('12');
      await expect(today).toHaveCSS('border-top-color', accent);
      await expect(today).toHaveCSS('border-top-width', '2px');
      await expect(today).not.toHaveCSS('background-color', accent);
      await expect(picked).toHaveText('20');
      await expect(picked).toHaveCSS('background-color', accent);
      await expect(picked).toHaveCSS('box-shadow', 'none');
      for (const cell of [today, picked, dayCell(page, 5)]) {
        expect(await textContrast(cell)).toBeGreaterThanOrEqual(MIN_CONTRAST);
      }

      await dayCell(page, 12).click();
      await openCalendar(page);
      await expect(picked).toHaveText('12');
      await expect(picked).toHaveAttribute('aria-current', 'date');
      await expect(picked).toHaveCSS('background-color', accent);
      await expect(picked).toHaveCSS('box-shadow', /inset/);
    });

    for (const [width, height] of [[1280, 720], [390, 844], [320, 640]] as const) {
      test(`the calendar fits a ${width}px screen and keeps its size from month to month`, async ({ page }) => {
        await page.setViewportSize({ width, height });
        await openNewItem(page);
        await openCalendar(page);
        const popup = popupOf(page);
        await expect(popup).toContainText('January 2027');
        await expect(popup).toBeInViewport({ ratio: 1 });
        await expect(dayCell(page, 5)).toHaveCSS('height', '30px');
        await expect(dayCell(page, 5)).toHaveCSS('font-size', '14px');
        for (const name of ['Previous month', 'Next month']) {
          const arrow = popup.getByRole('button', { name });
          await expect(arrow).toHaveCSS('border-top-width', '1px');
          await expect(arrow).toHaveCSS('border-top-left-radius', '4px');
        }

        const size = () => popup.evaluate((node: HTMLElement) => `${node.offsetWidth} ${node.offsetHeight}`);
        const before = await size();
        // February 2027 fills four weeks exactly, May spreads over six
        for (const month of ['February 2027', 'March 2027', 'April 2027', 'May 2027']) {
          await popup.getByRole('button', { name: 'Next month' }).click();
          await expect(popup).toContainText(month);
          expect(await size()).toBe(before);
        }
        const cut = await popup.evaluate((panel) => [panel, ...panel.querySelectorAll<HTMLElement>('.datefield-dow, button')]
          .filter((node) => node.scrollWidth > node.clientWidth).map((node) => node.textContent));
        expect(cut).toEqual([]);

        const button = (await popup.getByRole('button', { name: 'Today' }).boundingBox())!;
        const date = (await popup.getByText('Tue 12 Jan', { exact: true }).boundingBox())!;
        expect(date.x).toBeGreaterThan(button.x + button.width);
      });
    }
  });
}
