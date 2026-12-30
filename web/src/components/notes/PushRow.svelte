<script lang="ts">
  /* This browser's notifications as a row with a labelled button: what the header bell does, said in words. Where
     push cannot work the button is disabled and the row says why. Until the browser has said whether it is subscribed,
     the row claims neither state. */
  import { onMount } from 'svelte';
  import Icon from '../icons/Icon.svelte';
  import { pushSupported } from '../../lib/notifications/push';
  import { push, refreshPush, togglePush } from '../../lib/notifications/pushState.svelte';

  const supported = pushSupported();
  const unsupportedReason = window.isSecureContext
    ? 'This browser does not support notifications.'
    : 'Open the manager over HTTPS to turn on notifications here.';

  let busy = $state(false);
  let checkFailed = $state(false);

  const checking = $derived(supported && !push.known && !checkFailed);
  const unchecked = $derived(supported && !push.known && checkFailed);

  const status = $derived.by(() => {
    if (checking) {
      return 'Checking browser notifications';
    }
    if (unchecked) {
      return "Couldn't check browser notifications";
    }
    return push.subscribed ? 'Browser notifications are on' : 'Browser notifications are off';
  });

  const action = $derived.by(() => {
    if (checking) {
      return 'Checking';
    }
    if (unchecked) {
      return 'Try again';
    }
    return push.subscribed ? 'Disable now' : 'Enable now';
  });

  function check(): void {
    checkFailed = false;
    refreshPush().catch(() => (checkFailed = true));
  }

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
      check();
    }
  });
</script>

<div class="settings-row push-row" data-testid="push-row">
  <div>
    <div>{status}</div>
    {#if !supported}
      <div class="desc">{unsupportedReason}</div>
    {/if}
  </div>
  <button type="button" class="push-button" disabled={!supported || checking || busy} onclick={() => (unchecked ? check() : void toggle())}>
    <Icon glyph="bell" size="16px" />
    <span>{action}</span>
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
