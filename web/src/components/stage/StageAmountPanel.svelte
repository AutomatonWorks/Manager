<script lang="ts">
  /* The third column of the stage modal (Ultra's stage image, amount, coffee and preview block). */
  import NumberStepper from '../settings/NumberStepper.svelte';
  import StageAlerts from './StageAlerts.svelte';
  import { amountSpec, coffeeView, prefillNote, type PreviewView } from '../../lib/stages/stageModal';
  import type { AmountFlow, Prefill, StageTypeInfo } from '../../lib/stages/stageApi';
  import type { Account } from '../../lib/settings/settingsSession';

  interface Props {
    flow: AmountFlow | 'preset';
    type: StageTypeInfo | undefined;
    /** the picked stage's image key, '' while no stage with one is picked */
    image: string;
    amount: number;
    espresso: boolean;
    /** today's dailies, and so the coffee, are done (the HoYoLAB notes or the automaton's Dailies lock) */
    dailiesDone: boolean;
    /** the automaton offers its preset coffee as a setting */
    presetCoffee: boolean;
    prefill: Prefill;
    preview: PreviewView;
    previewError: string;
    /** why the run cannot start (no accounts, no preset stage setting), else '' */
    problem: string;
    accounts: Account[];
    account: string;
    onamount: (value: unknown) => void;
    onespresso: (value: boolean) => void;
    onaccount: (id: string) => void;
  }

  let {
    flow,
    type,
    image,
    amount,
    espresso,
    dailiesDone,
    presetCoffee,
    prefill,
    preview,
    previewError,
    problem,
    accounts,
    account,
    onamount,
    onespresso,
    onaccount,
  }: Props = $props();

  const spec = $derived(amountSpec(type));
  const coffee = $derived(coffeeView(flow, type?.coffee ?? 'choose', { espresso, dailiesDone, presetChoice: presetCoffee }));
  const note = $derived(prefillNote(flow, type, prefill));
</script>

<div class="zzz-col zzz-col-preview">
  {#if image !== ''}
    <div class="zzz-img-wrap"><img src={`/api/zzz/stage-image/${encodeURIComponent(image)}`} alt="" /></div>
  {/if}
  {#if (flow === 'preset') && (accounts.length > 1)}
    <div class="zzz-field">
      <label for="zzzAccount">Account</label>
      <select id="zzzAccount" value={account} onchange={(event) => onaccount(event.currentTarget.value)}>
        {#each accounts as option (option.id)}
          <option value={option.id}>{option.name}</option>
        {/each}
      </select>
    </div>
  {/if}
  <div class="zzz-inline">
    {#if flow !== 'preset'}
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
          <span class="zzz-coffee-heading">Coffee selection</span>
          <div class="zzz-coffee-row" class:disabled={coffee.locked}>
            <label>
              <input
                type="checkbox"
                checked={espresso && !coffee.locked}
                disabled={coffee.locked}
                onchange={(event) => onespresso(event.currentTarget.checked)}
              />
              <span>{coffee.label}</span>
            </label>
          </div>
        {/if}
      </div>
    {/if}
  </div>
  {#if flow === 'preset'}
    <p class="zzz-prefill-note">Spends all available battery.</p>
  {:else if note !== null}
    <p class="zzz-prefill-note" class:stale={note.stale}>{note.text}</p>
  {/if}
  <div class="zzz-preview" aria-live="polite">
    {#each preview.lines as line (line.label)}
      <div class="zzz-preview-line"><span>{line.label}</span><span>{line.value}</span></div>
    {/each}
  </div>
  <StageAlerts messages={[problem, preview.note, previewError]} />
</div>
