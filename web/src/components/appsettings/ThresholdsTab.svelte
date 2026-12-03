<script lang="ts">
  /* Settings > Alert thresholds (Ultra's thresholds tab): one pill per game, then a row per line with its Urgent /
     Warn / Lead time fields. Edits only the draft table; the modal's Save sends it. */
  import { untrack } from 'svelte';
  import NumberStepper from '../settings/NumberStepper.svelte';
  import { gameInfo } from '../../lib/calendar.svelte';
  import type { GameKey } from '../../lib/calendarTypes';
  import { FIELD_SHAPES, type ThresholdData } from '../../lib/thresholdsApi';

  let { data = $bindable() }: { data: ThresholdData } = $props();

  let active = $state<GameKey | undefined>(untrack(() => data.games[0]));

  // the typed number as is; the modal clamps the table to each field's range when it saves
  function setField(game: GameKey, line: string, field: string, value: number | string): void {
    const table = data.thresholds[game];
    const parsed = parseFloat(String(value));
    if ((table !== undefined) && !Number.isNaN(parsed)) {
      table[line][field] = parsed;
    }
  }
</script>

{#if active === undefined}
  <div class="empty">No games to show.</div>
{:else}
  <div class="subtabs" role="tablist">
    {#each data.games as game (game)}
      <button type="button" role="tab" class:active={active === game} aria-selected={active === game} onclick={() => (active = game)}
        >{gameInfo(game)?.label ?? game}</button
      >
    {/each}
  </div>
  {#each data.fields[active] ?? [] as { line, label } (line)}
    {@const values = data.thresholds[active]?.[line] ?? {}}
    <div class="th-row" data-line={line}>
      <div>{label}</div>
      <div class="th-inputs">
        {#each FIELD_SHAPES.filter(([field]) => field in values) as [field, colour, text, min, max, step] (field)}
          <label class="th-field {colour}"
            ><span class="th-field-label">{text}</span>
            <NumberStepper
              id={`th-${active}-${line}-${field}`}
              value={values[field]}
              {min}
              {max}
              {step}
              disabled={false}
              onchange={(value) => setField(active as GameKey, line, field, value)}
            /></label
          >
        {/each}
      </div>
    </div>
  {/each}
{/if}
