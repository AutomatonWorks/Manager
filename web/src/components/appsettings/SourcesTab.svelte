<script lang="ts">
  /* Settings > Sources: each game's two calendar sources (a switch each, when it last fetched, why the last fetch
     failed, how many items it has on the calendar now), then the filter rules. A source switched off is not fetched
     for the game and its items are hidden and never notify until it is back on; nothing is deleted. Everything
     edits a draft the modal's Save commits. */
  import FilterRulesList from './FilterRulesList.svelte';
  import { SOURCE_LABELS } from '../../lib/calendarFilters';
  import { absDate } from '../../lib/calendarRows';
  import type { FilterRule, GameKey, SourceName, SourceReport, SourceStatus } from '../../lib/calendarTypes';
  import type { SourcesDraft } from '../../lib/sourcesDraft';

  interface Props {
    draft: SourcesDraft;
    /** the last fetches, as the server reported them when Settings opened */
    report: SourceReport;
    games: { key: GameKey; label: string }[];
    /** a new rule to open the editor on ("Hide events like this...") */
    startRule: FilterRule | null;
    onstarted: () => void;
  }

  let { draft = $bindable(), report, games, startRule, onstarted }: Props = $props();

  const SOURCES: SourceName[] = ['ennead', 'automatonworks'];

  function statusText(info: SourceStatus): string {
    const fetched = (info.okAt > 0) ? `Fetched ${absDate(info.okAt)}` : 'Never fetched';
    return info.enabled ? `${fetched}, ${info.shown} item${(info.shown === 1) ? '' : 's'} shown` : `${fetched}, off`;
  }
</script>

<p class="sub settings-intro">Where the calendar's events come from, and rules that hide or mute some of them.</p>
{#each games as game (game.key)}
  {@const switches = draft.switches[game.key]}
  {#if switches !== undefined}
    <div class="line-group" data-game={game.key}>
      <div class="line-group-head"><span>{game.label}</span></div>
      <div class="line-group-body">
        {#each SOURCES as source (source)}
          {@const info = report[game.key]?.[source]}
          <div class="settings-row source-row" data-source={source}>
            <div>
              <span>{SOURCE_LABELS[source]}</span>
              {#if info !== undefined}
                <span class="sub">{statusText(info)}</span>
                {#if info.error}
                  <span class="source-error">Last fetch failed: {info.error}</span>
                {/if}
              {/if}
            </div>
            <label class="switch"
              ><input type="checkbox" aria-label={`${SOURCE_LABELS[source]} for ${game.label}`} bind:checked={switches[source]} /><span class="track"></span></label
            >
          </div>
        {/each}
      </div>
    </div>
  {/if}
{/each}
<FilterRulesList bind:draft {startRule} {onstarted} />

<style>
  .settings-intro {
    margin: 0 0 10px;
  }
</style>
