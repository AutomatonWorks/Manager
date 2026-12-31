import { describe, expect, it } from 'vitest';
import { commonValue, editedThresholds, leadProblem, type ThresholdData } from './thresholdsApi';

describe('editedThresholds', () => {
  it('clamps every numeric field to its range and leaves the flags alone', () => {
    const table = { zzz: { events: { urgent_pct: 140, warn_pct: 40, lead_h: 0 }, battery: { red_h: 2.26, amber_h: 6, green: true } } };
    expect(editedThresholds({ games: ['zzz'], thresholds: table, fields: {} }, { events: {}, banner: {} })).toEqual({
      zzz: { events: { urgent_pct: 100, warn_pct: 40, lead_h: 1 }, battery: { red_h: 2.3, amber_h: 6, green: true } },
    });
    expect(table.zzz.events.urgent_pct).toBe(140);
  });
});

describe('shared thresholds', () => {
  const data: ThresholdData = {
    games: ['genshin', 'zzz'], fields: {},
    thresholds: {
      genshin: { events: { lead_h: 48, warn_pct: 40, urgent_pct: 15 }, banner: { amber_h: 72, red_h: 24 } },
      zzz: { events: { lead_h: 36, warn_pct: 30, urgent_pct: 15 }, banner: { amber_h: 48, red_h: 12 } },
      hsr: { events: { lead_h: 60, warn_pct: 20, urgent_pct: 10 }, banner: { amber_h: 24, red_h: 6 } },
    },
  };

  it('distinguishes mixed values from shared values and preserves both until edited', () => {
    expect(commonValue(data, 'events', 'warn_pct')).toBeNull();
    expect(commonValue(data, 'events', 'urgent_pct')).toBe(15);
    expect(editedThresholds(data, { events: {}, banner: {}, leadText: '' })).toEqual(data.thresholds);
  });

  it('only changes edited fields on visible games', () => {
    const table = editedThresholds(data, { events: { warn_pct: 0 }, banner: { red_h: 10 }, leadText: '2d 12h' });
    for (const game of data.games) {
      expect(table[game]?.events).toEqual({ ...data.thresholds[game]?.events, warn_pct: 0, lead_h: 60 });
      expect(table[game]?.banner).toEqual({ ...data.thresholds[game]?.banner, red_h: 10 });
    }
    expect(table.hsr).toEqual(data.thresholds.hsr);
    expect(data.thresholds.zzz?.events.lead_h).toBe(36);
  });

  it('keeps the global lead time between one hour and thirty days', () => {
    expect(leadProblem('1h')).toBe('');
    expect(leadProblem('30d')).toBe('');
    expect(leadProblem('0h')).toContain('1h');
    expect(leadProblem('721h')).toContain('30d');
    expect(leadProblem('oops')).toContain('2d 12h');
  });
});
