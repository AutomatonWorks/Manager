<script lang="ts">
  /* Game notes > Manage > Games & accounts: this browser's notifications, then two switches per HoYoLAB account and
     game the clients allow, grouped by game: Show (the card, its events and reminders) and Notify (its alerts and
     event reminders as pushes). Each works without the other. In a game with several accounts, dragging a card by its name, or
     its arrows, moves it within its game in the notes' card order (the one dragging the cards sets); hidden cards keep a
     place too. */
  import DragGrip from '../controls/DragGrip.svelte';
  import DragName from '../controls/DragName.svelte';
  import MoveButtons from '../controls/MoveButtons.svelte';
  import PushRow from './PushRow.svelte';
  import SkeletonRows from '../ui/loading/SkeletonRows.svelte';
  import { inOrder } from '../../lib/clients/accountOrder';
  import { choiceDetail, notifiesNow, shownNow } from '../../lib/notes/layout/noteCardChoices';
  import type { CardChange, CardChoiceGame } from '../../lib/notes/notesTypes';

  interface Props {
    games: CardChoiceGame[] | null;
    loadError: string;
    pending: CardChange[];
    /** every card key, in the order the notes show them */
    order: string[];
    ontoggle: (change: CardChange) => void;
    /** a game's card keys in order, and which of them moves where */
    onmove: (gameKeys: string[], from: number, to: number) => void;
  }

  let { games, loadError, pending, order, ontoggle, onmove }: Props = $props();
</script>

<PushRow />
{#if games === null}
  {#if loadError}
    <div class="empty">{loadError}</div>
  {:else}
    <SkeletonRows rows={5} />
  {/if}
{:else if games.length === 0}
  <div class="empty">No HoYoLAB account. Log in from the client.</div>
{:else}
  {#each games as game (game.key)}
    {@const cards = inOrder(game.cards, order)}
    {@const keys = cards.map((card) => card.key)}
    {@const sortable = cards.length > 1}
    <div class="line-group" data-testid="card-group" data-game={game.key}>
      <div class="line-group-head">
        <span class="choice-game">{game.label}</span>
        <span class="choice-col">Show</span>
        <span class="choice-col">Notify</span>
      </div>
      <div class="line-group-body">
        {#each cards as choice, index (choice.key)}
          <div class="settings-row choice-row" class:drag-row={sortable} data-key={choice.key}>
            {#if sortable}
              <DragGrip onmove={(from, to) => onmove(keys, from, to)} />
            {/if}
            <div class="card-choice">
              <div class="card-choice-name">
                {#if sortable}
                  <DragName name={choice.accountName} onmove={(from, to) => onmove(keys, from, to)} />
                {:else}
                  {choice.accountName}
                {/if}
              </div>
              <div class="desc">{choiceDetail(choice)}</div>
            </div>
            <div class="card-choice-actions">
              {#if sortable}
                <MoveButtons label={choice.accountName} first={index === 0} last={index === cards.length - 1} onmove={(delta) => onmove(keys, index, index + delta)} />
              {/if}
              <div class="choice-col">
                <label class="switch">
                  <input
                    type="checkbox"
                    aria-label={`${game.label}: show ${choice.accountName}`}
                    checked={shownNow(choice, pending)}
                    onchange={(event) => ontoggle({ key: choice.key, shown: event.currentTarget.checked })}
                  />
                  <span class="track"></span>
                </label>
              </div>
              <div class="choice-col">
                <label class="switch">
                  <input
                    type="checkbox"
                    aria-label={`${game.label}: notify ${choice.accountName}`}
                    checked={notifiesNow(choice, pending)}
                    onchange={(event) => ontoggle({ key: choice.key, notify: event.currentTarget.checked })}
                  />
                  <span class="track"></span>
                </label>
              </div>
            </div>
          </div>
        {/each}
      </div>
    </div>
  {/each}
{/if}

<style>
  .choice-game {
    flex: 1;
  }

  /* the same width in the head and in the rows, so each switch sits under its title */
  .choice-col {
    display: flex;
    justify-content: center;
    flex: none;
    width: 56px;
  }

  .card-choice {
    min-width: 0;
    overflow-wrap: anywhere;
  }

  /* a row on phones too: the switches have to stay under their titles */
  .settings-row.choice-row {
    flex-direction: row;
    align-items: center;
  }

  .choice-row > .card-choice-actions {
    align-self: center;
  }

  .card-choice-actions {
    display: flex;
    align-items: center;
    gap: 8px;
    flex: none;
  }

  .card-choice-name {
    font-weight: 600;
  }

  @media (max-width: 640px) {
    .line-group-head,
    .card-choice-actions {
      gap: 0;
    }
  }

  /* too narrow for the account beside the arrows and both switches: they go under it */
  @media (max-width: 380px) {
    .settings-row.choice-row.drag-row {
      flex-wrap: wrap;
      row-gap: 6px;
    }

    .choice-row.drag-row > .card-choice {
      flex: 1 1 calc(100% - 22px);
    }

    .choice-row.drag-row > .card-choice-actions {
      margin-left: auto;
    }
  }
</style>
