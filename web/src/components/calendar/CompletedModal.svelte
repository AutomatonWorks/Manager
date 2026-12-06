<script lang="ts">
  /* Completed: one game's done items and the one-shot items that ended without being done, by category and soonest
     end first; a tab per account when the game has more than one in scope. A done item has a restore button; an
     ended one has nothing to restore to. Built from the calendar payload already polled; it follows every poll while
     open. */
  import { untrack } from 'svelte';
  import Icon from '../icons/Icon.svelte';
  import Modal from '../modal/Modal.svelte';
  import AccountTabs from './AccountTabs.svelte';
  import ModalRow from './ModalRow.svelte';
  import { markDone } from '../../lib/calendar.svelte';
  import { completedSections, windowDates } from '../../lib/calendarRows';
  import type { CalendarRow, TrackedAccount } from '../../lib/calendarTypes';
  import { clock } from '../../lib/live.svelte';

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
        <div class="cal-section">{section.title}</div>
        {#each section.rows as row (row.key)}
          <ModalRow {row} text={windowDates(row)} level={row.level} {onedit}>
            {#snippet lead()}
              {#if row.done}
                <button class="icon cal-undo" title="Restore" aria-label="Restore" onclick={() => void markDone(row, false)}
                  ><Icon glyph="undo" size="15px" /></button
                >
              {/if}
            {/snippet}
          </ModalRow>
        {/each}
      {/each}
    </div>
  </div>
</Modal>
