/* The dashboard's live data: the clients poll, the manager's reachability, and the clock the run timers
   tick on. One store for the whole page, like Ultra's refreshAll. */

import { ApiError, fetchClients, fetchHealth, fetchWolMacs, type ClientInfo } from '../api';
import { withDeadline } from '../deadline';
import { applyDashboardState, fetchDashboardState } from './dashboardState.svelte';
import { fetchPendingPairs, type PendingPair } from '../clients/pairApi';
import { fetchSchedules, scheduleStore } from '../schedule/schedules.svelte';

const POLL_MS = 8000;
// Longer than one poll without a good answer: what is on screen is not current (the PC slept, or the browser
// throttled the tab). Only said when the catch-up takes long enough to be worth a word: on a LAN it lands
// in ~25 ms, and dimming the page for that is a flicker, not information.
const RESUME_STALE_MS = 12000;
const TELL_AFTER_MS = 250;
// A phone that locks or hops Wi-Fi mid-request can leave the fetch hanging forever with no error, and the
// one-pass-at-a-time rule then parks every later poll behind it until the page is reloaded.
const PASS_TIMEOUT_MS = 10000;

export const live = $state({
  clients: [] as ClientInfo[],
  /** PCs asking to join with a PIN, shown above the client cards */
  pairs: [] as PendingPair[],
  /** {clientId: MAC} set on the dashboard for Wake-on-LAN */
  wolMacs: {} as Record<string, string>,
  /** the first answer landed, success or failure */
  booted: false,
  reachable: true,
  /** the tab came back after a sleep and is catching up */
  refreshing: false,
  /** "your action landed, the cards are catching up": the header spinner */
  busy: false,
  version: __APP_VERSION__,
});

/** Seconds, ticked every second; held still while a <select> has focus, since a native popup shuts on any
    layout change near it. */
export const clock = $state({ now: Date.now() / 1000 });

let lastGood = 0;
// The manager going away and answering again IS a restart from the tab's point of view (a deploy, a crash
// recovery): reloading then picks up the new web app with no version to remember to bump.
let wasDown = false;
let running: Promise<void> | null = null;
let again = false;

function markReachable(ok: boolean): void {
  live.refreshing = false;
  live.reachable = ok;
  live.booted = true;
  if (!ok) {
    wasDown = true;
    return;
  }
  if (wasDown) {
    location.reload();
    return;
  }
  lastGood = Date.now();
}

/** The start got no answer: says so before the first poll does. wasDown stays as it is, or a manager that is only slow
    to answer would reload the page on every start. */
export function startUnreachable(): void {
  live.reachable = false;
  live.booted = true;
}

async function pass(): Promise<void> {
  try {
    const [clients, pairs, dashboard, wolMacs, schedules] = await withDeadline(Promise.all([
      fetchClients(),
      fetchPendingPairs(),
      fetchDashboardState(),
      fetchWolMacs(),
      fetchSchedules(),
    ]), PASS_TIMEOUT_MS);
    applyDashboardState(dashboard, clients.map((client) => client.clientId));
    live.clients = clients;
    live.pairs = pairs;
    live.wolMacs = wolMacs;
    scheduleStore.list = schedules;
    markReachable(true);
  } catch (error) {
    // logged out is not down: marking it so would reload the page on the next good answer, after the login
    if ((error instanceof ApiError) && (error.status === 401)) {
      return;
    }
    markReachable(false);
  }
}

/** One pass at a time; a call that arrives mid-pass queues exactly one more, so a change is never dropped. */
export function refreshAll(): Promise<void> {
  if (running !== null) {
    again = true;
    return running;
  }
  running = (async () => {
    try {
      await pass();
      while (again) {
        again = false;
        await pass();
      }
    } finally {
      running = null;
      again = false;
    }
  })();
  return running;
}

/** refreshAll with the header's busy spinner, after something the user did. */
export async function refreshAfterAction(): Promise<void> {
  live.busy = true;
  try {
    await refreshAll();
  } finally {
    live.busy = false;
  }
}

function onResume(): void {
  if ((document.visibilityState !== 'visible') || ((Date.now() - lastGood) < RESUME_STALE_MS)) {
    return;
  }
  const tell = setTimeout(() => {
    live.refreshing = true;
  }, TELL_AFTER_MS);
  void refreshAll().finally(() => clearTimeout(tell));
}

function tick(): void {
  if (document.activeElement?.tagName !== 'SELECT') {
    clock.now = Date.now() / 1000;
  }
}

/** Starts the poll and the clock; returns the teardown. */
export function startLive(): () => void {
  void fetchHealth()
    .then((health) => {
      live.version = health.version;
    })
    .catch(() => {
      // the poll reports the manager unreachable; the build's own version stays
    });
  void refreshAll();
  const poll = setInterval(() => void refreshAll(), POLL_MS);
  const ticker = setInterval(tick, 1000);
  document.addEventListener('visibilitychange', onResume);
  window.addEventListener('pageshow', onResume);
  window.addEventListener('online', onResume);
  return () => {
    clearInterval(poll);
    clearInterval(ticker);
    document.removeEventListener('visibilitychange', onResume);
    window.removeEventListener('pageshow', onResume);
    window.removeEventListener('online', onResume);
  };
}
