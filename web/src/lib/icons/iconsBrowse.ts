/* What the picker lists when no query is typed: every icon of one pack, or a random spread across the library. */

import { fetchPackIcons } from './iconsApi';
import { perPackShare, shuffled } from './iconsPaging';

const packCache = new Map<string, string[]>();

/** Every icon of a pack, fetched once per page load. */
export async function packIconsCached(prefix: string): Promise<string[]> {
  const known = packCache.get(prefix);
  if (known) {
    return known;
  }
  const icons = await fetchPackIcons(prefix);
  packCache.set(prefix, icons);
  return icons;
}

/** There is no endpoint listing all the icons, so this walks the packs in random order, taking a random slice of
    each, until it has enough: a handful of requests, then cached. A pack that will not load is skipped, unless that leaves
    nothing to show: then its error is the answer. */
export async function randomIcons(
  prefixes: string[],
  count: number,
  load: (prefix: string) => Promise<string[]> = packIconsCached,
  random: () => number = Math.random,
): Promise<string[]> {
  const share = perPackShare(count);
  const picked: string[] = [];
  const failures: unknown[] = [];
  for (const prefix of shuffled(prefixes, random)) {
    if (picked.length >= count) {
      break;
    }
    try {
      picked.push(...shuffled(await load(prefix), random).slice(0, share));
    } catch (error) {
      failures.push(error);
    }
  }
  if ((picked.length === 0) && (failures.length > 0)) {
    throw failures[0];
  }
  return shuffled(picked, random).slice(0, count);
}
