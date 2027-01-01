import { describe, expect, it } from 'vitest';
import { backupSize, backupWhen, clampWhole, SECTION_KEYS, sectionLabel, sectionSummary } from './backupsApi';


describe('clampWhole', () => {
  it('rounds and clamps into the range', () => {
    expect(clampWhole('2.6', 1, 10, 5)).toBe(3);
    expect(clampWhole('0', 1, 10, 5)).toBe(1);
    expect(clampWhole(5000, 1, 999, 14)).toBe(999);
  });

  it('keeps the fallback for anything unreadable', () => {
    expect(clampWhole('', 1, 10, 5)).toBe(5);
    expect(clampWhole('abc', 1, 10, 5)).toBe(5);
  });
});

describe('sectionSummary', () => {
  it('keeps removals and resets distinct from the number of items restored', () => {
    const counts = { set: 2, removed: 1, reset: 3 };
    expect(sectionSummary('calendar', counts, false)).toBe('2 restored, 1 removed, 3 reset');
    expect(sectionSummary('calendar', { ...counts, set: 0 }, true)).toBe('1 removed, 3 reset');
  });

  it('describes clearing instead of interpreting the defaults as deletion counts', () => {
    expect(sectionSummary('schedules', { set: 0 }, true)).toBe('Remove all schedules');
    expect(sectionSummary('queuePresets', { set: 0 }, true)).toBe('Remove all presets');
    expect(sectionSummary('prefs', { set: 4 }, true)).toBe('Reset to defaults');
  });

  it('names the units in the restore preview', () => {
    expect(sectionSummary('links', { set: 1 }, false)).toBe('1 link');
    expect(sectionSummary('calendarFilters', { off: 1, rules: 2, links: 0 }, false)).toBe('1 source off, 2 rules, 0 links');
    expect(sectionSummary('notes', { set: 2, cards: 1 }, false)).toBe('2 games, 1 card');
  });
});

describe('sections', () => {
  it('offers every section the manager backs up, in restore order', () => {
    expect(SECTION_KEYS).toEqual(['calendar', 'calendarFilters', 'links', 'thresholds', 'games', 'notes', 'prefs', 'schedules', 'queuePresets']);
    expect(sectionLabel('schedules')).toBe('Schedules');
    expect(sectionLabel('unknown')).toBe('unknown');
  });
});

describe('backupWhen', () => {
  it('shows the year and the seconds in local time', () => {
    const at = new Date(2026, 11, 30, 14, 5, 9).getTime() / 1000;
    expect(backupWhen(at)).toBe('30 Dec 2026 14:05:09');
  });
});

describe('backupSize', () => {
  it('shows bytes, then kilobytes', () => {
    expect(backupSize(900)).toBe('900 B');
    expect(backupSize(2048)).toBe('2.0 KB');
  });
});
