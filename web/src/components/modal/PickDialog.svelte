<script lang="ts">
  /* "Close which game?" / "Start which automaton?" (Ultra's pick dialog): one button per choice, and pressing one is
     the confirmation; Cancel, Escape or the backdrop answer null. */
  import Modal from './Modal.svelte';
  import { closePick, type PickRequest } from '../../lib/dialogs/dialogs.svelte';

  let { request }: { request: PickRequest } = $props();
</script>

<Modal id="pickModal" titleId="pickTitle" layer={60} onclose={() => closePick(null)}>
  {#snippet head()}
    <h2 id="pickTitle">{request.title}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={() => closePick(null)}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <p class="sub pick-desc">{request.desc}</p>
    <div class="pick-list">
      {#each request.options as option (option.value)}
        <button onclick={() => closePick(option.value)}>{option.label}</button>
      {/each}
    </div>
    <div class="confirm-buttons">
      <button class="quiet" onclick={() => closePick(null)}>Cancel</button>
    </div>
  </div>
</Modal>
