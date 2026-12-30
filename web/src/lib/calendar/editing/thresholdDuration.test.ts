import { describe, expect, it } from 'vitest';
import { MAX_THRESHOLD_HOURS, durationError, durationText, parseDuration, steppedDuration } from './thresholdDuration';

describe('durationText', () => {
  it('shows days and hours, leaving out a zero part', () => {
    expect([0, 5, 24, 36, 48, 68].map(durationText)).toEqual(['0h', '5h', '1d', '1d 12h', '2d', '2d 20h']);
  });

  it('reads back as the same hours, whole or not', () => {
    for (const hours of [0, 0.45, 10.56, 10.6, 10.666666666666666, 34.6, 36, 167.5, MAX_THRESHOLD_HOURS]) {
      expect(parseDuration(durationText(hours))).toBe(hours);
    }
  });
});

describe('parseDuration', () => {
  it('reads days and hours, and a bare number as days', () => {
    const read = { '2d 12h': 60, '2d12h': 60, ' 2 D 12 H ': 60, '36h': 36, '3d': 72, '1.5': 36, '1,5': 36, '.5d': 12, '0': 0, '1.5d 1.5h': 37.5 };
    for (const [text, hours] of Object.entries(read)) {
      expect(parseDuration(text), text).toBe(hours);
    }
  });

  it('leaves out binary noise', () => {
    expect(1.1 * 24).toBeGreaterThan(26.4);
    expect(parseDuration('1.1')).toBe(26.4);
  });

  it('refuses anything else', () => {
    for (const text of ['', ' ', 'soon', '2d 12', '12h 2d', '1 2h', '-1', '1e3', '2dd', 'd', 'h', '1.2.3', 'Infinity']) {
      expect(parseDuration(text), text).toBeNull();
    }
  });
});

describe('durationError', () => {
  it('takes a blank, a duration up to the limit and the text it opened with', () => {
    for (const text of ['', '  ', '0', '999', '999d', '23976h']) {
      expect(durationError(text, '')).toBe('');
    }
    expect(durationError('1200d', '1200d')).toBe('');
  });

  it('says why it refuses the rest', () => {
    expect(durationError('2 days', '')).toBe('Enter a time like 2d 12h or 36h.');
    expect(durationError('999d 1h', '')).toBe('Enter 999d or less.');
  });
});

describe('steppedDuration', () => {
  it('moves by 12 hours and keeps the part that is not whole', () => {
    expect([steppedDuration(48, 1), steppedDuration(48, -1), steppedDuration(12, 1)]).toEqual(['2d 12h', '1d 12h', '1d']);
    expect(steppedDuration(10.56, 1)).toBe('22.56h');
  });

  it('stops at zero and at the limit', () => {
    expect(steppedDuration(4, -1)).toBe('0h');
    expect(steppedDuration(MAX_THRESHOLD_HOURS - 4, 1)).toBe('999d');
    expect(steppedDuration(MAX_THRESHOLD_HOURS + 100, -1)).toBe('999d');
  });
});
