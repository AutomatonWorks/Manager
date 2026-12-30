import { describe, expect, it } from 'vitest';
import {
  STALE_AFTER_SECONDS,
  agoLabel,
  chunkRows,
  clampColumns,
  draftHidden,
  isStale,
  manageableLabels,
  notesCols,
  parseLine,
  sortByOrder,
  withToggle,
} from './notesLines';

describe('agoLabel', () => {
  it('says never when there is no age', () => {
    expect(agoLabel(null)).toBe('never updated');
  });

  it('steps from just now to minutes, hours and days', () => {
    expect(agoLabel(12)).toBe('updated just now');
    expect(agoLabel(60)).toBe('updated 1m ago');
    expect(agoLabel(59 * 60)).toBe('updated 59m ago');
    expect(agoLabel(3 * 3600 + 5)).toBe('updated 3h ago');
    expect(agoLabel(50 * 3600)).toBe('updated 2d ago');
  });
});

describe('isStale', () => {
  it('is stale only past ten minutes', () => {
    expect(isStale(null)).toBe(false);
    expect(isStale(STALE_AFTER_SECONDS)).toBe(false);
    expect(isStale(STALE_AFTER_SECONDS + 1)).toBe(true);
  });
});

describe('columns', () => {
  it('clamps the setting to 1-3', () => {
    expect(clampColumns(0)).toBe(1);
    expect(clampColumns(2)).toBe(2);
    expect(clampColumns(9)).toBe(3);
  });

  it('never uses more columns than cards', () => {
    expect(notesCols(3, 2)).toBe(2);
    expect(notesCols(2, 5)).toBe(2);
    expect(notesCols(3, 0)).toBe(1);
  });

  it('chunks cards into rows of that many', () => {
    expect(chunkRows([1, 2, 3, 4, 5], 2)).toEqual([[1, 2], [3, 4], [5]]);
    expect(chunkRows([], 3)).toEqual([]);
  });
});

describe('parseLine', () => {
  it('splits label and value at the first colon and sizes the meter', () => {
    const line = parseLine('Resin: 57/240 (3h 10m - Tue 14:30)', 'warn');
    expect(line).toEqual({ level: 'warn', label: 'Resin', value: '57/240', detail: '(3h 10m - Tue 14:30)', meterPercent: 24 });
  });

  it('sets the time of a full resource apart too', () => {
    expect(parseLine('Realm coins: 2400/2400 (full)', 'urgent')).toMatchObject({ value: '2400/2400', detail: '(full)' });
  });

  it('spells out the done and not done marks and leaves other text alone', () => {
    expect(parseLine('Dailies: \u2705', 'done').value).toBe('Complete');
    expect(parseLine('Periodic Conquest: \u274c', 'warn').value).toBe('Incomplete');
    expect(parseLine('Expeditions: 5h 00m - 21:00', 'done')).toMatchObject({ value: '5h 00m - 21:00', detail: '' });
  });

  it('keeps a text without a label whole and without a meter', () => {
    expect(parseLine('Nothing to report', 'done')).toEqual({ level: 'done', label: null, value: 'Nothing to report', detail: '', meterPercent: null });
  });

  it('shows no meter for a max of 1 or a value past the max', () => {
    expect(parseLine('Daily: 1/1', 'normal').meterPercent).toBeNull();
    expect(parseLine('Odd: 9/4', 'normal').meterPercent).toBeNull();
  });

  it('treats an unknown level as normal', () => {
    expect(parseLine('A: b', 'purple').level).toBe('normal');
    expect(parseLine('A: b', 'error').level).toBe('error');
  });
});

describe('hidden lines', () => {
  it('keeps a hidden label in the list even when it left the live one', () => {
    expect(manageableLabels(['A', 'B'], ['B', 'C'])).toEqual(['A', 'B', 'C']);
  });

  it('applies only this game\'s unsaved toggles to its saved hidden lines', () => {
    const pending = [
      { game: 'zzz', label: 'A', hidden: false },
      { game: 'zzz', label: 'C', hidden: true },
      { game: 'hsr', label: 'B', hidden: false },
    ];
    expect(draftHidden(['A', 'B'], pending, 'zzz')).toEqual(['B', 'C']);
  });

  it('replaces an earlier toggle of the same line', () => {
    const first = withToggle([], { game: 'zzz', label: 'Battery', hidden: true });
    const other = withToggle(first, { game: 'hsr', label: 'Battery', hidden: true });
    const again = withToggle(other, { game: 'zzz', label: 'Battery', hidden: false });
    expect(again).toEqual([
      { game: 'hsr', label: 'Battery', hidden: true },
      { game: 'zzz', label: 'Battery', hidden: false },
    ]);
  });
});

describe('sortByOrder', () => {
  it('follows the canonical order and sinks unknown games to the end', () => {
    const order = ['genshin', 'zzz', 'hsr'];
    expect(sortByOrder(['hsr', 'x', 'genshin', 'zzz'], order, (key) => key)).toEqual(['genshin', 'zzz', 'hsr', 'x']);
  });
});
