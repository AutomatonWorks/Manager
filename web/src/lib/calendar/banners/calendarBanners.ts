/* The banner card's countdown, from Ultra's banners.js: coloured by the game's banner thresholds (amber within
   amberH hours of the end, red within redH), with the local clock time it ends at. */

import { calDelta, LOCALE } from '../rows/calendarRows';

export type BannerLevel = 'green' | 'amber' | 'red';

export interface BannerTimer {
  text: string;
  level: BannerLevel;
}

const HOUR = 3600;

/** What each game calls its limited banners, the heading of the card's main countdown. */
export const LIMITED_BANNER_NAME: Record<string, string> = {
  genshin: 'Event Wish',
  zzz: 'Exclusive Channel',
  hsr: 'Event Warp',
};

/** "18:00", or "12/12 18:00" when that is not today. */
export function localEndLabel(endTime: number, now: number): string {
  const end = new Date(endTime * 1000);
  const time = end.toLocaleTimeString(LOCALE, { hour: '2-digit', minute: '2-digit' });
  if (end.toDateString() === new Date(now * 1000).toDateString()) {
    return time;
  }
  return `${end.toLocaleDateString(LOCALE, { day: '2-digit', month: '2-digit' })} ${time}`;
}

/** null when the banner has no end time. */
export function bannerTimer(endTime: number | null, redH: number, amberH: number, now: number): BannerTimer | null {
  if (!endTime) {
    return null;
  }
  const left = endTime - now;
  const hoursLeft = left / HOUR;
  let level: BannerLevel = 'green';
  if (hoursLeft <= redH) {
    level = 'red';
  } else if (hoursLeft <= amberH) {
    level = 'amber';
  }
  const text = left <= 0 ? 'Ended' : `Ends in ${calDelta(left)} (${localEndLabel(endTime, now)})`;
  return { text, level };
}
