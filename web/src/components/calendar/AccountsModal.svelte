<script lang="ts">
  /* A game card's Manage: one switch per HoYoLAB account a client allows for the game, ON = the card has a section
     for it. Each switch is saved at once; the card follows when the modal closes. Any number may be on, none
     included. An account switched off keeps its done, snooze and reminder state for when it is back on. */
  import { onMount } from 'svelte';
  import Modal from '../modal/Modal.svelte';
  import { errorText } from '../../lib/api';
  import { reloadCalendar } from '../../lib/calendar.svelte';
  import { accountDetail } from '../../lib/calendarAccounts';
  import { fetchAccounts, setAccountTracked } from '../../lib/calendarAccountsApi';
  import type { AccountsGame, AccountsReport, GameKey } from '../../lib/calendarTypes';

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
      <div class="empty">{error || 'Loading...'}</div>
    {:else if (entry === null) || (entry.accounts.length === 0)}
      <div class="empty">No HoYoLAB account allows this game. Log in from the client.</div>
    {:else}
      {#each entry.accounts as account (account.id)}
        <div class="settings-row" data-testid="cal-account-choice" data-account={account.id}>
          <div class="cal-account-choice">
            <div class="cal-account-choice-name">{account.name}</div>
            <div class="desc">{accountDetail(account)}</div>
          </div>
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

  .cal-accounts-note {
    font-size: 12px;
    color: var(--faint);
  }
</style>
