<script lang="ts">
  /* One game's card in Events & Reminders (Ultra's eventCard): Manage next to the title (which accounts the card
     tracks), Completed, Upcoming and + in the header, then one section per tracked account in scope, each headed by
     the account and listing what is active or starting soon for it. "N hidden" counts what the filter rules hide
     and toggles showing it. */
  import Icon from '../../icons/Icon.svelte';
  import AccountHead from '../accounts/AccountHead.svelte';
  import CardSections from './CardSections.svelte';
  import { calendar } from '../../../lib/calendar/calendar.svelte';
  import { accountSections, offersAccountChoice } from '../../../lib/calendar/accounts/calendarAccounts';
  import { compactSections } from '../../../lib/calendar/rows/calendarRows';
  import type { CalendarRow, GameInfo, TrackedAccount } from '../../../lib/calendar/calendarTypes';
  import { clock } from '../../../lib/dashboard/live.svelte';

  interface Props {
    game: GameInfo;
    rows: CalendarRow[];
    /** the tracked accounts in scope of the Tracking filter, one section each */
    accounts: TrackedAccount[];
    oncompleted: () => void;
    onupcoming: () => void;
    oncreate: () => void;
    onmonth: () => void;
    onmanage: () => void;
    onedit: (row: CalendarRow) => void;
    /** items of this game a HIDE rule catches */
    hidden: number;
    showHidden: boolean;
    ontogglehidden: () => void;
  }

  let { game, rows, accounts, oncompleted, onupcoming, oncreate, onmonth, onmanage, onedit, hidden, showHidden, ontogglehidden }: Props = $props();

  const sections = $derived(accountSections(accounts, rows));
  const showAccounts = $derived(offersAccountChoice(calendar.payload?.accounts[game.key] ?? []));
  // centred like a deliberate state only when no account heading sits above it
  const empty = $derived(
    (sections.length === 0)
      || (!showAccounts && (compactSections(sections[0].rows, clock.now).length === 0)),
  );
</script>

<div class="card" data-testid="event-card" data-game={game.key}>
  <h3>
    {game.label}
    {#if calendar.payload?.multiAccount}
      <button class="cal-manage" title="Choose which HoYoLAB accounts this card tracks" data-tour="events-manage" onclick={onmanage}>Manage</button>
    {/if}
    <span class="meta">
      {#if hidden > 0}
        <button class="hidden-toggle" aria-pressed={showHidden} title={showHidden ? 'Stop showing the items your filter rules hide' : 'Show the items your filter rules hide'} onclick={ontogglehidden}
          >{hidden} hidden</button
        >
      {/if}
      <button title="Restore a completed item for this game" onclick={oncompleted}>Completed</button>
      <button title="Show items for this game starting further out than the compact list" onclick={onupcoming}>Upcoming</button>
      <button class="icon cal-plus" title="Add a new item" aria-label="Add a new item" onclick={oncreate}><Icon glyph="plus" size="15px" /></button>
    </span>
  </h3>
  <div class="note-body" class:is-empty={empty}>
    {#each sections as section (section.account.id)}
      <div class="cal-account" data-testid="cal-account" data-account={section.account.id}>
        {#if showAccounts}<AccountHead account={section.account} />{/if}
        <CardSections rows={section.rows} {onmonth} {onedit} />
      </div>
    {:else}
      <div class="cal-account-empty">
        {#if calendar.payload?.accounts[game.key]?.length}
          Select an account to see events.
        {:else}
          No accounts tracked. Check Game Notes cards and event settings.
        {/if}
      </div>
    {/each}
  </div>
</div>
