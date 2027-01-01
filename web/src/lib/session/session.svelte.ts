/* Who may see the dashboard. The pollers run only while logged in; any 401 later (the session expired, or a
   password change ended it) stops them and brings the login screen back, once. */

import { ApiError, errorText, onSessionLost } from '../api';
import { fetchAuthState, logout } from './authApi';
import { startCalendar } from '../calendar/calendar.svelte';
import { startLinks } from '../links/links.svelte';
import { startLive, startUnreachable } from '../dashboard/live.svelte';
import { withDeadline } from '../deadline';
import { showMessage } from '../dialogs/dialogs.svelte';
import { startNotes } from '../notes/notes.svelte';
import { startWorkerUpdates } from '../notifications/push';

// with the app's own loading it has to stay under the 12 s of index.html's watchdog
const AUTH_TIMEOUT_MS = 4000;

export type SessionView = 'checking' | 'login' | 'setup' | 'in';

export const session = $state({ view: 'checking' as SessionView });

let teardowns: (() => void)[] = [];

function stopPollers(): void {
  for (const teardown of teardowns) {
    teardown();
  }
  teardowns = [];
}

/** Logged in (or just set up): the dashboard and its pollers. */
export function enter(): void {
  session.view = 'in';
  if (teardowns.length === 0) {
    teardowns = [startLive(), startCalendar(), startNotes(), startLinks(), startWorkerUpdates()];
  }
}

function leave(): void {
  stopPollers();
  session.view = 'login';
  // a reset-password on the server since then means there is no password to log in with
  void fetchAuthState()
    .then((state) => {
      if (state.setupRequired && (session.view === 'login')) {
        session.view = 'setup';
      }
    })
    .catch(() => {
      // unreachable: the login screen is the right guess
    });
}

function sessionLost(): void {
  // every poller in flight gets its own 401: only the first one counts
  if (session.view === 'in') {
    leave();
  }
}

export async function logOut(): Promise<void> {
  try {
    await logout();
  } catch (error) {
    // a 401 means the session is already gone; after anything else its cookie may still open the dashboard
    if (!((error instanceof ApiError) && (error.status === 401))) {
      await showMessage("Couldn't log out", errorText(error));
      return;
    }
  }
  leave();
}

/** Asks the server first and starts the pollers only once logged in; returns the teardown. */
export function bootSession(): () => void {
  onSessionLost(sessionLost);
  withDeadline(fetchAuthState(), AUTH_TIMEOUT_MS)
    .then((state) => {
      if (state.setupRequired) {
        session.view = 'setup';
      } else if (state.loggedIn) {
        enter();
      } else {
        session.view = 'login';
      }
    })
    .catch(() => {
      // unreachable: the dashboard says so, and its first 401 once the manager answers brings the login
      startUnreachable();
      enter();
    });
  return stopPollers;
}
