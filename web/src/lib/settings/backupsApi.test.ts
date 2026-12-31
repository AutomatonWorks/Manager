import { describe, expect, it } from 'vitest';
import { backupSize, backupWhen, clampWhole, describeCounts, SECTION_KEYS, sectionLabel } from './backupsApi';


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
