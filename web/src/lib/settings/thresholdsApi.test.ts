import { describe, expect, it } from 'vitest';
import { clampedTable } from './thresholdsApi';

describe('clampedTable', () => {
  it('clamps every numeric field to its range and leaves the flags alone', () => {
    const table = { zzz: { events: { urgent_pct: 140, warn_pct: 40, lead_h: 0 }, battery: { red_h: 2.26, amber_h: 6, green: true } } };
    expect(clampedTable(table)).toEqual({
      zzz: { events: { urgent_pct: 100, warn_pct: 40, lead_h: 1 }, battery: { red_h: 2.3, amber_h: 6, green: true } },
    });
    expect(table.zzz.events.urgent_pct).toBe(140);
  });
});
