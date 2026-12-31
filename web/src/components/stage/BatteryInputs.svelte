<script lang="ts">
  /* The ZZZ stage modal's own inputs: the battery (or Notorious Hunt's runs) and the coffee. */
  import NumberStepper from '../settings/NumberStepper.svelte';
  import { amountSpec, type CoffeeView } from '../../lib/stages/stageModal';
  import type { StageTypeInfo } from '../../lib/stages/stageApi';

  interface Props {
    preset: boolean;
    type: StageTypeInfo | undefined;
    amount: number;
    espresso: boolean;
    /** null where there is no coffee to show */
    coffee: CoffeeView | null;
    onamount: (value: unknown) => void;
    onespresso: (value: boolean) => void;
  }

  let { preset, type, amount, espresso, coffee, onamount, onespresso }: Props = $props();

  const spec = $derived(amountSpec(type));
</script>

{#if !preset}
  <div class="zzz-field" id="zzzAmountRow">
    <label for="zzzAmount">{spec.label}</label>
    <NumberStepper id="zzzAmount" value={amount} min={spec.min} max={spec.max} disabled={false} onchange={onamount} />
  </div>
{/if}
{#if coffee !== null}
  <div class="zzz-coffee-col">
    {#if coffee.claimed}
      <p class="zzz-coffee-claimed">Coffee already claimed</p>
    {:else}
      <span class="zzz-coffee-heading" id="coffeeHeading">Coffee</span>
      {#if coffee.locked}
        <div class="zzz-coffee-row">Special only (+80)</div>
      {:else}
        <div class="stage-options" role="group" aria-labelledby="coffeeHeading">
          <button type="button" aria-pressed={!espresso} onclick={() => onespresso(false)}>Special<br />+80</button>
          <button type="button" aria-pressed={espresso} onclick={() => onespresso(true)}>Espresso<br />+60</button>
        </div>
      {/if}
    {/if}
  </div>
{/if}
