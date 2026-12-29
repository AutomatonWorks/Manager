<script lang="ts">
  /* A game card's Manage: one switch per HoYoLAB account a client allows for the game, ON = the card has a section
     for it. Each switch is saved at once; the card follows when the modal closes. Any number may be on, none
     included. An account switched off keeps its done, snooze and reminder state for when it is back on. The arrows
     order the accounts, which is also the order of the card's sections; saved at once too. */
  import { onMount } from 'svelte';
  import MoveButtons from '../../controls/MoveButtons.svelte';
  import Modal from '../../modal/Modal.svelte';
  import SkeletonRows from '../../ui/loading/SkeletonRows.svelte';
  import { movedId } from '../../../lib/clients/accountOrder';
  import { errorText } from '../../../lib/api';
  import { reloadCalendar } from '../../../lib/calendar/calendar.svelte';
  import { accountDetail } from '../../../lib/calendar/accounts/calendarAccounts';
  import { fetchAccounts, setAccountOrder, setAccountTracked } from '../../../lib/calendar/accounts/calendarAccountsApi';
  import type { AccountsGame, AccountsReport, GameKey } from '../../../lib/calendar/calendarTypes';

  interface Props {
    game: GameKey;
    label: string;
    onclose: () => void;
  }

  let { game, label, onclose }: Props = $props();

  let report = $state<AccountsReport | null>(null);
  let error = $state('');

  const entry = $derived<AccountsGame | null>(report?.games.find((each) => each.key === game) ?? null);

  onMount(() => {
    void (async () => {
      try {
        report = await fetchAccounts();
      } catch (failure) {
        error = `Couldn't load the accounts: ${errorText(failure)}`;
      }
    })();
  });

  async function toggle(account: string, tracked: boolean): Promise<void> {
    error = '';
    try {
      report = await setAccountTracked(game, account, tracked);
    } catch (failure) {
      error = `Couldn't save: ${errorText(failure)}`;
    }
  }

  async function move(index: number, delta: number): Promise<void> {
    if (entry === null) {
      return;
    }
    error = '';
    try {
      report = await setAccountOrder(game, movedId(entry.accounts.map((account) => account.id), index, delta));
    } catch (failure) {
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
        <div class="empty">{error}</div>
      {:else}
        <SkeletonRows rows={3} />
      {/if}
    {:else if (entry === null) || (entry.accounts.length === 0)}
      <div class="empty">No accounts available. Enable a card for this game in Game Notes under Manage.</div>
    {:else}
      {#each entry.accounts as account, index (account.id)}
        <div class="settings-row" data-testid="cal-account-choice" data-account={account.id}>
          <div class="cal-account-choice">
            <div class="cal-account-choice-name">{account.name}</div>
            <div class="desc">{accountDetail(account)}</div>
          </div>
          <div class="cal-account-actions">
            <MoveButtons label={account.name} first={index === 0} last={index === entry.accounts.length - 1} onmove={(delta) => void move(index, delta)} />
            <label class="switch">
              <input
                type="checkbox"
                aria-label={`${label}: ${account.name}`}
                checked={account.tracked}
                onchange={(event) => void toggle(account.id, event.currentTarget.checked)}
              />
              <span class="track"></span>
            </label>
          </div>
        </div>
      {/each}
      <p class="rem-error" role="alert">{error}</p>
    {/if}
  </div>
  {#snippet foot()}
    <span class="sub cal-accounts-note">An account switched off keeps its progress.</span>
    <span class="spacer"></span>
    <button class="primary" onclick={close}>Done</button>
  {/snippet}
</Modal>

<style>
  .cal-account-choice {
    min-width: 0;
  }

  .cal-account-choice-name {
    font-weight: 700;
  }

  .cal-account-actions {
    display: flex;
    align-items: center;
    gap: 6px;
    flex: none;
  }

  .cal-accounts-note {
    font-size: 12px;
    color: var(--faint);
  }
</style>
