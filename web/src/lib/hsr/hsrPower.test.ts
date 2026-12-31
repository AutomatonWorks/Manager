import { describe, expect, it } from 'vitest';
import type { LockState } from '../locks/locks';
import { availablePower, clampPower, echoAttemptsLeft, hasWeeklyEcho, hsrPick, hsrPreviewView, NO_POWER_LEFT, NOT_ENOUGH_POWER, powerNote, savedAttempts } from './hsrPower';

const NO_ECHO = { echoSpent: 0, echoAttempts: 0, immersifiers: 0 };
const AT = 1_767_000_000;

describe('the HSR preset preview', () => {
  it('lists Trailblaze Power, attempts and runs like HSR picker', () => {
    expect(hsrPreviewView({ powerSpent: 280, attempts: 7, runs: [240, 40], ...NO_ECHO }).lines).toEqual([
      { label: 'Trailblaze Power spent', value: '280' },
      { label: 'Attempts', value: '7' },
      { label: 'Runs', value: '2' },
      { label: 'Power per run', value: '240 + 40', breakdown: true },
    ]);
  });

  it('groups equal costs without conflating attempts and runs', () => {
    const view = hsrPreviewView({ powerSpent: 600, attempts: 60, runs: [200, 200, 200], ...NO_ECHO });
    expect(view.lines.slice(1)).toEqual([
      { label: 'Attempts', value: '60' },
      { label: 'Runs', value: '3' },
      { label: 'Power per run', value: '3 \u00d7 200', breakdown: true },
    ]);
  });

  it('blocks a type with no attempts left this week and says when nothing is affordable', () => {
    expect(hsrPreviewView({ unavailable: 'Weekly Limit Reached' })).toEqual({ lines: [], note: 'Weekly Limit Reached', blocked: true, insufficient: false });
    expect(hsrPreviewView({ powerSpent: 0, attempts: 0, runs: [], ...NO_ECHO })).toEqual({ lines: [], note: NOT_ENOUGH_POWER, blocked: false, insufficient: true });
    expect(hsrPreviewView(null).blocked).toBe(false);
  });

  it('lists the weekly boss before the preset stage', () => {
    const echo = { label: 'Weekly Echo of War', value: '60 (2x)' };
    expect(hsrPreviewView({ powerSpent: 140, attempts: 14, runs: [140], ...NO_ECHO, echoSpent: 60, echoAttempts: 2 }).lines).toEqual([
      echo,
      { label: 'Preset stage', value: '140 (14x)' },
      { label: 'Runs', value: '1' },
      { label: 'Power per run', value: '140', breakdown: true },
    ]);
    expect(hsrPreviewView({ powerSpent: 0, attempts: 0, runs: [], ...NO_ECHO, echoSpent: 60, echoAttempts: 2 })).toEqual({ lines: [echo], note: NO_POWER_LEFT, blocked: false, insufficient: false });
  });

  it('counts the weekly boss only when it is on and chosen', () => {
    expect(hasWeeklyEcho({ WeeklyEcho: true, WeeklyEchoStageID: 3 })).toBe(true);
    expect(hasWeeklyEcho({ WeeklyEcho: true, WeeklyEchoStageID: 0 })).toBe(false);
    expect(hasWeeklyEcho({ WeeklyEcho: false, WeeklyEchoStageID: 3 })).toBe(false);
    expect(hasWeeklyEcho({})).toBe(false);
  });

  it('lists no runs with Quick Farm', () => {
    const labels = hsrPreviewView({ powerSpent: 80, attempts: 8, runs: [80], ...NO_ECHO }, { quickFarm: true }).lines.map((line) => line.label);
    expect(labels).toEqual(['Trailblaze Power spent', 'Attempts']);
  });

  it('shows the last Immersifiers and what they pay for as approximate', () => {
    const reply = { powerSpent: 200, attempts: 8, runs: [120, 80], ...NO_ECHO, immersifiers: 3 };
    const view = hsrPreviewView(reply, { quickFarm: false, immersifiers: { count: 3, at: AT } });
    expect(view.lines.map((line) => [line.label, line.value])).toEqual([
      ['Immersifiers', '~3'], ['Trailblaze Power spent', '~200'], ['Attempts', '~8'], ['Runs', '~2'], ['Power per run', '~120 + 80'],
    ]);
    expect(view.lines[0].title).toContain('Last read in game: ');
  });

  it('does not call a run paid by Immersifiers alone too little power', () => {
    const reply = { powerSpent: 0, attempts: 2, runs: [0], ...NO_ECHO, immersifiers: 2 };
    expect(hsrPreviewView(reply, { quickFarm: false, immersifiers: { count: 2, at: AT } })).toMatchObject({ note: '', insufficient: false });
  });

  it.each([
    [850, false, [['Coupons', '~850'], ['Runs', '1'], ['Power per run', '240']]],
    [850, true, [['Coupons used', '24 of ~850']]],
    // 3 coupons an attempt: 10 of them pay for three
    [10, true, [['Coupons used', '9 of ~10'], ['Attempts left to fight', '~5']]],
  ])('shows the last %i coupons, Quick Farm %s', (count, quickFarm, expected) => {
    const lines = hsrPreviewView({ powerSpent: 240, attempts: 8, runs: [240], ...NO_ECHO }, { quickFarm, coupons: { count, at: AT } }).lines;
    expect(lines.slice(2).map((line) => [line.label, line.value])).toEqual(expected);
  });

  it('caps the runs at the account setting, or 24 without one', () => {
    expect(savedAttempts({ max_attempts_per_run: 6 })).toBe(6);
    expect(savedAttempts({})).toBe(24);
    expect(savedAttempts({ max_attempts_per_run: 99 })).toBe(24);
  });
});

describe('the Echo of War attempts left', () => {
  const lock = (state: Partial<LockState>) => ({
    locks: [{ id: 'EchoOfWar', held: false, ignored: false, blocks: false, unlocksAt: null, count: 0, countMax: 3, ...state }],
    modes: [],
    macros: [],
  });
  const read = (echoLeft: number) => ({ available: true as const, powerCurrent: 200, powerMax: 300, echoLeft, stale: null });

  it.each([
    ['none past the lock, whatever HoYoLAB says', read(3), lock({ held: true, blocks: true, count: 3 }), 0],
    ['the automaton counted more', read(3), lock({ count: 2 }), 1],
    ['HoYoLAB counted more', read(1), lock({ count: 0 }), 1],
    ['an ignored lock', read(2), lock({ held: true, ignored: true, count: 3 }), 2],
    ['no locks', read(2), null, 2],
    ['no reading', { available: false as const }, lock({ count: 1 }), 2],
    ['neither', { available: false as const }, null, null],
  ])('%s', (_, prefill, locks, left) => {
    expect(echoAttemptsLeft(prefill, locks)).toBe(left);
  });
});

describe('the amount of an HSR macro run', () => {
  it('goes out as typed, with Quick Farm only when it is on', () => {
    expect(hsrPick({ type: 2, stage: 3 }, 5, false)).toEqual({ typeId: 2, stageId: 3, amount: 5 });
    expect(hsrPick({ type: 2, stage: 3 }, 200, true)).toEqual({ typeId: 2, stageId: 3, amount: 200, quickFarm: 1 });
  });

  it('starts with 40 for each Immersifier on top of the power, like on the PC', () => {
    const reading = { available: true, powerCurrent: 200, powerMax: 300, echoLeft: 2, stale: null } as const;
    expect(availablePower(reading, { count: 3, at: AT })).toBe(320);
    expect(availablePower(reading, undefined)).toBe(200);
    expect(availablePower({ available: false }, { count: 3, at: AT })).toBe(0);
  });

  it('is a whole number the preview takes', () => {
    expect(['160.6', -5, 12345, ''].map(clampPower)).toEqual([161, 0, 9999, 0]);
  });

  it('asks for the amount without a reading and warns about an old one', () => {
    const live = { available: true, powerCurrent: 180, powerMax: 300, echoLeft: 2, stale: null } as const;
    expect(powerNote({ available: false })?.stale).toBe(false);
    expect(powerNote(live)).toBeNull();
    expect(powerNote({ ...live, stale: 'Mon 09:15' })).toEqual({ text: 'HoYoLAB reading is stale (as of Mon 09:15)', stale: true });
  });
});
