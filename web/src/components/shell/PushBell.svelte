<script lang="ts">
  /* Ultra's header bell: accent when this browser is subscribed, dim when not; a click toggles. Where push cannot
     work (plain HTTP, or a browser without it) it stays visible but disabled, and its title says why. */
  import { onMount } from 'svelte';
  import { errorText } from '../../lib/api';
  import { toast } from '../../lib/dialogs.svelte';
  import { bellTitle, currentSubscription, disablePush, enablePush, pushSupport } from '../../lib/push';

  const support = pushSupport();
  let subscribed = $state(false);
  let working = $state(false);

  async function refresh(): Promise<void> {
    subscribed = (await currentSubscription()) !== null;
  }

  async function toggle(): Promise<void> {
    working = true;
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
    try {
      await refresh();
    } finally {
      working = false;
    }
  }

  onMount(() => {
    if (support === 'ok') {
      refresh().catch(() => {});
    }
  });
</script>

<button
  class="icon quiet bell"
  class:on={subscribed}
  title={bellTitle(support, subscribed)}
  aria-label={bellTitle(support, subscribed)}
  aria-pressed={subscribed}
  disabled={(support !== 'ok') || working}
  data-testid="push-bell"
  onclick={toggle}
>
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
    ><path d="M18 8a6 6 0 0 0-12 0c0 7-3 8-3 8h18s-3-1-3-8" /><path d="M13.7 20a2 2 0 0 1-3.4 0" /></svg
  >
</button>

<style>
  .bell.on {
    color: var(--accent);
  }
</style>
