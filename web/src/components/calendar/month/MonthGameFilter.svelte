<script lang="ts">
  /* The month view's filter by game, in its head. Left out with fewer than two games: nothing to filter. */
  import type { MonthFilter } from '../../../lib/calendar/month/calendarMonth';
  import type { GameInfo, GameKey } from '../../../lib/calendar/calendarTypes';

  interface Props {
    games: GameInfo[];
    filter: MonthFilter;
  }

  let { games, filter = $bindable() }: Props = $props();

  function pickGame(game: GameKey | ''): void {
    filter = { ...filter, game };
  }
</script>

{#if games.length >= 2}
  <div class="cal-filter" role="group" aria-label="Filter by game">
    <button type="button" class="cal-filter-btn" aria-pressed={filter.game === ''} onclick={() => pickGame('')}>All games</button>
    {#each games as game (game.key)}
      <button type="button" class="cal-filter-btn g-{game.key}" aria-pressed={filter.game === game.key} onclick={() => pickGame(game.key)}
        >{game.shortLabel}</button
      >
    {/each}
  </div>
{/if}
