<script lang="ts">
  /* One account's card for one game in Game notes (Ultra's noteCard): the title with the account's tag and a
     per-card "as of" marker, the in-game header, then the lines. An error replaces the lines; a snapshot too old to
     trust shows a spinner instead of numbers nobody should act on. The right edge is the width grip
     (lib/noteWidthDrag.ts), keyed by the card's key. */
  import GripDots from './GripDots.svelte';
  import NoteLine from './NoteLine.svelte';
  import type { NoteCard } from '../../lib/notesTypes';

  interface Props {
    card: NoteCard;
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

  let { card, stale, share, grip, lineEnd, ongrip }: Props = $props();
</script>

<div class="card" data-testid="note-card" data-key={card.key} data-game={card.game} style:--note-share={share}>
  <h3>
    <span class="note-title">{card.label || card.game}</span>
    <span class="note-account" data-testid="note-account">{card.accountName}</span>
    {#if card.stale}<span class="meta">as of {card.stale}</span>{/if}
  </h3>
  {#if card.header}<div class="sub">{card.header}</div>{/if}
  <div class="note-body">
    {#if card.error}
      <NoteLine text={`unavailable: ${card.error}`} level="error" />
    {:else if stale}
      <div class="note-stale"><div class="spinner"></div><span class="notes-empty-text">Refreshing...</span></div>
    {:else}
      {#each card.lines as line, index (index)}
        <NoteLine text={line.text} level={line.level} />
      {/each}
    {/if}
  </div>
  {#if grip}
    <div class="note-grip" class:line-end={lineEnd} data-testid="note-grip" role="presentation" onpointerdown={ongrip}><GripDots /></div>
  {/if}
</div>
