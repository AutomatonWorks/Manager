<script lang="ts">
  /* The pull history export's result (Ultra's wide #jsonModal): the import URL, then Copy and open for each pull
     tracker in the header links and Copy link, on one row inside the body as Ultra's .json-foot has them. The
     clipboard only exists on a secure page (HTTPS or localhost): on plain HTTP those buttons are left out, and
     selecting the text still works. Add tracker opens the link editor set to Pull tracker; a tracker added there gets
     its button here at once. */
  import { onMount } from 'svelte';
  import CopyButton from '../../controls/CopyButton.svelte';
  import LinkEditorModal from '../../links/LinkEditorModal.svelte';
  import Modal from '../../modal/Modal.svelte';
  import { errorText } from '../../../lib/api';
  import { showMessage } from '../../../lib/dialogs/dialogs.svelte';
  import { gachaResult, type GachaResult } from '../../../lib/gacha/gachaExport.svelte';
  import { pullTrackers } from '../../../lib/links/linkDisplay';
  import { addLinkNow, headerLinks } from '../../../lib/links/links.svelte';

  let { result }: { result: GachaResult } = $props();

  // after the modal's own first-control focus, as Ultra focuses the text box once the popup shows
  const FOCUS_DELAY_MS = 50;

  const trackers = $derived(pullTrackers(headerLinks.links, result.game));
  const canCopy = window.isSecureContext;
  let box: HTMLTextAreaElement;
  let addingTracker = $state(false);

  onMount(() => {
    const timer = setTimeout(() => box.focus(), FOCUS_DELAY_MS);
    return () => clearTimeout(timer);
  });

  function close(): void {
    gachaResult.current = null;
  }

  async function copy(): Promise<boolean> {
    try {
      await navigator.clipboard.writeText(result.url);
    } catch (error) {
      await showMessage("Couldn't copy", errorText(error));
      return false;
    }
    return true;
  }

  function copyAndOpen(url: string): Promise<boolean> {
    const copied = copy();
    window.open(url, '_blank', 'noopener');
    return copied;
  }
</script>

<Modal id="gachaModal" titleId="gachaModalTitle" onclose={close}>
  {#snippet head()}
    <h2 id="gachaModalTitle">{result.title}</h2>
    <span class="spacer"></span>
    <button class="quiet" title="Add a pull tracker to the header links" onclick={() => (addingTracker = true)}>Add tracker</button>
    <button class="icon quiet" aria-label="Close" onclick={close}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <textarea aria-label={result.title} spellcheck="false" readonly value={result.url} bind:this={box}></textarea>
    {#if canCopy}
      <div class="json-foot">
        {#each trackers as tracker (tracker.name)}
          <CopyButton label="Copy and open {tracker.name}" oncopy={() => copyAndOpen(tracker.url)} />
        {/each}
        <CopyButton label="Copy link" oncopy={copy} />
      </div>
    {/if}
  </div>
</Modal>

{#if addingTracker}
  <LinkEditorModal link={null} types={headerLinks.types} defaultType="pull_tracker" onsave={addLinkNow} onclose={() => (addingTracker = false)} />
{/if}
