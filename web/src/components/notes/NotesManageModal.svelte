<script lang="ts">
  /* Game notes > Manage (Ultra's #linesModal, with an accounts tab): Games & accounts (which account and game pairs
     get a card and which notify),
     Lines (a switch per note line, per game) and Layout (Cards per row, applied as you pick and put back when the
     modal closes without Save; Reset layout). Nothing but the column preview reaches the server until Save is
     pressed; a change of cards then asks for a poll, so the new set shows at once. That tab's arrows reorder the
     cards too, saved the same way as dragging them. */
  import { onMount } from 'svelte';
  import CardsTab from './CardsTab.svelte';
  import LineGroup from './LineGroup.svelte';
  import AnswerButton from '../controls/AnswerButton.svelte';
  import Modal from '../modal/Modal.svelte';
  import SkeletonRows from '../ui/loading/SkeletonRows.svelte';
  import { errorText } from '../../lib/api';
  import { slidingTabs } from '../../lib/motion/slidingTabs';
  import { calendar, reloadCalendar } from '../../lib/calendar/calendar.svelte';
  import { showMessage } from '../../lib/dialogs/dialogs.svelte';
  import { movedCard } from '../../lib/clients/accountOrder';
  import { withCardChange } from '../../lib/notes/layout/noteCardChoices';
  import { resetNoteWidths } from '../../lib/notes/layout/noteLayouts.svelte';
  import {
    fetchHiddenLines, fetchNoteCards, refreshNotes, saveNotesColumns, saveNotesOrder, setHiddenLine, setNoteCard,
  } from '../../lib/notes/notesApi';
  import { MAX_COLUMNS, MIN_COLUMNS, sortByOrder, withToggle } from '../../lib/notes/notesLines';
  import { loadNotesColumns, notes, reloadNotesAfterAction } from '../../lib/notes/notes.svelte';
  import type { CardChange, CardChoiceGame, HiddenLineChange, HiddenLines } from '../../lib/notes/notesTypes';
  import { resetRowHeights } from '../../lib/dashboard/rowSize';
  import { fetchThresholds, saveThresholds, type ThresholdData } from '../../lib/settings/thresholdsApi';

  let { onclose }: { onclose: () => void } = $props();

  type Tab = 'cards' | 'lines' | 'layout';
  const TABS: [Tab, string][] = [
    ['cards', 'Games & accounts'],
    ['lines', 'Trackers'],
    ['layout', 'Layout'],
  ];
  const COLUMN_CHOICES = Array.from({ length: (MAX_COLUMNS - MIN_COLUMNS) + 1 }, (_, index) => MIN_COLUMNS + index);

  let tab = $state<Tab>('cards');
  let cardGames = $state<CardChoiceGame[] | null>(null);
  let cardsError = $state('');
  let lines = $state<HiddenLines | null>(null);
  let thresholds = $state<ThresholdData | null>(null);
  let loadError = $state('');
  let pendingCards = $state<CardChange[]>([]);
  let cardOrder = $state<string[]>([]);
  let orderChanged = $state(false);
  let pendingToggles = $state<HiddenLineChange[]>([]);
  let pendingBossTarget = $state<number | null>(null);
  let pendingColumns = $state<number | null>(null);
  let saving = $state(false);

  const games = $derived(
    sortByOrder(Object.keys(lines?.labels ?? {}), calendar.payload?.games.map((game) => game.key) ?? [], (key) => key),
  );

  onMount(() => {
    void loadNotesColumns();
    fetchNoteCards()
      .then((data) => {
        cardGames = data.games;
        cardOrder = data.order;
      })
      .catch((failure: unknown) => {
        cardsError = errorText(failure);
      });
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

  async function resetLayout(): Promise<boolean> {
    resetNoteWidths();
    resetRowHeights();
    return true;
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

  function moveCard(gameKeys: string[], from: number, to: number): void {
    cardOrder = movedCard(cardOrder, gameKeys, from, to);
    orderChanged = true;
  }

  async function writeCards(): Promise<void> {
    if (orderChanged) {
      await saveNotesOrder(cardOrder);
      orderChanged = false;
    }
    for (const change of pendingCards) {
      await setNoteCard(change);
    }
    if (pendingCards.length > 0) {
      void reloadCalendar();
      await refreshNotes();
    }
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
      await writeCards();
    } catch (failure) {
      saving = false;
      await showMessage("Couldn't save", errorText(failure));
      return;
    }
    close();
    void reloadNotesAfterAction();
  }
</script>

<Modal id="linesModal" titleId="linesTitle" onclose={close}>
  {#snippet head()}
    <h2 id="linesTitle">Game notes</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={close}>&times;</button>
  {/snippet}
  <div class="tabs settings-tabs" role="tablist" {@attach slidingTabs}>
    {#each TABS as [key, label] (key)}
      <button type="button" class="tab-btn" class:active={tab === key} role="tab" aria-selected={tab === key} onclick={() => (tab = key)}>{label}</button>
    {/each}
  </div>
  <div class="modal-body">
    {#if tab === 'cards'}
      <CardsTab
        games={cardGames}
        loadError={cardsError}
        pending={pendingCards}
        order={cardOrder}
        ontoggle={(change) => (pendingCards = withCardChange(pendingCards, change))}
        onmove={moveCard}
      />
    {:else if tab === 'lines'}
      <p class="sub hidden-note">Hidden trackers disappear from the dashboard and never trigger push notifications.</p>
      {#if lines === null}
        {#if loadError}
          <div class="empty">{loadError}</div>
        {:else}
          <SkeletonRows rows={6} />
        {/if}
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
    {:else}
      <div class="settings-row">
        <div>
          <div>Cards per row</div>
          <div class="desc">How many cards sit side by side. Narrow screens use fewer.</div>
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
          <div class="desc">Every card width and row height dragged on this device.</div>
        </div>
        <AnswerButton label="Reset layout" answer="Layout reset" onpress={resetLayout} />
      </div>
    {/if}
  </div>
  {#snippet foot()}
    <button class="primary" disabled={saving} onclick={() => void save()}>Save</button>
  {/snippet}
</Modal>

<style>
  .hidden-note {
    margin: 0 0 10px;
  }

  .seg {
    margin: 0;
  }
</style>
