import { describe, expect, it } from 'vitest';
import { detailText, refusalText } from './api';
import {
  appliedNotice,
  changedValues,
  isDisabled,
  isShown,
  numberValue,
  readSchema,
  stageName,
  teamChoices,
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

  it('greys a disabled_by row while its switch is on', () => {
    expect(isDisabled(perRun, { Lock: true })).toBe(true);
    expect(isDisabled(perRun, { Lock: false })).toBe(false);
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

describe('stage teams', () => {
  it('take their teams from the team choice of the same group, without None', () => {
    const group: SettingsGroup = {
      title: 'Team settings',
      fields: [
        {
          key: 'DefaultTeam',
          type: 'choice',
          label: 'Default team used',
          default: 0,
          choices: [
            { value: 0, label: 'None' },
            { value: 1, label: 'Team one' },
          ],
        },
        { key: 'stage_teams', type: 'stage_teams', label: 'Team per stage', default: [] },
      ],
    };
    expect(teamChoices(group)).toEqual([{ value: 1, label: 'Team one' }]);
  });

  it('name a stage by its type and name, or by its ids when the catalog lacks it', () => {
    const catalog = { types: [{ id: 1, name: 'Patrol', stages: [{ id: 7, name: 'Duet' }] }] };
    expect(stageName(catalog, { type: 1, stage: 7 })).toBe('Patrol: Duet');
    expect(stageName(catalog, { type: 9, stage: 9 })).toBe('9-9');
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
