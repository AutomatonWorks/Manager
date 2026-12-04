<script lang="ts">
  /* Current Banners (Ultra's #bannersSection): one card per game from Ennead's banners, up to three across. */
  import BannerCard from './BannerCard.svelte';
  import RowGrip from '../notes/RowGrip.svelte';
  import { calendar } from '../../lib/calendar.svelte';
</script>

<section id="bannersSection">
  <div class="section-head"><h2>Current Banners</h2></div>
  <div id="banners" style:--bcols={Math.min(Math.max(calendar.payload?.games.length ?? 1, 1), 3)}>
    {#if calendar.payload !== null}
      {#each calendar.payload.games as game (game.key)}
        <BannerCard label={game.label} banners={calendar.payload.banners[game.key] ?? null} />
      {/each}
    {/if}
  </div>
  <RowGrip row="banners" />
</section>
