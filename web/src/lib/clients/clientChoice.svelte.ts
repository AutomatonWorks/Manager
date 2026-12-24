/* The PC on screen and the failed runs already seen, both this browser's own: switching PC on the phone leaves the
   desktop where it was. */

import type { ClientInfo } from '../api';
import { storageGet, storageSet } from '../storage';
import { failureKey, unseenFailure } from './clientChoice';

const CLIENT_KEY = 'ua_client';
const SEEN_KEY = 'ua_seen_failures';

function savedSeen(): Record<string, string> {
  try {
    return (JSON.parse(storageGet(SEEN_KEY) ?? '{}') as Record<string, string> | null) ?? {};
  } catch {
    return {};
  }
}

export const clientChoice = $state({
  saved: storageGet(CLIENT_KEY),
  pinned: null as string | null,
  seen: savedSeen(),
});

export function pickClient(clientId: string): void {
  clientChoice.saved = clientId;
  storageSet(CLIENT_KEY, clientId);
}

/** The PC on screen stays there, and its failed run counts as seen. */
export function showClient(client: ClientInfo): void {
  clientChoice.pinned = client.clientId;
  if (unseenFailure(client, clientChoice.seen)) {
    clientChoice.seen[client.clientId] = failureKey(client);
    storageSet(SEEN_KEY, JSON.stringify(clientChoice.seen));
  }
}
