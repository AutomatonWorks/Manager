<script lang="ts">
  /* Game notes > Manage (Ultra's #linesModal): Cards per row (applied as you pick, saved with Save, put back when
     the modal closes without it), Reset layout, and a switch per note line. Nothing but the column preview
     reaches the server until Save is pressed. */
  import { onMount } from 'svelte';
  import LineGroup from './LineGroup.svelte';
  import Modal from '../modal/Modal.svelte';
  import { errorText } from '../../lib/api';
  import { calendar } from '../../lib/calendar.svelte';
  import { toast } from '../../lib/dialogs.svelte';
  import { resetNoteWidths } from '../../lib/noteLayouts.svelte';
  import { fetchHiddenLines, saveNotesColumns, setHiddenLine } from '../../lib/notesApi';
  import { MAX_COLUMNS, MIN_COLUMNS, sortByOrder, withToggle } from '../../lib/notesLines';
  import { loadNotesColumns, notes, reloadNotesAfterAction } from '../../lib/notes.svelte';
  import type { HiddenLineChange, HiddenLines } from '../../lib/notesTypes';
  import { resetRowHeights } from '../../lib/rowSize';
  import { fetchThresholds, saveThresholds, type ThresholdData } from '../../lib/thresholdsApi';

  let { onclose }: { onclose: () => void } = $props();

  const COLUMN_CHOICES = Array.from({ length: (MAX_COLUMNS - MIN_COLUMNS) + 1 }, (_, index) => MIN_COLUMNS + index);

  let lines = $state<HiddenLines | null>(null);
  let thresholds = $state<ThresholdData | null>(null);
  let loadError = $state('');
  let pendingToggles = $state<HiddenLineChange[]>([]);
  let pendingBossTarget = $state<number | null>(null);
  let pendingColumns = $state<number | null>(null);
  let saving = $state(false);

  const games = $derived(
    sortByOrder(Object.keys(lines?.labels ?? {}), calendar.payload?.games.map((game) => game.key) ?? [], (key) => key),
  );

  onMount(() => {
    void loadNotesColumns();
    fetchHiddenLines()
      .then((data) => {
        lines = data;
      })
      .catch((failure: unknown) => {
        loadError = errorText(failure);
      });
    // the weekly boss target lives in the alert thresholds; without them that row is simply not offered
    fetchThresholds()
      .then((table) => {
        thresholds = table;
      })
      .catch(() => {
        // no thresholds: no boss row
      });
  });

  function bossTargetOf(game: string): number | null {
    if ((game !== 'genshin') || (thresholds === null)) {
      return null;
    }
    const target = thresholds.thresholds.genshin?.weekly_boss?.target;
    return (typeof target === 'number') ? target : 3;
  }

  function pickColumns(columns: number): void {
    pendingColumns = columns;
    notes.columns = columns;
  }

  // the column preview is live; an abandoned edit has to snap back
  function close(): void {
    if (pendingColumns !== null) {
      pendingColumns = null;
      void loadNotesColumns();
    }
    onclose();
  }

  function resetLayout(): void {
    resetNoteWidths();
    resetRowHeights();
    toast('layout reset');
  }

  async function writeThresholds(target: number): Promise<void> {
    if (thresholds === null) {
      return;
    }
    const table = $state.snapshot(thresholds.thresholds);
    const boss = table.genshin?.weekly_boss;
    if (boss !== undefined) {
      boss.target = target;
    }
    await saveThresholds(table);
  }

  async function save(): Promise<void> {
    saving = true;
    try {
      for (const change of pendingToggles) {
        await setHiddenLine(change);
      }
      if (pendingColumns !== null) {
        await saveNotesColumns(pendingColumns);
        pendingColumns = null;
      }
      if (pendingBossTarget !== null) {
        await writeThresholds(pendingBossTarget);
      }
    } catch (failure) {
      toast(`failed: ${errorText(failure)}`);
      saving = false;
      return;
    }
    toast('saved');
    close();
    void reloadNotesAfterAction();
  }
</script>

<Modal id="linesModal" titleId="linesTitle" onclose={close}>
  {#snippet head()}
    <h2 id="linesTitle">Note lines</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={close}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <div class="settings-row">
      <div>
        <div>Cards per row</div>
        <div class="desc">How many game cards sit side by side. Narrow screens use fewer.</div>
      </div>
      <div class="seg">
        {#each COLUMN_CHOICES as columns (columns)}
          <button type="button" class="seg-btn" class:active={notes.columns === columns} onclick={() => pickColumns(columns)}>{columns}</button>
        {/each}
      </div>
    </div>
    <div class="settings-row">
      <div>
        <div>Layout</div>
        <div class="desc">Card widths and row heights dragged on this device.</div>
      </div>
      <button type="button" onclick={resetLayout}>Reset layout</button>
    </div>
    <p class="sub hidden-note">Hidden lines disappear from the dashboard and never trigger push notifications.</p>
    <div>
      {#if lines === null}
        <div class="empty">{loadError || 'Loading...'}</div>
      {:else if games.length === 0}
        <div class="empty">No note data yet. Refresh notes first.</div>
      {:else}
        {#each games as game (game)}
          <LineGroup
            gameKey={game}
            title={lines.gameLabels[game] ?? game}
            labels={lines.labels[game] ?? []}
            hidden={lines.hidden[game] ?? []}
            bossTarget={bossTargetOf(game)}
            ontoggle={(label, hidden) => (pendingToggles = withToggle(pendingToggles, { game, label, hidden }))}
            onboss={(target) => (pendingBossTarget = target)}
          />
        {/each}
      {/if}
    </div>
  </div>
  {#snippet foot()}
    <button class="primary" disabled={saving} onclick={() => void save()}>Save</button>
  {/snippet}
</Modal>

<style>
  .hidden-note {
    margin: 12px 0 6px;
  }

  .seg {
    margin: 0;
  }
</style>
