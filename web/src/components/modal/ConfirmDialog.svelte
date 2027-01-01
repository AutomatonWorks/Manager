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
    {#if request.desc !== ''}
      <p class="confirm-desc">{request.desc}</p>
    {/if}
    {#if request.notice}
      <p class="confirm-notice">{request.notice}</p>
    {/if}
    {#if request.targetMac}
      <p class="confirm-mac"><span>Target MAC</span><strong>{request.targetMac}</strong></p>
    {/if}
    {#if request.timing}
      <p class="confirm-timing"><span>{request.timing.label}</span><strong>{request.timing.time}</strong></p>
    {/if}
    <div class="confirm-buttons">
      {#if request.cancelLabel !== null}
        <button onclick={() => closeDialog(false)}>{request.cancelLabel}</button>
      {/if}
      {#if !request.busy}
        <button class={request.danger ? 'danger-solid' : 'primary'} onclick={() => closeDialog(true)}>{request.okLabel}</button>
      {/if}
    </div>
  </div>
</Modal>

<style>
  .confirm-notice,
  .confirm-mac,
  .confirm-timing {
    margin: 0;
    font-size: 15.5px;
  }

  .confirm-desc + .confirm-notice,
  .confirm-desc + .confirm-mac,
  .confirm-desc + .confirm-timing {
    margin-top: 12px;
  }

  .confirm-mac + .confirm-timing {
    margin-top: 6px;
  }

  .confirm-notice {
    color: var(--warn);
    overflow-wrap: anywhere;
  }

  .confirm-mac,
  .confirm-timing {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 16px;
  }

  .confirm-mac span,
  .confirm-timing span {
    color: var(--dim);
  }

  .confirm-mac strong,
  .confirm-timing strong {
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }

  .confirm-mac strong {
    font-family: ui-monospace, Consolas, monospace;
  }
</style>
