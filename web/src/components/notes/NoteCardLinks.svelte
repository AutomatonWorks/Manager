<script lang="ts">
  /* A game notes card's own links, at the right end of its title: one icon per header link with a page for this
     game, opening it in one click (the name shows on hover). Not on a phone, where they stay in the drawer. */
  import { MediaQuery } from 'svelte/reactivity';
  import { gameLinksFor, iconSrc } from '../../lib/links/linkDisplay';
  import { headerLinks } from '../../lib/links/links.svelte';
  import { PHONE } from '../../lib/mobile/phoneNav.svelte';

  let { game }: { game: string } = $props();

  const phone = new MediaQuery(PHONE);
  const entries = $derived(gameLinksFor(headerLinks.links, game));

  /** Beside the title the strip sits at the right; wrapped under it (a narrow card) it centres. CSS cannot tell a
      wrapped flex item, so the strip compares its top with the text block's on every resize of the card head.
      Only margins change, which never moves the wrap point. */
  function centreWhenWrapped(strip: HTMLElement): () => void {
    const head = strip.parentElement;
    if (head === null) {
      return () => {};
    }
    const observer = new ResizeObserver(() => {
      const text = strip.previousElementSibling as HTMLElement | null;
      strip.classList.toggle('wrapped', (text !== null) && (strip.offsetTop > text.offsetTop + 1));
    });
    observer.observe(head);
    return () => observer.disconnect();
  }
</script>

{#if !phone.current && (entries.length > 0)}
  <!-- the title drags the card: a press on a link must stay a click -->
  <span class="note-links" data-testid="note-links" role="presentation" style:--note-link-icon-size={`${headerLinks.style.noteSize}px`}
    onpointerdown={(event) => event.stopPropagation()} {@attach centreWhenWrapped}>
    {#each entries as { link, url } (link.id)}
      <a class="note-link" href={url} target="_blank" rel="noopener" title={link.name} aria-label={link.name}
        ><img src={iconSrc(link) || undefined} alt="" referrerpolicy="no-referrer" /></a
      >
    {/each}
  </span>
{/if}
