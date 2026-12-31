<script lang="ts">
  /* Settings > Sources > Reset imported events: one game's calendar from scratch. Deletes its Ennead and AutomatonWorks API events,
     with what was marked done, snoozed or reminded on them, and fetches both sources again; custom events stay
     (server: eventcalendar/timing/SourceReset.py). Acts at once after a confirm, not through the modal's Save. */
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
    const question = 'Manager will delete and fetch imported events again. '
      + 'You will lose edits, reminders, snoozes, completion marks and duplicate links.\n\n'
      + 'Custom events and filter rules stay.';
    if (!(await askConfirm(`Reset imported events for ${game.label}?`, question, 'Reset events', 'Cancel', true))) {
      return;
    }
    clearing = game.key;
    try {
      const reply = await clearGameSources(game.key);
      onreport(reply.sources);
      await reloadCalendar();
      cleared[game.key] = `${reply.removed} imported event${(reply.removed === 1) ? '' : 's'} removed.`;
    } catch (failure) {
      await showMessage(`Couldn't reset events for ${game.label}`, errorText(failure));
    } finally {
      clearing = null;
    }
  }
</script>

<div class="line-group">
  <div class="line-group-head"><span>Reset imported events</span></div>
  <div class="line-group-body">
    <p class="sub">Delete and fetch imported events again. Custom events stay.</p>
    {#each games.filter((game) => game.enabled) as game (game.key)}
      <div class="settings-row" data-clear-game={game.key}>
        <div>
          <div>{game.label}</div>
          <div class="sub" role="status">{cleared[game.key] ?? ''}</div>
        </div>
        <button class="source-danger" disabled={clearing !== null} onclick={() => void clear(game)}>{(clearing === game.key) ? 'Resetting...' : 'Reset...'}</button>
      </div>
    {/each}
  </div>
</div>

<style>
  p.sub {
    margin-top: 8px;
  }
</style>
