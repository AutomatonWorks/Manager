/* The header links as the page shows them: GET /api/links polled like the calendar (that is how a favicon copy the
   manager fetched in the background shows up), and the icon size and restyle switch. Settings previews a size or
   restyle live on the real header; closing it without Save puts the saved ones back. A failed poll keeps what is on
   screen. */

import { DEFAULT_ICON_SIZE } from './linkDisplay';
import { fetchIconSettings, fetchLinks, saveIconSettings, type HeaderLink, type IconSettings } from './linksApi';

const POLL_MS = 8000;

export const headerLinks = $state({
  links: [] as HeaderLink[],
  types: {} as Record<string, string>,
  defaultType: '',
  /** what the header shows: the saved settings, or Settings' live preview */
  style: { size: DEFAULT_ICON_SIZE, restyle: true } as IconSettings,
});

let savedStyle: IconSettings = { size: DEFAULT_ICON_SIZE, restyle: true };

export async function reloadLinks(): Promise<void> {
  try {
    const payload = await fetchLinks();
    headerLinks.links = payload.links;
    headerLinks.types = payload.types;
    headerLinks.defaultType = payload.defaultType;
  } catch {
    // unknown is not empty: keep the strip as it is
  }
}

/** The saved size and restyle, now on the header too. Throws when the server cannot be read. */
export async function loadStyle(): Promise<IconSettings> {
  savedStyle = await fetchIconSettings();
  headerLinks.style = { ...savedStyle };
  return { ...savedStyle };
}

/** Starts the poll; returns the teardown. */
export function startLinks(): () => void {
  loadStyle().catch(() => {
    // the defaults stay
  });
  void reloadLinks();
  const poll = setInterval(() => void reloadLinks(), POLL_MS);
  return () => clearInterval(poll);
}

export function previewStyle(style: IconSettings): void {
  headerLinks.style = { ...style };
}

export function revertStyle(): void {
  headerLinks.style = { ...savedStyle };
}

export async function saveStyle(style: IconSettings): Promise<void> {
  savedStyle = await saveIconSettings(style);
  headerLinks.style = { ...savedStyle };
}
