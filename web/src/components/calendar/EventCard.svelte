<script lang="ts">
  /* One game's card in Events & Reminders (Ultra's eventCard): Completed, Upcoming and + in the header, then what
     is active or starting soon, by category. Notices come first without a header of their own, framed together as
     a quiet FYI strip. A game with nothing active says so and points at the month view. */
  import Icon from '../icons/Icon.svelte';
  import CalRow from './CalRow.svelte';
  import { compactSections } from '../../lib/calendarRows';
  import type { CalendarRow, GameInfo } from '../../lib/calendarTypes';
  import { clock } from '../../lib/live.svelte';

  interface Props {
    game: GameInfo;
    rows: CalendarRow[];
    oncompleted: () => void;
    onupcoming: () => void;
    oncreate: () => void;
    onmonth: () => void;
    onedit: (row: CalendarRow) => void;
  }

  let { game, rows, oncompleted, onupcoming, oncreate, onmonth, onedit }: Props = $props();

  const sections = $derived(compactSections(rows, clock.now));
</script>

<div class="card" data-testid="event-card" data-game={game.key}>
  <h3>
    {game.label}
    <span class="meta">
      <button title="Restore a completed item for this game" onclick={oncompleted}>Completed</button>
      <button title="Show items for this game starting further out than the compact list" onclick={onupcoming}>Upcoming</button>
      <button class="icon cal-plus" title="Add a new item" aria-label="Add a new item" onclick={oncreate}><Icon glyph="plus" size="15px" /></button>
    </span>
  </h3>
  <div class="note-body" class:is-empty={sections.length === 0}>
    {#each sections as section (section.category)}
      {#if section.category === 'notice'}
        <div class="notice-group">
          {#each section.rows as row (row.key)}
            <CalRow {row} {onedit} />
          {/each}
        </div>
      {:else}
        <div class="cal-section">{section.title}</div>
        {#each section.rows as row (row.key)}
          <CalRow {row} {onedit} />
        {/each}
      {/if}
    {:else}
      <div class="cal-empty">
        Nothing active right now. Check the <button type="button" class="link-btn" onclick={onmonth}>calendar</button>.
      </div>
    {/each}
  </div>
</div>
