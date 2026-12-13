/* Which lines the update card shows, worked out from the server's check, the clients list and the automatons' latest
   releases alone. */

import type { AutomatonEntry, ClientInfo } from './api';
import type { AutomatonReleases, ServerUpdate } from './updateApi';

export interface UpdateLine {
  /** the key of the line; a client's id for a PC line */
  id: string;
  text: string;
  /** the sentence under the title; '' for a PC line */
  body: string;
  /** set on a PC line: the one that gets an Update button */
  clientId: string | null;
  downloading: boolean;
  error: string;
  /** the release page of an automaton line; '' elsewhere */
  url: string;
}

function serverLine(server: ServerUpdate | null): UpdateLine | null {
  if ((server === null) || (server.kind !== 'image') || !server.available || (server.latest === null)) {
    return null;
  }
  return {
    id: 'server',
    text: `Automaton Manager ${server.latest} is available`,
    body: `This server runs ${server.current}. Pull the new image and recreate the container, or let your container manager do it.`,
    clientId: null,
    downloading: false,
    error: '',
    url: '',
  };
}

function clientLine(client: ClientInfo): UpdateLine | null {
  const update = client.update;
  if (!client.online || (update === null) || (update === undefined) || !update.available) {
    return null;
  }
  return {
    id: client.clientId,
    text: `${client.name}: ${update.available} is available (has ${client.version})`,
    body: '',
    clientId: client.clientId,
    downloading: update.state === 'downloading',
    error: update.state === 'failed' ? (update.error ?? 'The update failed.') : '',
    url: '',
  };
}

/* An automaton is never updated from here: started by hand on its PC, it offers its own update. */
function automatonLine(client: ClientInfo, entry: AutomatonEntry, releases: AutomatonReleases): UpdateLine | null {
  const manifest = entry.manifest;
  const release = manifest?.releaseRepo ? releases[manifest.releaseRepo] : undefined;
  if ((manifest === undefined) || (release === undefined) || !isNewer(release.version, manifest.appVersion)) {
    return null;
  }
  return {
    id: `${client.clientId}/${entry.id}`,
    text: `${entry.id} on ${client.name}: ${release.version} is available (has ${manifest.appVersion})`,
    body: 'Open it by hand on that PC to update it.',
    clientId: null,
    downloading: false,
    error: '',
    url: release.url,
  };
}

const VERSION_PATTERN = /^v?(\d+(?:\.\d+)*)$/;

function versionParts(text: string): number[] | null {
  const match = VERSION_PATTERN.exec(text.trim());
  return match === null ? null : match[1].split('.').map(Number);
}

/** The server's comparison (updates.Versions.IsNewer): number by number, and a longer version wins a tie. */
export function isNewer(candidate: string, current: string): boolean {
  const candidateParts = versionParts(candidate);
  const currentParts = versionParts(current);
  if ((candidateParts === null) || (currentParts === null)) {
    return false;
  }
  for (let index = 0; index < Math.min(candidateParts.length, currentParts.length); index++) {
    if (candidateParts[index] !== currentParts[index]) {
      return candidateParts[index] > currentParts[index];
    }
  }
  return candidateParts.length > currentParts.length;
}

export function updateLines(server: ServerUpdate | null, clients: ClientInfo[],
                            releases: AutomatonReleases | null = null): UpdateLine[] {
  const automatons = clients.flatMap((client) =>
    client.automatons.map((entry) => automatonLine(client, entry, releases ?? {})));
  const lines = [serverLine(server), ...clients.map(clientLine), ...automatons];
  return lines.filter((line): line is UpdateLine => line !== null);
}
