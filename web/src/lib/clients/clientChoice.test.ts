import { describe, expect, it } from 'vitest';
import type { ClientInfo, RunState } from '../api';
import { chosenClient, failureKey, pickerStatus, unseenFailure } from './clientChoice';

function client(clientId: string, overrides: Partial<ClientInfo> = {}): ClientInfo {
  return {
    clientId,
    name: clientId,
    version: '0.66.3',
    online: true,
    connectedAt: 100,
    lastSeen: 100,
    automatons: [],
    mac: '',
    ip: '',
    hostReachable: null,
    run: null,
    runAge: null,
    ...overrides,
  };
}

function ended(outcome: 'completed' | 'failed' | 'halted', extra: Partial<Extract<RunState, { state: 'idle' }>> = {}): RunState {
  return { state: 'idle', outcome, reason: 'A: timed out', endedAt: 50, ...extra };
}

describe('the PC on screen', () => {
  const desk = client('desk', { online: false });
  const laptop = client('laptop');

  it('is the picked one even while it is offline, else the first online', () => {
    expect(chosenClient([desk, laptop], 'desk', null)).toBe(desk);
    expect(chosenClient([desk, laptop], null, null)).toBe(laptop);
    expect(chosenClient([desk], null, null)).toBe(desk);
    expect(chosenClient([], 'desk', null)).toBeUndefined();
  });

  it('stays when it goes offline, and a picked one takes its place back when it returns', () => {
    expect(chosenClient([laptop, desk], null, 'desk')).toBe(desk);
    expect(chosenClient([laptop], 'desk', null)).toBe(laptop);
    expect(chosenClient([laptop, desk], 'desk', 'laptop')).toBe(desk);
  });
});

describe('the failed-run mark', () => {
  it('is for a run that failed or was halted, never for one the user stopped', () => {
    expect(failureKey(client('a', { run: ended('failed') }))).not.toBe('');
    expect(failureKey(client('a', { run: ended('halted', { haltedBy: 'login_limit' }) }))).not.toBe('');
    expect(failureKey(client('a', { run: ended('halted', { haltedBy: 'user' }) }))).toBe('');
    expect(failureKey(client('a', { run: ended('completed') }))).toBe('');
    expect(failureKey(client('a', { run: { state: 'idle' } }))).toBe('');
    expect(failureKey(client('a'))).toBe('');
  });

  it('goes once seen, and comes back when a later run fails the same way', () => {
    const failed = client('a', { run: ended('failed') });
    const seen = { a: failureKey(failed) };
    expect(unseenFailure(failed, {})).toBe(true);
    expect(unseenFailure(failed, seen)).toBe(false);
    expect(unseenFailure(client('a', { run: ended('failed', { endedAt: 90 }) }), seen)).toBe(true);
  });

  it('shows in the list, where a running PC says its step', () => {
    const failed = client('a', { run: ended('failed') });
    expect(pickerStatus(failed, {}, 100)).toEqual({ cls: 'failed', text: 'failed' });
    expect(pickerStatus(failed, { a: failureKey(failed) }, 100)).toEqual({ cls: 'online', text: 'online' });
    const busy = client('a', { run: { state: 'running', automaton: 'A', step: 1, total: 2 } });
    expect(pickerStatus(busy, {}, 100)).toEqual({ cls: 'running', text: 'running, step 1/2' });
  });
});
