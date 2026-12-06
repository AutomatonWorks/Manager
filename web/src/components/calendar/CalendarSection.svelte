<script lang="ts">
  /* Events & Reminders (Ultra's #eventsSection): one card per game, the Tracking filter (only with more than one
     account tracked anywhere; on its own line below the two-column breakpoint), the month view, the sources report
     with each game's server region, and Refresh, which fetches every source now. Owns the calendar's modals and the
     one snooze picker. The Tracking filter narrows every card, Completed, Upcoming and the month view to one
     account. Items a HIDE filter rule catches are left out of every list and the month view unless the "N hidden"
     toggle shows them. */
  import { MediaQuery } from 'svelte/reactivity';
  import Dropdown from '../controls/Dropdown.svelte';
  import Icon from '../icons/Icon.svelte';
  import AccountsModal from './AccountsModal.svelte';
  import CompletedModal from './CompletedModal.svelte';
  import EventCard from './EventCard.svelte';
  import CalendarItemModal from './item/CalendarItemModal.svelte';
  import MonthModal from './MonthModal.svelte';
  import SnoozePicker from './SnoozePicker.svelte';
  import SourcesModal from './SourcesModal.svelte';
  import UpcomingModal from './UpcomingModal.svelte';
  import RowGrip from '../notes/RowGrip.svelte';
  import { calendar, changeTracking, gameInfo, refreshNow } from '../../lib/calendar.svelte';
  import { effectiveTracking, hasSeveralTracked, scopedPayload, trackingOptions } from '../../lib/calendarAccounts';
  import { hiddenCount, shownRows } from '../../lib/calendarFilters';
  import type { CalendarPayload, CalendarRow, GameKey, TrackedAccount } from '../../lib/calendarTypes';
  import { DESKTOP } from '../../lib/desktopQuery';
  import { clock } from '../../lib/live.svelte';
  import { snoozePicker } from '../../lib/snoozePicker.svelte';

  /** What the item modal (create / edit) opens on: item null is a new item for the game. An edit target always
      carries the stored key, also for a preview row (see editTarget). */
  interface ItemTarget {
    game: GameKey;
    item: CalendarRow | null;
  }

  let completedGame = $state<GameKey | null>(null);
  let upcomingGame = $state<GameKey | null>(null);
  let manageGame = $state<GameKey | null>(null);
  let monthOpen = $state(false);
  let sourcesOpen = $state(false);
  let itemTarget = $state<ItemTarget | null>(null);
  let monthItemTarget = $state<ItemTarget | null>(null);
  const desktop = new MediaQuery(DESKTOP);

  const filtering = $derived((calendar.payload !== null) && calendar.payload.multiAccount && hasSeveralTracked(calendar.payload));
  const tracking = $derived((calendar.payload === null) ? '' : effectiveTracking(calendar.payload));
  const scoped = $derived<CalendarPayload | null>((calendar.payload === null) ? null : scopedPayload(calendar.payload, tracking));

  function rowsOf(game: GameKey): CalendarRow[] {
    return shownRows(scoped?.items[game] ?? [], calendar.showHidden);
  }

  function accountsOf(game: GameKey): TrackedAccount[] {
    return scoped?.accounts[game] ?? [];
  }

  const shownPayload = $derived<CalendarPayload | null>(
    (scoped === null)
      ? null
      : {
          ...scoped,
          items: Object.fromEntries(Object.entries(scoped.items).map(([game, rows]) => [game, shownRows(rows, calendar.showHidden)])),
        },
  );

  function oncreate(game: GameKey): void {
    itemTarget = { game, item: null };
  }

  function onedit(row: CalendarRow): void {
    itemTarget = { game: row.game, item: row };
  }
</script>

{#snippet trackingFilter(wide: boolean)}
  {#if calendar.payload !== null}
    <Dropdown label="Tracking" options={trackingOptions(calendar.payload, clock.now)} value={tracking} onchange={(account) => void changeTracking(account)} {wide} />
  {/if}
{/snippet}

<section id="eventsSection">
  <div class="section-head">
    <h2>Events &amp; Reminders</h2>
    <span class="spacer"></span>
    {#if filtering && desktop.current}
      {@render trackingFilter(false)}
    {/if}
    <button title="Each game's server region, and where the two sources disagree" onclick={() => (sourcesOpen = true)}>Sources</button>
    <button title="Month view of every event and challenge" disabled={calendar.payload === null} onclick={() => (monthOpen = true)}>Calendar</button>
    <button class="btn-refresh" class:busy={calendar.refreshing} disabled={calendar.refreshing} onclick={() => void refreshNow()}
      ><Icon glyph="refresh" size="15px" /> Refresh</button
    >
  </div>
  {#if filtering && !desktop.current}
    <div class="cal-tracking-line">{@render trackingFilter(true)}</div>
  {/if}
  <div id="events">
    {#if (calendar.payload === null) || (scoped === null)}
      <div class="empty">{calendar.loaded ? `Couldn't load the calendar: ${calendar.error}` : 'Loading...'}</div>
    {:else}
      {#each calendar.payload.games as game (game.key)}
        <EventCard
          {game}
          rows={rowsOf(game.key)}
          accounts={accountsOf(game.key)}
          hidden={hiddenCount(scoped.items[game.key] ?? [])}
          showHidden={calendar.showHidden}
          ontogglehidden={() => (calendar.showHidden = !calendar.showHidden)}
          oncompleted={() => (completedGame = game.key)}
          onupcoming={() => (upcomingGame = game.key)}
          oncreate={() => oncreate(game.key)}
          onmonth={() => (monthOpen = true)}
          onmanage={() => (manageGame = game.key)}
          {onedit}
        />
      {/each}
    {/if}
  </div>
  <RowGrip row="events" />
</section>

{#if completedGame !== null}
  <CompletedModal label={gameInfo(completedGame)?.label ?? completedGame} rows={rowsOf(completedGame)} accounts={accountsOf(completedGame)} {onedit} onclose={() => (completedGame = null)} />
{/if}
{#if upcomingGame !== null}
  <UpcomingModal label={gameInfo(upcomingGame)?.label ?? upcomingGame} rows={rowsOf(upcomingGame)} accounts={accountsOf(upcomingGame)} {onedit} onclose={() => (upcomingGame = null)} />
{/if}
{#if manageGame !== null}
  <AccountsModal game={manageGame} label={gameInfo(manageGame)?.label ?? manageGame} onclose={() => (manageGame = null)} />
{/if}
{#if sourcesOpen}
  <SourcesModal onclose={() => (sourcesOpen = false)} />
{/if}
{#if itemTarget !== null}
  <CalendarItemModal game={itemTarget.game} item={itemTarget.item} onmonth={() => (monthOpen = true)} onclose={() => (itemTarget = null)} />
{/if}
<!-- after the item modal: the month view opens over it, so a half-filled item survives a look at the month -->
{#if monthOpen && (shownPayload !== null)}
  <MonthModal payload={shownPayload} onedit={(row) => (monthItemTarget = { game: row.game, item: row })} onclose={() => (monthOpen = false)} />
{/if}
<!-- an item opened from the month view goes over the month; its own Month view button just goes back to it -->
{#if monthItemTarget !== null}
  <CalendarItemModal
    game={monthItemTarget.game}
    item={monthItemTarget.item}
    onmonth={() => (monthItemTarget = null)}
    onclose={() => (monthItemTarget = null)}
  />
{/if}
{#if (snoozePicker.row !== null) && (snoozePicker.anchor !== null)}
  {#key snoozePicker.anchor}
    <SnoozePicker row={snoozePicker.row} anchor={snoozePicker.anchor} />
  {/key}
{/if}
