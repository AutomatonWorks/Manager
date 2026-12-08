/* Which lines the update card shows, worked out from the server's check and the clients list alone. */

import type { ClientInfo } from './api';
import type { ServerUpdate } from './updateApi';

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
  };
}

export function updateLines(server: ServerUpdate | null, clients: ClientInfo[]): UpdateLine[] {
  const lines = [serverLine(server), ...clients.map(clientLine)];
  return lines.filter((line): line is UpdateLine => line !== null);
}
