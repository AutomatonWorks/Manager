import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { ClientInfo, RunState } from '../../api';
import { registerDialog } from '../../dialogs/modalStack';
import { openEndedQueue } from './endedQueue';
import { closeRunReport, runReport } from './runReport.svelte';

const QUEUE: RunState = { state: 'running', automaton: 'ZZZ-Automaton', step: 1, total: 2 };
const SINGLE: RunState = { ...QUEUE, total: 1 };
const IDLE: RunState = { state: 'idle', outcome: 'completed', endedAt: 5 };
const STOPPED: RunState = { state: 'idle', outcome: 'halted', haltedBy: 'user', endedAt: 5 };

let answer: { endedAt: number | null; total: number; entries?: unknown[] } | null;
let clientId = '';
let made = 0;

function pc(run: RunState | null, id = clientId): ClientInfo {
  return { clientId: id, run } as ClientInfo;
}

async function poll(run: RunState | null): Promise<void> {
  await openEndedQueue([pc(run)], pc(run));
}

beforeEach(() => {
  // the queues seen outlive a test
  made += 1;
  clientId = `pc-${made}`;
  answer = { endedAt: 5, total: 2 };
  vi.stubGlobal('fetch', vi.fn(async () => {
    if (answer === null) {
      throw new TypeError('no network');
    }
    const report = { runId: 'r1', startedAt: 1, entries: [], ...answer };
    return new Response(JSON.stringify({ report, active: false, supported: true }), { headers: { 'Content-Type': 'application/json' } });
  }));
});

afterEach(() => {
  closeRunReport();
  vi.unstubAllGlobals();
});

describe('openEndedQueue', () => {
  it('opens the report once when a queue it saw running ends', async () => {
    await poll(QUEUE);
    expect(runReport.clientId).toBeNull();
    await poll(IDLE);
    expect(runReport.clientId).toBe(clientId);
    closeRunReport();
    await poll(IDLE);
    expect(runReport.clientId).toBeNull();
  });

  it('leaves a single run and a queue that ended before the page alone', async () => {
    await poll(IDLE);
    expect(runReport.clientId).toBeNull();
    answer = { endedAt: 5, total: 1 };
    await poll(SINGLE);
    await poll(IDLE);
    expect(runReport.clientId).toBeNull();
  });

  it('opens it for a single run the user stopped, when it had done something', async () => {
    answer = { endedAt: 5, total: 1, entries: [] };
    await poll(SINGLE);
    await poll(STOPPED);
    expect(runReport.clientId).toBeNull();
    answer = { endedAt: 5, total: 1, entries: [{}] };
    await poll(SINGLE);
    await poll(STOPPED);
    expect(runReport.clientId).toBe(clientId);
  });

  it('opens it for a PC that went to sleep, but not for one that dropped off mid-queue', async () => {
    await poll(QUEUE);
    answer = { endedAt: null, total: 2 };
    await poll(null);
    expect(runReport.clientId).toBeNull();
    answer = { endedAt: 5, total: 2 };
    await poll(null);
    expect(runReport.clientId).toBe(clientId);
  });

  it('waits for an open dialog and for a failed read', async () => {
    await poll(QUEUE);
    const unregister = registerDialog(30, () => undefined);
    await poll(IDLE);
    expect(runReport.clientId).toBeNull();
    unregister();
    answer = null;
    await poll(IDLE);
    expect(runReport.clientId).toBeNull();
    answer = { endedAt: 5, total: 2 };
    await poll(IDLE);
    expect(runReport.clientId).toBe(clientId);
  });

  it("keeps another PC's report until that PC is on screen", async () => {
    const other = pc(IDLE, `${clientId}-other`);
    await openEndedQueue([pc(QUEUE), other], other);
    await openEndedQueue([pc(IDLE), other], other);
    expect(runReport.clientId).toBeNull();
    await openEndedQueue([pc(IDLE), other], pc(IDLE));
    expect(runReport.clientId).toBe(clientId);
  });
});
