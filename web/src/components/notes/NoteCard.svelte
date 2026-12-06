<script lang="ts">
  /* One game's card in Game notes (Ultra's noteCard): the title with a per-game "as of" marker, the account
     header, then the lines. An error replaces the lines; a snapshot too old to trust shows a spinner instead of
     numbers nobody should act on. The right edge is the width grip (lib/noteWidthDrag.ts). */
  import GripDots from './GripDots.svelte';
  import NoteLine from './NoteLine.svelte';
  import type { NoteGame } from '../../lib/notesTypes';

  interface Props {
    game: NoteGame;
    /** the snapshot is too old to show its numbers */
    stale: boolean;
    /** the card's width as a share of the notes' width, once the grips have set one */
    share: number | null;
    /** a card with a neighbour on its line has a width grip */
    grip: boolean;
    /** the last card of its line, whose grip sits in the wider gap before the clients column */
    lineEnd: boolean;
    ongrip: (event: PointerEvent) => void;
  }

  let { game, stale, share, grip, lineEnd, ongrip }: Props = $props();
</script>

<div class="card" data-testid="note-card" data-game={game.key} style:--note-share={share}>
  <h3>
    <span class="note-title">{game.label || game.key}</span>
    {#if game.stale}<span class="meta">as of {game.stale}</span>{/if}
  </h3>
  {#if game.header}<div class="sub">{game.header}</div>{/if}
  <div class="note-body">
    {#if game.error}
      <NoteLine text={`unavailable: ${game.error}`} level="error" />
    {:else if stale}
      <div class="note-stale"><div class="spinner"></div><span class="notes-empty-text">Refreshing...</span></div>
    {:else}
      {#each game.lines as line, index (index)}
        <NoteLine text={line.text} level={line.level} />
      {/each}
    {/if}
  </div>
  {#if grip}
    <div class="note-grip" class:line-end={lineEnd} data-testid="note-grip" role="presentation" onpointerdown={ongrip}><GripDots /></div>
  {/if}
</div>
