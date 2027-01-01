<script lang="ts">
  /* "Close which game?" / "Start which automaton?" (Ultra's pick dialog): one row per choice, and pressing one is
     the confirmation; Cancel, Escape or the backdrop answer null. */
  import Modal from './Modal.svelte';
  import { closePick, type PickRequest } from '../../lib/dialogs/dialogs.svelte';

  let { request }: { request: PickRequest } = $props();
</script>

<Modal id="pickModal" titleId="pickTitle" layer={60} onclose={() => closePick(null)}>
  {#snippet head()}
    <h2 id="pickTitle">{request.title}</h2>
    <span class="spacer"></span>
    <span class="sub modal-host" title={request.host}>{request.host}</span>
    <button class="icon quiet" aria-label="Close" onclick={() => closePick(null)}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <div class="pick-list">
      {#each request.options as option (option.value)}
        <button onclick={() => closePick(option.value)}>
          <span class="pick-name">{option.label}</span>
          <span class="pick-action" class:danger={option.danger}>{option.action}</span>
        </button>
      {/each}
    </div>
    <div class="confirm-buttons">
      <button onclick={() => closePick(null)}>Cancel</button>
    </div>
  </div>
</Modal>
