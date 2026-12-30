import { describe, expect, it } from 'vitest';
import { macTyped } from '../dialogs/dialogs.svelte';
import { nextOccurrence, nextRunFor, scheduleBody, scheduleSummary, type Schedule } from './scheduleRules';
import { elapsed } from '../controls/wake';

const STEP = { automaton: 'Test-Automaton', mode: 'dailies', onFinish: 'none' };

function schedule(overrides: Partial<Schedule> = {}): Schedule {
  return { id: 'a1', clientId: 'c1', steps: [STEP], at: '09:00', days: [], wake: true, enabled: true, ...overrides };
}

// Friday 2026-05-01, 08:00 local
const FRIDAY_MORNING = new Date(2026, 4, 1, 8, 0);

describe('nextOccurrence', () => {
  it('is later today when the time has not come yet', () => {
    expect(nextOccurrence(schedule(), FRIDAY_MORNING)).toEqual(new Date(2026, 4, 1, 9, 0));
  });

  it('is tomorrow once the time has passed', () => {
    expect(nextOccurrence(schedule({ at: '07:00' }), FRIDAY_MORNING)).toEqual(new Date(2026, 4, 2, 7, 0));
  });

  it('counts Monday as 0, not Sunday', () => {
    expect(nextOccurrence(schedule({ days: [0] }), FRIDAY_MORNING)).toEqual(new Date(2026, 4, 4, 9, 0));
  });

  it('comes round a week later when only today was picked and its time passed', () => {
    expect(nextOccurrence(schedule({ at: '07:00', days: [4] }), FRIDAY_MORNING)).toEqual(new Date(2026, 4, 8, 7, 0));
  });

  it('is null for a time it cannot read', () => {
    expect(nextOccurrence(schedule({ at: '9:00' }), FRIDAY_MORNING)).toBeNull();
  });
});

describe('nextRunFor', () => {
  it('is the soonest enabled schedule that runs the automaton', () => {
    const list = [
      schedule({ id: 'late', at: '20:00' }),
      schedule({ id: 'off', at: '08:30', enabled: false }),
      schedule({ id: 'queue', at: '10:00', steps: [{ ...STEP, automaton: 'Other' }, STEP] }),
      schedule({ id: 'other', at: '08:15', steps: [{ ...STEP, automaton: 'Other' }] }),
    ];
    expect(nextRunFor(list, 'Test-Automaton', FRIDAY_MORNING)).toEqual(new Date(2026, 4, 1, 10, 0));
    expect(nextRunFor(list, 'Nobody', FRIDAY_MORNING)).toBeNull();
  });
});

describe('scheduleSummary', () => {
  it('says the days, what runs and whether it wakes the PC', () => {
    expect(scheduleSummary(schedule())).toEqual({ days: 'Every day', run: 'Test-Automaton - wake first' });
    expect(scheduleSummary(schedule({ days: [0, 6], wake: false }))).toEqual({ days: 'Mon Sun', run: 'Test-Automaton' });
    expect(scheduleSummary(schedule({ steps: [STEP, STEP] }))).toEqual({ days: 'Every day', run: '2 steps - wake first' });
  });
});

describe('scheduleBody', () => {
  it('carries the steps as they are, days in order', () => {
    const preset = { ...STEP, label: 'Stage 3', preset: { account: 'acc1', values: { Stage: 3 } } };
    expect(scheduleBody('c1', [preset, STEP], '05:00', new Set([4, 0]), true)).toEqual({
      clientId: 'c1', steps: [preset, STEP], at: '05:00', days: [0, 4], wake: true,
    });
  });
});

describe('Wake-on-LAN text', () => {
  it('groups a typed MAC whatever it was typed as', () => {
    expect(macTyped('aa-bb-cc-dd-ee-ff')).toBe('AA:BB:CC:DD:EE:FF');
    expect(macTyped('aabbccddeeff00')).toBe('AA:BB:CC:DD:EE:FF');
    expect(macTyped('zz')).toBe('');
  });

  it('says how long the wake has taken', () => {
    expect(elapsed(125_000)).toBe('02m 05s');
  });
});
