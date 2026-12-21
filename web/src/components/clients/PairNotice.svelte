<script lang="ts">
  /* One PC asking to join this manager: its name, the PIN field and Approve / Reject. The PIN is the one the PC
     shows on its own screen; a wrong one stays here with the server's reason, and the third rejects the request. */
  import { errorText } from '../../lib/api';
  import { refreshAfterAction } from '../../lib/dashboard/live.svelte';
  import { PIN_LENGTH, approvePair, isPin, rejectPair, type PendingPair } from '../../lib/clients/pairApi';

  let { pair }: { pair: PendingPair } = $props();

  let pin = $state('');
  let error = $state('');
  let sending = $state(false);

  const pinId = $derived(`pairPin-${pair.id}`);

  async function send(action: () => Promise<void>): Promise<void> {
    sending = true;
    error = '';
    try {
      await action();
    } catch (failure) {
      error = errorText(failure);
      pin = '';
      return;
    } finally {
      sending = false;
    }
    await refreshAfterAction();
  }

  function approve(event: SubmitEvent): void {
    event.preventDefault();
    if (isPin(pin)) {
      void send(() => approvePair(pair.id, pin));
    }
  }
</script>

<form class="pair-notice" data-testid="pair-notice" onsubmit={approve}>
  <p class="pair-text"><b>{pair.name}</b> wants to connect to this manager. Type the PIN shown on that PC.</p>
  <div class="pair-row">
    <label class="pair-pin-label" for={pinId}>PIN</label>
    <input
      type="text"
      id={pinId}
      class="pair-pin"
      inputmode="numeric"
      autocomplete="off"
      maxlength={PIN_LENGTH}
      placeholder="0000"
      bind:value={pin}
    />
    <button class="primary" type="submit" disabled={sending || !isPin(pin)}>Approve</button>
    <button type="button" class="quiet" disabled={sending} onclick={() => void send(() => rejectPair(pair.id))}>Reject</button>
  </div>
  {#if error}
    <p class="pair-error" role="alert">{error}</p>
  {/if}
</form>
