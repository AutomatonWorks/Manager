/* The update routes the corner card uses: the server's own check, the automatons' latest releases, dismissing one of
   those, and the "update yourself" command for a PC. */

import { errorText, request, sendCommand } from '../api';
import type { AutomatonUpdate } from './updates';

export interface ServerUpdate {
  current: string;
  latest: string | null;
  available: boolean;
  kind: 'image' | 'none';
}

export interface AutomatonRelease {
  version: string;
  /** the release page */
  url: string;
}

/** By repo ("owner/repo"); null when the check could not be read: the card then has no automaton lines. */
export type AutomatonReleases = Record<string, AutomatonRelease>;

/** null when the check could not be read: the card then simply has no server line. */
export async function fetchServerUpdate(): Promise<ServerUpdate | null> {
  try {
    return await request<ServerUpdate>('/api/update');
  } catch {
    return null;
  }
}

export async function fetchAutomatonReleases(): Promise<AutomatonReleases | null> {
  try {
    return (await request<{ releases: AutomatonReleases }>('/api/automaton-updates')).releases;
  } catch {
    return null;
  }
}

/** Kept on the manager with the rest of the dashboard's state, so every device stops showing it. */
export async function dismissUpdate(update: AutomatonUpdate): Promise<void> {
  await request(`/api/dashboard_state/${encodeURIComponent(update.clientId)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ dismissedUpdates: { [update.automaton]: update.version } }),
  });
}

/** null when the PC took it, else the reason to show under its line. */
export async function startClientUpdate(clientId: string): Promise<string | null> {
  try {
    const result = await sendCommand(clientId, 'self_update', {});
    return result.ok ? null : (result.detail ?? result.error ?? 'The update could not start.');
  } catch (error) {
    return errorText(error);
  }
}
