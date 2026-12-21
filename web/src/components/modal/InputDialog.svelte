<script lang="ts">
  /* One line of text to type (Ultra's askInput): Cancel or Save. Enter saves. The MAC variant groups hex as it is
     typed. */
  import { onMount, untrack } from 'svelte';
  import Modal from './Modal.svelte';
  import { closeInput, macTyped, type InputRequest } from '../../lib/dialogs/dialogs.svelte';

  let { request }: { request: InputRequest } = $props();

  // after the modal's own first-control focus, which would land on the close button
  const FOCUS_DELAY_MS = 50;

  let value = $state(untrack(() => request.value));
  let field: HTMLInputElement;

  onMount(() => {
    const timer = setTimeout(() => {
      field.focus();
      field.select();
    }, FOCUS_DELAY_MS);
    return () => clearTimeout(timer);
  });
</script>

<Modal id="inputModal" titleId="inputTitle" layer={60} onclose={() => closeInput(null)}>
  {#snippet head()}
    <h2 id="inputTitle">{request.title}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={() => closeInput(null)}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <p class="sub input-desc">{request.desc}</p>
    <input
      type="text"
      class="input-field"
      aria-label={request.title}
      bind:value
      bind:this={field}
      oninput={() => {
        if (request.mac) {
          value = macTyped(value);
        }
      }}
      onkeydown={(event) => {
        if (event.key === 'Enter') {
          event.preventDefault();
          closeInput(value);
        }
      }}
    />
    <div class="confirm-buttons">
      <button class="quiet" onclick={() => closeInput(null)}>Cancel</button>
      <button class="primary" onclick={() => closeInput(value)}>Save</button>
    </div>
  </div>
</Modal>
