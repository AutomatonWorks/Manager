<script lang="ts">
  /* A game's own links as icons, each opening its page in one click (the name shows on hover). */
  import { iconSrc, type GameLink } from '../../lib/links/linkDisplay';
  import { headerLinks } from '../../lib/links/links.svelte';

  let { entries }: { entries: GameLink[] } = $props();
</script>

{#each entries as { link, url } (link.id)}
  <a class="game-link" href={url} target="_blank" rel="noopener" title={link.name} aria-label={link.name}
    style:--game-link-icon-size={`${headerLinks.style.noteSize}px`}
    ><img src={iconSrc(link) || undefined} alt="" referrerpolicy="no-referrer" /></a
  >
{/each}
