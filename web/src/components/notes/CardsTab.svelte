<script lang="ts">
  /* Game notes > Manage > Cards: one switch per HoYoLAB account and game the clients allow, grouped by game. ON =
     the card shows; a hidden card is not fetched and sends no alerts. */
  import { choiceDetail, shownNow } from '../../lib/noteCardChoices';
  import type { CardChange, CardChoiceGame } from '../../lib/notesTypes';

  interface Props {
    games: CardChoiceGame[] | null;
    loadError: string;
    pending: CardChange[];
    ontoggle: (change: CardChange) => void;
  }

  let { games, loadError, pending, ontoggle }: Props = $props();
</script>

{#if games === null}
  <div class="empty">{loadError || 'Loading...'}</div>
{:else if games.length === 0}
  <div class="empty">No HoYoLAB account. Log in from the client.</div>
{:else}
  {#each games as game (game.key)}
    <div class="line-group" data-testid="card-group" data-game={game.key}>
      <div class="line-group-head">{game.label}</div>
      <div class="line-group-body">
        {#each game.cards as choice (choice.key)}
          <div class="settings-row" data-key={choice.key}>
            <div class="card-choice">
              <div class="card-choice-name">{choice.accountName}</div>
              <div class="desc">{choiceDetail(choice)}</div>
            </div>
            <label class="switch">
              <input
                type="checkbox"
                aria-label={`${game.label}: ${choice.accountName}`}
                checked={shownNow(choice, pending)}
                onchange={(event) => ontoggle({ key: choice.key, shown: event.currentTarget.checked })}
              />
              <span class="track"></span>
            </label>
          </div>
        {/each}
      </div>
    </div>
  {/each}
{/if}

<style>
  .card-choice {
    min-width: 0;
  }

  .card-choice-name {
    font-weight: 600;
  }
</style>
