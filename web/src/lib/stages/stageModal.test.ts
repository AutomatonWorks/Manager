import { describe, expect, it } from 'vitest';
import { NO_PREFILL, type Prefill, type PreviewReply, type StageTypeInfo } from './stageApi';
import { amountSpec, clampAmount, coffeeView, confirmLabel, macroPick, NOT_ENOUGH, prefillNote, previewView, startingStage } from './stageModal';

function stageType(id: number, overrides: Partial<StageTypeInfo> = {}): StageTypeInfo {
  return {
    id,
    name: `Type ${id}`,
    unit: 'battery',
    coffee: 'choose',
    cardsAdjustable: true,
    presetAllowed: true,
    stages: [
      { id: 1, name: 'First', burnout: false, image: '' },
      { id: 2, name: 'Second', burnout: false, image: '' },
    ],
    ...overrides,
  };
}

describe('the amount field', () => {
  it('counts runs for a type that counts runs, battery for the rest', () => {
    expect(amountSpec(stageType(6, { unit: 'runs' }))).toEqual({ label: 'Runs', min: 1, max: 9 });
    expect(amountSpec(stageType(2))).toEqual({ label: 'Battery', min: 0, max: 9999 });
    expect(amountSpec(undefined).label).toBe('Battery');
  });

  it('keeps a typed amount a whole number within the field', () => {
    const battery = amountSpec(stageType(2));
    expect(clampAmount(battery, '160.6')).toBe(161);
    expect(clampAmount(battery, -5)).toBe(0);
    expect(clampAmount(battery, 12345)).toBe(9999);
    expect(clampAmount(battery, '')).toBe(0);
    expect(clampAmount(amountSpec(stageType(6, { unit: 'runs' })), 0)).toBe(1);
  });
});

describe('the coffee row', () => {
  const choose = { dailiesDone: false, presetChoice: true };

  it('is never there for the combat flow', () => {
    expect(coffeeView('combat', 'choose', choose)).toBeNull();
    expect(coffeeView('combat', 'choose', { ...choose, dailiesDone: true })).toBeNull();
  });

  it('is the claimed coffee for the interactive bonus', () => {
    expect(coffeeView('interactive', 'choose', choose)).toEqual({ claimed: false, locked: false });
  });

  it('is gone for a type with no bonus and locked for a type fixed to Special', () => {
    expect(coffeeView('interactive', 'hidden', choose)).toBeNull();
    expect(coffeeView('interactive', 'off', choose)).toEqual({ claimed: false, locked: true });
  });

  it('is the coffee the preset run drinks, for any type, when the automaton offers it', () => {
    expect(coffeeView('preset', 'off', choose)).toEqual({ claimed: false, locked: false });
    expect(coffeeView('preset', 'choose', { ...choose, presetChoice: false })).toBeNull();
  });

  it('says the coffee is already claimed once the dailies are done', () => {
    expect(coffeeView('interactive', 'choose', { ...choose, dailiesDone: true })).toEqual({ claimed: true });
    expect(coffeeView('preset', 'choose', { ...choose, dailiesDone: true, presetChoice: false })).toEqual({ claimed: true });
    expect(coffeeView('interactive', 'hidden', { ...choose, dailiesDone: true })).toBeNull();
  });
});

describe('the prefill note', () => {
  const battery = stageType(2);
  const live: Prefill = { available: true, batteryCurrent: 120, batteryMax: 240, dailiesDone: false, stale: null };

  it('asks for the amount without a reading and warns about an old one', () => {
    expect(prefillNote('combat', battery, NO_PREFILL)?.stale).toBe(false);
    expect(prefillNote('combat', battery, live)).toBeNull();
    expect(prefillNote('interactive', battery, { ...live, stale: 'Mon 09:15' })).toEqual({
      text: 'HoYoLAB reading is stale (as of Mon 09:15)',
      stale: true,
    });
  });

  it('is not there for the preset flow or a type that counts runs', () => {
    expect(prefillNote('preset', battery, NO_PREFILL)).toBeNull();
    expect(prefillNote('combat', stageType(6, { unit: 'runs' }), NO_PREFILL)).toBeNull();
  });
});

describe('the preview', () => {
  it('shows nothing until a reply has landed, and never calls that insufficient', () => {
    expect(previewView(null)).toEqual({ lines: [], note: '', insufficient: false });
  });

  it('shows what the battery pays for', () => {
    const reply: PreviewReply = { batterySpent: 160, runs: [80, 80] };
    expect(previewView(reply)).toEqual({
      lines: [
        { label: 'Battery spent', value: '160' },
        { label: 'Runs', value: '2' },
        { label: 'Battery per run', value: '2 \u00d7 80', breakdown: true },
      ],
      note: '',
      insufficient: false,
    });
  });

  it('groups equal costs and keeps the remaining run separate', () => {
    const runs = Array<number>(20).fill(100);
    expect(previewView({ batterySpent: 2000, runs }).lines[2].value).toBe('20 \u00d7 100');
    expect(previewView({ batterySpent: 2060, runs: [...runs, 60] }).lines[2].value).toBe('20 \u00d7 100 + 60');
    expect(previewView({ batterySpent: 80, runs: [80] }).lines[2].value).toBe('80');
  });

  it('says there is not enough battery instead of a run that cannot happen', () => {
    expect(previewView({ batterySpent: 0, runs: [] })).toEqual({ lines: [], note: NOT_ENOUGH, insufficient: true });
  });

  it('shows the run count of Notorious Hunt', () => {
    expect(previewView({ notoriousRuns: 3 }).lines).toEqual([{ label: 'Runs', value: '3' }]);
  });

  it('turns the button into Start Combat Anyway only once insufficient is confirmed', () => {
    expect(confirmLabel(false)).toBe('Start combat');
    expect(confirmLabel(true)).toBe('Start combat anyway');
  });
});

describe('the pick a macro run carries', () => {
  const state = { typeId: 3, stageId: 12, amount: 7, espresso: true };

  it('sends the amount raw, even below one battery step, and the coffee only for the interactive flow, as 0 or 1', () => {
    expect(macroPick(state, 'interactive')).toEqual({ typeId: 3, stageId: 12, amount: 7, espresso: 1 });
    expect(macroPick(state, 'combat')).toEqual({ typeId: 3, stageId: 12, amount: 7, espresso: 0 });
    expect(macroPick({ ...state, espresso: false }, 'interactive').espresso).toBe(0);
  });
});

describe('where the picker starts', () => {
  const types = [stageType(2), stageType(3)];

  it('starts on the saved stage', () => {
    expect(startingStage(types, { type: 3, stage: 2 })).toEqual({ typeId: 3, stageId: 2 });
  });

  it('falls back to the first stage of the saved type, then to the first type', () => {
    expect(startingStage(types, { type: 3, stage: 99 })).toEqual({ typeId: 3, stageId: 1 });
    expect(startingStage(types, { type: 99, stage: 1 })).toEqual({ typeId: 2, stageId: 1 });
    expect(startingStage(types, null)).toEqual({ typeId: 2, stageId: 1 });
  });

  it('has no stage when the type lists none, and no start without types', () => {
    expect(startingStage([stageType(2, { stages: [] })], null)).toEqual({ typeId: 2, stageId: null });
    expect(startingStage([], null)).toBeNull();
  });
});
