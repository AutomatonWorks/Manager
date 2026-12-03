/* Library icons are drawn as inline SVG (the server's own copy, already refused if unsafe), so currentColor and
   multicolour packs both work. Each icon is fetched once per page load; a failed fetch is remembered as "no icon"
   for the same reason a successful one is. */

import { cleanIcon, iconSvgUrl } from './iconsValue';

const cache = new Map<string, Promise<string>>();

async function fetchSvg(url: string): Promise<string> {
  try {
    const response = await fetch(url);
    return response.ok ? await response.text() : '';
  } catch {
    return '';
  }
}

/** The SVG markup of a library icon, "" for an emoji, an invalid value or an icon the server does not have. */
export function loadIconSvg(value: string): Promise<string> {
  const icon = cleanIcon(value);
  const url = iconSvgUrl(icon);
  if (!url) {
    return Promise.resolve('');
  }
  let pending = cache.get(icon);
  if (pending === undefined) {
    pending = fetchSvg(url);
    cache.set(icon, pending);
  }
  return pending;
}

/** Forgets what was fetched, so icons that were missing while the library downloaded get asked for again. */
export function forgetIconSvgs(): void {
  cache.clear();
}
