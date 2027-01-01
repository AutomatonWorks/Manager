<script lang="ts">
  /* The share / import popup (Ultra's #jsonModal): a JSON text box with one action. Read-only for Share (the
     action copies it), editable for Import (the action parses it and the caller reports what is wrong, which shows
     until the text is edited). */
  import CopyButton from '../../controls/CopyButton.svelte';
  import Modal from '../../modal/Modal.svelte';
  import { shake } from '../../../lib/motion/feedback';

  interface Props {
    title: string;
    gameLabel: string;
    value: string;
    readonly: boolean;
    actionLabel: string;
    /** a returned string is the error shown under the box; "" closes nothing by itself */
    onaction: (text: string) => Promise<string> | string;
    onclose: () => void;
  }

  let { title, gameLabel, value, readonly, actionLabel, onaction, onclose }: Props = $props();

  // the box starts on what the popup opened with and is the user's from then on
  // svelte-ignore state_referenced_locally
  let text = $state(value);
  let error = $state('');
  let box: HTMLTextAreaElement;
  const invalid = $derived(!readonly && (error !== ''));

  async function run(): Promise<boolean> {
    error = await onaction(text);
    return error === '';
  }

  async function submit(): Promise<void> {
    if (!(await run())) {
      box.focus();
      shake(box);
    }
  }
</script>

<Modal id="jsonModal" titleId="jsonModalTitle" {onclose}>
  {#snippet head()}
    <h2 id="jsonModalTitle">{title}</h2>
    <span class="spacer"></span>
    <span class="json-game">{gameLabel}</span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <textarea id="jsonModalText" aria-label={title} aria-invalid={invalid} aria-describedby={(error === '') ? undefined : 'jsonModalError'} spellcheck="false"
      placeholder={readonly ? undefined : 'Paste event JSON here'} {readonly} bind:this={box} bind:value={text} oninput={() => (error = '')}></textarea>
    {#if error !== ''}
      <p id="jsonModalError" class="rem-error" role="alert">{error}</p>
    {/if}
  </div>
  {#snippet foot()}
    <button onclick={onclose}>{readonly ? 'Close' : 'Cancel'}</button>
    {#if readonly}
      <CopyButton label={actionLabel} oncopy={run} />
    {:else}
      <button class="primary" disabled={text.trim() === ''} onclick={() => void submit()}>{actionLabel}</button>
    {/if}
  {/snippet}
</Modal>
