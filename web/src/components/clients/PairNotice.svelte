<script lang="ts">
  /* One PC asking to join this manager: its name, the PIN field and Approve / Reject. The PIN is the one the PC
     shows on its own screen; a wrong one stays here with the server's reason, and the third rejects the request. */
  import { ApiError, errorText } from '../../lib/api';
  import { refreshAfterAction } from '../../lib/dashboard/live.svelte';
  import { PIN_LENGTH, approvePair, isPin, rejectPair, type PendingPair } from '../../lib/clients/pairApi';

  let { pair }: { pair: PendingPair } = $props();

  let pin = $state('');
  let error = $state('');
  let sending = $state(false);
  let wrongPin = $state(false);
  let pinInput: HTMLInputElement;

  const pinId = $derived(`pairPin-${pair.id}`);

  async function send(action: 'approve' | 'reject'): Promise<void> {
    if (sending) {
      return;
    }
    sending = true;
    error = '';
    wrongPin = false;
    try {
      if (action === 'approve') {
        await approvePair(pair.id, pin);
      } else {
        await rejectPair(pair.id);
      }
    } catch (failure) {
      error = failure instanceof TypeError ? "Couldn't reach Manager. Try again." : errorText(failure);
      if ((action === 'approve') && (failure instanceof ApiError) && (failure.status === 400)) {
        wrongPin = true;
        pin = '';
        pinInput.focus();
      }
      return;
    } finally {
      sending = false;
    }
    await refreshAfterAction();
  }

  function approve(event: SubmitEvent): void {
    event.preventDefault();
    if (isPin(pin)) {
      void send('approve');
    }
  }
</script>

<form class="pair-notice" data-testid="pair-notice" aria-labelledby="{pinId}-title" onsubmit={approve}>
  <h3 id="{pinId}-title">{pair.name} wants to connect</h3>
  <p class="pair-text" id="{pinId}-hint">Enter the {PIN_LENGTH}-digit PIN shown on that PC.</p>
  <div class="pair-row">
    <label class="pair-pin-label" for={pinId}>PIN</label>
    <input
      type="text"
      id={pinId}
      class="pair-pin"
      inputmode="numeric"
      autocomplete="off"
      maxlength={PIN_LENGTH}
      readonly={sending}
      aria-invalid={wrongPin && (pin === '')}
      aria-describedby="{pinId}-hint{error ? ' ' + pinId + '-error' : ''}"
      bind:this={pinInput}
      bind:value={pin}
    />
    <div class="pair-actions">
      <button class="primary" type="submit" disabled={sending || !isPin(pin)}>Approve</button>
      <button type="button" disabled={sending} onclick={() => void send('reject')}>Reject</button>
    </div>
  </div>
  {#if error}
    <p class="pair-error" id="{pinId}-error" role="alert">{error}</p>
  {/if}
</form>
