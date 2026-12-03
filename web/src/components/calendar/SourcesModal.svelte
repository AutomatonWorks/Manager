<script lang="ts">
  /* Each game's server region (it sets the daily and weekly reset and where the sources' times land) and the report
     comparing the two sources, there to validate the AutomatonWorks API's scraper: matched items whose dates
     differ, and items only one source lists. */
  import { onMount } from 'svelte';
  import Modal from '../modal/Modal.svelte';
  import { calendar, changeRegion, loadDiscrepancies } from '../../lib/calendar.svelte';
  import { absDate } from '../../lib/calendarRows';
  import type { Discrepancies, GameKey, ItemBrief, Region } from '../../lib/calendarTypes';

  let { onclose }: { onclose: () => void } = $props();

  let report = $state<Discrepancies | null>(null);
  let loading = $state(true);

  async function load(): Promise<void> {
    loading = true;
    report = await loadDiscrepancies();
    loading = false;
  }

  onMount(() => {
    void load();
  });

  async function onRegion(game: GameKey, select: HTMLSelectElement, was: Region): Promise<void> {
    if (await changeRegion(game, select.value as Region)) {
      await load();
    } else {
      // refused: the select goes back to what the server still has
      select.value = was;
    }
  }

  function span(item: ItemBrief): string {
    return `${absDate(item.startTime)} to ${absDate(item.endTime)}`;
  }
</script>

{#snippet briefList(title: string, items: ItemBrief[])}
  {#if items.length > 0}
    <div class="cal-section">{title} ({items.length})</div>
    {#each items as item (item.key)}
      <div class="disc-item"><span class="disc-name">{item.name}</span><span class="sub">{span(item)}</span></div>
    {/each}
  {/if}
{/snippet}

<Modal id="calSourcesModal" titleId="calSourcesTitle" {onclose}>
  {#snippet head()}
    <h2 id="calSourcesTitle">Calendar sources</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    {#each calendar.payload?.games ?? [] as game (game.key)}
      {@const found = report?.[game.key] ?? null}
      <div class="line-group" data-game={game.key}>
        <div class="line-group-head"><span>{game.label}</span></div>
        <div class="line-group-body">
          <div class="settings-row">
            <div><label for="region-{game.key}">Server region</label></div>
            <select
              id="region-{game.key}"
              value={game.region}
              onchange={(event) => void onRegion(game.key, event.currentTarget, game.region)}
            >
              {#each calendar.payload?.regions ?? [] as region (region.key)}
                <option value={region.key}>{region.label} (UTC{region.utcOffsetHours >= 0 ? '+' : ''}{region.utcOffsetHours})</option>
              {/each}
            </select>
          </div>
          {#if loading}
            <div class="empty">Loading...</div>
          {:else if found === null}
            <div class="empty">Not compared yet: both sources have to be fetched first.</div>
          {:else}
            <div class="sub disc-summary">Checked {absDate(found.checkedAt)}: {found.matched} matched.</div>
            {#if found.differentDates.length > 0}
              <div class="cal-section">Different dates ({found.differentDates.length})</div>
              {#each found.differentDates as pair (pair.ennead.key)}
                <div class="disc-item">
                  <span class="disc-name">{pair.ennead.name}</span>
                  <span class="sub">Ennead: {span(pair.ennead)}</span>
                  <span class="sub">API: {span(pair.api)}</span>
                </div>
              {/each}
            {/if}
            {@render briefList('Only in Ennead', found.onlyEnnead)}
            {@render briefList('Only in the AutomatonWorks API', found.onlyApi)}
          {/if}
        </div>
      </div>
    {/each}
  </div>
</Modal>
