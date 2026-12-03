<script lang="ts">
  /* The third column of the stage modal (Ultra's amount, coffee and preview block). Ultra's stage image goes
     above the amount once the manifest carries one; today it does not, so there is none. */
  import NumberStepper from '../settings/NumberStepper.svelte';
  import { amountSpec, coffeeView, type PreviewView } from '../../lib/stageModal';
  import type { AmountFlow, StageTypeInfo } from '../../lib/stageApi';
  import type { Account } from '../../lib/settingsSession';

  interface Props {
    flow: AmountFlow | 'preset';
    type: StageTypeInfo | undefined;
    amount: number;
    espresso: boolean;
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

  let { flow, type, amount, espresso, preview, previewError, problem, accounts, account, onamount, onespresso, onaccount }: Props = $props();

  const spec = $derived(amountSpec(type));
  const coffee = $derived(coffeeView(flow, type?.coffee ?? 'choose', espresso));
</script>

<div class="zzz-col zzz-col-preview">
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
      </div>
    {/if}
  </div>
  {#if problem}
    <p class="zzz-prefill-note stale">{problem}</p>
  {/if}
  {#if flow === 'preset'}
    <p class="zzz-prefill-note">Spends all available battery.</p>
  {:else if type?.unit !== 'runs'}
    <p class="zzz-prefill-note">No live HoYoLAB battery reading available. Enter an amount manually.</p>
  {/if}
  <div class="zzz-preview" aria-live="polite">
    {#each preview.lines as line (line.label)}
      <div class="zzz-preview-line"><span>{line.label}</span><span>{line.value}</span></div>
    {/each}
    {#if preview.note}
      <div class="zzz-preview-note">{preview.note}</div>
    {/if}
    {#if previewError}
      <div class="zzz-preview-note">{previewError}</div>
    {/if}
  </div>
</div>
