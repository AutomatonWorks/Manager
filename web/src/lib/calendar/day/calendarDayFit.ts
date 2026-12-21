/* How many chips a month-view day cell shows: every one when they all fit, otherwise as many as fit above the
   "+N more" line, which takes one chip's height itself. Heights are pixels, as the cell measures them. */

export interface DayFit {
  shown: number;
  more: number;
}

/** pitch: one chip's height plus the gap above it; 0 until the first measurement, which shows every chip. */
export function chipsThatFit(available: number, pitch: number, total: number): DayFit {
  if ((pitch <= 0) || ((total * pitch) <= available)) {
    return { shown: total, more: 0 };
  }
  const shown = Math.max(0, Math.floor(available / pitch) - 1);
  return { shown, more: total - shown };
}
