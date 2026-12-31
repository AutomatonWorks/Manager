<script lang="ts">
  /* Settings > Sources: the two calendar sources, one switch each for every game (when one last fetched, how many
     items it has on the calendar now, which games' last fetch failed and why), then the filter rules. A source
     switched off is not fetched for any game and its items are hidden and never notify until it is back on; nothing
     is deleted. Everything edits a draft the modal's Save commits, bar Clear (ClearSourcesGroup), which acts at once. */
  import ClearSourcesGroup from './ClearSourcesGroup.svelte';
  import FilterRulesList from './FilterRulesList.svelte';
  import { SOURCE_LABELS } from '../../../lib/calendar/editing/calendarFilters';
  import { absDate } from '../../../lib/calendar/rows/calendarRows';
  import type { FilterRule, GameKey, SourceName, SourceReport } from '../../../lib/calendar/calendarTypes';
  import type { SourcesDraft } from '../../../lib/settings/sourcesDraft';

  interface Props {
    draft: SourcesDraft;
    /** the last fetches, as the server reported them when Settings opened */
    report: SourceReport;
    /** for the names of the games whose fetch failed, and the games Clear lists */
    games: { key: GameKey; label: string; enabled: boolean }[];
    /** a new rule to open the editor on ("Hide events like this...") */
    startRule: FilterRule | null;
    onstarted: () => void;
    /** the sources report after Clear refetched a game */
    onreport: (report: SourceReport) => void;
  }

  let { draft = $bindable(), report, games, startRule, onstarted, onreport }: Props = $props();

  const SOURCES: SourceName[] = ['ennead', 'automatonworks'];

  function gameLabel(game: GameKey): string {
    return games.find((entry) => entry.key === game)?.label ?? game;
  }
</script>

<div class="line-group">
  <div class="line-group-head"><span>Calendar sources for all games</span></div>
  <div class="line-group-body">
    {#each SOURCES as source (source)}
      {@const info = report[source]}
      <div class="settings-row source-row" data-source={source}>
        <div>
          <span>{SOURCE_LABELS[source]}</span>
          {#if info !== undefined}
            <span class="sub">{info.okAt === null ? 'Never fetched' : `Fetched ${absDate(info.okAt)}`}</span>
            {#each info.errors as failure (failure.game)}
              <span class="source-error">{gameLabel(failure.game)}: {failure.error}</span>
            {/each}
          {/if}
        </div>
        {#if info !== undefined}
          <span class="source-count">{info.shown} shown</span>
        {/if}
        <label class="switch"
          ><input type="checkbox" aria-label={SOURCE_LABELS[source]} bind:checked={draft.switches[source]} /><span class="track"></span></label
        >
      </div>
    {/each}
  </div>
</div>
<ClearSourcesGroup {games} {onreport} />
<FilterRulesList bind:draft {startRule} {onstarted} />
