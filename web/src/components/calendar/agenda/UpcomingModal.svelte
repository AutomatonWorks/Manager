<script lang="ts">
  /* Upcoming: one game's items not yet soon enough for the compact card, by category and soonest start first; a tab
     per account when the game has more than one in scope. Here nothing can be completed or snoozed, only
     unsnoozed; a recurring item carries the repeat icon (#10). */
  import { untrack } from 'svelte';
  import Modal from '../../modal/Modal.svelte';
  import AccountTabs from '../accounts/AccountTabs.svelte';
  import LeadButtons from './LeadButtons.svelte';
  import ModalRow from './ModalRow.svelte';
  import { calStatus, canUnsnooze, timerClass, upcomingSections } from '../../../lib/calendar/rows/calendarRows';
  import type { CalendarRow, TrackedAccount } from '../../../lib/calendar/calendarTypes';
  import { anyLeaving } from '../../../lib/calendar/calendar.svelte';
  import { clock } from '../../../lib/dashboard/live.svelte';
  import { leaveRow } from '../../../lib/motion/transitions';

  interface Props {
    label: string;
    rows: CalendarRow[];
    /** the tracked accounts in scope: one tab each when there is more than one */
    accounts: TrackedAccount[];
    onedit: (row: CalendarRow) => void;
    onclose: () => void;
  }

  let { label, rows, accounts, onedit, onclose }: Props = $props();

  let selected = $state(untrack(() => accounts[0]?.id ?? ''));
  const account = $derived(accounts.find((entry) => entry.id === selected) ?? accounts[0]);
  const accountRows = $derived(rows.filter((row) => row.account === account?.id));
  const sections = $derived(upcomingSections(accountRows, clock.now));
  // a row without the unsnooze button keeps its slot when another row has one, so names line up
  const keepSlot = $derived(accountRows.some((row) => !row.done && !row.soon && canUnsnooze(row)));
</script>

<Modal id="upcomingModal" titleId="upcomingTitle" {onclose}>
  {#snippet head()}
    <h2 id="upcomingTitle">Upcoming: {label}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <AccountTabs {accounts} bind:selected />
  <div class="modal-body">
    <div class="cal-list">
      {#if sections.length === 0}
        <div class="cal-empty">Nothing else coming up.</div>
      {/if}
      {#each sections as section (section.category)}
        <div class="cal-section" out:leaveRow={{ active: anyLeaving }}>{section.title}</div>
        {#each section.rows as row (row.key)}
          {@const status = calStatus(row, clock.now)}
          <ModalRow {row} text={status.text} level={status.level} statusClass={timerClass(status.kind)} showRecurring {onedit}>
            {#snippet lead()}
              <LeadButtons {row} showDone={false} showSnooze={canUnsnooze(row)} keepSnoozeSlot={keepSlot} />
            {/snippet}
          </ModalRow>
        {/each}
      {/each}
    </div>
  </div>
</Modal>
