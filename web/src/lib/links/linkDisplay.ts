/* How a header link shows: its icon, its per-game entries in dashboard order, and the pull trackers a game has. */

import type { HeaderLink } from './linksApi';

const PULL_TRACKER = 'pull_tracker';

export interface GameLink {
  link: HeaderLink;
  url: string;
}

export const DEFAULT_ICON_SIZE = 20;
export const DEFAULT_NOTE_ICON_SIZE = 32;
export const MIN_ICON_SIZE = 10;
export const MAX_ICON_SIZE = 64;

/** The manager's own copy; the remote favicon only while that copy has not landed yet. */
export function iconSrc(link: Pick<HeaderLink, 'icon' | 'favicon'>): string {
  return link.icon || link.favicon;
}

/** A typed size clamped to the allowed range; anything unreadable is the default. */
export function clampIconSize(value: string | number): number {
  const parsed = parseInt(String(value), 10);
  if (Number.isNaN(parsed)) {
    return DEFAULT_ICON_SIZE;
  }
  return Math.max(MIN_ICON_SIZE, Math.min(MAX_ICON_SIZE, parsed));
}

/** Game keys in dashboard order (gameOrder), then any the dashboard does not know, as they come. */
export function sortGameKeys(keys: string[], gameOrder: string[]): string[] {
  const known = gameOrder.filter((key) => keys.includes(key));
  return [...known, ...keys.filter((key) => !gameOrder.includes(key))];
}

/** A link's per-game [game, url] entries in dashboard order. */
export function linkGameEntries(link: Pick<HeaderLink, 'gameLinks'>, gameOrder: string[]): [string, string][] {
  return sortGameKeys(Object.keys(link.gameLinks), gameOrder).map((key) => [key, link.gameLinks[key]]);
}

/** Links typed "Pull tracker" that apply to this game: its own per-game URL, or the general one for a tracker that
    was never split per game. */
export function pullTrackers(links: HeaderLink[], game: string): { name: string; url: string }[] {
  const found: { name: string; url: string }[] = [];
  for (const link of links) {
    if (link.type !== PULL_TRACKER) {
      continue;
    }
    const perGame = link.gameLinks;
    const url = perGame[game] || (Object.keys(perGame).length ? '' : link.url);
    if (url) {
      found.push({ name: link.name, url });
    }
  }
  return found;
}

/** The header strip on a wide screen: only links with a general URL, which open it directly. Per-game pages go on
    the game's cards instead (noteLinksFor, bannerLinksFor). */
export function generalLinks(links: HeaderLink[]): HeaderLink[] {
  return links.filter((link) => link.url !== '');
}

/** The links with a page for this game, in Settings' order, each opening that page. */
function gameLinksFor(links: HeaderLink[], game: string): GameLink[] {
  return links.filter((link) => Boolean(link.gameLinks[game])).map((link) => ({ link, url: link.gameLinks[game] }));
}

/** What a game's notes card shows: its pages, except the pull trackers'. */
export function noteLinksFor(links: HeaderLink[], game: string): GameLink[] {
  return gameLinksFor(links, game).filter(({ link }) => link.type !== PULL_TRACKER);
}

/** What a game's banner card shows: its pages on the pull trackers. */
export function bannerLinksFor(links: HeaderLink[], game: string): GameLink[] {
  return gameLinksFor(links, game).filter(({ link }) => link.type === PULL_TRACKER);
}
