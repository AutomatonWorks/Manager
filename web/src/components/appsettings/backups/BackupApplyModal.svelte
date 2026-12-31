<script lang="ts">
  /* Restore or clear (Ultra's restore / clear flow): choose the sections, see the dry run's report, then apply.
     Clearing asks for "yes" typed out, as Ultra did. Either reloads the page once applied, which also drops any
     unsaved Settings edits. */
  import Modal from '../../modal/Modal.svelte';
  import { errorText } from '../../../lib/api';
  import { clearSections, describeCounts, restoreBackup, SECTION_KEYS, SECTIONS, type ApplyResult } from '../../../lib/settings/backupsApi';

  interface Props {
    mode: 'restore' | 'clear';
    /** the bundle to restore; null when clearing */
    bundle: unknown;
    onclose: () => void;
  }

  let { mode, bundle, onclose }: Props = $props();

  let chosen = $state<Record<string, boolean>>(Object.fromEntries(SECTION_KEYS.map((key) => [key, true])));
  let preview = $state<ApplyResult | null>(null);
  let typed = $state('');
  let busy = $state(false);
  let error = $state('');

  const isClear = $derived(mode === 'clear');
  const available = $derived(SECTIONS.filter(([key]) => isClear || (key !== 'queuePresets')
    || ((bundle as { sections?: { queuePresets?: unknown } } | null)?.sections?.queuePresets != null)));
  const sections = $derived(available.map(([key]) => key).filter((key) => chosen[key]));
  const canApply = $derived((preview !== null) && !busy && (!isClear || (typed.trim().toLowerCase() === 'yes')));

  function run(dryRun: boolean): Promise<ApplyResult> {
    return isClear ? clearSections(sections, dryRun) : restoreBackup(bundle, sections, dryRun);
  }

  async function step(work: () => Promise<void>): Promise<void> {
    busy = true;
    error = '';
    try {
      await work();
    } catch (failure) {
      error = `${isClear ? 'Clear' : 'Restore'} failed: ${errorText(failure)}`;
    } finally {
      busy = false;
    }
  }

  function showPreview(): Promise<void> {
    return step(async () => {
      preview = await run(true);
    });
  }

  function apply(): Promise<void> {
    return step(async () => {
      await run(false);
      location.reload();
    });
  }
</script>

<Modal id="backupApplyModal" titleId="backupApplyTitle" {onclose}>
  {#snippet head()}
    <h2 id="backupApplyTitle">{isClear ? 'Delete everything?' : 'Restore this backup?'}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    {#if preview === null}
      {#each available as [key, label] (key)}
        <div class="settings-row" data-section={key}>
          <div>{label}</div>
          <label class="switch"><input type="checkbox" aria-label={label} disabled={busy} bind:checked={chosen[key]} /><span class="track"></span></label>
        </div>
      {/each}
    {:else}
      <p class="confirm-desc" data-testid="backup-preview">{describeCounts(preview)}</p>
      {#if isClear}
        <p class="sub type-yes">Type "yes" to permanently clear everything above. This also discards any unsaved Settings edits.</p>
        <input type="text" aria-label="Type yes to confirm" bind:value={typed} />
      {:else}
        <p class="sub type-yes">This replaces everything above and discards any unsaved Settings edits.</p>
      {/if}
    {/if}
    <p class="rem-error" role="alert">{error}</p>
  </div>
  {#snippet foot()}
    <button class="quiet" onclick={onclose}>Cancel</button>
    {#if preview === null}
      <button class="primary" disabled={busy || (sections.length === 0)} onclick={() => void showPreview()}>Preview</button>
    {:else}
      <button class={isClear ? 'danger-solid' : 'primary'} disabled={!canApply} onclick={() => void apply()}>{isClear ? 'Clear' : 'Restore'}</button>
    {/if}
  {/snippet}
</Modal>

<style>
  .type-yes {
    margin: 12px 0;
    white-space: pre-line;
  }

  input[type='text'] {
    width: 100%;
  }
</style>
