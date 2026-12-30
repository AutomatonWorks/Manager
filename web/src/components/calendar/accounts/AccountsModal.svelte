<script lang="ts">
  /* A game card's Manage: one switch per HoYoLAB account a client allows for the game, ON = the card has a section
     for it. Each switch is saved at once; the card follows when the modal closes. Any number may be on, none
     included. An account switched off keeps its done, snooze and reminder state for when it is back on. With several
     accounts, dragging one by its name, or its arrows, orders them, which is also the order of the card's sections;
     saved at once too. */
  import { onMount } from 'svelte';
  import DragGrip from '../../controls/DragGrip.svelte';
  import DragName from '../../controls/DragName.svelte';
  import MoveButtons from '../../controls/MoveButtons.svelte';
  import Modal from '../../modal/Modal.svelte';
  import SkeletonRows from '../../ui/loading/SkeletonRows.svelte';
  import { movedItem } from '../../../lib/listOrder';
  import { errorText } from '../../../lib/api';
  import { reloadCalendar } from '../../../lib/calendar/calendar.svelte';
  import { accountWho, openLabel } from '../../../lib/calendar/accounts/calendarAccounts';
  import { fetchAccounts, setAccountOrder, setAccountTracked } from '../../../lib/calendar/accounts/calendarAccountsApi';
  import type { AccountsGame, AccountsReport, AllowedAccount, GameKey } from '../../../lib/calendar/calendarTypes';

  interface Props {
    game: GameKey;
    label: string;
    onclose: () => void;
  }

  let { game, label, onclose }: Props = $props();

  let report = $state<AccountsReport | null>(null);
  let error = $state('');
  let moves = 0;

  const entry = $derived<AccountsGame | null>(report?.games.find((each) => each.key === game) ?? null);

  async function load(): Promise<void> {
    error = '';
    try {
      report = await fetchAccounts();
    } catch (failure) {
      error = `Couldn't load the accounts: ${errorText(failure)}`;
    }
  }

  onMount(() => {
    void load();
  });

  async function toggle(account: AllowedAccount, box: HTMLInputElement): Promise<void> {
    error = '';
    try {
      report = await setAccountTracked(game, account.id, box.checked);
    } catch (failure) {
      // the saved value did not change, so nothing re-renders the box: put it back by hand
      const saved = entry?.accounts.find((each) => each.id === account.id)?.tracked ?? false;
      box.checked = saved;
      error = `Couldn't save ${account.name}: ${errorText(failure)}. Tracking is still ${saved ? 'on' : 'off'}.`;
    }
  }

  // shown at once, or a dropped account would jump back until the server answers; only the last move's answer counts
  async function move(from: number, to: number): Promise<void> {
    if (entry === null) {
      return;
    }
    const moved = entry;
    const before = moved.accounts;
    moves += 1;
    const own = moves;
    error = '';
    moved.accounts = movedItem(before, from, to);
    try {
      const saved = await setAccountOrder(game, moved.accounts.map((account) => account.id));
      if (own === moves) {
        report = saved;
      }
    } catch (failure) {
      if (own === moves) {
        moved.accounts = before;
      }
      error = `Couldn't save: ${errorText(failure)}`;
    }
  }

  function close(): void {
    onclose();
    void reloadCalendar();
  }
</script>

<Modal id="calAccountsModal" titleId="calAccountsTitle" onclose={close}>
  {#snippet head()}
    <h2 id="calAccountsTitle">{label} - tracked accounts</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={close}>&times;</button>
  {/snippet}
  <div class="modal-body">
    {#if report === null}
      {#if error}
        <div class="cal-account-failure">
          <p class="rem-error" role="alert">{error}</p>
          <button onclick={() => void load()}>Retry</button>
        </div>
      {:else}
        <SkeletonRows rows={3} />
      {/if}
    {:else if (entry === null) || (entry.accounts.length === 0)}
      <div class="empty">No accounts available. Enable a card for this game in Game Notes under Manage.</div>
    {:else}
      {@const sortable = entry.accounts.length > 1}
      <div>
        {#each entry.accounts as account, index (account.id)}
          <div class="cal-account-row" class:drag-row={sortable} data-key={account.id} data-testid="cal-account-choice" data-account={account.id}>
            {#if sortable}
              <DragGrip onmove={(from, to) => void move(from, to)} />
            {/if}
            <div class="cal-account-choice">
              <div class="cal-account-choice-name">
                {#if sortable}
                  <DragName name={account.name} onmove={(from, to) => void move(from, to)} />
                {:else}
                  {account.name}
                {/if}
              </div>
              <div class="cal-account-detail">{accountWho(account)} <span class="cal-account-open">{openLabel(account.open)}</span></div>
            </div>
            <div class="cal-account-actions">
              {#if sortable}
                <div class="cal-account-moves">
                  <MoveButtons label={account.name} first={index === 0} last={index === entry.accounts.length - 1} onmove={(delta) => void move(index, index + delta)} />
                </div>
              {/if}
              <label class="switch">
                <input
                  type="checkbox"
                  aria-label={`${label}: ${account.name}`}
                  checked={account.tracked}
                  onchange={(event) => void toggle(account, event.currentTarget)}
                />
                <span class="track"></span>
              </label>
            </div>
          </div>
        {/each}
      </div>
      {#if error}
        <p class="rem-error" role="alert">{error}</p>
      {/if}
    {/if}
  </div>
  {#snippet foot()}
    <span class="cal-accounts-note">Progress is kept when tracking is off.</span>
    <button class="primary" onclick={close}>Done</button>
  {/snippet}
</Modal>

<style>
  .cal-account-row {
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 8px 0;
    border-bottom: 1px solid var(--line);
  }

  .cal-account-row:last-child {
    border-bottom: none;
  }

  .cal-account-choice {
    flex: 1;
    min-width: 0;
    overflow-wrap: anywhere;
  }

  .cal-account-choice-name {
    font-weight: 700;
  }

  .cal-account-detail {
    font-size: 13px;
    color: var(--dim);
  }

  /* --heading is the ice blue on dark and stays readable on light */
  .cal-account-open {
    margin-left: 6px;
    color: var(--heading);
    white-space: nowrap;
  }

  .cal-account-actions {
    display: flex;
    align-items: center;
    gap: 7px;
    flex: none;
  }

  .cal-account-moves {
    display: flex;
    gap: 2px;
  }

  .cal-account-moves :global(button.icon) {
    width: 34px;
    padding-left: 0;
    padding-right: 0;
  }

  .cal-account-actions .switch {
    margin-left: 4px;
  }

  .cal-account-failure {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .cal-account-failure .rem-error {
    flex: 1;
    min-width: 0;
  }

  .cal-accounts-note {
    flex: 1;
    align-self: center;
    min-width: 0;
    font-size: 13px;
    color: var(--faint);
  }
</style>
