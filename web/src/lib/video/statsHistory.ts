/* The stats panel's graphs keep the last minute, one point a second. */

export const HISTORY = 60;

/** One second of a graph; null is a second without a reading. */
export type Point = number | null;

export function keepLast(list: Point[], value: Point): Point[] {
  return [...list.slice(-(HISTORY - 1)), value];
}

/** The top of a graph: a little over its highest point, never under `floor`, so a quiet line stays near the bottom
    instead of swelling to fill the box. */
export function graphMax(values: Point[], floor: number): number {
  return Math.max(floor, Math.max(0, ...values.map((value) => value ?? 0)) * 1.2);
}
