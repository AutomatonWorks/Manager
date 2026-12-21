import { describe, expect, it } from 'vitest';
import type { ClientInfo } from '../api';
import {
  confirmQuestion,
  failureText,
  interruptQuestion,
  powerActionsOf,
  powerLabel,
  powerWorking,
  watchStep,
  type PowerAction,
} from './powerText';

function client(overrides: Partial<ClientInfo> = {}): ClientInfo {
  return {
    clientId: 'gaming',
    name: 'GAMING-PC',
    version: '1.0.0',
    online: true,
    connectedAt: 1,
    lastSeen: 1,
    automatons: [],
    mac: '',
    ip: '',
    hostReachable: null,
    run: null,
    runAge: null,
    power: ['sleep', 'hibernate', 'shutdown', 'restart'],
    ...overrides,
  };
}

const TOOK = '00m 06s';

describe('powerActionsOf', () => {
  it('keeps the PC order and drops what it does not know', () => {
    expect(powerActionsOf(client({ power: ['sleep', 'shutdown', 'restart', 'explode'] }))).toEqual(['sleep', 'shutdown', 'restart']);
  });

  it('is empty for an offline PC, a missing list and an empty list', () => {
    expect(powerActionsOf(client({ online: false }))).toEqual([]);
    expect(powerActionsOf(client({ power: undefined }))).toEqual([]);
    expect(powerActionsOf(client({ power: [] }))).toEqual([]);
  });
});

describe('the questions', () => {
  it('names the action and the PC, and the OK button the action', () => {
    expect(confirmQuestion('shutdown', 'GAMING-PC')).toMatchObject({ title: 'Shut down GAMING-PC?', okLabel: 'Shut down' });
    expect(confirmQuestion('sleep', 'GAMING-PC').desc).toBe('Do you really want to enter sleep mode?');
  });

  it('asks nothing more of an idle PC', () => {
    expect(interruptQuestion('sleep', client(), 'GAMING-PC')).toBeNull();
    expect(interruptQuestion('sleep', client({ run: { state: 'idle', outcome: 'completed' } }), 'GAMING-PC')).toBeNull();
  });

  it('names what is running, with its step when there are several', () => {
    const running = client({ run: { state: 'running', automaton: 'ZZZ-Automaton', step: 3, total: 7 } });
    expect(interruptQuestion('restart', running, 'GAMING-PC')).toEqual({
      title: 'Interrupt the run?',
      desc: 'GAMING-PC is running ZZZ-Automaton (step 3 of 7).\nRestarting now stops it mid-step.',
      okLabel: 'Restart anyway',
    });
    const single = client({ run: { state: 'running', automaton: 'ZZZ-Automaton', step: 1, total: 1 } });
    expect(interruptQuestion('sleep', single, 'GAMING-PC')?.desc).toBe('GAMING-PC is running ZZZ-Automaton.\nGoing to sleep now stops it mid-step.');
  });

  it('turns a refusal into plain words', () => {
    expect(failureText('hibernate', 'GAMING-PC', { ok: false, detail: 'hibernation is off' })).toEqual({
      title: "Couldn't hibernate GAMING-PC",
      desc: 'hibernation is off',
    });
    expect(failureText('shutdown', 'GAMING-PC', { ok: false }).title).toBe("Couldn't shut down GAMING-PC");
  });

  it('labels the four actions', () => {
    const all: PowerAction[] = ['sleep', 'hibernate', 'shutdown', 'restart'];
    expect(all.map(powerLabel)).toEqual(['Sleep', 'Hibernate', 'Shut down', 'Restart']);
    expect(powerWorking('sleep', 'GAMING-PC')).toBe('Putting GAMING-PC to sleep');
  });
});

describe('watchStep', () => {
  it('waits while the PC is still online', () => {
    const step = watchStep('sleep', 'going-down', { online: true }, 'GAMING-PC', 4000, TOOK);
    expect(step).toMatchObject({ finished: false, title: null });
    expect(step.desc).toContain('Waiting for GAMING-PC to go to sleep...');
  });

  it('waits while it is offline but still answers the ping', () => {
    expect(watchStep('shutdown', 'going-down', { online: false, hostReachable: true }, 'GAMING-PC', 4000, TOOK).finished).toBe(false);
  });

  it('is done once it is offline and silent, in the action words', () => {
    const state = { online: false, hostReachable: false };
    expect(watchStep('sleep', 'going-down', state, 'GAMING-PC', 9000, TOOK)).toMatchObject({ finished: true, title: 'GAMING-PC is asleep' });
    expect(watchStep('hibernate', 'going-down', state, 'GAMING-PC', 9000, TOOK).title).toBe('GAMING-PC is hibernating');
    const off = watchStep('shutdown', 'going-down', { online: false, hostReachable: null }, 'GAMING-PC', 9000, TOOK);
    expect(off).toMatchObject({ finished: true, title: 'GAMING-PC is off' });
    expect(off.desc).toContain(TOOK);
  });

  it('gives up on a PC that stays on after three minutes', () => {
    const step = watchStep('sleep', 'going-down', { online: true }, 'GAMING-PC', 3 * 60 * 1000 + 1, '03m 00s');
    expect(step).toMatchObject({ finished: true, title: 'Still on' });
    expect(step.desc).toBe("GAMING-PC hasn't gone to sleep after 03m 00s. Check the PC.");
  });

  it('a restart waits for it to go away, then to come back', () => {
    const online = { online: true };
    const down = { online: false, hostReachable: false };
    const first = watchStep('restart', 'going-down', online, 'GAMING-PC', 2000, TOOK);
    expect(first).toMatchObject({ phase: 'going-down', finished: false });
    const gone = watchStep('restart', first.phase, down, 'GAMING-PC', 6000, TOOK);
    expect(gone).toMatchObject({ phase: 'coming-back', finished: false });
    expect(gone.desc).toContain('to come back');
    expect(watchStep('restart', gone.phase, down, 'GAMING-PC', 30000, TOOK).finished).toBe(false);
    expect(watchStep('restart', gone.phase, online, 'GAMING-PC', 60000, '01m 00s')).toMatchObject({
      finished: true,
      title: 'GAMING-PC is back',
      desc: 'GAMING-PC restarted in 01m 00s.',
    });
  });

  it('a restart gives up after five minutes, not three', () => {
    const down = { online: false };
    expect(watchStep('restart', 'coming-back', down, 'GAMING-PC', 4 * 60 * 1000, TOOK).finished).toBe(false);
    expect(watchStep('restart', 'coming-back', down, 'GAMING-PC', 5 * 60 * 1000 + 1, '05m 00s')).toMatchObject({
      finished: true,
      title: 'Still not back',
    });
  });
});
