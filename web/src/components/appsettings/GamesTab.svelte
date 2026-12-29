<script lang="ts" module>
  import type { GameKey } from '../../lib/calendar/calendarTypes';

  export interface GameDraft {
    key: GameKey;
    label: string;
    enabled: boolean;
  }
</script>

<script lang="ts">
  /* Settings > Games (Ultra's Games tab): the three games in dashboard order with up / down, and a switch each.
     Every game starts enabled; only the enabled ones show. Edits a draft the modal saves. */
  import MoveButtons from '../controls/MoveButtons.svelte';

  let { games = $bindable() }: { games: GameDraft[] } = $props();

  function move(index: number, delta: number): void {
    const next = [...games];
    [next[index], next[index + delta]] = [next[index + delta], next[index]];
    games = next;
  }
</script>

<p class="sub settings-intro">
  Tracked games and the order they are displayed, from left to right.
</p>
{#each games as game, index (game.key)}
  <div class="settings-row" data-game={game.key}>
    <div>{game.label}</div>
    <div class="game-row-actions">
      <MoveButtons label={game.label} first={index === 0} last={index === games.length - 1} onmove={(delta) => move(index, delta)} />
      <label class="switch"
        ><input type="checkbox" aria-label={`Enable ${game.label}`} bind:checked={game.enabled} /><span class="track"></span></label
      >
    </div>
  </div>
{/each}

<style>
  .settings-intro {
    margin: 0 0 10px;
  }

  .game-row-actions {
    display: flex;
    align-items: center;
    gap: 6px;
  }
</style>
