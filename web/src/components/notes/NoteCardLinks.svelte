<script lang="ts">
  /* A game notes card's own links, at the right end of its title: one icon per header link with a page for this
     game, opening it in one click (the name shows on hover). Not on a phone, where they stay in the drawer. */
  import { MediaQuery } from 'svelte/reactivity';
  import { gameLinksFor, iconSrc } from '../../lib/linkDisplay';
  import { headerLinks } from '../../lib/links.svelte';
  import { PHONE } from '../../lib/phoneNav.svelte';

  let { game }: { game: string } = $props();

  const phone = new MediaQuery(PHONE);
  const entries = $derived(gameLinksFor(headerLinks.links, game));
</script>

{#if !phone.current && (entries.length > 0)}
  <!-- the title drags the card: a press on a link must stay a click -->
  <span class="note-links" data-testid="note-links" role="presentation" onpointerdown={(event) => event.stopPropagation()}>
    {#each entries as { link, url } (link.id)}
      <a class="note-link" href={url} target="_blank" rel="noopener" title={link.name} aria-label={link.name}
        ><img src={iconSrc(link) || undefined} alt="" referrerpolicy="no-referrer" /></a
      >
    {/each}
  </span>
{/if}
