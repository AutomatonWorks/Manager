/* The stats panel's graphs keep the last minute, one point a second. */

export const HISTORY = 60;

export function keepLast(list: number[], value: number): number[] {
  return [...list.slice(-(HISTORY - 1)), value];
}

/** The top of a graph: a little over its highest point, never under `floor`, so a quiet line stays near the bottom
    instead of swelling to fill the box. */
export function graphMax(values: number[], floor: number): number {
  return Math.max(floor, Math.max(0, ...values) * 1.2);
}
