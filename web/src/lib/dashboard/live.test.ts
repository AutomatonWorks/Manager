import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { live, refreshAll, retryNow, startLive } from './live.svelte';

let answers: { resolve: (response: Response) => void; reject: (error: Error) => void }[] = [];
const hangingFetch = vi.fn(() => new Promise<Response>((resolve, reject) => {
  answers.push({ resolve, reject });
}));

async function failAll(): Promise<void> {
  const ended = refreshAll();
  // mid-pass, refreshAll queues one more, whose requests only show up once the first has failed
  const failing = setInterval(() => {
    for (const answer of answers.splice(0)) {
      answer.reject(new Error('down'));
    }
  }, 1);
  await ended;
  clearInterval(failing);
}

beforeEach(() => {
  answers = [];
  hangingFetch.mockClear();
  vi.stubGlobal('fetch', hangingFetch);
});

afterEach(async () => {
  await failAll();
  vi.unstubAllGlobals();
});

describe('retryNow', () => {
  it('asks once however often it is pressed, and lets go when the manager does not answer', async () => {
    retryNow();
    const asked = hangingFetch.mock.calls.length;
    expect(asked).toBeGreaterThan(0);
    retryNow();
    expect(live.retrying).toBe(true);
    for (const answer of answers.splice(0)) {
      answer.reject(new Error('down'));
    }
    await vi.waitFor(() => expect(live.retrying).toBe(false));
    expect(live.reachable).toBe(false);
    expect(hangingFetch).toHaveBeenCalledTimes(asked);
  });

  it('joins a poll already on its way', async () => {
    void refreshAll();
    const asked = hangingFetch.mock.calls.length;
    retryNow();
    expect(live.retrying).toBe(true);
    for (const answer of answers.splice(0)) {
      answer.reject(new Error('down'));
    }
    await vi.waitFor(() => expect(live.retrying).toBe(false));
    expect(hangingFetch).toHaveBeenCalledTimes(asked);
  });

  it('lets go when the session has expired', async () => {
    retryNow();
    for (const answer of answers.splice(0)) {
      answer.resolve(new Response('{}', { status: 401 }));
    }
    await vi.waitFor(() => expect(live.retrying).toBe(false));
  });
});

it('a new session does not show when the previous one was last updated', () => {
  const target = { addEventListener: vi.fn(), removeEventListener: vi.fn() };
  vi.stubGlobal('document', target);
  vi.stubGlobal('window', target);
  live.lastGood = Date.now();
  const stop = startLive();
  expect(live.lastGood).toBe(0);
  stop();
});
