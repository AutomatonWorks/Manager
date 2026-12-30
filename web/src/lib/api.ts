/* The manager's HTTP API as the dashboard uses it. Every failure throws an ApiError carrying the server's own
   reason (FastAPI's {"detail": ...}), so the UI can show it instead of a bare status code. */

export interface LaunchMode {
  key: string;
  label: string;
  needsStage: boolean;
  endsInGame: boolean;
}

export interface MacroDef {
  id: string;
  label: string;
  section: string;
  needsGui: boolean;
  stagePicker: string | null;
}

export interface LockDef {
  id: string;
  /** when the lock opens again */
  reset: 'daily' | 'weekly' | 'cooldown';
}

export interface Manifest {
  accountModes?: string[];
  app: string;
  appVersion: string;
  commonsVersion: string;
  /** "owner/repo" the manager checks for a newer release; '' (or absent from an older server) when unknown */
  releaseRepo?: string;
  launchModes: LaunchMode[];
  macros: MacroDef[];
  remoteOps: string[];
  remoteSettings: Record<string, unknown>;
  locks: LockDef[];
}

export interface RunInfo {
  id: string;
  kind: 'launch' | 'macro';
  target: string;
  startedAt: number;
  endedAt: number | null;
}

export interface LastEnd {
  runId: string | null;
  status: 'completed' | 'error';
  action: string;
  at: number;
}

export type AutomatonStatus =
  | { state: 'closed' }
  | { state: 'broken'; problem: string }
  | {
      state: 'idle' | 'running';
      macro: string;
      step: string;
      run: RunInfo | null;
      lastEnd: LastEnd | null;
    };

export type GameState = 'open' | 'stuck' | 'closed';

/** The game the automaton launches, as the PC sees it: open (it has a window), stuck (a process left without one)
    or closed. exe is the full path from the automaton's settings, image the process name the PC looks for. */
export interface GameInfo {
  state: GameState;
  exe: string;
  image: string;
}

export interface AutomatonEntry {
  id: string;
  status: AutomatonStatus;
  manifest?: Manifest;
  /** absent from a client that predates game presence */
  game?: GameInfo;
  /** the game is open and the automaton is not running beside it (started from HoYoPlay) */
  missing?: boolean;
}

/** The run engine of the PC: one step of how many while it runs, how the last run ended after. */
export type RunState =
  | { state: 'running'; automaton: string; step: number; total: number; waitingForUser?: boolean }
  | {
      state: 'idle';
      outcome?: 'completed' | 'failed' | 'halted';
      reason?: string;
      /** who ended a halted run: 'user' (Stop, the panic button) or 'login_limit' */
      haltedBy?: string;
      /** when it ended, on the PC's clock; absent from an older agent */
      endedAt?: number;
    };

/** What the PC's Windows app reports about a newer release of itself. */
export interface ClientUpdate {
  /** the newer version */
  available: string;
  state: 'idle' | 'downloading' | 'failed';
  error?: string;
}

export interface ClientInfo {
  clientId: string;
  name: string;
  version: string;
  online: boolean;
  connectedAt: number | null;
  lastSeen: number;
  automatons: AutomatonEntry[];
  /** the MAC the agent last reported, for Wake-on-LAN; '' before any */
  mac: string;
  /** the LAN IPv4 the agent last reported, which the manager pings while it is offline */
  ip: string;
  /** offline, its PC answers that ping: on, with the agent not running. null while online */
  hostReachable: boolean | null;
  /** null while offline */
  run: RunState | null;
  /** seconds since the run started; null when none runs */
  runAge: number | null;
  /** the power actions this PC can do, in menu order; absent or empty: none (offline, an old or a Linux agent) */
  power?: string[];
  /** absent or null: nothing newer */
  update?: ClientUpdate | null;
}

export interface Health {
  status: string;
  version: string;
}

/** The agent's (or the automaton's) own reply to a command. */
export interface CommandResult {
  ok: boolean;
  error?: string;
  detail?: string;
  [key: string]: unknown;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

interface ValidationIssue {
  msg?: string;
  loc?: unknown[];
}

/** FastAPI sends {"detail": "text"}, or a list of issues for a body that does not validate. */
export function detailText(body: unknown): string {
  if ((typeof body !== 'object') || (body === null) || !('detail' in body)) {
    return '';
  }
  const detail = (body as { detail: unknown }).detail;
  if (typeof detail === 'string') {
    return detail;
  }
  if (Array.isArray(detail)) {
    return detail
      .map((issue: ValidationIssue) => {
        const where = (issue.loc ?? []).slice(1).join('.');
        return where ? `${where}: ${issue.msg ?? ''}` : (issue.msg ?? '');
      })
      .join('; ');
  }
  return '';
}

let sessionLost: () => void = () => {};

/** Called on a 401 from any route but the login ones, where a 401 is a wrong password, not a lost session. */
export function onSessionLost(handler: () => void): void {
  sessionLost = handler;
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    if ((response.status === 401) && !path.startsWith('/api/auth')) {
      sessionLost();
    }
    let detail = '';
    try {
      detail = detailText(await response.json());
    } catch {
      // not JSON: the status line is all there is
    }
    throw new ApiError(response.status, detail || `HTTP ${response.status}`);
  }
  return (await response.json()) as T;
}

export function sendJson<T>(path: string, method: string, body: unknown): Promise<T> {
  return request<T>(path, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
}

interface ManifestCache {
  revision: string;
  byClient: Map<string, Map<string, Manifest>>;
}

let manifests: ManifestCache | undefined;

export async function fetchClients(): Promise<ClientInfo[]> {
  // A concurrent poll may finish first. Restore from the exact revision sent with this request.
  const sent = manifests;
  const body = await request<{ clients: ClientInfo[]; manifestRevision?: string }>('/api/clients', {
    headers: { 'X-Manifest-Revision': sent?.revision ?? '-' },
  });
  if (sent && (body.manifestRevision === sent.revision)) {
    for (const client of body.clients) {
      const known = sent.byClient.get(client.clientId);
      for (const entry of client.automatons) {
        const manifest = known?.get(entry.id);
        if (manifest) {
          entry.manifest = manifest;
        }
      }
    }
  } else if (body.manifestRevision && (manifests === sent)) {
    const byClient = new Map<string, Map<string, Manifest>>();
    for (const client of body.clients) {
      const entries = new Map<string, Manifest>();
      for (const entry of client.automatons) {
        if (entry.manifest) {
          entries.set(entry.id, entry.manifest);
        }
      }
      byClient.set(client.clientId, entries);
    }
    manifests = { revision: body.manifestRevision, byClient };
  }
  return body.clients;
}

/** {clientId: MAC} set on the dashboard, which wins over the MAC the agent reports. */
export async function fetchWolMacs(): Promise<Record<string, string>> {
  return (await request<{ wolMacs: Record<string, string> }>('/api/wol_macs')).wolMacs ?? {};
}

/** '' clears it, back to the MAC the agent reports. */
export async function saveWolMac(clientId: string, mac: string): Promise<void> {
  await request(`/api/clients/${encodeURIComponent(clientId)}/wol_mac`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ mac }),
  });
}

export function fetchHealth(): Promise<Health> {
  return request<Health>('/api/health');
}

export async function forgetClient(clientId: string): Promise<void> {
  await request<{ ok: boolean }>(`/api/clients/${encodeURIComponent(clientId)}`, { method: 'DELETE' });
}

export async function sendCommand(clientId: string, action: string, data: Record<string, unknown>): Promise<CommandResult> {
  const body = await request<{ ok: boolean; result: CommandResult }>(
    `/api/clients/${encodeURIComponent(clientId)}/command`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action, data }),
    },
  );
  return body.result ?? { ok: false, error: 'failed', detail: 'the client sent no reply' };
}

/** "busy: ZZZ-Automaton runs Do dailies", "invalid_value: MaxCards": the code says what kind of refusal, the
    detail what it is about (for a settings refusal the detail is just the key, so both are needed). */
export function refusalText(result: CommandResult): string {
  const code = result.error ?? '';
  const detail = result.detail ?? '';
  if (code && detail) {
    return `${code}: ${detail}`;
  }
  return detail || code || 'no reason given';
}

export function errorText(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
