import { describe, expect, it } from 'vitest';
import { WAKE_GIVE_UP_MS, wakeFailed, wakeStep } from './wakeText';

const NAME = 'GAMING-PC';
const MAC = 'AA:BB:CC:00:11:22';
const TOOK = '00m 06s';
const LATE_MS = WAKE_GIVE_UP_MS + 1;
const LATE = '03m 00s';

describe('wakeStep', () => {
  it.each([
    [{ online: false, hostReachable: false }, 'Waiting for PC'],
    [{}, 'Waiting for PC'],
    [{ online: false, hostReachable: true }, 'Waiting for client'],
  ])('says what it is waiting for, with the time apart: %o', (state, desc) => {
    expect(wakeStep(state, NAME, MAC, 6000, TOOK)).toEqual({
      finished: false,
      title: null,
      desc,
      timing: { label: 'Elapsed', time: TOOK },
      targetMac: null,
    });
  });

  it('is done once the client connects, even past the limit', () => {
    expect(wakeStep({ online: true }, NAME, MAC, LATE_MS, LATE)).toEqual({
      finished: true,
      title: 'GAMING-PC is up',
      desc: '',
      timing: { label: 'Woke in', time: LATE },
      targetMac: null,
    });
  });

  it('still waits at exactly three minutes', () => {
    expect(wakeStep({ online: false }, NAME, MAC, WAKE_GIVE_UP_MS, LATE).finished).toBe(false);
  });

  it('points at the client, not the MAC, when the PC is on', () => {
    expect(wakeStep({ online: false, hostReachable: true }, NAME, MAC, LATE_MS, LATE)).toEqual({
      finished: true,
      title: 'GAMING-PC is on',
      desc: 'Client not connected.\nCheck that the Manager client is running on GAMING-PC.',
      timing: { label: 'Elapsed', time: LATE },
      targetMac: null,
    });
  });

  it.each([{ online: false, hostReachable: false }, {}])('points at the MAC when the PC never answered: %o', (state) => {
    expect(wakeStep(state, NAME, MAC, LATE_MS, LATE)).toEqual({
      finished: true,
      title: "GAMING-PC didn't respond",
      desc: 'Check the MAC address and Wake-on-LAN settings.',
      timing: { label: 'Elapsed', time: LATE },
      targetMac: MAC,
    });
  });
});

it('a packet that could not be sent names the PC', () => {
  expect(wakeFailed(NAME)).toBe("Couldn't wake GAMING-PC");
});
