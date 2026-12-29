<script lang="ts">
  /* Game notes (Ultra's #notesSection): one HoYoLAB card per shown account and game, the snapshot's age, the
     Account filter (only with cards from more than one account; on its own line below the two-column breakpoint),
     Manage (which cards and lines show, cards per row) and Refresh. "Cards per row" is a maximum, never more
     columns than cards. Each card with a neighbour to its right has a width grip between them; the first drag freezes every
     card's width as a share of the notes' width, one set per column count, kept on this device. */
  import { MediaQuery } from 'svelte/reactivity';
  import Dropdown from '../controls/Dropdown.svelte';
  import Icon from '../icons/Icon.svelte';
  import NotesManageModal from './NotesManageModal.svelte';
  import NoteCard from './NoteCard.svelte';
  import RowGrip from './RowGrip.svelte';
  import SkeletonCards from '../ui/loading/SkeletonCards.svelte';
  import { calendar } from '../../lib/calendar/calendar.svelte';
  import { DESKTOP } from '../../lib/mobile/desktopQuery';
  import { accountOptions, effectiveAccount, filterCards, hasSeveralAccounts } from '../../lib/notes/noteAccounts';
  import { noteLayouts } from '../../lib/notes/layout/noteLayouts.svelte';
  import { beginWidthDrag } from '../../lib/notes/layout/noteWidthDrag';
  import { notes, refreshNow, reorderNotes, setNotesAccount } from '../../lib/notes/notes.svelte';
  import { agoLabel, chunkRows, isStale, notesCols } from '../../lib/notes/notesLines';
  import type { NoteCard as NoteCardData } from '../../lib/notes/notesTypes';

  let manageOpen = $state(false);
  // state: the cards get it as a prop
  let notesBox = $state<HTMLDivElement>() as HTMLDivElement;
  const desktop = new MediaQuery(DESKTOP);

  const allCards = $derived(notes.payload?.cards ?? []);
  const filtering = $derived((calendar.payload?.multiAccount === true) && hasSeveralAccounts(allCards));
  const account = $derived(filtering ? effectiveAccount(allCards, notes.account) : '');
  const cards = $derived(filterCards(allCards, account));
  const loading = $derived((notes.payload === null) && !notes.loaded);
  const cols = $derived(notesCols(notes.columns, loading ? notes.columns : cards.length));
  const layout = $derived(noteLayouts[cols] ?? null);
  const stale = $derived(isStale(notes.payload?.ageSeconds ?? null));
  // flat cards for the grid until a layout exists, rows of `cols` cards once it does
  const rows = $derived(chunkRows(cards, cols));

  function shareOf(key: string): number | null {
    return (layout === null) ? null : (layout[key]?.share ?? (1 / cols));
  }
</script>

{#snippet accountFilter(wide: boolean)}
  <Dropdown multipleAccounts label="Account" options={accountOptions(allCards)} value={account} onchange={setNotesAccount} {wide} />
{/snippet}

<section id="notesSection">
  <div class="section-head">
    <h2>Game notes</h2>
    <span class="section-age" data-testid="notes-age">{allCards.length ? agoLabel(notes.payload?.ageSeconds ?? null) : ''}</span>
    <span class="spacer"></span>
    {#if filtering && desktop.current}
      {@render accountFilter(false)}
    {/if}
    <button title="Choose which cards and trackers show" data-tour="notes-manage" onclick={() => (manageOpen = true)}>Manage</button>
    <button class="btn-refresh" class:busy={notes.refreshing} onclick={() => void refreshNow()}><Icon glyph="refresh" size="15px" /> Refresh</button>
  </div>
  {#if filtering && !desktop.current}
    <div class="notes-account-line">{@render accountFilter(true)}</div>
  {/if}
  <div id="notes" data-cols={cols} bind:this={notesBox}>
    {#snippet card(note: NoteCardData, grip: boolean)}
      <NoteCard card={note} box={notesBox} {stale} share={shareOf(note.key)} {grip} ongrip={(event) => beginWidthDrag(event, notesBox, cols, note.key)} ondrop={(target) => void reorderNotes(note.key, target, cards.map((each) => each.key))} />
    {/snippet}
    {#if notes.payload === null}
      {#if notes.loaded}
        <div class="empty notes-empty">Couldn't load the notes: {notes.error}</div>
      {:else}
        <SkeletonCards count={notes.columns} lines={6} />
      {/if}
    {:else if cards.length === 0}
      <div class="empty notes-empty">
        {#if allCards.length > 0}
          <span class="notes-empty-text">Select an account to see game notes.</span>
        {:else if notes.payload.accounts}
          <div class="spinner"></div><span class="notes-empty-text">No game notes yet.</span>
        {:else}
          <span class="notes-empty-text">No HoYoLAB account. Log in from the client.</span>
        {/if}
      </div>
    {:else if layout === null}
      {#each rows as row, rowIndex (rowIndex)}
        {#each row as note, index (note.key)}
          {@render card(note, index < (row.length - 1))}
        {/each}
      {/each}
    {:else}
      {#each rows as row, rowIndex (rowIndex)}
        <div class="note-row">
          {#each row as note, index (note.key)}
            {@render card(note, index < (row.length - 1))}
          {/each}
        </div>
      {/each}
    {/if}
  </div>
  <RowGrip row="top" />
</section>

{#if manageOpen}
  <NotesManageModal onclose={() => (manageOpen = false)} />
{/if}
