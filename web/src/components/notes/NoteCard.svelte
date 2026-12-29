<script lang="ts">
  /* One account's card for one game in Game notes (Ultra's noteCard): the title with the account's tag and a
     per-card "as of" marker, the in-game header, and beside both the card's game links (NoteCardLinks), then the lines. An error replaces the lines; a snapshot too old to
     trust shows a spinner instead of numbers nobody should act on. The right edge is the width grip
     (lib/noteWidthDrag.ts), keyed by the card's key; the title drags the card to another place (lib/noteCardDrag.ts). */
  import GripDots from './GripDots.svelte';
  import NoteCardLinks from './NoteCardLinks.svelte';
  import NoteLine from './NoteLine.svelte';
  import { startCardDrag } from '../../lib/notes/layout/noteCardDrag';
  import type { NoteCard } from '../../lib/notes/notesTypes';

  interface Props {
    card: NoteCard;
    /** the snapshot is too old to show its numbers */
    stale: boolean;
    /** the card's width as a share of the notes' width, once the grips have set one */
    share: number | null;
    /** a card with a neighbour to its right on its line has a width grip between them */
    grip: boolean;
    ongrip: (event: PointerEvent) => void;
    /** the card was dragged by its title and dropped on the card with `targetKey` */
    ondrop: (targetKey: string) => void;
    /** the element holding every note card */
    box: HTMLElement;
  }

  let { card, stale, share, grip, ongrip, ondrop, box }: Props = $props();
  let cardEl: HTMLDivElement;
</script>

<div class="card" data-testid="note-card" data-key={card.key} data-game={card.game} style:--note-share={share} bind:this={cardEl}>
  <div class="note-head">
    <div class="note-head-text">
      <h3 class="note-drag" title="Drag to reorder" onpointerdown={(event) => startCardDrag(event, event.currentTarget, cardEl, box, ondrop)}>
        <span class="note-title">{card.label || card.game}</span>
        <span class="note-account" data-testid="note-account">{card.accountName}</span>
        {#if card.stale}<span class="meta">as of {card.stale}</span>{/if}
      </h3>
      {#if card.header}<div class="sub">{card.header}</div>{/if}
    </div>
    <NoteCardLinks game={card.game} />
  </div>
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
    <div class="note-grip" data-testid="note-grip" role="presentation" onpointerdown={ongrip}><GripDots /></div>
  {/if}
</div>
