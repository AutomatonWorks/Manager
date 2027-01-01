/* The picker's list handling, kept apart from the component so it can be tested: paging, narrowing to a pack,
   the random spread the picker opens on, and the order of the pack list. */

import { LOCALE } from '../calendar/rows/calendarRows';
import { EMOJI_PREFIX } from './iconsValue';
import type { PackMap } from './iconsApi';

export const PAGE_SIZES = [80, 160, 500, 1000];
/** size of the random spread shown when no pack and no query is set */
export const RANDOM_COUNT = 1000;
const RANDOM_PACK_SHARE = 6;

export function countLabel(count: number, noun: string): string {
  return `${count.toLocaleString(LOCALE)} ${noun}${(count === 1) ? '' : 's'}`;
}

export function pageCount(total: number, pageSize: number): number {
  return Math.max(1, Math.ceil(total / pageSize));
}

/** A narrower filter can strand the current page past the end. */
export function clampPage(page: number, total: number, pageSize: number): number {
  return Math.min(Math.max(page, 0), pageCount(total, pageSize) - 1);
}

export function pageSlice<T>(items: T[], page: number, pageSize: number): T[] {
  return items.slice(page * pageSize, (page + 1) * pageSize);
}

export function shuffled<T>(items: T[], random: () => number = Math.random): T[] {
  const copy = [...items];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

/** How many icons each pack lends to the random spread. */
export function perPackShare(count: number): number {
  return Math.ceil(count / RANDOM_PACK_SHARE);
}

/** Emoji first, then by display name. */
export function sortedPacks(packs: PackMap): [string, PackMap[string]][] {
  return Object.entries(packs).sort((a, b) => {
    const emojiFirst = Number(b[0] === EMOJI_PREFIX) - Number(a[0] === EMOJI_PREFIX);
    return emojiFirst || (a[1].name ?? a[0]).localeCompare(b[1].name ?? b[0]);
  });
}

/** The "" pack option means the random spread with no query, and "every pack" once a query narrows things. */
export function allPacksLabel(query: string): string {
  return query ? 'All' : 'Random selection';
}
