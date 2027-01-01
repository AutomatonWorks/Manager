<script lang="ts">
  /* Current Banners (Ultra's #bannersSection): one card per game with its running banners, or its
     next ones after the header's button, up to three across. */
  import BannerCard from './BannerCard.svelte';
  import SkeletonCards from '../../ui/loading/SkeletonCards.svelte';
  import { calendar } from '../../../lib/calendar/calendar.svelte';

  const MAX_ACROSS = 3;

  let upcoming = $state(false);
</script>

<section id="bannersSection">
  <div class="section-head">
    <h2>{upcoming ? 'Next Banners' : 'Current Banners'}</h2>
    <span class="spacer"></span>
    <button class="banner-toggle" disabled={calendar.payload === null} onclick={() => (upcoming = !upcoming)}>{upcoming ? 'Show current' : 'Show next'}</button>
  </div>
  <div id="banners" style:--bcols={Math.min(Math.max(calendar.payload?.games.length ?? MAX_ACROSS, 1), MAX_ACROSS)}>
    {#if calendar.payload !== null}
      {#each calendar.payload.games as game (game.key)}
        <BannerCard game={game.key} label={game.label} banners={calendar.payload.banners[game.key] ?? null} {upcoming} />
      {/each}
    {:else if !calendar.loaded}
      <SkeletonCards count={MAX_ACROSS} lines={4} />
    {/if}
  </div>
</section>
