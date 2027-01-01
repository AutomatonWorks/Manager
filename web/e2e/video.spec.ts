import { expect, test, type Page, type Route } from './test';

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

test('Watch opens the player on whichever game is in front and sends the pickers', async ({ page }) => {
  const calls = await mockVideo(page, ANSWER);
  await openPlayer(page);
  await expect(page.locator('#videoTitle')).not.toHaveText(/:/);
  await expect(page.locator('#videoFps')).toHaveValue('30');
  await expect(page.locator('#videoStreamQuality')).toHaveValue('normal');
  await expect.poll(() => calls.offers.length).toBe(1);
  expect(calls.offers[0]).toMatchObject({ automaton: '', fps: 30, maxWidth: 960, maxBitrate: 8_000_000 });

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

/** A connection with made-up stats, one second further on at every read. The ping is window.rtt, in seconds. */
async function fakeStats(page: Page): Promise<void> {
  await page.addInitScript(() => {
    let reads = 0;
    RTCPeerConnection.prototype.setRemoteDescription = () => Promise.resolve();
    RTCPeerConnection.prototype.getStats = () => {
      reads += 1;
      const entries = [
        {
          id: 'V', type: 'inbound-rtp', kind: 'video', codecId: 'C', bytesReceived: reads * 5_660_000, framesDropped: 1200 + reads,
          packetsLost: 3, packetsReceived: 997, jitterBufferDelay: reads * 2.4, jitterBufferEmittedCount: reads * 100,
          framesPerSecond: 29, frameWidth: 1280, frameHeight: 720, powerEfficientDecoder: true,
        },
        { id: 'A', type: 'inbound-rtp', kind: 'audio', bytesReceived: reads * 12_000, packetsLost: 0, packetsReceived: 500 },
        { id: 'C', type: 'codec', mimeType: 'video/H264' },
        { id: 'T', type: 'transport', bytesReceived: 184_000_000, selectedCandidatePairId: 'P' },
        { id: 'P', type: 'candidate-pair', remoteCandidateId: 'R', currentRoundTripTime: (window as unknown as { rtt?: number }).rtt },
        { id: 'R', type: 'remote-candidate', candidateType: 'host' },
      ];
      return Promise.resolve(new Map(entries.map((entry) => [entry.id, entry])) as unknown as RTCStatsReport);
    };
  });
}

async function setPing(page: Page, seconds: number | undefined): Promise<void> {
  await page.evaluate((value) => Object.assign(window, { rtt: value }), seconds);
}

test('a missing ping reads as a dash and breaks its line; a real 0 is drawn', async ({ page }) => {
  await mockVideo(page, ANSWER);
  await fakeStats(page);
  await openPlayer(page);
  await setPing(page, 0.012);
  await page.locator('#videoStats').click();
  const ping = page.locator('.stream-stats .ping');
  await expect(ping.locator('.stat-value')).toHaveText('12 ms');
  await expect(ping.locator('polyline')).toHaveCount(1);
  await setPing(page, undefined);
  await expect(ping.locator('.stat-value')).toHaveText('-');
  await setPing(page, 0);
  await expect(ping.locator('.stat-value')).toHaveText('0 ms');
  await expect(ping.locator('polyline')).toHaveCount(2);
  await expect(page.locator('.stream-stats .fps polyline')).toHaveCount(1);
});

for (const size of [{ width: 1280, height: 720 }, { width: 320, height: 640 }, { width: 740, height: 360 }]) {
  test(`the stats panel shows every figure whole at ${size.width}x${size.height}`, async ({ page }) => {
    await mockVideo(page, ANSWER);
    await fakeStats(page);
    // opened wide: a phone shows one view at a time, and the PC's is not the first
    await openPlayer(page);
    await page.setViewportSize(size);
    await page.locator('#videoStreamQuality').selectOption('high');
    await setPing(page, 0.012);
    await page.locator('#videoStats').click();
    const panel = page.getByTestId('stream-stats');
    await expect(panel.locator('.bitrate .stat-value')).toHaveText(/^4\d\.\d \/ 50\.0 Mbps$/);
    await expect(panel.locator('.fps .stat-value')).toHaveText('29 / 30');
    await expect(panel.locator('.dropped .stat-value')).toHaveText(/^\d\.\d\/s 12\d\d total$/);
    const rows = panel.locator('.stat-row');
    await expect(rows.nth(0)).toHaveText(/^1280x720\s*H264 \(hardware\)$/);
    await expect(rows.nth(1)).toHaveText(/^Video loss 0\.3%\s*Buffer 24 ms$/);
    await expect(rows.nth(2)).toHaveText(/^Audio loss 0\.0%\s*9\d kbps$/);
    await expect(rows.nth(3)).toHaveText(/^Used 184 MB\s*Direct \(LAN\)$/);

    const box = (await panel.boundingBox())!;
    if (size.width === 320) {
      expect(box.x).toBe(10);
      expect(box.x + box.width).toBeLessThanOrEqual(310);
    } else {
      expect(box.width).toBe(330);
    }
    const outside = await panel.evaluate((element) => {
      const edge = element.getBoundingClientRect();
      return [...element.querySelectorAll('.stat-head > *, .stat-row > *')].filter((part) => {
        const rect = part.getBoundingClientRect();
        return (rect.left < edge.left) || (rect.right > edge.right) || (rect.bottom > edge.bottom);
      }).length;
    });
    expect(outside).toBe(0);
    const controls = (await page.locator('.video-bottom').boundingBox())!;
    expect(box.y + box.height).toBeLessThanOrEqual(controls.y);
    await page.locator('#videoStreamQuality').selectOption('normal');
  });
}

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

test('an error from the offer shows why over the picture', async ({ page }) => {
  await mockVideo(page, { status: 409, json: { detail: "this PC's agent has no video support" } });
  await openPlayer(page);
  await expect(page.locator('.video-problem')).toHaveText("Couldn't start the stream: this PC's agent has no video support");
  await expect(page.locator('#videoState')).toHaveText('Failed');
  // the stream never ran: there is nothing to reconnect
  await expect(page.getByRole('button', { name: 'Reconnect' })).toHaveCount(0);
});

/** The mocked answer is accepted, and the test says what becomes of the connection with `peerState`. */
async function fakePeer(page: Page): Promise<void> {
  await page.addInitScript(() => {
    RTCPeerConnection.prototype.setRemoteDescription = function fake(this: RTCPeerConnection): Promise<void> {
      (window as unknown as { peer: RTCPeerConnection }).peer = this;
      return Promise.resolve();
    };
  });
}

async function peerState(page: Page, state: RTCPeerConnectionState): Promise<void> {
  // a pick closes the connection before it, which then no longer counts
  await page.waitForFunction(() => {
    const { peer } = window as unknown as { peer?: RTCPeerConnection };
    return (peer !== undefined) && (peer.connectionState !== 'closed');
  });
  await page.evaluate((value) => {
    const { peer } = window as unknown as { peer: RTCPeerConnection };
    Object.defineProperty(peer, 'connectionState', { value, configurable: true });
    peer.onconnectionstatechange?.(new Event('connectionstatechange'));
  }, state);
}

test('the state reads Live in green, and a lost stream in red', async ({ page }) => {
  await mockVideo(page, ANSWER);
  await fakePeer(page);
  await openPlayer(page);
  const state = page.locator('#videoState');
  await peerState(page, 'connected');
  await expect(state).toHaveText('Live');
  await expect(state).toHaveCSS('color', 'rgb(123, 216, 143)');
  await peerState(page, 'disconnected');
  await expect(state).toHaveText('Disconnected');
  await expect(state).toHaveCSS('color', 'rgb(255, 131, 152)');
  await peerState(page, 'failed');
  await expect(state).toHaveText('Failed');
  await expect(state).toHaveCSS('color', 'rgb(255, 131, 152)');
});

test('Reconnect starts a dropped stream again with the current picks, once', async ({ page }) => {
  const calls = await mockVideo(page, ANSWER);
  await fakePeer(page);
  await openPlayer(page);
  await expect.poll(() => calls.offers.length).toBe(1);
  await page.locator('#videoFps').selectOption('60');
  await expect.poll(() => calls.offers.length).toBe(2);
  await page.locator('#videoStreamQuality').selectOption('high');
  await expect.poll(() => calls.offers.length).toBe(3);
  await peerState(page, 'connected');
  const reconnect = page.locator('#videoReconnect');
  await expect(reconnect).toHaveCount(0);
  await peerState(page, 'disconnected');

  let answer = (): void => {};
  const held = new Promise<void>((resolve) => (answer = resolve));
  await page.route('**/api/clients/*/video/offer', async (route) => {
    await held;
    await route.fallback();
  });
  await reconnect.dblclick();
  await expect(reconnect).toBeDisabled();
  await expect(page.locator('.video-problem')).toContainText('Stream disconnected.');
  expect(await page.evaluate(() => document.fullscreenElement)).toBeNull();
  answer();
  await expect(page.locator('.video-problem')).toHaveCount(0);
  await expect(page.locator('#videoModal')).toBeVisible();
  expect(calls.offers).toHaveLength(4);
  expect(calls.offers[3]).toMatchObject({ fps: 60, maxWidth: 1280, maxBitrate: 50_000_000 });
});

test('a Reconnect that fails says why and can be tried again', async ({ page }) => {
  await mockVideo(page, ANSWER);
  await fakePeer(page);
  await openPlayer(page);
  await peerState(page, 'failed');
  await page.route('**/api/clients/*/video/offer', (route) => route.fulfill({ status: 504, json: { detail: 'the PC did not answer' } }));
  await page.locator('#videoReconnect').click();
  await expect(page.locator('.video-problem')).toContainText("Couldn't start the stream: the PC did not answer");
  await expect(page.locator('#videoReconnect')).toBeEnabled();
});

test('no Reconnect once the PC is offline', async ({ page }) => {
  await mockVideo(page, ANSWER);
  await fakePeer(page);
  await openPlayer(page);
  await peerState(page, 'disconnected');
  await expect(page.locator('#videoReconnect')).toBeVisible();
  await page.route('**/api/clients', async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.clients[0].online = false;
    await route.fulfill({ response, json: body });
  });
  await expect(page.locator('.video-problem')).toContainText('went offline.', { timeout: 15_000 });
  await expect(page.locator('#videoReconnect')).toHaveCount(0);
});

for (const width of [320, 390]) {
  test(`the controls stay on one row, whole, at ${width}px`, async ({ page }) => {
    await mockVideo(page, ANSWER);
    await fakeTracks(page);
    // opened wide: a phone shows one view at a time, and the PC's is not the first
    await openPlayer(page);
    await page.setViewportSize({ width, height: 640 });
    const quality = page.locator('#videoStreamQuality');
    await quality.selectOption('saver');
    const sound = page.locator('#videoSound');
    await expect(sound).toBeVisible();
    const controls = [page.locator('#videoFps'), quality, sound, page.locator('#videoStats'), page.locator('#videoFull')];
    const boxes = await Promise.all(controls.map(async (control) => (await control.boundingBox())!));
    let right = 0;
    for (const box of boxes) {
      expect(box.height).toBe(36);
      expect(box.y).toBeCloseTo(boxes[0].y, 0);
      expect(box.x).toBeGreaterThan(right);
      right = box.x + box.width;
    }
    expect(right).toBeLessThanOrEqual(width);
    // "Data saver" is not cut: the select is at least as wide as its text wants
    const wanted = await quality.evaluate((select: HTMLSelectElement) => {
      const copy = select.cloneNode(true) as HTMLSelectElement;
      copy.style.cssText = 'position: absolute; width: max-content';
      select.after(copy);
      const width = copy.getBoundingClientRect().width;
      copy.remove();
      return width;
    });
    expect(boxes[1].width).toBeGreaterThanOrEqual(wanted);
    await quality.selectOption('normal');
  });
}
