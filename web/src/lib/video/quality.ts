/* The player's two picks (Ultra's player.js STREAM_QUALITY and the FPS / Bitrate selects): FPS (15/30/60/90) and
   Bitrate (data saver / normal / high). Bitrate maps to a capture width plus a bitrate ceiling; the browser's
   bandwidth estimate moves the bitrate below that ceiling. Both are remembered per device. */

import { storageGet, storageSet } from '../storage';

export interface QualityChoice {
  value: string;
  label: string;
}

export const FPS_CHOICES: QualityChoice[] = [
  { value: '15', label: '15' },
  { value: '30', label: '30' },
  { value: '60', label: '60' },
  { value: '90', label: '90' },
];

export const BITRATE_CHOICES: QualityChoice[] = [
  { value: 'saver', label: 'Data saver' },
  { value: 'normal', label: 'Normal' },
  { value: 'high', label: 'High' },
];

export const DEFAULT_FPS = '30';
export const DEFAULT_BITRATE = 'normal';
// the stats panel's toggle, remembered the same way: '1' when it is on
export const STATS_KEY = 'ua_video_stats';
// the stream's sound on this device: '1' when it plays unmuted
export const SOUND_KEY = 'ua_video_sound';

export const FPS_KEY = 'ua_video_fps';
export const BITRATE_KEY = 'ua_video_bitrate';

export interface StreamQuality {
  maxWidth: number;
  maxBitrate: number;
}

const STREAM_QUALITY: Record<string, StreamQuality> = {
  saver: { maxWidth: 640, maxBitrate: 1_500_000 },
  normal: { maxWidth: 960, maxBitrate: 8_000_000 },
  high: { maxWidth: 1280, maxBitrate: 50_000_000 },
};

/** An unknown pick falls back to Normal. */
export function qualityFor(bitrate: string): StreamQuality {
  return STREAM_QUALITY[bitrate] ?? STREAM_QUALITY[DEFAULT_BITRATE];
}

/** An unparsable pick falls back to 30. */
export function fpsFor(fps: string): number {
  return parseInt(fps, 10) || parseInt(DEFAULT_FPS, 10);
}

/** The saved pick, when it is still one of the choices; anything else (a value from another version, a hand edit)
    is ignored. */
export function savedPick(key: string, choices: QualityChoice[], fallback: string): string {
  const saved = storageGet(key);
  return ((saved !== null) && choices.some((choice) => choice.value === saved)) ? saved : fallback;
}

export function savePick(key: string, value: string): void {
  storageSet(key, value);
}
