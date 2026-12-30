/* The calendar item modal's state and the rules from Ultra's calendar/item-modal.js: what an item opens as, how a
   recurring item's end follows its start, and the body Save sends. Thresholds show in days and are stored in hours. */

import { RESET_HOUR, nextServerReset } from '../calendarReset';
import type { CalendarRow, Category, EventThresholds, ItemFields } from '../calendarTypes';
import { NOTICE_ICON, cleanIcon } from '../../icons/iconsValue';

const DAY = 86400;
const HOUR = 3600;
const MAX_THRESHOLD_DAYS = 999;
// the limit an imported item has too
const MAX_INTERVAL_DAYS = 3650;
const MAX_MONTH_DAY = 31;

/** durationDays while the field holds text the browser cannot read as a number: blank would mean a full cycle. */
export const UNREADABLE_DURATION = 'unreadable';

export interface ItemForm {
  category: Category;
  name: string;
  icon: string;
  start: number;
  end: number;
  /** days as typed; "" falls back to the game default */
  redDays: string;
  amberDays: string;
  leadDays: string;
  repeatable: boolean;
  daysPerWeek: number;
  recurring: boolean;
  monthly: boolean;
  /** null while its field is blank or not a number */
  cadenceDays: number | null;
  monthlyDay: number | null;
  /** "" is one full cycle */
  durationDays: string;
  notifyDays: string;
  /** a user item's one account, "" for every account the game tracks */
  forAccount: string;
}

export type GeneralField = 'name' | 'start' | 'end';

export type RecurrenceField = 'interval' | 'monthlyDay' | 'duration';

/** A field Save can refuse. */
export type FormField = GeneralField | RecurrenceField;

const RECURRENCE_FIELDS: readonly RecurrenceField[] = ['interval', 'monthlyDay', 'duration'];

// the order they are checked in: a recurring item's End follows from its recurrence, so that goes first
const FORM_FIELDS: readonly FormField[] = ['name', 'start', ...RECURRENCE_FIELDS, 'end'];

export interface Refusal {
  field: FormField;
  message: string;
}

export interface ThresholdPlaceholders {
  red: string;
  amber: string;
  lead: string;
}

export function round1(value: number): number {
  return Math.round(value * 10) / 10;
}

/** A number typed into a field, clamped to [min, max]; null for a blank or non-numeric one. */
export function clampNum(text: string, min: number, max: number): number | null {
  if (text.trim() === '') {
    return null;
  }
  const value = parseFloat(text);
  if (Number.isNaN(value)) {
    return null;
  }
  return Math.min(max, Math.max(min, value));
}

function daysText(hours: number | null): string {
  return (hours === null) ? '' : String(round1(hours / 24));
}

/** Days in one cycle: the cadence, or the month that starts at start for a monthly item. */
export function cycleDays(start: number, monthly: boolean, cadenceDays: number): number {
  if (!monthly) {
    return cadenceDays;
  }
  const next = new Date(start * 1000);
  next.setUTCMonth(next.getUTCMonth() + 1);
  return Math.round(((next.getTime() / 1000) - start) / DAY);
}

/** The Duration field for a window: blank when it fills the whole cycle. */
export function durationValue(start: number, end: number, monthly: boolean, cadenceDays: number): string {
  const days = Math.max(1, Math.round((end - start) / DAY));
  return (days < cycleDays(start, monthly, cadenceDays)) ? String(days) : '';
}

/** Days from now to a reminder, as the Notify field shows it. */
export function notifyText(remindAt: number | null, now: number): string {
  if (remindAt === null) {
    return '';
  }
  return String(Math.max(1, Math.round((remindAt - now) / DAY)));
}

/** What a blank field falls back to: the game's thresholds (Settings > Alert thresholds) for this window. */
export function placeholders(start: number, end: number, defaults: EventThresholds): ThresholdPlaceholders {
  const durationD = Math.max(0.01, (end - start) / DAY);
  return {
    red: ((defaults.urgentPct / 100) * durationD).toFixed(1),
    amber: ((defaults.warnPct / 100) * durationD).toFixed(1),
    lead: (defaults.leadH / 24).toFixed(1),
  };
}

/** What the modal opens as: the item's stored window, or a new item spanning the next full game day. */
export function itemForm(item: CalendarRow | null, offsetHours: number, now: number): ItemForm {
  if (item === null) {
    const start = nextServerReset(offsetHours, now);
    return {
      category: 'reminder', name: '', icon: '', start, end: start + DAY - 60,
      redDays: '', amberDays: '', leadDays: '', repeatable: false, daysPerWeek: 7,
      recurring: false, monthly: false, cadenceDays: 7, monthlyDay: 1, durationDays: '', notifyDays: '',
      forAccount: '',
    };
  }
  const monthly = item.repeatMonthlyDay > 0;
  const recurring = (item.repeatDays > 0) || monthly;
  return {
    category: item.category,
    name: item.name,
    icon: item.icon || ((item.category === 'notice') ? NOTICE_ICON : ''),
    start: item.baseStart,
    end: item.baseEnd,
    redDays: daysText(item.redH),
    amberDays: daysText(item.amberH),
    leadDays: daysText(item.leadH),
    repeatable: item.daysPerWeek > 0,
    daysPerWeek: item.daysPerWeek || 7,
    recurring,
    monthly,
    cadenceDays: (recurring && !monthly) ? item.repeatDays : 7,
    monthlyDay: monthly ? item.repeatMonthlyDay : 1,
    durationDays: recurring ? durationValue(item.baseStart, item.baseEnd, monthly, item.repeatDays) : '',
    notifyDays: notifyText(item.remindAt, now),
    forAccount: item.forAccount ?? '',
  };
}

function isWholeBetween(value: number | null, min: number, max: number): value is number {
  return (value !== null) && Number.isInteger(value) && (value >= min) && (value <= max);
}

/** The longest Duration the form allows: one cycle, or any interval while the interval itself is wrong. */
export function maxDuration(form: ItemForm): number {
  const interval = isWholeBetween(form.cadenceDays, 1, MAX_INTERVAL_DAYS) ? form.cadenceDays : MAX_INTERVAL_DAYS;
  return cycleDays(form.start, form.monthly, interval);
}

function recurrenceError(form: ItemForm, field: RecurrenceField): string {
  if (!form.recurring) {
    return '';
  }
  if (field === 'interval') {
    return (form.monthly || isWholeBetween(form.cadenceDays, 1, MAX_INTERVAL_DAYS)) ? '' : `Interval must be a whole number from 1 to ${MAX_INTERVAL_DAYS}.`;
  }
  if (field === 'monthlyDay') {
    return (!form.monthly || isWholeBetween(form.monthlyDay, 1, MAX_MONTH_DAY)) ? '' : `Day of month must be a whole number from 1 to ${MAX_MONTH_DAY}.`;
  }
  const longest = maxDuration(form);
  if ((form.durationDays.trim() === '') || isWholeBetween(Number(form.durationDays), 1, longest)) {
    return '';
  }
  return (longest === 1) ? 'Duration must be 1 or blank.' : `Duration must be a whole number from 1 to ${longest}.`;
}

/** A recurring item's end is derived: Duration days after the start (blank = one cycle), minus a second. It stays
    where it was while a recurrence field is wrong. */
export function recurringEnd(form: ItemForm): number {
  if (RECURRENCE_FIELDS.some((field) => recurrenceError(form, field) !== '')) {
    return form.end;
  }
  const days = (form.durationDays.trim() === '') ? maxDuration(form) : Number(form.durationDays);
  return (form.start + (days * DAY)) - 1;
}

/** The end after the start or a recurrence field changed: derived when recurring, otherwise only nudged past a
    start that caught up with it (End never follows Start on every edit). */
export function settledEnd(form: ItemForm): number {
  if (form.recurring) {
    return recurringEnd(form);
  }
  return (form.end > form.start) ? form.end : form.start + 60;
}

/** The unix time with its wall-clock time moved to the daily reset (plus offsetMinutes), on the same server date. */
export function snapToReset(value: number, offsetHours: number, offsetMinutes: number): number {
  const server = new Date((value + (offsetHours * HOUR)) * 1000);
  const midnight = Date.UTC(server.getUTCFullYear(), server.getUTCMonth(), server.getUTCDate()) / 1000;
  return ((midnight + (RESET_HOUR * HOUR)) - (offsetHours * HOUR)) + (offsetMinutes * 60);
}

// an untouched field keeps the stored hours: the shown days are rounded, so re-sending them would move the threshold
function thresholdHours(text: string, shown: string, stored: number | null): number | null {
  if (text === shown) {
    return stored;
  }
  const days = clampNum(text, 0, MAX_THRESHOLD_DAYS);
  return (days === null) ? null : round1(days * 24);
}

/** What stops one field from saving, "" when nothing does. */
export function fieldError(form: ItemForm, field: FormField): string {
  if (field === 'name') {
    return (form.name.trim() === '') ? 'Message is required.' : '';
  }
  if (field === 'start') {
    return (form.start <= 0) ? 'Start is required.' : '';
  }
  if (field !== 'end') {
    return recurrenceError(form, field);
  }
  if (form.end <= 0) {
    return 'End is required.';
  }
  return ((form.start > 0) && (form.end <= form.start)) ? 'End must be after start.' : '';
}

/** The fields Save sends, or the first field that stops it. initial is the form as it opened. */
export function buildFields(form: ItemForm, initial: ItemForm, item: CalendarRow | null): ItemFields | Refusal {
  const refused = FORM_FIELDS.find((field) => fieldError(form, field) !== '');
  if (refused !== undefined) {
    return { field: refused, message: fieldError(form, refused) };
  }
  return {
    category: form.category,
    name: form.name.trim(),
    icon: cleanIcon(form.icon),
    startTime: form.start,
    endTime: form.end,
    redH: thresholdHours(form.redDays, initial.redDays, item?.redH ?? null),
    amberH: thresholdHours(form.amberDays, initial.amberDays, item?.amberH ?? null),
    leadH: thresholdHours(form.leadDays, initial.leadDays, item?.leadH ?? null),
    repeatDays: (form.recurring && !form.monthly) ? (form.cadenceDays ?? 0) : 0,
    repeatMonthlyDay: (form.recurring && form.monthly) ? (form.monthlyDay ?? 0) : 0,
    daysPerWeek: form.repeatable ? (form.daysPerWeek || 7) : 0,
    multiplier: item?.multiplier ?? 0,
  };
}

/** The Notify field as Save sends it: undefined when untouched, null to clear, or days from now. */
export function notifyDays(form: ItemForm, initial: ItemForm): number | null | undefined {
  if (form.notifyDays === initial.notifyDays) {
    return undefined;
  }
  const days = clampNum(form.notifyDays, 0, 3650);
  return ((days === null) || (days === 0)) ? null : days;
}

/** The Accounts field as Save sends it: always on a create (null is every account), on a user item's edit only once
    changed, never on a source item, which is for every account. */
export function accountField(form: ItemForm, initial: ItemForm, item: CalendarRow | null): { forAccount?: string | null } {
  if ((item !== null) && ((item.origin !== 'user') || (form.forAccount === initial.forAccount))) {
    return {};
  }
  return { forAccount: (form.forAccount === '') ? null : form.forAccount };
}
