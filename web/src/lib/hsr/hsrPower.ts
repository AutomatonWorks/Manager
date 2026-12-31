/* The HSR stage picker's Trailblaze Power (server/routes/Hsr.py): what HoYoLAB last read and what a run of the picked
   stage type spends, shown the way the ZZZ modal does (stages/stageModal.ts). */

import { sendJson } from '../api';
import type { Manifest } from '../api';
import type { AccountLocks } from '../locks/locks';
import type { SettingValues, StagePick } from '../settings/settingsSchema';
import type { ItemCount } from '../settings/settingsSession';
import { costPerRun } from '../stages/stageModal';

const HSR_APP = 'HSR-Automaton';
const ATTEMPTS_KEY = 'max_attempts_per_run';
const ATTEMPTS_CAP = 24;
const ECHO_LOCK = 'EchoOfWar';
const WEEKLY_ECHO_KEY = 'WeeklyEcho';
const WEEKLY_ECHO_STAGE_KEY = 'WeeklyEchoStageID';
export const POWER_MAX = 9999;
/** the stage type that takes Immersifiers, each in place of 40 Trailblaze Power */
export const ORNAMENT_EXTRACTION = 1;
const IMMERSIFIER_POWER = 40;
const POWER_PER_COUPON = 10;
export const NOT_ENOUGH_POWER = 'Not enough Trailblaze Power for a run.';
export const NO_POWER_LEFT = 'Not enough Trailblaze Power left for the preset stage.';

export type HsrPrefill =
  | { available: false }
  | { available: true; powerCurrent: number; powerMax: number; echoLeft: number; stale: string | null };

export const NO_HSR_PREFILL: HsrPrefill = { available: false };

export type HsrPreview =
  | { unavailable: string }
  | { powerSpent: number; attempts: number; runs: number[]; echoSpent: number; echoAttempts: number; immersifiers: number };

export interface HsrPreviewQuery {
  typeId: number;
  /** with 40 for each Immersifier in it, like the amount of a pick */
  amount: number;
  immersifiers: number;
  /** null: neither HoYoLAB nor the automaton gave a count, so the whole week's attempts are assumed */
  echoLeft: number | null;
  attemptsPerRun: number;
  /** the run spends the week's Echo of War attempts before the stage */
  weeklyEcho: boolean;
}

export interface HsrPreviewView {
  lines: { label: string; value: string; title?: string; breakdown?: boolean }[];
  /** "Weekly Limit Reached" or "not enough", else '' */
  note: string;
  /** the type cannot run at all this week: Run is greyed out */
  blocked: boolean;
  /** a preview CONFIRMED the power does not pay for one run; unknown (not loaded yet) is never insufficient */
  insufficient: boolean;
}

/** The pick a macro run carries. The amount goes out as typed; Quick Farm only when on, off leaves it to the coupon lock. */
export function hsrPick(picked: StagePick, amount: number, quickFarm: boolean): Record<string, number> {
  return { typeId: picked.type, stageId: picked.stage, amount, ...(quickFarm ? { quickFarm: 1 } : {}) };
}

export function isHsr(manifest: Manifest | undefined): boolean {
  return manifest?.app === HSR_APP;
}

/** A typed amount as a whole number the preview and the automaton take. */
export function clampPower(value: unknown): number {
  return Math.min(POWER_MAX, Math.max(0, Math.round(Number(value) || 0)));
}

/** What a run can spend by default: like the PC picker, each Immersifier counts as its 40 Trailblaze Power. */
export function availablePower(prefill: HsrPrefill, immersifiers: ItemCount | undefined): number {
  return prefill.available ? clampPower(prefill.powerCurrent + ((immersifiers?.count ?? 0) * IMMERSIFIER_POWER)) : 0;
}

/** The line under the amount of a macro run; null when the reading is live. */
export function powerNote(prefill: HsrPrefill): { text: string; stale: boolean } | null {
  if (!prefill.available) {
    return { text: 'No HoYoLAB reading. Enter power manually.', stale: false };
  }
  return prefill.stale === null ? null : { text: `HoYoLAB reading is stale (as of ${prefill.stale})`, stale: true };
}

/** The account's max attempts per run, or the cap when it has none. */
export function savedAttempts(values: SettingValues): number {
  const value = values[ATTEMPTS_KEY];
  return (typeof value === 'number') && (value >= 1) && (value <= ATTEMPTS_CAP) ? value : ATTEMPTS_CAP;
}

/** Whether the account's preset runs fight a weekly boss first; without a chosen boss they only report an error. */
export function hasWeeklyEcho(values: SettingValues): boolean {
  const stage = values[WEEKLY_ECHO_STAGE_KEY];
  return (values[WEEKLY_ECHO_KEY] === true) && (typeof stage === 'number') && (stage > 0);
}

/** The week's Echo of War attempts left, null when nobody knows: the lower of HoYoLAB's count, which lags behind the
    game, and the automaton's, which misses what was played by hand. */
export function echoAttemptsLeft(prefill: HsrPrefill, locks: AccountLocks | null): number | null {
  const read = prefill.available ? prefill.echoLeft : null;
  const lock = locks?.locks.find((state) => state.id === ECHO_LOCK);
  if (lock?.blocks) {
    return 0;
  }
  // an ignored lock stops nothing, so its count does not either
  if ((lock === undefined) || lock.held || (lock.countMax <= 0)) {
    return read;
  }
  const counted = Math.max(0, lock.countMax - lock.count);
  return read === null ? counted : Math.min(read, counted);
}

/** Of the account with this UID, or of the first one without. */
export async function fetchHsrPrefill(uid: string): Promise<HsrPrefill> {
  try {
    return await sendJson<HsrPrefill>('/api/hsr/prefill', 'POST', { uid });
  } catch {
    return NO_HSR_PREFILL;
  }
}

export function fetchHsrPreview(query: HsrPreviewQuery): Promise<HsrPreview> {
  return sendJson<HsrPreview>('/api/hsr/preview', 'POST', query);
}

export interface HsrStock {
  quickFarm: boolean;
  /** only for the stage types that take them, and once the automaton has read them */
  immersifiers?: ItemCount;
  coupons?: ItemCount;
}

type Spent = Exclude<HsrPreview, { unavailable: string }>;

/** '~' because the count is from the last time the automaton saw it. */
function stockLine(label: string, item: ItemCount, value = `~${item.count}`): HsrPreviewView['lines'][number] {
  return { label, value, title: `Last read in game: ${new Date(item.at * 1000).toLocaleString()}` };
}

/** Quick Farm takes what the coupons cover and fights the rest. */
function couponLines(reply: Spent, coupons: ItemCount, quickFarm: boolean): HsrPreviewView['lines'] {
  if (!quickFarm) {
    return [stockLine('Coupons', coupons)];
  }
  const perAttempt = reply.powerSpent / reply.attempts / POWER_PER_COUPON;
  const farmed = Math.min(reply.attempts, Math.floor(coupons.count / perAttempt));
  const left = reply.attempts - farmed;
  return [
    stockLine('Coupons used', coupons, `${farmed * perAttempt} of ~${coupons.count}`),
    ...(left > 0 ? [{ label: 'Attempts left to fight', value: `~${left}` }] : []),
  ];
}

/** With Quick Farm the coupons replace the fights, so there are no runs to list. */
export function hsrPreviewView(reply: HsrPreview | null, { quickFarm, immersifiers, coupons }: HsrStock = { quickFarm: false }): HsrPreviewView {
  if (reply === null) {
    return { lines: [], note: '', blocked: false, insufficient: false };
  }
  if ('unavailable' in reply) {
    return { lines: [], note: reply.unavailable, blocked: true, insufficient: false };
  }
  const hasEcho = reply.echoSpent > 0;
  const echo = hasEcho ? [{ label: 'Weekly Echo of War', value: `${reply.echoSpent} (${reply.echoAttempts}x)` }] : [];
  if (reply.attempts <= 0) {
    return { lines: echo, note: hasEcho ? NO_POWER_LEFT : NOT_ENOUGH_POWER, blocked: false, insufficient: !hasEcho };
  }
  // an old count of Immersifiers makes everything they pay for just as uncertain
  const about = reply.immersifiers > 0 ? '~' : '';
  return {
    lines: [
      ...echo,
      ...(immersifiers === undefined ? [] : [stockLine('Immersifiers', immersifiers)]),
      // one row less with the weekly boss, or the runs do not fit under the picture and the account
      ...(hasEcho
        ? [{ label: 'Preset stage', value: `${about}${reply.powerSpent} (${reply.attempts}x)` }]
        : [
            { label: 'Trailblaze Power spent', value: `${about}${reply.powerSpent}` },
            { label: 'Attempts', value: `${about}${reply.attempts}` },
          ]),
      ...(coupons === undefined ? [] : couponLines(reply, coupons, quickFarm)),
      ...(quickFarm ? [] : [
        { label: 'Runs', value: `${about}${reply.runs.length}` },
        { label: 'Power per run', value: `${about}${costPerRun(reply.runs)}`, breakdown: true },
      ]),
    ],
    note: '',
    blocked: false,
    insufficient: false,
  };
}
