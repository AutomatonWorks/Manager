<script lang="ts">
  /* The month view's filters. part "games": one badge per game plus All, in the head (left out with fewer than
     two games, where there is nothing to filter). part "types": one badge per chip kind plus All, then the two
     on/off switches, End days and Projected, on their own row under the head. */
  import { KINDS, type ChipKind, type MonthFilter } from '../../../lib/calendar/month/calendarMonth';
  import type { GameInfo, GameKey } from '../../../lib/calendar/calendarTypes';

  interface Props {
    games: GameInfo[];
    filter: MonthFilter;
    showEnds: boolean;
    part: 'games' | 'types';
  }

  let { games, filter = $bindable(), showEnds = $bindable(), part }: Props = $props();

  function pickGame(game: GameKey | ''): void {
    filter = { ...filter, game };
  }

  function pickKind(kind: ChipKind | ''): void {
    filter = { ...filter, kind };
  }
</script>

{#if part === 'games'}
  {#if games.length >= 2}
    <div class="cal-filter" role="group" aria-label="Filter by game">
      <button type="button" class="cal-filter-btn" aria-pressed={filter.game === ''} onclick={() => pickGame('')}>All</button>
      {#each games as game (game.key)}
        <button type="button" class="cal-filter-btn g-{game.key}" aria-pressed={filter.game === game.key} onclick={() => pickGame(game.key)}
          >{game.shortLabel}</button
        >
      {/each}
    </div>
  {/if}
{:else}
  <div class="cal-types" role="group" aria-label="Filter by type">
    <button type="button" class="cal-filter-btn" aria-pressed={filter.kind === ''} onclick={() => pickKind('')}>All</button>
    {#each KINDS as [kind, label] (kind)}
      <button type="button" class="cal-filter-btn k-{kind}" aria-pressed={filter.kind === kind} onclick={() => pickKind(kind)}>{label}</button>
    {/each}
    <span class="cal-filter-sep"></span>
    <button type="button" class="cal-toggle t-ends" aria-pressed={showEnds} onclick={() => (showEnds = !showEnds)}>End days</button>
    <button
      type="button"
      class="cal-toggle t-proj"
      aria-pressed={filter.projected}
      onclick={() => (filter = { ...filter, projected: !filter.projected })}>Projected</button
    >
  </div>
{/if}
