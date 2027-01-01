import { expect, test, type Locator, type Page } from './test';
import { dragRow } from './dragRow';
import { expectMoveButtons } from './moveButtons';

// Settings > Links against the real manager. The favicon is the manager's own icon, so caching it never leaves the
// machine. Whatever happens here, no link is left behind for the other specs.

const NAME = 'E2E Wiki';

test.afterEach(async ({ page }) => {
  const body = (await (await page.request.get('/api/links')).json()) as { links: { id: string }[] };
  for (const link of body.links) {
    await page.request.delete(`/api/links/${link.id}`);
  }
});

test('dragging a link by its name in Settings reorders the header on Save', async ({ page, baseURL }) => {
  for (const name of ['One', 'Two', 'Three']) {
    const fields = { name, url: 'https://wiki.example/', favicon: new URL('/icon-192.png', baseURL).href, type: 'information', gameLinks: {} };
    expect((await page.request.post('/api/links', { data: fields })).ok()).toBe(true);
  }
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.locator('#settingsModal');
  await settings.getByRole('tab', { name: 'Links' }).click();
  const rows = settings.locator('[data-link]');
  await expect(rows).toHaveCount(3);
  await expectMoveButtons(page, rows.nth(1));
  await dragRow(page, rows.nth(2).getByTestId('drag-grip'), rows.nth(0));
  await expect(rows.nth(0)).toHaveAttribute('data-link', 'Three');
  // the name drags the row too
  await dragRow(page, rows.nth(1).getByText('One'), rows.nth(2));
  await expect(rows.nth(2)).toHaveAttribute('data-link', 'One');
  await settings.getByRole('button', { name: 'Save' }).click();
  await expect(settings).toHaveCount(0);
  const { links } = (await (await page.request.get('/api/links')).json()) as { links: { name: string }[] };
  expect(links.map((link) => link.name)).toEqual(['Three', 'Two', 'One']);
});

test('Links previews both sizes, filters only the header and reverts on Cancel', async ({ page }) => {
  const links = [
    { id: 'one', name: 'Atlas', type: 'map', icon: '/icon-192.png', favicon: '', url: '', gameLinks: { zzz: 'https://atlas.example/zzz' } },
    { id: 'two', name: NAME, type: 'information', icon: '/icon.svg', favicon: '', url: 'https://wiki.example/', gameLinks: { zzz: 'https://wiki.example/zzz' } },
  ];
  await page.route('**/api/links', (route) => route.fulfill({ json: { links, types: { map: 'Map', information: 'Information' }, defaultType: 'map' } }));
  await page.route('**/api/links/settings', (route) => route.fulfill({ json: { size: 20, noteSize: 32, restyle: true } }));
  await page.goto('/');
  const header = page.getByTestId('header-links').getByRole('link', { name: NAME }).locator('img');
  await expect(header).toHaveCSS('width', '20px');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.locator('#settingsModal');
  await settings.getByRole('tab', { name: 'Links' }).click();
  const samples = settings.locator('.size-field img');
  await expect(samples.first()).toHaveAttribute('src', '/icon.svg');
  await expect(samples.last()).toHaveAttribute('src', '/icon-192.png');
  await expect(samples.first()).toHaveCSS('filter', /grayscale/);
  await expect(samples.last()).toHaveCSS('filter', 'none');
  await expect(settings.locator('[data-link="Atlas"] .tag')).toHaveText(['ZZZ']);
  await expect(settings.locator(`[data-link="${NAME}"] .tag`)).toHaveText(['Header', 'ZZZ']);
  await settings.getByLabel('Header icon size').fill('40');
  await settings.getByLabel('Game cards icon size').fill('64');
  await expect(header).toHaveCSS('width', '40px');
  await expect(samples.first()).toHaveCSS('width', '40px');
  await expect(samples.last()).toHaveCSS('width', '64px');
  await settings.getByText('Grayscale icons in header and mobile menu').click();
  await expect(samples.first()).toHaveCSS('filter', 'none');
  await expect(header).toHaveCSS('filter', 'none');
  await page.setViewportSize({ width: 320, height: 640 });
  await settings.getByLabel('Header icon size').fill('99');
  await expect(samples.first()).toHaveCSS('width', '64px');
  expect(await settings.locator('.modal-body').evaluate((node) => node.scrollWidth > node.clientWidth)).toBe(false);
  await page.setViewportSize({ width: 1280, height: 720 });
  await settings.getByRole('button', { name: 'Cancel' }).click();
  await expect(header).toHaveCSS('width', '20px');
  await expect(header).toHaveCSS('filter', /grayscale/);
});

test('a link added in Settings shows in the header and goes once deleted', async ({ page, baseURL }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.locator('#settingsModal');
  await settings.getByRole('tab', { name: 'Links' }).click();
  await expect(settings.getByText('No custom links yet.')).toBeVisible();
  await expect(settings.locator('.size-field img[src="/icon.svg"]')).toHaveCount(2);
  await settings.getByRole('button', { name: 'Add link' }).click();

  const editor = page.locator('#linkModal');
  await expect(editor.getByText('Save in Settings to apply.')).toBeVisible();
  await editor.getByLabel('Name').fill(NAME);
  await editor.getByLabel('URL', { exact: true }).fill('https://wiki.example/');
  await editor.getByLabel('Favicon URL').fill(new URL('/icon-192.png', baseURL).href);
  await editor.getByRole('button', { name: 'Add link' }).click();
  await expect(editor).toHaveCount(0);
  await expect(settings.locator(`[data-link="${NAME}"]`)).toBeVisible();
  // staged: nothing reaches the header before Save
  await expect(page.getByTestId('header-links').getByRole('link', { name: NAME })).toHaveCount(0);

  await settings.getByRole('button', { name: 'Save' }).click();
  await expect(settings).toHaveCount(0);
  const headerLink = page.getByTestId('header-links').getByRole('link', { name: NAME });
  await expect(headerLink).toHaveAttribute('href', 'https://wiki.example/');
  await expect(headerLink.locator('img')).toHaveAttribute('src', /^\/api\/links\/[0-9a-f]+\/icon\?v=/);

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  await settings.getByRole('tab', { name: 'Links' }).click();
  await settings.getByRole('button', { name: `Delete ${NAME}` }).click();
  await page.locator('#confirmModal').getByRole('button', { name: 'Delete' }).click();
  await expect(settings.getByText('No custom links yet.')).toBeVisible();
  await settings.getByRole('button', { name: 'Save' }).click();
  await expect(settings).toHaveCount(0);
  await expect(headerLink).toHaveCount(0);
});

const TYPES = { information: 'Information', pull_tracker: 'Pull tracker' };
const GAME_NOTE = 'Game links appear in Game Notes on desktop and in the menu on mobile.';
const TRACKER_NOTE = 'Game links appear in Current Banners on desktop and in the menu on mobile.';
const IN_USE = 'Per-game links are in use. Clear them to edit this URL.';

/** The link editor from Settings > Links: on the saved link called `edit`, or on a new one. */
async function openEditor(page: Page, links: object[] = [], edit = ''): Promise<Locator> {
  await page.route('**/api/links', (route) => route.fulfill({ json: { links, types: TYPES, defaultType: 'information' } }));
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.locator('#settingsModal');
  await settings.getByRole('tab', { name: 'Links' }).click();
  await settings.getByRole('button', { name: edit ? `Edit ${edit}` : 'Add link' }).click();
  const editor = page.locator('#linkModal');
  // the modal focuses its first field a moment after opening
  await expect(editor.getByLabel('Name')).toBeFocused();
  return editor;
}

async function box(locator: Locator): Promise<{ x: number; y: number; width: number; height: number }> {
  const found = await locator.boundingBox();
  if (found === null) {
    throw new Error('not on screen');
  }
  return found;
}

test('a refused link says why under each field, and each message goes once its field is corrected', async ({ page }) => {
  const editor = await openEditor(page);
  const name = editor.getByLabel('Name');
  const url = editor.getByLabel('URL', { exact: true });
  const add = editor.getByRole('button', { name: 'Add link' });
  await expect(editor.getByRole('alert')).toHaveCount(0);
  await add.click();
  await expect(name).toBeFocused();
  await expect(name).toHaveAccessibleDescription('Enter a name.');
  await expect(url).toHaveAccessibleDescription('Enter a URL or add a per-game link.');

  await name.fill(NAME);
  await expect(editor.getByRole('alert')).toHaveText(['Enter a URL or add a per-game link.']);
  await expect(name).toHaveAttribute('aria-invalid', 'false');
  await name.fill('');
  await expect(editor.getByText('Enter a name.')).toHaveCount(0);
  await name.fill(NAME);
  await add.click();
  await expect(url).toBeFocused();

  // a per-game link corrects the URL too
  await editor.getByText('Per-game links', { exact: true }).click();
  await editor.getByLabel('Zenless Zone Zero').fill('https://wiki.example/zzz');
  await expect(editor.getByRole('alert')).toHaveCount(0);
  await add.click();
  await expect(editor).toHaveCount(0);
});

test('per-game links fold away without losing what was typed', async ({ page }) => {
  const editor = await openEditor(page);
  const title = editor.getByText('Per-game links', { exact: true });
  const zzz = editor.getByLabel('Zenless Zone Zero');
  const url = editor.getByLabel('URL', { exact: true });
  const count = editor.getByTestId('game-links-count');
  await expect(zzz).toBeHidden();
  await expect(count).toHaveCount(0);
  await url.fill('https://wiki.example/');

  await title.click();
  await expect(editor.getByText(GAME_NOTE)).toBeVisible();
  await zzz.fill('https://wiki.example/zzz');
  await expect(count).toHaveText('1 link');
  await expect(url).toBeDisabled();
  await expect(url).toHaveValue('https://wiki.example/');
  await expect(url).toHaveAccessibleDescription(IN_USE);

  await title.click();
  await expect(zzz).toBeHidden();
  await expect(count).toHaveText('1 link');
  await title.click();
  await expect(zzz).toHaveValue('https://wiki.example/zzz');
  await zzz.fill('');
  await expect(count).toHaveCount(0);
  await expect(url).toBeEnabled();
  await expect(url).toHaveValue('https://wiki.example/');
  await expect(editor.getByText(IN_USE)).toHaveCount(0);
});

test('per-game links open for a Pull tracker and for a link that has some', async ({ page }) => {
  const saved = { id: 'one', name: NAME, url: '', favicon: '', icon: '/icon-192.png', type: 'information', gameLinks: { zzz: 'https://wiki.example/zzz' } };
  const editor = await openEditor(page, [saved], NAME);
  await expect(editor.getByLabel('Zenless Zone Zero')).toHaveValue('https://wiki.example/zzz');
  await expect(editor.getByRole('button', { name: 'Save', exact: true })).toBeVisible();
  await expect(editor.getByText('Save in Settings to apply.')).toBeVisible();
  await editor.getByRole('button', { name: 'Cancel' }).click();

  await page.locator('#settingsModal').getByRole('button', { name: 'Add link' }).click();
  await expect(editor.getByText(GAME_NOTE)).toBeHidden();
  await editor.getByLabel('Type').selectOption('pull_tracker');
  await expect(editor.getByText(TRACKER_NOTE)).toBeVisible();
  await expect(editor.getByTestId('tracker-games-note')).toBeVisible();
});

test('the link editor sits in rows on a desktop and stacks on a narrow phone', async ({ page }) => {
  const editor = await openEditor(page);
  await editor.getByText('Per-game links', { exact: true }).click();
  const name = editor.getByLabel('Name');
  const type = editor.getByLabel('Type');
  const game = editor.getByText('Zenless Zone Zero');
  const gameInput = editor.getByLabel('Zenless Zone Zero');
  const nameBox = await box(name);
  const typeBox = await box(type);
  expect(typeBox.y).toBeCloseTo(nameBox.y, 0);
  expect(Math.abs(typeBox.height - nameBox.height)).toBeLessThan(1);
  expect(nameBox.width / (nameBox.width + typeBox.width)).toBeCloseTo(0.6, 2);
  expect((await box(gameInput)).x).toBeGreaterThan((await box(game)).x + (await box(game)).width);

  await page.setViewportSize({ width: 320, height: 640 });
  expect((await box(type)).y).toBeGreaterThan((await box(name)).y + (await box(name)).height);
  expect((await box(type)).width).toBeCloseTo((await box(name)).width, 0);
  expect((await box(gameInput)).y).toBeGreaterThanOrEqual((await box(game)).y + (await box(game)).height);
  expect(await editor.locator('.modal-body').evaluate((node) => node.scrollWidth > node.clientWidth)).toBe(false);
  const cancel = await box(editor.getByRole('button', { name: 'Cancel' }));
  expect((await box(editor.getByRole('button', { name: 'Add link' }))).y).toBeCloseTo(cancel.y, 0);
  const note = await box(editor.getByText('Save in Settings to apply.'));
  expect(note.x + note.width).toBeLessThanOrEqual(cancel.x);
});

test('a link added from the header is saved at once, so nothing points to Settings', async ({ page }) => {
  await page.route('**/api/links', (route) => route.fulfill({ json: { links: [], types: TYPES, defaultType: 'information' } }));
  await page.goto('/');
  await page.getByTestId('header-links').getByRole('button').click();
  const editor = page.locator('#linkModal');
  await expect(editor.getByRole('button', { name: 'Add link' })).toBeVisible();
  await expect(editor.getByText('Save in Settings to apply.')).toHaveCount(0);
});
