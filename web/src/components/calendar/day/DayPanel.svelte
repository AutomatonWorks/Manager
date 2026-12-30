<script lang="ts">
  /* The month view's expanded day, over the dimmed month: every item of the day (the month's filters still
     apply), grouped by game and then by account, with the full names. It registers as its own dialog, so Escape closes it before the
     month; a press and release outside it closes it too. Focus moves in on open and back to the day on close. */
  import { onMount } from 'svelte';
  import AccountHead from '../accounts/AccountHead.svelte';
  import DayPanelItem from './DayPanelItem.svelte';
  import { offersAccountChoice } from '../../../lib/calendar/accounts/calendarAccounts';
  import { calendar } from '../../../lib/calendar/calendar.svelte';
  import { dayTitle, groupByGame, shiftDay } from '../../../lib/calendar/day/calendarDayPanel';
  import type { DayChip } from '../../../lib/calendar/month/calendarMonth';
  import type { CalendarPayload, CalendarRow } from '../../../lib/calendar/calendarTypes';
  import { focusFirst, restoreFocus, trapTab } from '../../../lib/dialogs/focusTrap';
  import { registerDialog } from '../../../lib/dialogs/modalStack';

  interface Props {
    dayStart: number;
    chips: DayChip[];
    /** the month's payload: its games, rows and tracked accounts in scope */
    payload: CalendarPayload;
    /** opens another day: the one before or after */
    onstep: (dayStart: number) => void;
    onedit: (row: CalendarRow) => void;
    onclose: () => void;
  }

  let { dayStart, chips, payload, onstep, onedit, onclose }: Props = $props();

  // the month modal's own layer: opened after it, so it is the topmost of the two
  const LAYER = 30;

  let panelEl: HTMLDivElement;
  let downOutside = false;

  const groups = $derived(groupByGame(chips, payload));

  onMount(() => {
    const previous = document.activeElement;
    const unregister = registerDialog(LAYER, () => onclose());
    const timer = setTimeout(() => focusFirst(panelEl), 30);
    return () => {
      clearTimeout(timer);
      unregister();
      restoreFocus(previous);
    };
  });

  function onOverlayDown(event: MouseEvent): void {
    downOutside = event.target === event.currentTarget;
  }

  function onOverlayUp(event: MouseEvent): void {
    const dismiss = downOutside && (event.target === event.currentTarget);
    downOutside = false;
    if (dismiss) {
      onclose();
    }
  }

  // the month modal traps Tab over its whole dialog, the month included: keep it inside the panel
  function onkeydown(event: KeyboardEvent): void {
    if (event.key === 'Tab') {
      trapTab(event, panelEl);
      event.stopPropagation();
    }
  }
</script>

<div class="cal-day-overlay" role="presentation" onmousedown={onOverlayDown} onmouseup={onOverlayUp}>
  <div
    class="cal-day-panel"
    role="dialog"
    aria-modal="true"
    aria-labelledby="calDayTitle"
    tabindex="-1"
    data-testid="cal-day-panel"
    bind:this={panelEl}
    {onkeydown}
  >
    <div class="cal-day-head">
      <h3 id="calDayTitle">{dayTitle(dayStart)}</h3>
      <span class="sub" data-testid="cal-day-count">{chips.length} {(chips.length === 1) ? 'item' : 'items'}</span>
      <span class="spacer"></span>
      <button class="icon quiet" aria-label="Previous day" title="Previous day" onclick={() => onstep(shiftDay(dayStart, -1))}>&lt;</button>
      <button class="icon quiet" aria-label="Next day" title="Next day" onclick={() => onstep(shiftDay(dayStart, 1))}>&gt;</button>
      <button class="icon quiet" aria-label="Close day" title="Close" onclick={onclose}>&times;</button>
    </div>
    <div class="cal-day-body">
      {#each groups as group (group.game)}
        <section class="cal-day-group" aria-label={group.label}>
          <h4 class="cal-day-group-head g-{group.game}">{group.label}</h4>
          {#each group.shared as chip (chip.occurrence.identity)}
            <DayPanelItem {chip} doneRow={null} {onedit} />
          {/each}
          {#each group.accounts as accountGroup (accountGroup.account.id)}
            <div class="cal-day-account" data-testid="cal-day-account" data-account={accountGroup.account.id}>
              {#if offersAccountChoice(calendar.payload?.accounts[group.game] ?? [])}
                <AccountHead account={accountGroup.account} />
              {/if}
              {#each accountGroup.items as item (item.chip.occurrence.identity)}
                <DayPanelItem chip={item.chip} doneRow={item.doneRow} {onedit} />
              {/each}
            </div>
          {/each}
        </section>
      {:else}
        <div class="empty">Nothing on this day.</div>
      {/each}
    </div>
  </div>
</div>
