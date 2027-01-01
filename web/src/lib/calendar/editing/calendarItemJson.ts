/* Share and Import for a calendar item, in Ultra's JSON shape (snake_case), so an item copied out of Ultra pastes
   here and the other way round. Import only prefills the open new-item form: it never targets an existing item,
   and any key / done / automaton field in the pasted text is never read. */

import type { CalendarRow, Category, GameKey } from '../calendarTypes';
import { NOTICE_ICON, cleanIcon } from '../../icons/iconsValue';
import { durationValue, thresholdText, type ItemForm } from './calendarItemForm';

const DAY = 86400;
const FIVE_YEARS = 5 * 365 * DAY;
const CATEGORIES = new Set<string>(['reminder', 'event', 'challenge', 'notice']);

export interface ItemJson {
  game: GameKey;
  category: Category;
  name: string;
  icon: string;
  start_time: number;
  end_time: number;
  red_h: number | null;
  amber_h: number | null;
  lead_h: number | null;
  repeat_days: number;
  repeat_monthly_day: number;
  notify_days: number | null;
}

export type ImportedItem = Omit<ItemJson, 'game' | 'notify_days'>;

export type ImportResult = { ok: true; data: ImportedItem } | { ok: false; error: string };

export function itemJson(item: CalendarRow, now: number): ItemJson {
  return {
    game: item.game,
    category: item.category,
    name: item.name,
    icon: cleanIcon(item.icon),
    start_time: item.baseStart,
    end_time: item.baseEnd,
    red_h: item.redH,
    amber_h: item.amberH,
    lead_h: item.leadH,
    repeat_days: item.repeatDays,
    repeat_monthly_day: item.repeatMonthlyDay,
    notify_days: (item.remindAt === null) ? null : Math.max(1, Math.round((item.remindAt - now) / DAY)),
  };
}

function isFiniteNum(value: unknown): value is number {
  return (typeof value === 'number') && Number.isFinite(value);
}

function inRange(value: unknown, min: number, max: number): boolean {
  return (value === null) || (value === undefined) || (isFiniteNum(value) && (value >= min) && (value <= max));
}

function parseObject(raw: string): Record<string, unknown> | string {
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch (error) {
    return `Invalid JSON: ${(error as Error).message}. Fix it or paste the whole event again.`;
  }
  if ((parsed === null) || (typeof parsed !== 'object') || Array.isArray(parsed)) {
    return 'Paste a single event, from { to }.';
  }
  return parsed as Record<string, unknown>;
}

// the first rule the object breaks, or "" when it passes them all
function brokenRule(obj: Record<string, unknown>, name: string, now: number): string {
  if (!CATEGORIES.has(String(obj.category))) {
    return 'category must be "notice", "challenge", "event", or "reminder".';
  }
  if ((name === '') || (name.length > 200)) {
    return 'name must be 1-200 characters.';
  }
  if (!isFiniteNum(obj.start_time) || !isFiniteNum(obj.end_time)) {
    return 'start_time/end_time must be numbers (unix seconds).';
  }
  if (obj.end_time <= obj.start_time) {
    return 'end_time must be after start_time.';
  }
  if ((Math.abs(obj.start_time - now) > FIVE_YEARS) || (Math.abs(obj.end_time - now) > FIVE_YEARS)) {
    return 'start_time and end_time must be within 5 years of today.';
  }
  for (const key of ['red_h', 'amber_h', 'lead_h']) {
    if (!inRange(obj[key], 0, 999)) {
      return `${key} must be null or a number 0-999.`;
    }
  }
  if (!inRange(obj.repeat_days, 0, 3650)) {
    return 'repeat_days must be a number 0-3650.';
  }
  const monthly = obj.repeat_monthly_day;
  if ((monthly !== null) && (monthly !== undefined) && (!Number.isInteger(monthly) || !inRange(monthly, 0, 31))) {
    return 'repeat_monthly_day must be an integer 0-31.';
  }
  if (!inRange(obj.notify_days, 0, 3650)) {
    return 'notify_days must be a number 0-3650.';
  }
  return '';
}

/** Validates pasted JSON for expectedGame; labels name the games on the dashboard, the ones an error can point to. */
export function parseItemJson(raw: string, expectedGame: GameKey, labels: Record<string, string>, now: number): ImportResult {
  const obj = parseObject(raw);
  if (typeof obj === 'string') {
    return { ok: false, error: obj };
  }
  if (obj.game !== expectedGame) {
    const shown = (typeof obj.game === 'string') && Object.hasOwn(labels, obj.game);
    return {
      ok: false,
      error: shown ? `Open New item in ${labels[obj.game as string]} to import this event.` : `game must be "${expectedGame}" to import this event here.`,
    };
  }
  const name = (typeof obj.name === 'string') ? obj.name.trim() : '';
  const error = brokenRule(obj, name, now);
  if (error !== '') {
    return { ok: false, error };
  }
  const hours = (value: unknown): number | null => (isFiniteNum(value) ? value : null);
  return {
    ok: true,
    data: {
      category: obj.category as Category,
      name,
      icon: cleanIcon(obj.icon),
      start_time: Math.floor(obj.start_time as number),
      end_time: Math.floor(obj.end_time as number),
      red_h: hours(obj.red_h),
      amber_h: hours(obj.amber_h),
      lead_h: hours(obj.lead_h),
      repeat_days: (obj.repeat_days as number | undefined) || 0,
      repeat_monthly_day: (obj.repeat_monthly_day as number | undefined) || 0,
    },
  };
}

/** The form with an imported item laid over it; Notify is left as it was. */
export function applyImported(form: ItemForm, data: ImportedItem): ItemForm {
  const monthly = data.repeat_monthly_day > 0;
  const recurring = (data.repeat_days > 0) || monthly;
  return {
    ...form,
    category: data.category,
    name: data.name,
    icon: data.icon || ((data.category === 'notice') ? NOTICE_ICON : ''),
    start: data.start_time,
    end: data.end_time,
    redText: thresholdText(data.red_h),
    amberText: thresholdText(data.amber_h),
    leadText: thresholdText(data.lead_h),
    recurring,
    monthly,
    cadenceDays: (recurring && !monthly) ? data.repeat_days : 7,
    monthlyDay: monthly ? data.repeat_monthly_day : 1,
    durationDays: recurring ? durationValue(data.start_time, data.end_time, monthly, data.repeat_days) : '',
  };
}
