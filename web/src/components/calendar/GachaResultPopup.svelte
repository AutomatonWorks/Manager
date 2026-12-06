<script lang="ts">
  /* The pull history export's result (Ultra's wide #jsonModal): the import URL, Copy link, and Copy and open for each
     pull tracker in the header links. The clipboard only exists on a secure page (HTTPS or localhost): on plain HTTP
     those buttons are left out, and selecting the text still works. */
  import Modal from '../modal/Modal.svelte';
  import { errorText } from '../../lib/api';
  import { showMessage, toast } from '../../lib/dialogs.svelte';
  import { gachaResult, type GachaResult } from '../../lib/gachaExport.svelte';
  import { pullTrackers } from '../../lib/linkDisplay';
  import { headerLinks } from '../../lib/links.svelte';

  let { result }: { result: GachaResult } = $props();

  const trackers = $derived(pullTrackers(headerLinks.links, result.game));
  const canCopy = window.isSecureContext;

  function close(): void {
    gachaResult.current = null;
  }

  async function copy(): Promise<void> {
    try {
      await navigator.clipboard.writeText(result.url);
      toast('link copied');
    } catch (error) {
      await showMessage("Couldn't copy", errorText(error));
    }
  }

  function copyAndOpen(url: string): void {
    void copy();
    window.open(url, '_blank', 'noopener');
  }
</script>

{#snippet actions()}
  {#each trackers as tracker (tracker.name)}
    <button class="primary" onclick={() => copyAndOpen(tracker.url)}>Copy and open {tracker.name}</button>
  {/each}
  <button class="primary" onclick={() => void copy()}>Copy link</button>
{/snippet}

<!-- no clipboard, no buttons: an empty footer bar would be all there is -->
<Modal id="gachaModal" titleId="gachaModalTitle" onclose={close} foot={canCopy ? actions : undefined}>
  {#snippet head()}
    <h2 id="gachaModalTitle">{result.title}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={close}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <textarea aria-label={result.title} spellcheck="false" readonly value={result.url}></textarea>
  </div>
</Modal>
