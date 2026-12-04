import { describe, expect, it } from 'vitest';
import { hsrPreviewView, NOT_ENOUGH_POWER, savedAttempts } from './hsrPower';

describe('the HSR preset preview', () => {
  it('lists Trailblaze Power, attempts and runs like HSR picker', () => {
    expect(hsrPreviewView({ powerSpent: 280, attempts: 7, runs: [240, 40] }).lines).toEqual([
      { label: 'Trailblaze Power', value: '280' },
      { label: 'Attempts', value: '7' },
      { label: 'Runs', value: '2 (240, 40)' },
    ]);
  });

  it('blocks a type with no attempts left this week and says when nothing is affordable', () => {
    expect(hsrPreviewView({ unavailable: 'Weekly Limit Reached' })).toEqual({ lines: [], note: 'Weekly Limit Reached', blocked: true });
    expect(hsrPreviewView({ powerSpent: 0, attempts: 0, runs: [] })).toEqual({ lines: [], note: NOT_ENOUGH_POWER, blocked: false });
    expect(hsrPreviewView(null).blocked).toBe(false);
  });

  it('caps the runs at the account setting, or 24 without one', () => {
    expect(savedAttempts({ max_attempts_per_run: 6 })).toBe(6);
    expect(savedAttempts({})).toBe(24);
    expect(savedAttempts({ max_attempts_per_run: 99 })).toBe(24);
  });
});
