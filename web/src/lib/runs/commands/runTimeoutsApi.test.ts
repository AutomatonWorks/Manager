import { describe, expect, it } from 'vitest';
import { typedMinutesToSeconds } from './runTimeoutsApi';

describe('typedMinutesToSeconds', () => {
  it('turns whole minutes into seconds', () => {
    expect(typedMinutesToSeconds('Stall timeout', '30')).toBe(1800);
    expect(typedMinutesToSeconds('Stall timeout', ' 0 ')).toBe(0);
    expect(typedMinutesToSeconds('Stall timeout', '1440')).toBe(86400);
  });

  it('refuses anything else with the field and the range', () => {
    const reason = 'Stall timeout must be a whole number of minutes from 0 to 1440';
    for (const text of ['', 'soon', '1.5', '-1', '1441']) {
      expect(() => typedMinutesToSeconds('Stall timeout', text)).toThrow(reason);
    }
  });
});
