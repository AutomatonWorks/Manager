/* Whether this browser is subscribed to pushes, shared by the header bell and Game notes > Manage. */

import { currentSubscription, disablePush, enablePush } from './push';
import { errorText } from '../api';
import { showMessage } from '../dialogs/dialogs.svelte';

export const push = $state({ subscribed: false });

export async function refreshPush(): Promise<void> {
  push.subscribed = (await currentSubscription()) !== null;
}

export async function togglePush(): Promise<void> {
  try {
    const existing = await currentSubscription();
    if (existing) {
      await disablePush(existing);
    } else if (!(await enablePush())) {
      await showMessage('Notifications are blocked', 'Allow them for this site in the browser, then turn them on again.');
    }
  } catch (failure) {
    await showMessage("Couldn't change the notifications", errorText(failure));
  }
  await refreshPush();
}
