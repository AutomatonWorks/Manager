<script lang="ts">
  /* Ultra's header bell: accent when this browser is subscribed, dim when not; a click toggles. Hidden where push
     cannot work (no HTTPS, or a browser without it), as in Ultra. */
  import { onMount } from 'svelte';
  import { errorText } from '../../lib/api';
  import { toast } from '../../lib/dialogs/dialogs.svelte';
  import { bellTitle, currentSubscription, disablePush, enablePush, pushSupported } from '../../lib/notifications/push';

  /** given, the bell renders as a phone drawer row: icon, this label, and an on / off box */
  let { label = '' }: { label?: string } = $props();

  const supported = pushSupported();
  let subscribed = $state(false);

  async function refresh(): Promise<void> {
    subscribed = (await currentSubscription()) !== null;
  }

  async function toggle(): Promise<void> {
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
    await refresh();
  }

  onMount(() => {
    if (supported) {
      refresh().catch(() => {});
    }
  });
</script>

{#if supported}
  <button
    class="{label ? 'drawer-row' : 'icon quiet'} bell"
    class:on={subscribed}
    title={bellTitle(subscribed)}
    aria-label={bellTitle(subscribed)}
    aria-pressed={subscribed}
    data-testid="push-bell"
    onclick={toggle}
  >
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
      ><path d="M18 8a6 6 0 0 0-12 0c0 7-3 8-3 8h18s-3-1-3-8" /><path d="M13.7 20a2 2 0 0 1-3.4 0" /></svg
    >
    {#if label}
      <span>{label}</span>
      <span class="drawer-check" class:on={subscribed}></span>
    {/if}
  </button>
{/if}

<style>
  .icon.bell.on {
    color: var(--accent);
  }
</style>
