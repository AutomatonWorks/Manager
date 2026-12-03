/* The add / edit link form: the fields as typed, the games it offers a URL for, and what Save sends. */

import { sortGameKeys } from './linkDisplay';
import type { LinkFields } from './linksApi';

export interface LinkForm {
  name: string;
  url: string;
  favicon: string;
  type: string;
  /** one entry per offered game; '' for none */
  gameUrls: Record<string, string>;
}

/** The watched games plus any this link already has a URL for: a URL for a game no longer watched must survive the
    next save. In dashboard order. */
export function formGames(link: LinkFields | null, gameOrder: string[]): string[] {
  const own = Object.keys(link?.gameLinks ?? {});
  return sortGameKeys([...new Set([...gameOrder, ...own])], gameOrder);
}

export function linkForm(link: LinkFields | null, defaultType: string, gameOrder: string[]): LinkForm {
  const gameUrls: Record<string, string> = {};
  for (const game of formGames(link, gameOrder)) {
    gameUrls[game] = link?.gameLinks[game] ?? '';
  }
  return {
    name: link?.name ?? '',
    url: link?.url ?? '',
    favicon: link?.favicon ?? '',
    type: (link === null) ? defaultType : link.type,
    gameUrls,
  };
}

/** With a per-game URL set the header icon opens a menu and the general URL is only its "Home" row. */
export function hasGameUrls(form: LinkForm): boolean {
  return Object.values(form.gameUrls).some((url) => url.trim() !== '');
}

/** The fields Save sends, or why it cannot. */
export function buildLinkFields(form: LinkForm): LinkFields | string {
  const gameLinks: Record<string, string> = {};
  for (const [game, url] of Object.entries(form.gameUrls)) {
    if (url.trim()) {
      gameLinks[game] = url.trim();
    }
  }
  const name = form.name.trim();
  const url = form.url.trim();
  if (!name || (!url && !Object.keys(gameLinks).length)) {
    return 'name and a URL (or at least one per-game link) are required';
  }
  return { name, url, favicon: form.favicon.trim(), type: form.type, gameLinks };
}

/** The Type choices: "Not set", the server's types, and a stored type this manager does not offer, so it round-trips
    instead of being reset. */
export function typeChoices(types: Record<string, string>, current: string): [string, string][] {
  const choices: [string, string][] = [['', 'Not set'], ...Object.entries(types)];
  if (current && !(current in types)) {
    choices.push([current, current]);
  }
  return choices;
}
