<script lang="ts">
  /* Completed: one game's done items, by account when more than one is in scope, then by category and soonest end
     first, each with a restore button. Built from the calendar payload already polled; it follows every poll while
     open. */
  import Icon from '../icons/Icon.svelte';
  import Modal from '../modal/Modal.svelte';
  import AccountHead from './AccountHead.svelte';
  import ModalRow from './ModalRow.svelte';
  import { markDone } from '../../lib/calendar.svelte';
  import { completedSections, windowDates } from '../../lib/calendarRows';
  import { accountSections } from '../../lib/calendarAccounts';
  import type { CalendarRow, TrackedAccount } from '../../lib/calendarTypes';

  interface Props {
    label: string;
    rows: CalendarRow[];
    /** the tracked accounts in scope: the list is grouped by account when there is more than one */
    accounts: TrackedAccount[];
    onedit: (row: CalendarRow) => void;
    onclose: () => void;
  }

  let { label, rows, accounts, onedit, onclose }: Props = $props();

  const groups = $derived(accountSections(accounts, rows).map((group) => ({ account: group.account, sections: completedSections(group.rows) })));
  const empty = $derived(groups.every((group) => group.sections.length === 0));
</script>

<Modal id="completedModal" titleId="completedTitle" {onclose}>
  {#snippet head()}
    <h2 id="completedTitle">Completed: {label}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <div class="cal-list">
      {#if empty}
        <div class="cal-empty">Nothing has been completed.</div>
      {/if}
      {#each groups as group (group.account.id)}
        {#if (groups.length > 1) && (group.sections.length > 0)}
          <AccountHead account={group.account} />
        {/if}
        {#each group.sections as section (section.category)}
          <div class="cal-section">{section.title}</div>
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
      {/each}
    </div>
  </div>
</Modal>
