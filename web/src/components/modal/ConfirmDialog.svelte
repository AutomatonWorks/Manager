<script lang="ts">
  /* The shared confirm / error dialog: Cancel + OK for a question, a lone OK for a message. */
  import Modal from './Modal.svelte';
  import { closeDialog, type DialogRequest } from '../../lib/dialogs.svelte';

  let { request }: { request: DialogRequest } = $props();
</script>

<Modal id="confirmModal" titleId="confirmTitle" layer={60} onclose={() => closeDialog(false)}>
  {#snippet head()}
    <h2 id="confirmTitle">{request.title}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={() => closeDialog(false)}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <p class="confirm-desc">{request.desc}</p>
    <div class="confirm-buttons">
      {#if request.cancelLabel !== null}
        <button class="quiet" onclick={() => closeDialog(false)}>{request.cancelLabel}</button>
      {/if}
      <button class="primary" onclick={() => closeDialog(true)}>{request.okLabel}</button>
    </div>
  </div>
</Modal>
