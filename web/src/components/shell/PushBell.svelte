<script lang="ts">
  /* Ultra's header bell: accent when this browser is subscribed, dim when not; a click toggles. Hidden where push
     cannot work (no HTTPS, or a browser without it), as in Ultra. */
  import { onMount } from 'svelte';
  import { bellTitle, pushSupported } from '../../lib/notifications/push';
  import { push, refreshPush, togglePush } from '../../lib/notifications/pushState.svelte';

  /** given, the bell renders as a phone drawer row: icon, this label, and a switch */
  let { label = '' }: { label?: string } = $props();

  const supported = pushSupported();

  onMount(() => {
    if (supported) {
      refreshPush().catch(() => {});
    }
  });
</script>

{#if supported}
  <button
    class="{label ? 'drawer-row' : 'icon quiet'} bell"
    class:on={push.subscribed}
    title={label ? undefined : bellTitle(push.subscribed)}
    aria-label={label || bellTitle(push.subscribed)}
    role={label ? 'switch' : undefined}
    aria-checked={label ? push.subscribed : undefined}
    aria-pressed={label ? undefined : push.subscribed}
    data-testid="push-bell"
    onclick={() => void togglePush()}
  >
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
      ><path d="M18 8a6 6 0 0 0-12 0c0 7-3 8-3 8h18s-3-1-3-8" /><path d="M13.7 20a2 2 0 0 1-3.4 0" /></svg
    >
    {#if label}
      <span>{label}</span>
      <span class="switch" class:on={push.subscribed} aria-hidden="true"><span class="track"></span></span>
    {/if}
  </button>
{/if}

<style>
  .icon.bell.on {
    color: var(--accent);
  }
</style>
