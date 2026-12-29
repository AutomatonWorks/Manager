<script lang="ts">
  /* The share / import popup (Ultra's #jsonModal): a JSON text box with one action. Read-only for Share (the
     action copies it), editable for Import (the action parses it and the caller reports what is wrong). */
  import CopyButton from '../../controls/CopyButton.svelte';
  import Modal from '../../modal/Modal.svelte';

  interface Props {
    title: string;
    value: string;
    readonly: boolean;
    actionLabel: string;
    /** a returned string is the error shown under the box; "" closes nothing by itself */
    onaction: (text: string) => Promise<string> | string;
    onclose: () => void;
  }

  let { title, value, readonly, actionLabel, onaction, onclose }: Props = $props();

  // the box starts on what the popup opened with and is the user's from then on
  // svelte-ignore state_referenced_locally
  let text = $state(value);
  let error = $state('');

  async function run(): Promise<boolean> {
    error = await onaction(text);
    return error === '';
  }
</script>

<Modal id="jsonModal" titleId="jsonModalTitle" {onclose}>
  {#snippet head()}
    <h2 id="jsonModalTitle">{title}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <textarea id="jsonModalText" aria-label={title} spellcheck="false" {readonly} bind:value={text}></textarea>
    <p class="rem-error" role="alert">{error}</p>
  </div>
  {#snippet foot()}
    <button class="quiet" onclick={onclose}>Cancel</button>
    {#if readonly}
      <CopyButton label={actionLabel} oncopy={run} />
    {:else}
      <button class="primary" onclick={() => void run()}>{actionLabel}</button>
    {/if}
  {/snippet}
</Modal>
