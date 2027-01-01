/* How the player's stats panel writes its figures. */

import type { Route, StreamFigures } from './streamStats';

const ROUTE_TEXT: Record<Route, string> = {
  lan: 'Direct (LAN)',
  internet: 'Direct (internet)',
  relay: 'Relay',
};

/** 6.8 for 6_800_000; one decimal, so a saver stream still moves. */
export function mbps(bits: number): string {
  return (bits / 1_000_000).toFixed(1);
}

export function dataSize(bytes: number): string {
  if (bytes >= 1_000_000_000) {
    return `${(bytes / 1_000_000_000).toFixed(2)} GB`;
  }
  return `${Math.round(bytes / 1_000_000)} MB`;
}

export function routeText(route: Route | null): string {
  return (route === null) ? '' : ROUTE_TEXT[route];
}

/** One line under the graphs; a side the browser did not report is ''. */
export interface FootRow {
  left: string;
  right: string;
}

function codecText(figures: StreamFigures): string {
  if ((figures.codec === '') || (figures.hardware === null)) {
    return figures.codec;
  }
  return `${figures.codec} (${figures.hardware ? 'hardware' : 'software'})`;
}

/** The picture, the video link and the sound; a row with nothing to say is left out. */
export function footRows(figures: StreamFigures): FootRow[] {
  const rows: FootRow[] = [
    { left: (figures.width > 0) ? `${figures.width}x${figures.height}` : '', right: codecText(figures) },
    {
      left: `Video loss ${figures.lossPercent.toFixed(1)}%`,
      right: (figures.bufferMs === null) ? '' : `Buffer ${Math.round(figures.bufferMs)} ms`,
    },
  ];
  if (figures.audio !== null) {
    rows.push({
      left: `Audio loss ${figures.audio.lossPercent.toFixed(1)}%`,
      right: `${Math.round(figures.audio.bitrate / 1000)} kbps`,
    });
  }
  return rows.filter((row) => (row.left !== '') || (row.right !== ''));
}
