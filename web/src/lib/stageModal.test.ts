import { describe, expect, it } from 'vitest';
import type { PreviewReply, StageTypeInfo } from './stageApi';
import { amountSpec, clampAmount, coffeeView, confirmLabel, macroPick, NOT_ENOUGH, previewView, startingStage } from './stageModal';

function stageType(id: number, overrides: Partial<StageTypeInfo> = {}): StageTypeInfo {
  return {
    id,
    name: `Type ${id}`,
    unit: 'battery',
    coffee: 'choose',
    cardsAdjustable: true,
    presetAllowed: true,
    stages: [
      { id: 1, name: 'First', burnout: false },
      { id: 2, name: 'Second', burnout: false },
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
  it('is only there for the interactive flow', () => {
    expect(coffeeView('combat', 'choose', false)).toBeNull();
    expect(coffeeView('preset', 'choose', false)).toBeNull();
    expect(coffeeView('interactive', 'choose', false)).toEqual({ locked: false, label: 'Special (+80)' });
    expect(coffeeView('interactive', 'choose', true)).toEqual({ locked: false, label: 'Espresso (+60)' });
  });

  it('is gone for a type with no bonus and locked for a type fixed to Special', () => {
    expect(coffeeView('interactive', 'hidden', false)).toBeNull();
    expect(coffeeView('interactive', 'off', true)).toEqual({ locked: true, label: 'Special only' });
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
        { label: 'Runs', value: '2 (80, 80)' },
      ],
      note: '',
      insufficient: false,
    });
  });

  it('says there is not enough battery instead of a run that cannot happen', () => {
    expect(previewView({ batterySpent: 0, runs: [] })).toEqual({ lines: [], note: NOT_ENOUGH, insufficient: true });
  });

  it('shows the run count of Notorious Hunt', () => {
    expect(previewView({ notoriousRuns: 3 }).lines).toEqual([{ label: 'Runs', value: '3' }]);
  });

  it('turns the button into Start Combat Anyway only once insufficient is confirmed', () => {
    expect(confirmLabel(false)).toBe('Start Combat');
    expect(confirmLabel(true)).toBe('Start Combat Anyway');
  });
});

describe('the pick a macro run carries', () => {
  const state = { typeId: 3, stageId: 12, amount: 7, espresso: true };

  it('sends the amount raw, even below one battery step', () => {
    expect(macroPick(state, 'combat').amount).toBe(7);
  });

  it('sends the coffee only for the interactive flow, as 0 or 1', () => {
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
