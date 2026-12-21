<script lang="ts">
  /* "Mark as duplicate": pick the other source's item that is the same event as this one. Items whose windows overlap
     come first; the search box narrows by title. Linking keeps the Ennead item on the calendar and the API one as
     its twin, the way a title match does. */
  import Modal from '../../modal/Modal.svelte';
  import { linkSame } from '../../../lib/calendar/calendar.svelte';
  import { linkCandidates } from '../../../lib/calendar/editing/calendarFilters';
  import { absDate } from '../../../lib/calendar/rows/calendarRows';
  import type { CalendarRow } from '../../../lib/calendar/calendarTypes';

  interface Props {
    row: CalendarRow;
    /** every row of the row's game */
    rows: CalendarRow[];
    onlinked: () => void;
    onclose: () => void;
  }

  let { row, rows, onlinked, onclose }: Props = $props();

  let query = $state('');
  let busy = $state(false);

  const candidates = $derived(linkCandidates(row, rows, query));
  const otherSource = $derived((row.origin === 'api') ? 'AutomatonWorks API' : 'Ennead');

  async function pick(other: CalendarRow): Promise<void> {
    busy = true;
    const ok = await linkSame(row, other);
    busy = false;
    if (ok) {
      onlinked();
    }
  }
</script>

<Modal id="linkPickerModal" titleId="linkPickerTitle" {onclose}>
  {#snippet head()}
    <h2 id="linkPickerTitle">Mark as duplicate</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <p class="sub rem-note">"{row.name}" is the same event as this {otherSource} item:</p>
    <input type="search" aria-label="Search" placeholder="Search by title" bind:value={query} />
    <div class="link-list">
      {#each candidates as other (other.fileKey)}
        <button type="button" class="link-pick" disabled={busy} onclick={() => void pick(other)}
          ><span class="disc-name">{other.name}</span><span class="sub">{absDate(other.baseStart)} to {absDate(other.baseEnd)}</span></button
        >
      {:else}
        <div class="empty">No {otherSource} item {query ? 'matches' : 'to link with'}.</div>
      {/each}
    </div>
  </div>
</Modal>
