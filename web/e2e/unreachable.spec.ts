import { expect, test, type BrowserContext, type Page } from '@playwright/test';

// The manager's name still points at an address nobody answers on: requests hang instead of failing.

// each test sits through a watchdog in a browser context of its own, so they need not wait for each other
test.describe.configure({ mode: 'parallel' });

const FAILURE = 'Dashboard failed to start';
const WATCHDOG_MS = 12_000;
const hang = (): Promise<void> => new Promise(() => {});

async function cachedPaths(page: Page): Promise<string[]> {
  return page.evaluate(async () => {
    const cache = await caches.open('am-shell-v1');
    return (await cache.keys()).map((request) => new URL(request.url).pathname);
  });
}

/** Opens the dashboard until its service worker holds the page and its assets. */
async function fillCache(page: Page): Promise<void> {
  await page.goto('/');
  await expect(page.getByText('Manager online')).toBeVisible({ timeout: 15_000 });
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => undefined));
  await page.reload();
  await expect(page.getByText('Manager online')).toBeVisible({ timeout: 15_000 });
  await expect.poll(async () => (await cachedPaths(page)).filter((path) => path.startsWith('/assets/')).length).toBe(2);
}

async function goDead(context: BrowserContext): Promise<void> {
  await context.route('**/*', async (route) => {
    // the page's own request has already timed out here, so the test need not sit through it
    if (new URL(route.request().url()).pathname === '/') {
      await route.abort('timedout');
      return;
    }
    await hang();
  });
}

test('a dead address opens the saved app as unreachable, with no startup failure', async ({ page, context }) => {
  await fillCache(page);
  await page.clock.install();
  await goDead(context);
  await page.reload({ waitUntil: 'commit' });
  await expect(page.getByText('Manager unreachable', { exact: true })).toBeVisible({ timeout: 10_000 });
  await page.clock.fastForward(WATCHDOG_MS);
  await expect(page.getByText(FAILURE)).toHaveCount(0);
  await context.unrouteAll({ behavior: 'ignoreErrors' });
});

test('assets of an older build leave the cache, the current ones stay', async ({ page }) => {
  await fillCache(page);
  await page.evaluate(async () => {
    const cache = await caches.open('am-shell-v1');
    await cache.put('/assets/index-OLD.js', new Response('old'));
  });
  await page.reload();
  await expect.poll(async () => cachedPaths(page)).not.toContain('/assets/index-OLD.js');
  expect((await cachedPaths(page)).filter((path) => path.startsWith('/assets/'))).toHaveLength(2);
});

test('the startup failure goes away by itself once a late app starts', async ({ browser }) => {
  // no service worker: the script itself is what arrives late
  const context = await browser.newContext({ serviceWorkers: 'block' });
  const page = await context.newPage();
  await page.clock.install();
  let release: () => void = () => {};
  const released = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route('**/assets/*.js', async (route) => {
    await released;
    await route.continue();
  });
  await page.goto('/', { waitUntil: 'commit' });
  await page.locator('#app').waitFor({ state: 'attached' });
  await page.clock.fastForward(WATCHDOG_MS);
  await expect(page.getByText(FAILURE)).toBeVisible();
  release();
  await expect(page.locator('body.booted')).toBeVisible({ timeout: 10_000 });
  await expect(page.getByText(FAILURE)).toHaveCount(0);
  await context.close();
});
