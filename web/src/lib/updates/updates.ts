/* Which lines the update card shows, worked out from the server's check, the clients list and the automatons' latest
   releases alone. */

import type { AutomatonEntry, ClientInfo } from '../api';
import type { AutomatonReleases, ServerUpdate } from './updateApi';

export interface DismissedUpdates {
  manager?: string;
  clients: Record<string, string>;
  automatons: Record<string, Record<string, string>>;
}

export interface UpdateLine {
  id: string;
  name: string;
  current: string;
  latest: string;
  clientId: string | null;
  /** Only automaton rows need a separate PC label. */
  onPC?: string;
  downloading: boolean;
  error: string;
}

function serverLine(server: ServerUpdate | null): UpdateLine | null {
  if ((server === null) || (server.kind !== 'image') || !server.available || (server.latest === null)) {
    return null;
  }
  return {
    id: 'server',
    name: 'Automaton Manager',
    current: server.current,
    latest: server.latest,
    clientId: null,
    downloading: false,
    error: '',
  };
}

function clientLine(client: ClientInfo): UpdateLine | null {
  const update = client.update;
  if (!client.online || (update === null) || (update === undefined) || !update.available) {
    return null;
  }
  return {
    id: `pc/${client.clientId}`,
    name: client.name,
    current: client.version,
    latest: update.available,
    clientId: client.clientId,
    downloading: update.state === 'downloading',
    error: update.state === 'failed' ? (update.error ?? 'The update failed.') : '',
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
    id: `automaton/${client.clientId}/${entry.id}`,
    name: entry.id,
    onPC: client.name,
    current: manifest.appVersion,
    latest: release.version,
    clientId: client.clientId,
    downloading: false,
    error: '',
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

export function dismissalsFor(lines: UpdateLine[]): DismissedUpdates {
  const updates: DismissedUpdates = { clients: Object.create(null), automatons: Object.create(null) };
  for (const line of lines) {
    if (line.clientId === null) {
      updates.manager = line.latest;
    } else if (line.onPC === undefined) {
      updates.clients[line.clientId] = line.latest;
    } else {
      const apps = updates.automatons[line.clientId] ??= Object.create(null);
      apps[line.name] = line.latest;
    }
  }
  return updates;
}

function isDismissed(line: UpdateLine, dismissed: DismissedUpdates): boolean {
  if (line.clientId === null) {
    return dismissed.manager === line.latest;
  }
  return line.onPC === undefined
    ? dismissed.clients[line.clientId] === line.latest
    : dismissed.automatons[line.clientId]?.[line.name] === line.latest;
}

export function updateLines(server: ServerUpdate | null, clients: ClientInfo[],
                            releases: AutomatonReleases | null = null,
                            dismissed?: DismissedUpdates): UpdateLine[] {
  const automatons = clients.flatMap((client) =>
    client.automatons.map((entry) => automatonLine(client, entry, releases ?? {})));
  const lines = [serverLine(server), ...clients.map(clientLine), ...automatons];
  return lines.filter((line): line is UpdateLine => (line !== null) && (!dismissed || !isDismissed(line, dismissed)));
}
