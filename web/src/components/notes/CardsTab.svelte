<script lang="ts">
  /* Game notes > Manage > Cards: one switch per HoYoLAB account and game the clients allow, grouped by game. ON =
     the card shows; a hidden card is not fetched and sends no alerts. The arrows move a card within its game in
     the notes' card order (the one dragging the cards sets); hidden cards keep a place too. */
  import MoveButtons from '../controls/MoveButtons.svelte';
  import { inOrder } from '../../lib/clients/accountOrder';
  import { choiceDetail, shownNow } from '../../lib/notes/layout/noteCardChoices';
  import type { CardChange, CardChoiceGame } from '../../lib/notes/notesTypes';

  interface Props {
    games: CardChoiceGame[] | null;
    loadError: string;
    pending: CardChange[];
    /** every card key, in the order the notes show them */
    order: string[];
    ontoggle: (change: CardChange) => void;
    /** the card and its game's card keys in order, moved by delta (-1 up, 1 down) */
    onmove: (key: string, gameKeys: string[], delta: number) => void;
  }

  let { games, loadError, pending, order, ontoggle, onmove }: Props = $props();
</script>

{#if games === null}
  <div class="empty">{loadError || 'Loading...'}</div>
{:else if games.length === 0}
  <div class="empty">No HoYoLAB account. Log in from the client.</div>
{:else}
  {#each games as game (game.key)}
    {@const cards = inOrder(game.cards, order)}
    {@const keys = cards.map((card) => card.key)}
    <div class="line-group" data-testid="card-group" data-game={game.key}>
      <div class="line-group-head">{game.label}</div>
      <div class="line-group-body">
        {#each cards as choice, index (choice.key)}
          <div class="settings-row" data-key={choice.key}>
            <div class="card-choice">
              <div class="card-choice-name">{choice.accountName}</div>
              <div class="desc">{choiceDetail(choice)}</div>
            </div>
            <div class="card-choice-actions">
              <MoveButtons label={choice.accountName} first={index === 0} last={index === cards.length - 1} onmove={(delta) => onmove(choice.key, keys, delta)} />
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

  .card-choice-actions {
    display: flex;
    align-items: center;
    gap: 6px;
    flex: none;
  }

  .card-choice-name {
    font-weight: 600;
  }
</style>
