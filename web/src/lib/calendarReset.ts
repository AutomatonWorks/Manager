/* The game server's daily and weekly resets (04:00 and Monday 04:00 server time), from Ultra's calendar/reset.js and
   the server's eventcalendar/Timing.py. The offset is the game's resetUtcOffsetHours: fixed, no daylight saving, so
   the browser's own timezone never enters the arithmetic. */

export const RESET_HOUR = 4;
const DAY = 86400;
const HOUR = 3600;

/** The most recent daily reset at or before now: the start of the game day now falls in. */
export function currentServerReset(offsetHours: number, now: number): number {
  const serverNow = new Date((now + (offsetHours * HOUR)) * 1000);
  const serverMidnight = Date.UTC(serverNow.getUTCFullYear(), serverNow.getUTCMonth(), serverNow.getUTCDate()) / 1000;
  const reset = (serverMidnight + (RESET_HOUR * HOUR)) - (offsetHours * HOUR);
  return reset > now ? reset - DAY : reset;
}

/** The next daily reset strictly after now: a snooze's earliest end. */
export function nextServerReset(offsetHours: number, now: number): number {
  return currentServerReset(offsetHours, now) + DAY;
}

/** The Monday reset that opened the current game week. */
export function currentWeekStart(offsetHours: number, now: number): number {
  const dayStart = currentServerReset(offsetHours, now);
  const weekday = new Date((dayStart + (offsetHours * HOUR)) * 1000).getUTCDay();
  const sinceMonday = (weekday + 6) % 7;
  return dayStart - (sinceMonday * DAY);
}
