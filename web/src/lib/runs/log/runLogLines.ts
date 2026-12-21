/* How a run log line reads (Ultra's clients/log.js _renderLogLines). */

export interface LogLine {
  /** seconds since the epoch */
  t: number;
  level: string;
  msg: string;
}

function twoDigits(value: number): string {
  return String(value).padStart(2, '0');
}

/** "09:05:03", on this device's clock. */
export function logClock(t: number | undefined): string {
  const time = new Date((t ?? 0) * 1000);
  return `${twoDigits(time.getHours())}:${twoDigits(time.getMinutes())}:${twoDigits(time.getSeconds())}`;
}

/** "lvl-warning": colors the line by its level. */
export function levelClass(level: string | undefined): string {
  return `lvl-${(level || 'INFO').toLowerCase()}`;
}
