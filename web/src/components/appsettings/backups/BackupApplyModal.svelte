<script lang="ts">
  /* Restore or clear (Ultra's restore / clear flow): choose the sections, see the dry run's report, then apply.
     Clearing asks for "yes" typed out, as Ultra did. Either reloads the page once applied, which also drops any
     unsaved Settings edits. */
  import Modal from '../../modal/Modal.svelte';
  import { errorText } from '../../../lib/api';
  import { clearSections, restoreBackup, sectionLabel, sectionSummary, SECTION_KEYS, SECTIONS, type ApplyResult } from '../../../lib/settings/backupsApi';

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
  const title = $derived(preview === null
    ? (isClear ? 'Choose sections to clear' : 'Choose sections to restore')
    : (isClear ? 'Clear selected data?' : 'Restore selected sections?'));

  function selectAll(selected: boolean): void {
    for (const [key] of available) {
      chosen[key] = selected;
    }
  }

  function back(): void {
    preview = null;
    typed = '';
    error = '';
  }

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
      typed = '';
      await run(false);
      location.reload();
    });
  }
</script>

<Modal id="backupApplyModal" titleId="backupApplyTitle" {onclose}>
  {#snippet head()}
    <h2 id="backupApplyTitle">{title}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    {#if preview === null}
      <div class="bulk">
        <strong role="status">{sections.length} of {available.length} selected</strong>
        <button disabled={busy || sections.length === available.length} onclick={() => selectAll(true)}>Select all</button>
        <button disabled={busy || !sections.length} onclick={() => selectAll(false)}>Deselect all</button>
      </div>
      {#each available as [key, label] (key)}
        <label class="section-row" data-section={key}>
          <span>{label}</span>
          <span class="switch"><input type="checkbox" disabled={busy} bind:checked={chosen[key]} /><span class="track"></span></span>
        </label>
      {/each}
    {:else}
      <dl data-testid="backup-preview">
        {#each Object.entries(preview.counts) as [key, counts] (key)}
          <div class="section-row" data-section={key}>
            <dt>{sectionLabel(key)}</dt>
            <dd>{sectionSummary(key, counts, isClear)}</dd>
          </div>
        {/each}
      </dl>
      {#each preview.warnings as warning, index (index)}
        <p class="warning">{warning}</p>
      {/each}
      <p class="warning">{isClear ? 'Clearing is permanent.' : 'Selected sections will be replaced.'} Unsaved settings will be lost.</p>
      {#if isClear}
        <label>Type <strong>yes</strong> to confirm
          <input type="text" disabled={busy} autocomplete="off" bind:value={typed} />
        </label>
      {/if}
    {/if}
    <p class="rem-error" role="alert">{error}</p>
  </div>
  {#snippet foot()}
    {#if preview !== null}
      <button class="back" disabled={busy} onclick={back}>Back</button>
    {/if}
    <button onclick={onclose}>Cancel</button>
    {#if preview === null}
      <button class="primary" disabled={busy || (sections.length === 0)} onclick={() => void showPreview()}>Preview</button>
    {:else}
      <button class={isClear ? 'danger-solid' : 'primary'} disabled={!canApply} onclick={() => void apply()}>{isClear ? 'Clear selected' : 'Restore'}</button>
    {/if}
  {/snippet}
</Modal>

<style>
  .bulk, .section-row {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .bulk {
    flex-wrap: wrap;
    margin-bottom: 6px;
  }

  .bulk strong, .back {
    margin-right: auto;
  }

  .section-row {
    justify-content: space-between;
    padding: 10px 0;
    border-bottom: 1px solid var(--line);
  }

  label.section-row {
    cursor: pointer;
  }

  dl, dd {
    margin: 0;
  }

  dd, .bulk strong {
    color: var(--heading);
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }

  dd {
    text-align: right;
    max-width: 52%;
  }

  .warning {
    color: var(--warn);
    overflow-wrap: anywhere;
    margin: 12px 0;
  }

  @media (max-width: 440px) {
    .bulk strong {
      flex-basis: 100%;
    }
  }

  input[type='text'] {
    display: block;
    margin-top: 6px;
    width: 100%;
  }
</style>
