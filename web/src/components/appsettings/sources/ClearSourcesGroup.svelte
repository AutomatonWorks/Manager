<script lang="ts">
  /* Settings > Sources > Clear: one game's calendar from scratch. Deletes its Ennead and AutomatonWorks API events,
     with what was marked done, snoozed or reminded on them, and fetches both sources again; custom events stay
     (server: eventcalendar/SourceReset.py). Acts at once after a confirm, not through the modal's Save. */
  import { errorText } from '../../../lib/api';
  import { reloadCalendar } from '../../../lib/calendar/calendar.svelte';
  import { clearGameSources } from '../../../lib/calendar/editing/calendarFiltersApi';
  import type { GameKey, SourceReport } from '../../../lib/calendar/calendarTypes';
  import { askConfirm, showMessage } from '../../../lib/dialogs/dialogs.svelte';

  interface Props {
    games: { key: GameKey; label: string; enabled: boolean }[];
    /** the sources report after a clear refetched them */
    onreport: (report: SourceReport) => void;
  }

  let { games, onreport }: Props = $props();

  let clearing = $state<GameKey | null>(null);
  /** what each clear made since this opened removed */
  let cleared = $state<Partial<Record<GameKey, string>>>({});

  async function clear(game: { key: GameKey; label: string }): Promise<void> {
    const question = `Do you want to delete every ${game.label} event and fetch them again?\n`
      + 'Your custom events will not be removed.';
    if (!(await askConfirm(`Clear ${game.label}?`, question, 'Clear'))) {
      return;
    }
    clearing = game.key;
    try {
      const reply = await clearGameSources(game.key);
      onreport(reply.sources);
      await reloadCalendar();
      cleared[game.key] = `${reply.removed} event${(reply.removed === 1) ? '' : 's'} cleared and fetched again.`;
    } catch (failure) {
      await showMessage(`Couldn't clear ${game.label}`, errorText(failure));
    } finally {
      clearing = null;
    }
  }
</script>

<div class="line-group">
  <div class="line-group-head"><span>Clear</span></div>
  <div class="line-group-body">
    {#each games.filter((game) => game.enabled) as game (game.key)}
      <div class="settings-row" data-clear-game={game.key}>
        <div>
          <div>{game.label}</div>
          <div class="desc" role="status">{cleared[game.key] ?? 'Delete the events and fetch them again. Custom events are not removed.'}</div>
        </div>
        <button disabled={clearing !== null} onclick={() => void clear(game)}>{(clearing === game.key) ? 'Clearing...' : 'Clear'}</button>
      </div>
    {/each}
  </div>
</div>
