/* The two update routes the corner card uses: the server's own check, and the "update yourself" command for a PC. */

import { errorText, request, sendCommand } from './api';

export interface ServerUpdate {
  current: string;
  latest: string | null;
  available: boolean;
  kind: 'image' | 'none';
}

/** null when the check could not be read: the card then simply has no server line. */
export async function fetchServerUpdate(): Promise<ServerUpdate | null> {
  try {
    return await request<ServerUpdate>('/api/update');
  } catch {
    return null;
  }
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
