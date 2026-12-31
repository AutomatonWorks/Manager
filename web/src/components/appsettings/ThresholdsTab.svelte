<script lang="ts">
  import { tick } from 'svelte';
  import DurationField from '../calendar/item/DurationField.svelte';
  import NumberStepper from '../settings/NumberStepper.svelte';
  import { gameInfo } from '../../lib/calendar/calendar.svelte';
  import type { GameKey } from '../../lib/calendar/calendarTypes';
  import { durationText, parseDuration } from '../../lib/calendar/editing/thresholdDuration';
  import { commonValue, FIELD_SHAPES, leadProblem, MAX_LEAD_HOURS, type SharedEdits, type ThresholdData } from '../../lib/settings/thresholdsApi';

  let { data = $bindable(), shared = $bindable() }: { data: ThresholdData; shared: SharedEdits } = $props();
  let active = $state<GameKey | 'general'>('general');
  let leadField: DurationField | undefined = $state();

  const initialLead = $derived(commonValue(data, 'events', 'lead_h'));
  const leadDefault = $derived(initialLead === null ? 'Mixed' : durationText(initialLead));
  const leadHours = $derived(parseDuration(shared.leadText ?? '') ?? initialLead);

  function isShared(line: string): line is 'events' | 'banner' {
    return (line === 'events') || (line === 'banner');
  }

  const rows = $derived.by(() => {
    const game = (active === 'general') ? data.games[0] : active;
    return (data.fields[game] ?? []).filter(({ line }) => isShared(line) === (active === 'general')).map(({ line, label }) => {
      const values = data.thresholds[game]?.[line] ?? {};
      const fields = FIELD_SHAPES.filter(([key]) => key in values).map(([key, colour, text, unit, min, max, step]) => ({
        key, colour, text, unit, min, max, step,
        value: isShared(line) ? (shared[line][key] ?? commonValue(data, line, key)) : values[key],
      }));
      return { line, label: (line === 'events') ? 'Ending events' : label, fields };
    });
  });
  const mixed = $derived((active === 'general') && ((leadHours === null) || rows.some((row) => row.fields.some((field) => field.value === null))));

  export async function focusLead(): Promise<void> {
    active = 'general';
    await tick();
    leadField?.focus();
  }

  function setField(line: string, key: string, value: number | string): void {
    const parsed = parseFloat(String(value));
    if (isShared(line)) {
      if (Number.isNaN(parsed)) {
        delete shared[line][key];
      } else {
        shared[line][key] = parsed;
      }
    } else if ((active !== 'general') && !Number.isNaN(parsed)) {
      data.thresholds[active]![line][key] = parsed;
    }
  }
</script>

{#if data.games.length === 0}
  <div class="empty">No games to show.</div>
{:else}
  <div class="seg th-games" role="tablist" aria-label="Game">
    <button type="button" role="tab" class="seg-btn" class:active={active === 'general'} aria-selected={active === 'general'}
      onclick={() => (active = 'general')}>All games</button>
    {#each data.games as game (game)}
      <button type="button" role="tab" class="seg-btn" class:active={active === game} aria-selected={active === game}
        onclick={() => (active = game)}>{gameInfo(game)?.label ?? game}</button>
    {/each}
  </div>
  {#if active === 'general'}
    <section class="th-upcoming" class:mixed={leadHours === null}>
      <h3>Upcoming events</h3>
      <DurationField bind:this={leadField} id="global-lead" label="Show before start"
        text={shared.leadText ?? ((initialLead === null) ? '' : leadDefault)} placeholder={leadDefault}
        hours={leadHours} minHours={1} maxHours={MAX_LEAD_HOURS} problem={leadProblem(shared.leadText)}
        onchange={(text) => (shared.leadText = text)} />
    </section>
  {/if}
  <div class="th-columns" aria-hidden="true">
    <span>{active === 'general' ? '' : 'Hours remaining'}</span>
    <span class="amber">Warning</span>
    <span class="red">Urgent</span>
  </div>
  {#each rows as { line, label, fields } (line)}
    <div class="th-row" data-line={line}>
      <div class="th-title">
        {label}
        {#if active === 'general'}
          <span class="sub">{line === 'events' ? '% of event duration left' : 'Hours remaining'}</span>
        {/if}
      </div>
      {#each fields as { key, colour, text, unit, min, max, step, value } (key)}
        <div class="th-field {colour}" class:mixed={value === null}>
          <span class="th-field-label">{text}</span>
          <NumberStepper id={`th-${active}-${line}-${key}`} label={`${label} ${text} (${unit})`}
            {value} placeholder={value === null ? 'Mixed' : undefined} {min} {max} {step} {unit} disabled={false}
            onchange={(next) => setField(line, key, next)} />
        </div>
      {/each}
      {#if fields.length === 1}<span class="th-na" aria-hidden="true">-</span>{/if}
    </div>
  {/each}
  {#if mixed}<p class="sub">Mixed values stay unchanged until you edit them.</p>{/if}
{/if}
