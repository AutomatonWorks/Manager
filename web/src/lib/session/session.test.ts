import { afterEach, describe, expect, it, vi } from 'vitest';
import { closeDialog, dialog } from '../dialogs/dialogs.svelte';
import { logOut, session } from './session.svelte';

function answerLogout(status: number): void {
  vi.stubGlobal('fetch', vi.fn(async (path: string) => (path.endsWith('/logout')
    ? new Response('{}', { status })
    : new Response(JSON.stringify({ setupRequired: false, loggedIn: false, email: null })))));
}

describe('logOut', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('stays in and says so when the manager did not end the session', async () => {
    session.view = 'in';
    answerLogout(500);
    const leaving = logOut();
    await vi.waitFor(() => expect(dialog.current?.title).toBe("Couldn't log out"));
    closeDialog(true);
    await leaving;
    expect(session.view).toBe('in');
  });

  it.each([200, 401])('leaves on a %i', async (status) => {
    session.view = 'in';
    answerLogout(status);
    await logOut();
    expect(session.view).toBe('login');
  });
});
