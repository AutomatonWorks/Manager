<script lang="ts">
  /* Settings > Alert thresholds (Ultra's thresholds tab): a General segment and one per game, then a row per line
     with its Urgent / Warn / Lead time fields. General holds the lines every game has (events, the limited banner):
     the server keeps them per game, so a General edit is written to every game, and opening the tab lines the games
     up with the first one. Edits only the draft table; the modal's Save sends it. */
  import { untrack } from 'svelte';
  import NumberStepper from '../settings/NumberStepper.svelte';
  import { gameInfo } from '../../lib/calendar/calendar.svelte';
  import type { GameKey } from '../../lib/calendar/calendarTypes';
  import { FIELD_SHAPES, thresholdUnitNote, type ThresholdData } from '../../lib/settings/thresholdsApi';

  const GENERAL = 'general';
  const GENERAL_LINES = ['events', 'banner'];

  let { data = $bindable() }: { data: ThresholdData } = $props();

  let active = $state<string>(GENERAL);

  // the games the General lines are written to: every one that has them
  function gamesWith(line: string): GameKey[] {
    return data.games.filter((game) => data.thresholds[game]?.[line] !== undefined);
  }

  untrack(() => {
    for (const line of GENERAL_LINES) {
      const [first, ...rest] = gamesWith(line);
      for (const game of rest) {
        data.thresholds[game]![line] = { ...data.thresholds[first]![line] };
      }
    }
  });

  const rows = $derived.by(() => {
    if (active === GENERAL) {
      const first = data.games[0];
      return (data.fields[first] ?? []).filter(({ line }) => GENERAL_LINES.includes(line)).map((row) => ({ ...row, game: first }));
    }
    const game = active as GameKey;
    return (data.fields[game] ?? []).filter(({ line }) => !GENERAL_LINES.includes(line)).map((row) => ({ ...row, game }));
  });

  // the typed number as is; the modal clamps the table to each field's range when it saves
  function setField(line: string, field: string, value: number | string): void {
    const parsed = parseFloat(String(value));
    if (Number.isNaN(parsed)) {
      return;
    }
    const games = (active === GENERAL) ? gamesWith(line) : [active as GameKey];
    for (const game of games) {
      data.thresholds[game]![line][field] = parsed;
    }
  }
</script>

{#if data.games.length === 0}
  <div class="empty">No games to show.</div>
{:else}
  <div class="seg" role="tablist" aria-label="Game">
    <button type="button" role="tab" class="seg-btn" class:active={active === GENERAL} aria-selected={active === GENERAL} onclick={() => (active = GENERAL)}
      >General</button
    >
    {#each data.games as game (game)}
      <button type="button" role="tab" class="seg-btn" class:active={active === game} aria-selected={active === game} onclick={() => (active = game)}
        >{gameInfo(game)?.label ?? game}</button
      >
    {/each}
  </div>
  {#each rows as { line, label, game } (line)}
    {@const values = data.thresholds[game]?.[line] ?? {}}
    <div class="th-row" data-line={line}>
      <div class="th-title">{label}<span class="th-unit-note">{thresholdUnitNote(values)}</span></div>
      <div class="th-inputs">
        {#each FIELD_SHAPES.filter(([field]) => field in values) as [field, colour, text, unit, min, max, step] (field)}
          <label class="th-field {colour}"
            ><span class="th-field-label">{text}</span>
            <NumberStepper
              id={`th-${active}-${line}-${field}`}
              value={values[field]}
              {min}
              {max}
              {step}
              {unit}
              disabled={false}
              onchange={(value) => setField(line, field, value)}
            /></label
          >
        {/each}
      </div>
    </div>
  {/each}
{/if}
