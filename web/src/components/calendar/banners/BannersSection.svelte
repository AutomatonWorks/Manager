<script lang="ts">
  /* Current Banners (Ultra's #bannersSection): one card per game from Ennead's banners, up to three across. */
  import BannerCard from './BannerCard.svelte';
  import SkeletonCards from '../../ui/loading/SkeletonCards.svelte';
  import { calendar } from '../../../lib/calendar/calendar.svelte';

  const MAX_ACROSS = 3;
</script>

<section id="bannersSection">
  <div class="section-head"><h2>Current Banners</h2></div>
  <div id="banners" style:--bcols={Math.min(Math.max(calendar.payload?.games.length ?? MAX_ACROSS, 1), MAX_ACROSS)}>
    {#if calendar.payload !== null}
      {#each calendar.payload.games as game (game.key)}
        <BannerCard game={game.key} label={game.label} banners={calendar.payload.banners[game.key] ?? null} />
      {/each}
    {:else if !calendar.loaded}
      <SkeletonCards count={MAX_ACROSS} lines={4} />
    {/if}
  </div>
</section>
