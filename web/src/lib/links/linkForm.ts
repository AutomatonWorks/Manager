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

/** How many games have a URL of their own: those links open from the game's cards on desktop and the link menu on phones. */
export function gameUrlCount(form: LinkForm): number {
  return Object.values(form.gameUrls).filter((url) => url.trim() !== '').length;
}

/** Why each required field cannot be saved; '' for a field that can. */
export interface LinkErrors {
  name: string;
  url: string;
}

export function linkErrors(form: LinkForm): LinkErrors {
  const noUrl = (form.url.trim() === '') && (gameUrlCount(form) === 0);
  return {
    name: (form.name.trim() === '') ? 'Enter a name.' : '',
    url: noUrl ? 'Enter a URL or add a per-game link.' : '',
  };
}

/** The fields Save sends, for a form without errors. */
export function buildLinkFields(form: LinkForm): LinkFields {
  const gameLinks: Record<string, string> = {};
  for (const [game, url] of Object.entries(form.gameUrls)) {
    if (url.trim()) {
      gameLinks[game] = url.trim();
    }
  }
  return { name: form.name.trim(), url: form.url.trim(), favicon: form.favicon.trim(), type: form.type, gameLinks };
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
