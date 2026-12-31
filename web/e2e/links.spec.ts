import { expect, test } from './test';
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
  await settings.getByLabel('Game Notes icon size').fill('64');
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
  await expect(editor.getByText('Game links appear in Game Notes on desktop and in the menu on mobile.')).toBeVisible();
  await editor.getByLabel('Name').fill(NAME);
  await editor.getByLabel('URL', { exact: true }).fill('https://wiki.example/');
  await editor.getByLabel('Favicon URL').fill(new URL('/icon-192.png', baseURL).href);
  await editor.getByRole('button', { name: 'Add' }).click();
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
