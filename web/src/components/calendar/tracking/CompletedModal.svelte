<script lang="ts">
  /* Completed: one game's done items that have not ended yet (an ended one drops out), by category and soonest end
     first; a tab per account when the game has more than one in scope. Built from the calendar payload already
     polled; it follows every poll while open. */
  import { untrack } from 'svelte';
  import Icon from '../../icons/Icon.svelte';
  import Modal from '../../modal/Modal.svelte';
  import AccountTabs from '../accounts/AccountTabs.svelte';
  import ModalRow from '../agenda/ModalRow.svelte';
  import { anyLeaving, markDone } from '../../../lib/calendar/calendar.svelte';
  import { completedSections, windowDates } from '../../../lib/calendar/rows/calendarRows';
  import type { CalendarRow, TrackedAccount } from '../../../lib/calendar/calendarTypes';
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
  const sections = $derived(completedSections(rows.filter((row) => row.account === account?.id), clock.now));
</script>

<Modal id="completedModal" titleId="completedTitle" {onclose}>
  {#snippet head()}
    <h2 id="completedTitle">Completed: {label}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <AccountTabs {accounts} bind:selected />
  <div class="modal-body">
    <div class="cal-list">
      {#if sections.length === 0}
        <div class="cal-empty">Nothing has been completed.</div>
      {/if}
      {#each sections as section (section.category)}
        <div class="cal-section" out:leaveRow={{ active: anyLeaving }}>{section.title}</div>
        {#each section.rows as row (row.key)}
          <ModalRow {row} text={windowDates(row)} level={row.level} {onedit}>
            {#snippet lead()}
              <button class="icon cal-undo" title="Restore" aria-label="Restore" onclick={() => void markDone(row, false)}
                ><Icon glyph="undo" size="15px" /></button
              >
            {/snippet}
          </ModalRow>
        {/each}
      {/each}
    </div>
  </div>
</Modal>
