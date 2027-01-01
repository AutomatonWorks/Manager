/* Where a stats graph draws its line. */

import { HISTORY, type Point } from './statsHistory';

export interface Spot {
  x: number;
  y: number;
}

export interface Box {
  width: number;
  height: number;
}

/** The unbroken pieces of the line, the newest second at the right edge. A missing reading leaves a gap, and a lone one
    between gaps is a short dash, since a line of one point would not show. */
export function graphSegments(values: Point[], max: number, box: Box): Spot[][] {
  const step = box.width / (HISTORY - 1);
  const segments: Spot[][] = [];
  let current: Spot[] = [];
  values.forEach((value, index) => {
    if (value === null) {
      current = [];
      return;
    }
    if (current.length === 0) {
      segments.push(current);
    }
    const x = (HISTORY - values.length + index) * step;
    const y = box.height - 1 - ((Math.min(value, max) / max) * (box.height - 2));
    current.push({ x, y });
  });
  return segments.map((segment) => ((segment.length === 1) ? dash(segment[0], step, box.width) : segment));
}

function dash(spot: Spot, step: number, width: number): Spot[] {
  const left = Math.max(0, spot.x - (step / 2));
  const right = Math.min(width, spot.x + (step / 2));
  return [{ x: left, y: spot.y }, { x: right, y: spot.y }];
}
