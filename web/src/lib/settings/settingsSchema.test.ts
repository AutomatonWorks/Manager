import { describe, expect, it } from 'vitest';
import { detailText, refusalText } from '../api';
import {
  appliedNotice,
  boundedField,
  changedValues,
  controlType,
  fixedText,
  isDisabled,
  isShown,
  isToggledOff,
  numberValue,
  offeredField,
  readSchema,
  settingsColumns,
  settingsTabs,
  withdrawnChoices,
  type FieldDef,
  type SettingsGroup,
} from './settingsSchema';

const area: FieldDef = {
  key: 'Area',
  type: 'choice',
  label: 'Area',
  default: 1,
  choices: [
    { value: 1, label: 'North' },
    { value: 2, label: 'South' },
  ],
};
const temple: FieldDef = { key: 'Temple', type: 'bool', label: 'Temple', default: false, shown_when: ['Area', 2] };
const perRun: FieldDef = { key: 'PerRun', type: 'number', label: 'Per run', default: 5, min: 0, max: 99, disabled_by: 'Lock' };

describe('controlType', () => {
  it('uses a declared fallback for unfamiliar widgets and never guesses from the value', () => {
    expect(controlType({ ...area, type: 'map', fallback: 'choice' })).toBe('choice');
    expect(controlType({ ...area, type: 'map' })).toBeUndefined();
    expect(controlType({ ...area, type: 'map', fallback: 'path' })).toBeUndefined();
    expect(controlType({ ...area, fallback: 'number' })).toBe('choice');
  });
});

describe('boundedField', () => {
  const keep: FieldDef = { key: 'Keep', type: 'number', label: 'Keep', default: 700, min: 0, max: 1000, not_above: 'Start' };
  const start: FieldDef = { ...keep, key: 'Start', not_above: undefined, not_below: 'Keep' };

  it('stops each number at the other one as it is set right now', () => {
    expect(boundedField(keep, { Start: 800 })).toMatchObject({ min: 0, max: 800 });
    expect(boundedField(start, { Keep: 650 })).toMatchObject({ min: 650, max: 1000 });
  });

  it('keeps the own range without a number to go by', () => {
    expect(boundedField(keep, { Start: '' })).toMatchObject({ min: 0, max: 1000 });
    expect(boundedField(perRun, {})).toEqual(perRun);
  });
});

describe('readSchema', () => {
  it('accepts version 1 with fields', () => {
    const result = readSchema({ version: 1, groups: [{ title: 'Dailies', fields: [area] }] });
    expect('schema' in result).toBe(true);
  });

  it('says why it cannot show a schema', () => {
    expect(readSchema({})).toEqual({ problem: 'Nothing configurable for this game yet.' });
    expect(readSchema({ version: 2, groups: [] })).toEqual({
      problem: 'Settings schema version 2 is not supported by this Automaton Manager.',
    });
    expect(readSchema({ version: 1, groups: [{ title: 'Empty', fields: [] }] })).toEqual({
      problem: 'Nothing configurable for this game yet.',
    });
  });
});

describe('row rules', () => {
  it('shows a shown_when row only while its choice holds the value', () => {
    expect(isShown(temple, { Area: 1 })).toBe(false);
    expect(isShown(temple, { Area: 2 })).toBe(true);
    expect(isShown(area, {})).toBe(true);
  });

  it('gives a fixed_when row its text only while its choice holds the value', () => {
    const screen: FieldDef = { ...perRun, fixed_when: ['Area', 2, 'Popular'] };
    expect(fixedText(screen, { Area: 1 })).toBeUndefined();
    expect(fixedText(screen, { Area: 2 })).toBe('Popular');
    expect(fixedText(perRun, { Area: 2 })).toBeUndefined();
  });

  it('offers a choice_when option only while the other choice holds the value', () => {
    const screen: FieldDef = { ...area, key: 'Screen', choice_when: [2, 'Place', 1] };
    const groups: SettingsGroup[] = [{ title: 'Run', fields: [screen] }];
    expect(offeredField(screen, { Place: 0 }).choices).toEqual([{ value: 1, label: 'North' }]);
    expect(offeredField(screen, { Place: 1 })).toEqual(screen);
    expect(offeredField(area, { Place: 0 })).toEqual(area);
    expect(withdrawnChoices(groups, { Place: 0, Screen: 2 }, 'Place')).toEqual({ Screen: 1 });
    expect(withdrawnChoices(groups, { Place: 1, Screen: 2 }, 'Place')).toEqual({});
    expect(withdrawnChoices(groups, { Place: 0, Screen: 2 }, 'Other')).toEqual({});
  });

  it('greys a disabled_by row while its switch is on', () => {
    expect(isDisabled(perRun, { Lock: true })).toBe(true);
    expect(isDisabled(perRun, { Lock: false })).toBe(false);
  });

  it('greys an enabled_by row while its switch is off, or its lock is on', () => {
    const runs: FieldDef = { ...perRun, enabled_by: 'Outposts' };
    expect(isDisabled(runs, { Outposts: false, Lock: false })).toBe(true);
    expect(isDisabled(runs, { Outposts: true, Lock: true })).toBe(true);
    expect(isDisabled(runs, { Outposts: true, Lock: false })).toBe(false);
  });
});

describe('changedValues', () => {
  it('sends only what changed, comparing nested values by content', () => {
    const original = { Area: 1, PerRun: 5, stage_teams: [{ type: 1, stage: 2, team: 3 }], preset_stage: null };
    const current = { Area: 2, PerRun: 5, stage_teams: [{ type: 1, stage: 2, team: 3 }], preset_stage: { type: 1, stage: 4 } };
    expect(changedValues(original, current)).toEqual({ Area: 2, preset_stage: { type: 1, stage: 4 } });
  });
});

describe('numberValue', () => {
  it('sends an int when the text is one, else the text as typed for the automaton to refuse', () => {
    expect(numberValue(' 42 ')).toBe(42);
    expect(numberValue('-3')).toBe(-3);
    expect(numberValue('4.5')).toBe('4.5');
    expect(numberValue('')).toBe('');
  });
});

describe('tabs', () => {
  const group = (title: string, tab?: string, toggle?: string): SettingsGroup => ({ title, fields: [area], tab, toggle });

  it('put untagged groups on General first and the rest in the order the schema names them', () => {
    const tabs = settingsTabs([group('Default team', 'Teams'), group('Dailies'), group('Team A', 'Teams'), group('Run')]);
    expect(tabs.map((tab) => [tab.label, tab.groups.map((entry) => entry.title)])).toEqual([
      ['General', ['Dailies', 'Run']],
      ['Teams', ['Default team', 'Team A']],
    ]);
  });

  it('leave out General when every group has a tab of its own', () => {
    expect(settingsTabs([group('Team A', 'Teams')]).map((tab) => tab.key)).toEqual(['Teams']);
  });

  it('split into two columns with the first half, the larger one when odd, on the left', () => {
    const titles = (columns: SettingsGroup[][]): string[][] => columns.map((column) => column.map((entry) => entry.title));
    const five = ['Dailies', 'Training', 'Run', 'Outposts', 'Preset'].map((title) => group(title));
    expect(titles(settingsColumns(five))).toEqual([['Dailies', 'Training', 'Run'], ['Outposts', 'Preset']]);
    expect(titles(settingsColumns([group('Myriad')]))).toEqual([['Myriad']]);
  });

  it('grey out a group only while its toggle is off', () => {
    const team = group('Team A', 'Teams', 'TeamAEnabled');
    expect(isToggledOff(team, { TeamAEnabled: false })).toBe(true);
    expect(isToggledOff(team, { TeamAEnabled: true })).toBe(false);
    expect(isToggledOff(group('Dailies'), {})).toBe(false);
  });
});

describe('server replies', () => {
  it('say when a write waits for the running macro', () => {
    expect(appliedNotice('next_run')).toContain('next run');
    expect(appliedNotice('now')).toBe('');
  });

  it('show the refusal code with its detail', () => {
    expect(refusalText({ ok: false, error: 'invalid_value', detail: 'PerRun' })).toBe('invalid_value: PerRun');
    expect(refusalText({ ok: false, error: 'busy', detail: '' })).toBe('busy');
    expect(refusalText({ ok: false })).toBe('no reason given');
  });

  it("read FastAPI's detail, text or validation list", () => {
    expect(detailText({ detail: 'client not connected' })).toBe('client not connected');
    expect(detailText({ detail: [{ loc: ['body', 'action'], msg: 'Field required' }] })).toBe('action: Field required');
    expect(detailText('nope')).toBe('');
  });
});
