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

/** "960x540 - H264 (hardware)": the parts the browser did not report are left out. */
export function pictureLine(figures: StreamFigures): string {
  const parts: string[] = [];
  if (figures.width > 0) {
    parts.push(`${figures.width}x${figures.height}`);
  }
  if (figures.codec !== '') {
    const decoder = (figures.hardware === null) ? '' : figures.hardware ? ' (hardware)' : ' (software)';
    parts.push(`${figures.codec}${decoder}`);
  }
  return parts.join(' - ');
}

export function linkLine(figures: StreamFigures): string {
  const parts = [`Loss ${figures.lossPercent.toFixed(1)}%`];
  if (figures.bufferMs !== null) {
    parts.push(`Buffer ${Math.round(figures.bufferMs)} ms`);
  }
  return parts.join(' - ');
}

/** "Audio 96 kbps - Loss 0.0%", "" when the stream has no sound. */
export function audioLine(figures: StreamFigures): string {
  if (figures.audio === null) {
    return '';
  }
  return `Audio ${Math.round(figures.audio.bitrate / 1000)} kbps - Loss ${figures.audio.lossPercent.toFixed(1)}%`;
}
