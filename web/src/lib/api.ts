export interface ClientInfo {
  clientId: string;
  name: string;
  version: string;
  connectedAt: number;
  lastSeen: number;
}

/** Throws with the server's own reason when the request fails, so the UI can show it. */
async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`${response.status} ${response.statusText}: ${detail}`);
  }
  return (await response.json()) as T;
}

export async function fetchClients(): Promise<ClientInfo[]> {
  const body = await getJson<{ clients: ClientInfo[] }>('/api/clients');
  return body.clients;
}
