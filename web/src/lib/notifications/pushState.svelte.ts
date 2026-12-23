/* Whether this browser is subscribed to pushes, shared by the header bell and Game notes > Manage. */

import { currentSubscription, disablePush, enablePush } from './push';
import { errorText } from '../api';
import { toast } from '../dialogs/dialogs.svelte';

export const push = $state({ subscribed: false });

export async function refreshPush(): Promise<void> {
  push.subscribed = (await currentSubscription()) !== null;
}

export async function togglePush(): Promise<void> {
  try {
    const existing = await currentSubscription();
    if (existing) {
      await disablePush(existing);
      toast('notifications disabled');
    } else if (await enablePush()) {
      toast('notifications enabled');
    } else {
      toast('permission denied');
    }
  } catch (failure) {
    toast(`push setup failed: ${errorText(failure)}`);
  }
  await refreshPush();
}
