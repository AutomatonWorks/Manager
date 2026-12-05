import { describe, expect, it } from 'vitest';
import { backupSize, clampWhole, coverageText, describeCounts, SECTION_KEYS, sectionLabel } from './backupsApi';

describe('coverageText', () => {
  it('says hours under two days', () => {
    expect(coverageText(12, 3)).toBe('3 x 12h is about 36 hours of history.');
  });

  it('says weeks when the span is whole weeks', () => {
    expect(coverageText(12, 14)).toBe('14 x 12h is about 1 week of history.');
    expect(coverageText(24, 14)).toBe('14 x 24h is about 2 weeks of history.');
  });

  it('says days otherwise', () => {
    expect(coverageText(12, 5)).toBe('5 x 12h is about 3 days of history.');
  });
});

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

describe('describeCounts', () => {
  it('lists each section with its counts, then the warnings', () => {
    const text = describeCounts({
      counts: { calendar: { set: 2, removed: 1, reset: 0 }, links: { set: 1 } },
      warnings: ['1 link(s) skipped'],
    });
    expect(text).toBe(
      'Calendar (reminders, edited events): set 2, removed 1, reset 0\nHeader links: set 1\n\nWarnings:\n1 link(s) skipped',
    );
  });

  it('leaves out the warnings block when there are none', () => {
    expect(describeCounts({ counts: { prefs: { set: 1 } }, warnings: [] })).toBe('Refresh intervals and run timeouts: set 1');
  });
});

describe('sections', () => {
  it('offers every section the manager backs up, in restore order', () => {
    expect(SECTION_KEYS).toEqual(['calendar', 'calendarFilters', 'links', 'thresholds', 'games', 'notes', 'prefs', 'schedules']);
    expect(sectionLabel('schedules')).toBe('Schedules');
    expect(sectionLabel('unknown')).toBe('unknown');
  });
});

describe('backupSize', () => {
  it('shows bytes, then kilobytes', () => {
    expect(backupSize(900)).toBe('900 B');
    expect(backupSize(2048)).toBe('2.0 KB');
  });
});
