<script lang="ts">
  /* The MAC that Wake-on-LAN uses instead of the one the PC reports, grouped as it is typed. Enter saves, and empty
     goes back to the PC's own. */
  import { onMount, untrack } from 'svelte';
  import Modal from './Modal.svelte';
  import { closeInput, macIncomplete, macTyped, type InputRequest } from '../../lib/dialogs/dialogs.svelte';

  let { request }: { request: InputRequest } = $props();

  // after the modal's own first-control focus, which would land on the close button
  const FOCUS_DELAY_MS = 50;

  let value = $state(untrack(() => macTyped(request.value)));
  let field: HTMLInputElement;

  const incomplete = $derived(macIncomplete(value));

  function save(): void {
    if (!incomplete) {
      closeInput(value);
    }
  }

  function usePcAddress(): void {
    value = '';
    field.focus();
  }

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
    <h2 id="inputTitle">Wake-on-LAN</h2>
    <span class="spacer"></span>
    <span class="sub modal-host" title={request.host}>{request.host}</span>
    <button class="icon quiet" aria-label="Close" onclick={() => closeInput(null)}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <div class="mac-heading">
      <label for="macOverride">MAC override</label>
      <span class="sub mac-current">
        {#if request.reported}
          {request.host}'s current MAC: <span class="mac-address">{request.reported}</span>
        {:else}
          {request.host} has not reported a MAC
        {/if}
      </span>
    </div>
    <input
      id="macOverride"
      type="text"
      class="mac-field"
      placeholder={request.reported}
      autocomplete="off"
      spellcheck="false"
      aria-invalid={incomplete}
      aria-describedby="macError"
      bind:value
      bind:this={field}
      oninput={() => (value = macTyped(value))}
      onkeydown={(event) => {
        if (event.key === 'Enter') {
          event.preventDefault();
          save();
        }
      }}
    />
    <p id="macError" class="mac-error" role="status">{incomplete ? 'Enter all 12 hexadecimal digits.' : ''}</p>
    <div class="confirm-buttons">
      <button class="use-pc" disabled={!request.reported || (value === '')} onclick={usePcAddress}>Use PC address</button>
      <div class="answers">
        <button onclick={() => closeInput(null)}>Cancel</button>
        <button class="primary" disabled={incomplete} onclick={save}>Save</button>
      </div>
    </div>
  </div>
</Modal>

<style>
  .mac-heading {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 2px 12px;
    margin-bottom: 8px;
  }

  .mac-heading label {
    color: var(--heading);
    font-weight: 600;
  }

  .mac-current {
    min-width: 0;
    margin: 0 0 0 auto;
    overflow-wrap: anywhere;
    text-align: right;
  }

  .mac-address {
    font-family: ui-monospace, Consolas, monospace;
    white-space: nowrap;
  }

  .mac-field {
    width: 100%;
    font-family: ui-monospace, Consolas, monospace;
    font-size: 16px;
  }

  /* its line stays reserved, so the buttons do not move while typing */
  .mac-error {
    min-height: 1.4em;
    margin: 6px 0 0;
    font-size: 13px;
    line-height: 1.4;
    color: var(--urgent);
  }

  .confirm-buttons {
    flex-wrap: wrap;
    margin-top: 8px;
  }

  .use-pc {
    margin-right: auto;
  }

  .answers {
    display: flex;
    gap: 8px;
  }
</style>
