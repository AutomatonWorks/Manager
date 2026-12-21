import { describe, expect, it } from 'vitest';
import { chipsThatFit } from './calendarDayFit';

describe('chipsThatFit', () => {
  it('shows every chip when they all fit', () => {
    expect(chipsThatFit(100, 20, 5)).toEqual({ shown: 5, more: 0 });
  });

  it('keeps one line for "+N more" when they do not', () => {
    expect(chipsThatFit(100, 20, 15)).toEqual({ shown: 4, more: 11 });
  });

  it('rounds a partial line down', () => {
    expect(chipsThatFit(119, 20, 15)).toEqual({ shown: 4, more: 11 });
  });

  it('shows only "+N more" in a cell too short for any chip', () => {
    expect(chipsThatFit(25, 20, 3)).toEqual({ shown: 0, more: 3 });
  });

  it('shows everything before the first measurement', () => {
    expect(chipsThatFit(0, 0, 7)).toEqual({ shown: 7, more: 0 });
  });
});
