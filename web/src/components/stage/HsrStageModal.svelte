<script lang="ts">
  /* The HSR stage modal: the shared one (StagePicker, StageModalFrame) with Trailblaze Power, Quick Farm where ZZZ has
     its coffee, and the weekly boss of a preset run. The stages come from the automaton's own catalog, which carries
     every rule the picker needs. No Optimize: HSR has no such button (OPTIMIZE_RUNS). */
  import { untrack } from 'svelte';
  import NumberStepper from '../settings/NumberStepper.svelte';
  import StageModalFrame from './StageModalFrame.svelte';
  import { cachedHsrPrefill } from '../../lib/clients/automatonCache';
  import {
    availablePower,
    clampPower,
    echoAttemptsLeft,
    fetchHsrPreview,
    hasWeeklyEcho,
    hsrPick,
    hsrPreviewView,
    NO_HSR_PREFILL,
    ORNAMENT_EXTRACTION,
    POWER_MAX,
    powerNote,
    savedAttempts,
    type HsrPrefill,
    type HsrPreview,
    type HsrPreviewQuery,
  } from '../../lib/hsr/hsrPower';
  import type { StageType } from '../../lib/settings/settingsSchema';
  import { entrySchema } from '../../lib/stages/stageAccount';
  import { StagePicker, type StageModalProps } from '../../lib/stages/stagePicker.svelte';

  const props: StageModalProps = $props();

  // null until someone types an amount: it follows the stage type then
  let typed = $state<number | null>(null);
  let quickFarmOn = $state(false);

  const picker: StagePicker<StageType, HsrPrefill, HsrPreviewQuery, HsrPreview> = new StagePicker(untrack(() => props), {
    types: async () => {
      const types = entrySchema(props.entry)?.stages?.types ?? [];
      return picker.preset ? types.filter((type) => type.preset_allowed !== false) : types;
    },
    reading: cachedHsrPrefill,
    noReading: NO_HSR_PREFILL,
    query,
    preview: fetchHsrPreview,
    pick: (picked) => hsrPick(picked, power, quickFarm === true),
  });

  // null where the stage type or the flow has no Quick Farm to choose
  const quickFarm = $derived<boolean | null>((!picker.preset) && (picker.type?.quick_farm === true) ? quickFarmOn : null);
  const immersifiers = $derived(picker.typeId === ORNAMENT_EXTRACTION ? picker.counts.immersifiers : undefined);
  const coupons = $derived(picker.type?.quick_farm === true ? picker.counts.coupons : undefined);
  const available = $derived(availablePower(picker.reading, immersifiers));
  const power = $derived(typed ?? available);
  const view = $derived(hsrPreviewView(picker.preview, { quickFarm: quickFarm === true, immersifiers, coupons }));

  // The preset flow spends whatever the game holds; without a reading there is nothing to preview (the run still
  // starts and reads its own).
  function query(): HsrPreviewQuery | null {
    const { typeId, stageId, preset, reading, locks, values } = picker;
    if ((typeId === null) || (stageId === null) || (preset && !reading.available)) {
      return null;
    }
    return {
      typeId,
      amount: preset ? available : power,
      immersifiers: immersifiers?.count ?? 0,
      echoLeft: echoAttemptsLeft(reading, locks),
      attemptsPerRun: savedAttempts(values),
      // only the preset runs fight the weekly boss
      weeklyEcho: preset && hasWeeklyEcho(values),
    };
  }
</script>

<StageModalFrame {picker} game="hsr" energy="Trailblaze Power" {view} note={powerNote(picker.reading)}>
  {#snippet inputs()}
    {#if !picker.preset}
      <div class="zzz-field" id="zzzAmountRow">
        <label for="hsrAmount">Trailblaze Power</label>
        <NumberStepper id="hsrAmount" value={power} min={0} max={POWER_MAX} disabled={false} onchange={(value) => (typed = clampPower(value))} />
      </div>
    {/if}
    {#if quickFarm !== null}
      <div class="zzz-coffee-col">
        <span class="zzz-coffee-heading">Quick Farm</span>
        <div class="zzz-coffee-row">
          <label>
            <input type="checkbox" bind:checked={quickFarmOn} />
            <span>{quickFarm ? 'Use coupons' : 'Weekly limits'}</span>
          </label>
        </div>
      </div>
    {/if}
  {/snippet}
</StageModalFrame>
