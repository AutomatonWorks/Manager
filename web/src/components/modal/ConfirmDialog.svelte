<script lang="ts">
  /* The shared confirm / error dialog: Cancel + OK for a question, a lone OK for a message, and a spinner with no OK
     while something it reports is still under way (Wake PC). */
  import Modal from './Modal.svelte';
  import { closeDialog, type DialogRequest } from '../../lib/dialogs/dialogs.svelte';

  let { request }: { request: DialogRequest } = $props();
</script>

<Modal id="confirmModal" titleId="confirmTitle" layer={60} onclose={() => closeDialog(false)}>
  {#snippet head()}
    <h2 id="confirmTitle">{request.title}</h2>
    {#if request.busy}
      <span class="spinner" aria-hidden="true"></span>
    {/if}
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={() => closeDialog(false)}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <p class="confirm-desc">{request.desc}</p>
    <div class="confirm-buttons">
      {#if request.cancelLabel !== null}
        <button class="quiet" onclick={() => closeDialog(false)}>{request.cancelLabel}</button>
      {/if}
      {#if !request.busy}
        <button class={request.danger ? 'danger-solid' : 'primary'} onclick={() => closeDialog(true)}>{request.okLabel}</button>
      {/if}
    </div>
  </div>
</Modal>
