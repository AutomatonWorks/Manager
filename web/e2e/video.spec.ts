import { expect, test, type Page, type Route } from '@playwright/test';

// The live player against mocked video routes: the real local agent has no automatons and no media here, so
// /api/clients gets one invented automaton and the offer / ice_servers / DELETE routes are answered by the test.
// The mocked answer is not a real SDP, so the browser refuses it ("failed"); everything asserted here happens
// before and around that.

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});

const AUTOMATON = {
  id: 'Test-Automaton',
  status: { state: 'idle', macro: '', step: '', run: null, lastEnd: null },
  manifest: { app: 'Test-Automaton', appVersion: '1.0.0', commonsVersion: '1.0.0', launchModes: [], macros: [], remoteOps: [], remoteSettings: {} },
};

interface Calls {
  offers: Record<string, unknown>[];
  deletes: string[];
}

async function mockVideo(page: Page, offerReply: { status: number; json: unknown }): Promise<Calls> {
  const calls: Calls = { offers: [], deletes: [] };
  await page.route('**/api/clients', async (route: Route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.clients[0].automatons = [AUTOMATON];
    await route.fulfill({ response, json: body });
  });
  await page.route('**/api/video/ice_servers', (route) => route.fulfill({ json: { iceServers: [] } }));
  await page.route('**/api/clients/*/video/offer', (route) => {
    calls.offers.push(route.request().postDataJSON());
    return route.fulfill(offerReply);
  });
  await page.route('**/api/clients/*/video/*', (route) => {
    if (route.request().method() === 'DELETE') {
      calls.deletes.push(route.request().url());
      return route.fulfill({ json: { ok: true } });
    }
    return route.fallback();
  });
  return calls;
}

const ANSWER = { status: 200, json: { streamId: 'stream-1', sdp: 'v=0', type: 'answer', iceServers: [] } };

async function openPlayer(page: Page): Promise<void> {
  await page.goto('/');
  const watch = page.getByTestId('client-card').getByRole('button', { name: 'Watch', exact: true });
  await expect(watch).toBeEnabled({ timeout: 15_000 });
  await watch.click();
  await expect(page.locator('#videoModal')).toBeVisible();
}

test('Watch opens the player with the client and automaton in the title and sends the pickers', async ({ page }) => {
  const calls = await mockVideo(page, ANSWER);
  await openPlayer(page);
  await expect(page.locator('#videoTitle')).toHaveText(/: Test-Automaton$/);
  await expect(page.locator('#videoFps')).toHaveValue('30');
  await expect(page.locator('#videoStreamQuality')).toHaveValue('normal');
  await expect.poll(() => calls.offers.length).toBe(1);
  expect(calls.offers[0]).toMatchObject({ automaton: 'Test-Automaton', fps: 30, maxWidth: 960, maxBitrate: 8_000_000 });

  await page.locator('#videoFps').selectOption('60');
  await expect.poll(() => calls.offers.length).toBe(2);
  expect(calls.offers[1]).toMatchObject({ fps: 60, maxWidth: 960 });
  await page.locator('#videoStreamQuality').selectOption('high');
  await expect.poll(() => calls.offers.length).toBe(3);
  expect(calls.offers[2]).toMatchObject({ fps: 60, maxWidth: 1280, maxBitrate: 50_000_000 });
});

test('the picks are remembered after a reload', async ({ page }) => {
  await mockVideo(page, ANSWER);
  await openPlayer(page);
  await page.locator('#videoFps').selectOption('15');
  await page.locator('#videoStreamQuality').selectOption('saver');
  await page.reload();
  await openPlayer(page);
  await expect(page.locator('#videoFps')).toHaveValue('15');
  await expect(page.locator('#videoStreamQuality')).toHaveValue('saver');
  await page.locator('#videoFps').selectOption('30');
  await page.locator('#videoStreamQuality').selectOption('normal');
});

test('the stats button shows the stats panel, and it stays on after a reload', async ({ page }) => {
  await mockVideo(page, ANSWER);
  await openPlayer(page);
  const button = page.getByRole('button', { name: 'Stream stats' });
  await expect(page.getByTestId('stream-stats')).toHaveCount(0);
  await button.click();
  await expect(button).toHaveAttribute('aria-pressed', 'true');
  // the mocked answer never connects, so the panel has its graphs and no numbers yet
  await expect(page.getByTestId('stream-stats')).toContainText('Bitrate');
  await page.reload();
  await openPlayer(page);
  await expect(page.getByTestId('stream-stats')).toBeVisible();
  await button.click();
  await expect(page.getByTestId('stream-stats')).toHaveCount(0);
});

/** The mocked answer never connects: the stream's picture and sound tracks are made up in the page (a canvas, a
    silent audio graph) and handed to the player as if the PC had sent them. */
async function fakeTracks(page: Page): Promise<void> {
  await page.addInitScript(() => {
    RTCPeerConnection.prototype.setRemoteDescription = function fake(this: RTCPeerConnection): Promise<void> {
      const video = document.createElement('canvas').captureStream(5).getVideoTracks()[0];
      const audio = new AudioContext().createMediaStreamDestination().stream.getAudioTracks()[0];
      setTimeout(() => {
        for (const track of [video, audio]) {
          this.ontrack?.({ track } as unknown as RTCTrackEvent);
        }
      }, 100);
      return Promise.resolve();
    };
  });
}

test('the sound button unmutes the game on the PC to hear it, and mutes it again on the way out', async ({ page }) => {
  await mockVideo(page, ANSWER);
  await fakeTracks(page);
  const mutes: boolean[] = [];
  await page.route('**/api/clients/*/command', (route) => {
    const body = route.request().postDataJSON() as { action: string; data: { mute?: boolean } };
    if (body.action !== 'game_audio') {
      return route.fallback();
    }
    if (body.data.mute !== undefined) {
      mutes.push(body.data.mute);
    }
    return route.fulfill({ json: { ok: true, woke: false, result: { ok: true, muted: body.data.mute ?? true } } });
  });
  await openPlayer(page);
  const button = page.getByRole('button', { name: 'Game sound' });
  await expect(button).toHaveAttribute('aria-pressed', 'false');
  await button.click();
  await expect(button).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('#videoEl')).toHaveJSProperty('muted', false);
  await button.click();
  await expect(button).toHaveAttribute('aria-pressed', 'false');
  await expect(page.locator('#videoEl')).toHaveJSProperty('muted', true);
  await button.click();
  await page.keyboard.press('Escape');
  await expect.poll(() => mutes).toEqual([false, true, false, true]);
});

test('Escape closes the player and the stream is deleted', async ({ page }) => {
  const calls = await mockVideo(page, ANSWER);
  await openPlayer(page);
  await expect.poll(() => calls.offers.length).toBe(1);
  await page.keyboard.press('Escape');
  await expect(page.locator('#videoModal')).toHaveCount(0);
  await expect.poll(() => calls.deletes.length).toBe(1);
  expect(calls.deletes[0]).toMatch(/\/video\/stream-1$/);
});

test('the close button closes the player', async ({ page }) => {
  await mockVideo(page, ANSWER);
  await openPlayer(page);
  await page.getByRole('button', { name: 'Close the player' }).click();
  await expect(page.locator('#videoModal')).toHaveCount(0);
});

test('an error from the offer shows the watch failed toast', async ({ page }) => {
  await mockVideo(page, { status: 409, json: { detail: "this PC's agent has no video support" } });
  await openPlayer(page);
  await expect(page.getByRole('status').filter({ hasText: 'watch failed' })).toHaveText("watch failed: this PC's agent has no video support");
  await expect(page.locator('#videoState')).toHaveText('failed');
});
