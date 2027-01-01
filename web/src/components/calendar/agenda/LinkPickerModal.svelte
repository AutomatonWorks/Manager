<script lang="ts">
  /* "Mark as duplicate": pick the other source's item that is the same event as this one. Items whose windows overlap
     come first; the search box narrows by title. Linking keeps the Ennead item on the calendar and the API one as
     its twin, the way a title match does. */
  import Modal from '../../modal/Modal.svelte';
  import { linkSame } from '../../../lib/calendar/calendar.svelte';
  import { linkCandidates, linkGroups, SOURCE_LABELS } from '../../../lib/calendar/editing/calendarFilters';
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
  let searchEl: HTMLInputElement;

  const hasCandidates = $derived(linkCandidates(row, rows, '').length > 0);
  const groups = $derived(linkGroups(row, linkCandidates(row, rows, query)));
  const fromEnnead = $derived(row.origin === 'api');
  const ownSource = $derived(fromEnnead ? SOURCE_LABELS.ennead : SOURCE_LABELS.automatonworks);
  const otherSource = $derived(fromEnnead ? SOURCE_LABELS.automatonworks : SOURCE_LABELS.ennead);

  async function pick(other: CalendarRow): Promise<void> {
    busy = true;
    const ok = await linkSame(row, other);
    busy = false;
    if (ok) {
      onlinked();
    }
  }

  function clearSearch(): void {
    query = '';
    searchEl.focus();
  }
</script>

{#snippet dates(item: CalendarRow)}
  <span class="sub">{absDate(item.baseStart)} to {absDate(item.baseEnd)}</span>
{/snippet}

<Modal id="linkPickerModal" titleId="linkPickerTitle" {onclose}>
  {#snippet head()}
    <h2 id="linkPickerTitle">Mark as duplicate</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <div class="link-current" data-testid="link-current">
      <div class="link-current-head">
        <strong>{row.name}</strong>
        <span class="sub">{ownSource}</span>
      </div>
      {@render dates(row)}
    </div>
    <input type="search" aria-label="Search" placeholder={`Search ${otherSource} by title`} bind:value={query} bind:this={searchEl} />
    <div class="link-list">
      {#each groups as group (group.title)}
        <section class="link-group" aria-label={group.title}>
          <h3>{group.title}</h3>
          {#each group.rows as other (other.fileKey)}
            <button type="button" class="link-pick" disabled={busy} onclick={() => void pick(other)}>
              <span class="link-pick-text">
                <strong>{other.name}</strong>
                {@render dates(other)}
              </span>
              <span class="link-pick-action">Link</span>
            </button>
          {/each}
        </section>
      {:else}
        {#if hasCandidates}
          <div class="link-none">
            <span role="status">No matches</span>
            <button type="button" onclick={clearSearch}>Clear search</button>
          </div>
        {:else}
          <div class="empty">No {otherSource} item to link with.</div>
        {/if}
      {/each}
    </div>
  </div>
</Modal>
