<script lang="ts">
  /* This browser's notifications as a row with a labelled button: what the header bell does, said in words. Where
     push cannot work the button is disabled and the row says why. */
  import { onMount } from 'svelte';
  import Icon from '../icons/Icon.svelte';
  import { pushSupported } from '../../lib/notifications/push';
  import { push, refreshPush, togglePush } from '../../lib/notifications/pushState.svelte';

  const supported = pushSupported();
  const unsupportedReason = window.isSecureContext
    ? 'This browser does not support them.'
    : 'Open the manager over HTTPS to receive them here.';

  let busy = $state(false);

  async function toggle(): Promise<void> {
    busy = true;
    try {
      await togglePush();
    } finally {
      busy = false;
    }
  }

  onMount(() => {
    if (supported) {
      refreshPush().catch(() => {});
    }
  });
</script>

<div class="settings-row push-row" data-testid="push-row">
  <div>
    <div>Notifications on this browser</div>
    {#if !supported}
      <div class="desc">{unsupportedReason}</div>
    {/if}
  </div>
  <button type="button" class="push-button" disabled={!supported || busy} onclick={() => void toggle()}>
    <Icon glyph="bell" size="16px" />
    <span>{push.subscribed ? 'Disable notifications' : 'Enable notifications'}</span>
  </button>
</div>

<style>
  .push-row {
    margin-bottom: 14px;
  }

  .push-button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
  }
</style>
