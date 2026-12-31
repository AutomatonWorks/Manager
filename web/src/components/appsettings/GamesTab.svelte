<script lang="ts" module>
  import type { GameKey } from '../../lib/calendar/calendarTypes';

  export interface GameDraft {
    key: GameKey;
    label: string;
    enabled: boolean;
  }
</script>

<script lang="ts">
  /* Settings > Games (Ultra's Games tab): the three games in dashboard order, dragged by name or moved with up / down, and a switch each.
     Every game starts enabled; only the enabled ones show. Edits a draft the modal saves. */
  import DragGrip from '../controls/DragGrip.svelte';
  import DragName from '../controls/DragName.svelte';
  import MoveButtons from '../controls/MoveButtons.svelte';
  import { movedItem } from '../../lib/listOrder';

  let { games = $bindable() }: { games: GameDraft[] } = $props();

  function move(from: number, to: number): void {
    games = movedItem(games, from, to);
  }
</script>

<h3>Dashboard order</h3>
{#each games as game, index (game.key)}
  <div class="settings-row drag-row game-row" data-key={game.key} data-game={game.key}>
    <DragGrip onmove={move} />
    <div class:off={!game.enabled}><DragName name={game.label} onmove={move} /></div>
    <div class="game-row-actions">
      <MoveButtons label={game.label} first={index === 0} last={index === games.length - 1} onmove={(delta) => move(index, index + delta)} />
      <label class="switch"
        ><input type="checkbox" aria-label={`Enable ${game.label}`} bind:checked={game.enabled} /><span class="track"></span></label
      >
    </div>
  </div>
{/each}

<style>
  h3 {
    margin: 0;
    line-height: 1.3;
  }

  .game-row {
    --drag-dots-color: var(--dim);
    --drag-dots-opacity: 1;
  }

  .off {
    color: var(--dim);
  }

  .game-row-actions {
    display: flex;
    align-items: center;
    gap: 16px;
  }
</style>
