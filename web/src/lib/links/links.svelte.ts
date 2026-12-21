/* The header links as the page shows them: GET /api/links polled like the calendar (that is how a favicon copy the
   manager fetched in the background shows up), and the icon size and restyle switch. Settings previews a size or
   restyle live on the real header; closing it without Save puts the saved ones back. A failed poll keeps what is on
   screen. */

import { errorText } from '../api';
import { showMessage, toast } from '../dialogs/dialogs.svelte';
import { DEFAULT_ICON_SIZE, DEFAULT_NOTE_ICON_SIZE } from './linkDisplay';
import {
  createLink, fetchIconSettings, fetchLinks, saveIconSettings, type HeaderLink, type IconSettings, type LinkFields,
} from './linksApi';

const POLL_MS = 8000;
const DEFAULT_STYLE: IconSettings = { size: DEFAULT_ICON_SIZE, noteSize: DEFAULT_NOTE_ICON_SIZE, restyle: true };

export const headerLinks = $state({
  links: [] as HeaderLink[],
  types: {} as Record<string, string>,
  defaultType: '',
  /** what the header shows: the saved settings, or Settings' live preview */
  style: { ...DEFAULT_STYLE },
});

let savedStyle: IconSettings = { ...DEFAULT_STYLE };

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

/** A link added from outside Settings (the header's "+" tile, the pull history's Add tracker): nothing to Save
    later, so it writes through. False keeps the editor open on a failure. */
export async function addLinkNow(fields: LinkFields): Promise<boolean> {
  try {
    await createLink(fields);
  } catch (failure) {
    await showMessage('Add failed', errorText(failure));
    return false;
  }
  toast('link added');
  await reloadLinks();
  return true;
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
