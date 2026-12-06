<script lang="ts">
  /* Upcoming: one game's items not yet soon enough for the compact card, by account when more than one is in
     scope, then by category and soonest start first. Here nothing can be completed or snoozed, only unsnoozed; a
     recurring item carries the repeat icon (#10). */
  import Modal from '../modal/Modal.svelte';
  import AccountHead from './AccountHead.svelte';
  import LeadButtons from './LeadButtons.svelte';
  import ModalRow from './ModalRow.svelte';
  import { calStatus, canUnsnooze, timerClass, upcomingSections } from '../../lib/calendarRows';
  import { accountSections } from '../../lib/calendarAccounts';
  import type { CalendarRow, TrackedAccount } from '../../lib/calendarTypes';
  import { clock } from '../../lib/live.svelte';

  interface Props {
    label: string;
    rows: CalendarRow[];
    /** the tracked accounts in scope: the list is grouped by account when there is more than one */
    accounts: TrackedAccount[];
    onedit: (row: CalendarRow) => void;
    onclose: () => void;
  }

  let { label, rows, accounts, onedit, onclose }: Props = $props();

  const groups = $derived(accountSections(accounts, rows).map((group) => ({ account: group.account, sections: upcomingSections(group.rows) })));
  const empty = $derived(groups.every((group) => group.sections.length === 0));
  // a row without the unsnooze button keeps its slot when another row has one, so names line up
  const keepSlot = $derived(rows.some((row) => !row.done && !row.soon && canUnsnooze(row)));
</script>

<Modal id="upcomingModal" titleId="upcomingTitle" {onclose}>
  {#snippet head()}
    <h2 id="upcomingTitle">Upcoming: {label}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <div class="cal-list">
      {#if empty}
        <div class="cal-empty">Nothing else coming up.</div>
      {/if}
      {#each groups as group (group.account.id)}
        {#if (groups.length > 1) && (group.sections.length > 0)}
          <AccountHead account={group.account} />
        {/if}
        {#each group.sections as section (section.category)}
          <div class="cal-section">{section.title}</div>
          {#each section.rows as row (row.key)}
            {@const status = calStatus(row, clock.now)}
            <ModalRow {row} text={status.text} level={status.level} statusClass={timerClass(status.kind)} showRecurring {onedit}>
              {#snippet lead()}
                <LeadButtons {row} showDone={false} showSnooze={canUnsnooze(row)} keepSnoozeSlot={keepSlot} />
              {/snippet}
            </ModalRow>
          {/each}
        {/each}
      {/each}
    </div>
  </div>
</Modal>
