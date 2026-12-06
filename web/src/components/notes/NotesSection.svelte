<script lang="ts">
  /* Game notes (Ultra's #notesSection): one HoYoLAB card per game, the snapshot's age, Manage (which lines show,
     cards per row) and Refresh. "Cards per row" is a maximum, never more columns than cards. Each card with a
     neighbour has a width grip on its right edge; the first drag freezes every card's width as a share of the
     notes' width, one set per column count, kept on this device. */
  import Icon from '../icons/Icon.svelte';
  import LinesModal from './LinesModal.svelte';
  import NoteCard from './NoteCard.svelte';
  import RowGrip from './RowGrip.svelte';
  import { noteLayouts } from '../../lib/noteLayouts.svelte';
  import { beginWidthDrag } from '../../lib/noteWidthDrag';
  import { notes, refreshNow } from '../../lib/notes.svelte';
  import { agoLabel, chunkRows, isStale, notesCols } from '../../lib/notesLines';
  import type { NoteGame } from '../../lib/notesTypes';

  let linesOpen = $state(false);
  let notesBox: HTMLDivElement;

  const games = $derived(notes.payload?.games ?? []);
  const cols = $derived(notesCols(notes.columns, games.length));
  const layout = $derived(noteLayouts[cols] ?? null);
  const stale = $derived(isStale(notes.payload?.ageSeconds ?? null));
  // flat cards for the grid until a layout exists, rows of `cols` cards once it does
  const rows = $derived(chunkRows(games, cols));

  function shareOf(key: string): number | null {
    return (layout === null) ? null : (layout[key]?.share ?? (1 / cols));
  }
</script>

<section id="notesSection">
  <div class="section-head">
    <h2>Game notes</h2>
    <span class="section-age" data-testid="notes-age">{games.length ? agoLabel(notes.payload?.ageSeconds ?? null) : ''}</span>
    <span class="spacer"></span>
    <button title="Show / hide individual note lines" onclick={() => (linesOpen = true)}>Manage</button>
    <button class="btn-refresh" class:busy={notes.refreshing} onclick={() => void refreshNow()}><Icon glyph="refresh" size="15px" /> Refresh</button>
  </div>
  <div id="notes" data-cols={cols} bind:this={notesBox}>
    {#snippet card(game: NoteGame, grip: boolean, lineEnd: boolean)}
      <NoteCard {game} {stale} share={shareOf(game.key)} {grip} {lineEnd} ongrip={(event) => beginWidthDrag(event, notesBox, cols, game.key)} />
    {/snippet}
    {#if notes.payload === null}
      {#if notes.loaded}
        <div class="empty notes-empty">Couldn't load the notes: {notes.error}</div>
      {/if}
    {:else if games.length === 0}
      <div class="empty notes-empty">
        {#if notes.payload.accounts}
          <div class="spinner"></div><span class="notes-empty-text">No game notes yet.</span>
        {:else}
          <span class="notes-empty-text">No HoYoLAB account. Log in from the client.</span>
        {/if}
      </div>
    {:else if layout === null}
      {#each rows as row, rowIndex (rowIndex)}
        {#each row as game, index (game.key)}
          {@render card(game, row.length > 1, index === (row.length - 1))}
        {/each}
      {/each}
    {:else}
      {#each rows as row, rowIndex (rowIndex)}
        <div class="note-row">
          {#each row as game, index (game.key)}
            {@render card(game, row.length > 1, index === (row.length - 1))}
          {/each}
        </div>
      {/each}
    {/if}
  </div>
  <RowGrip row="top" />
</section>

{#if linesOpen}
  <LinesModal onclose={() => (linesOpen = false)} />
{/if}
