/* The text of an alert threshold or Notify field: "2d 12h", "36h" or a bare number of days, against the hours the store keeps. */

const DAY_HOURS = 24;
const STEP_HOURS = 12;
export const MAX_THRESHOLD_HOURS = 999 * DAY_HOURS;
// a double holds 15 digits exactly; what is past them is binary noise (1.1 * 24 is 26.400000000000002)
const EXACT_DIGITS = 15;

const NUMBER = String.raw`(\d+(?:[.,]\d+)?|[.,]\d+)`;
const BARE_DAYS = new RegExp(`^${NUMBER}$`);
const DAYS_AND_HOURS = new RegExp(String.raw`^(?:${NUMBER}\s*d)?\s*(?:${NUMBER}\s*h)?$`, 'i');

function numberOf(text: string | undefined): number {
  return (text === undefined) ? 0 : Number(text.replace(',', '.'));
}

function withoutNoise(hours: number): number {
  return Number(hours.toPrecision(EXACT_DIGITS));
}

/** "1d 12h"; hours that are not whole stay in hours ("34.6h"), so parsing the text gives back the same number. */
export function durationText(hours: number): string {
  if (!Number.isInteger(hours)) {
    return `${hours}h`;
  }
  const days = Math.floor(hours / DAY_HOURS);
  const rest = hours % DAY_HOURS;
  if (days === 0) {
    return `${rest}h`;
  }
  return (rest === 0) ? `${days}d` : `${days}d ${rest}h`;
}

/** The hours a typed duration means, null when it is blank or not one. */
export function parseDuration(text: string): number | null {
  const typed = text.trim();
  if (typed === '') {
    return null;
  }
  const bare = BARE_DAYS.exec(typed);
  if (bare !== null) {
    return withoutNoise(numberOf(bare[1]) * DAY_HOURS);
  }
  const parts = DAYS_AND_HOURS.exec(typed);
  if (parts === null) {
    return null;
  }
  const hours = numberOf(parts[2]);
  return (parts[1] === undefined) ? hours : withoutNoise((numberOf(parts[1]) * DAY_HOURS) + hours);
}

/** Why a field cannot be saved, "" when it can. shown is the text it opened with, always fine to keep. */
export function durationError(text: string, shown: string, maxHours = MAX_THRESHOLD_HOURS): string {
  if ((text === shown) || (text.trim() === '')) {
    return '';
  }
  const hours = parseDuration(text);
  if (hours === null) {
    return 'Enter a time like 2d 12h or 36h.';
  }
  return (hours > maxHours) ? `Enter ${durationText(maxHours)} or less.` : '';
}

/** The field's text after its minus (-1) or plus (1) button, from the hours in effect. */
export function steppedDuration(hours: number, direction: -1 | 1, maxHours = MAX_THRESHOLD_HOURS, minHours = 0): string {
  const next = withoutNoise(hours + (direction * STEP_HOURS));
  return durationText(Math.min(maxHours, Math.max(minHours, next)));
}
