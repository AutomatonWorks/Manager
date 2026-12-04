<script lang="ts">
  /* The ZZZ stage-select modal (Ultra's zzz/stage_select.js): one layout for every trigger that farms a picked
     stage.
       combat       a macro whose stage picker is "combat": amount sent, no coffee
       interactive  a macro whose stage picker is "interactive": amount and coffee sent
       preset       a launch mode that needs a stage: the account's preset stage (and preset coffee, where the
                    automaton offers it) is written first, then the mode launches; no amount, the run spends
                    everything, so the preview uses the battery HoYoLAB last reported
     Combat and interactive send the macro with a pick (typeId, stageId, amount, espresso). */
  import { onMount, untrack } from 'svelte';
  import Modal from '../modal/Modal.svelte';
  import StageAmountPanel from './StageAmountPanel.svelte';
  import StageLists from './StageLists.svelte';
  import { errorText, type AutomatonEntry } from '../../lib/api';
  import type { StageTarget } from '../../lib/clients';
  import { showMessage, toast } from '../../lib/dialogs.svelte';
  import { dispatchRun } from '../../lib/runCommand';
  import { readAccount, type Account } from '../../lib/settingsSession';
  import type { SettingValues } from '../../lib/settingsSchema';
  import {
    coffeeValue,
    entrySchema,
    loadStageAccounts,
    maxCardsField,
    presetCoffeeField,
    presetStageField,
    runPreset,
    saveCards,
    savedCards,
    savedEspresso,
    savedStage,
  } from '../../lib/stageAccount';
  import {
    fetchOptimize,
    fetchPrefill,
    fetchPreview,
    fetchStages,
    NO_PREFILL,
    type AmountFlow,
    type PickQuery,
    type Prefill,
    type PreviewReply,
    type StageTypeInfo,
  } from '../../lib/stageApi';
  import { amountSpec, clampAmount, confirmLabel, macroPick, previewView, startingStage } from '../../lib/stageModal';

  interface Props {
    clientId: string;
    hostname: string;
    entry: AutomatonEntry;
    target: StageTarget;
    onclose: () => void;
  }

  let { clientId, hostname, entry, target, onclose }: Props = $props();

  // what the modal was opened for does not change while it is open
  const { automaton, stageKey, cardsKey, coffeeKey, amountFlow } = untrack(() => {
    const schema = entrySchema(entry);
    return {
      automaton: entry.id,
      stageKey: presetStageField(schema)?.key,
      cardsKey: maxCardsField(schema)?.key,
      coffeeKey: presetCoffeeField(schema)?.key,
      amountFlow: (target.flow === 'preset' ? null : target.flow) as AmountFlow | null,
    };
  });

  let allTypes = $state<StageTypeInfo[]>([]);
  let loading = $state(true);
  let typeId = $state<number | null>(null);
  let stageId = $state<number | null>(null);
  // battery and runs are separate values: switching to Notorious Hunt and back must not swap one for the other
  let battery = $state(0);
  let runs = $state(1);
  let espresso = $state(false);
  let cards = $state(5);
  let cardsOptimized = $state(false);
  let accounts = $state<Account[]>([]);
  let account = $state('');
  let accountProblem = $state('');
  let preview = $state<PreviewReply | null>(null);
  let previewError = $state('');
  let working = $state(false);
  let prefill = $state<Prefill>(NO_PREFILL);
  let previewSeq = 0;

  const types = $derived(amountFlow === null ? allTypes.filter((type) => type.presetAllowed) : allTypes);
  const type = $derived(types.find((candidate) => candidate.id === typeId));
  const amount = $derived(type?.unit === 'runs' ? runs : battery);
  const dailiesDone = $derived(prefill.available && prefill.dailiesDone);
  const view = $derived(previewView(preview));
  const problem = $derived(amountFlow !== null ? '' : accountProblem || (stageKey === undefined ? 'This automaton has no preset stage setting.' : ''));

  function placeStage(saved: { type: number; stage: number } | null): void {
    const start = startingStage(types, saved);
    typeId = start?.typeId ?? null;
    stageId = start?.stageId ?? null;
  }

  async function loadAccount(): Promise<SettingValues | null> {
    try {
      const loaded = await loadStageAccounts(clientId, automaton);
      accounts = loaded.accounts;
      account = loaded.account;
      cards = savedCards(loaded.values, cardsKey);
      if (amountFlow === null) {
        espresso = savedEspresso(loaded.values, coffeeKey);
      }
      if (loaded.accounts.length === 0) {
        accountProblem = 'This automaton has no accounts yet.';
      }
      return loaded.values;
    } catch (error) {
      // combat and interactive only lose the card count; the preset flow cannot write without an account
      accountProblem = errorText(error);
      return null;
    }
  }

  onMount(() => {
    let closed = false;
    Promise.all([fetchStages(clientId, automaton), loadAccount(), fetchPrefill()])
      .then(([found, values, reading]) => {
        if (closed) {
          return;
        }
        allTypes = found;
        prefill = reading;
        placeStage((amountFlow === null) && (stageKey !== undefined) && (values !== null) ? savedStage(values, stageKey) : null);
        // the reading lands in the battery field; Notorious Hunt's runs are never guessed from it
        if ((amountFlow !== null) && reading.available && (type?.unit !== 'runs')) {
          setAmount(reading.batteryCurrent);
        }
        loading = false;
      })
      .catch(async (error: unknown) => {
        if (!closed) {
          await showMessage("Couldn't open the stage picker", errorText(error));
          onclose();
        }
      });
    return () => {
      closed = true;
    };
  });

  function selectType(id: number): void {
    typeId = id;
    stageId = types.find((candidate) => candidate.id === id)?.stages[0]?.id ?? null;
    if ((amountFlow !== null) && (types.find((candidate) => candidate.id === id)?.coffee === 'off')) {
      espresso = false;
    }
  }

  function setAmount(value: unknown): void {
    const clamped = clampAmount(amountSpec(type), value);
    if (type?.unit === 'runs') {
      runs = clamped;
    } else {
      battery = clamped;
    }
  }

  // The preset flow spends whatever the game holds, so its amount is HoYoLAB's battery; without a reading there is
  // nothing to preview (the run still starts and reads its own).
  function query(): PickQuery | null {
    if ((typeId === null) || (stageId === null)) {
      return null;
    }
    const flow = amountFlow ?? 'preset';
    const pickAmount = amountFlow === null ? (prefill.available ? prefill.batteryCurrent : 0) : amount;
    return { automaton, flow, typeId, stageId, amount: pickAmount, espresso, dailiesDone, cards };
  }

  $effect(() => {
    const request = (amountFlow === null) && (!prefill.available) ? null : query();
    const seq = ++previewSeq;
    previewError = '';
    if (request === null) {
      preview = null;
      return;
    }
    fetchPreview(clientId, request)
      .then((reply) => {
        if (seq === previewSeq) {
          preview = reply;
        }
      })
      .catch((error: unknown) => {
        if (seq === previewSeq) {
          preview = null;
          previewError = errorText(error);
        }
      });
  });

  // Fills the controls in and previews; deliberately does NOT start the run, so the user sees what it chose.
  async function optimize(): Promise<void> {
    const request = query();
    if (request === null) {
      return;
    }
    working = true;
    try {
      const reply = await fetchOptimize(clientId, request);
      if (!reply.applies) {
        toast('Nothing to optimize for this stage type');
      } else if (reply.runs.length === 0) {
        toast('Not enough battery for a run');
      } else {
        // the coffee is the user's to pick only where it is drunk: inert in the combat flow's math
        if ((type?.coffee === 'choose') && (amountFlow !== 'combat') && ((amountFlow !== null) || (coffeeKey !== undefined))) {
          espresso = reply.espresso;
        }
        if (reply.cardsApply) {
          cards = reply.cards;
          cardsOptimized = true;
        }
        toast(`${reply.runs.length} run${reply.runs.length === 1 ? '' : 's'} (${reply.runs.join(', ')})`);
      }
    } catch (error) {
      await showMessage("Couldn't optimize", errorText(error));
    } finally {
      working = false;
    }
  }

  // A macro reads max cards per run from the account, so what Optimize chose only takes effect once it is saved
  // there. Best effort: a failure must not block the run the user asked for.
  async function persistCards(): Promise<void> {
    if ((!cardsOptimized) || (!type?.cardsAdjustable) || (cardsKey === undefined) || (account === '')) {
      return;
    }
    const failure = await saveCards(clientId, automaton, account, cardsKey, cards);
    if (failure) {
      toast(`Couldn't save max cards: ${failure}`);
    }
  }

  async function chooseAccount(id: string): Promise<void> {
    account = id;
    try {
      const read = await readAccount(clientId, automaton, id);
      placeStage(stageKey === undefined ? null : savedStage(read.values, stageKey));
      espresso = savedEspresso(read.values, coffeeKey);
    } catch (error) {
      await showMessage("Couldn't read the account", errorText(error));
    }
  }

  async function start(): Promise<void> {
    if ((typeId === null) || (stageId === null)) {
      return;
    }
    working = true;
    const accepted = await sendStage(typeId, stageId);
    working = false;
    if (accepted) {
      onclose();
    }
  }

  async function sendStage(pickedType: number, pickedStage: number): Promise<boolean> {
    await persistCards();
    if (amountFlow === null) {
      const extra = coffeeKey === undefined ? {} : { [coffeeKey]: coffeeValue(espresso) };
      return (stageKey !== undefined) && (await runPreset(clientId, automaton, account, stageKey, { type: pickedType, stage: pickedStage }, target.key, extra));
    }
    const pick = macroPick({ typeId: pickedType, stageId: pickedStage, amount, espresso }, amountFlow);
    return dispatchRun(clientId, { automaton, macro: target.key, pick });
  }
</script>

<Modal id="stageSelectModal" titleId="stageModalTitle" {onclose}>
  {#snippet head()}
    <h2 id="stageModalTitle">{target.label}: {automaton} @ {hostname}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <div class="zzz-cols">
      <StageLists {types} {typeId} {stageId} {loading} onselecttype={selectType} onselectstage={(id) => (stageId = id)} />
      <StageAmountPanel
        flow={target.flow}
        {type}
        {amount}
        {espresso}
        {dailiesDone}
        presetCoffee={coffeeKey !== undefined}
        {prefill}
        preview={view}
        {previewError}
        {problem}
        {accounts}
        {account}
        onamount={setAmount}
        onespresso={(value) => (espresso = value)}
        onaccount={(id) => void chooseAccount(id)}
      />
    </div>
  </div>
  {#snippet foot()}
    <button class="quiet" onclick={onclose}>Cancel</button>
    <button
      disabled={working || (stageId === null) || (type?.unit === 'runs')}
      title={type?.unit === 'runs' ? 'Notorious Hunt does not spend battery' : 'Pick the coffee and card count that need the fewest runs'}
      onclick={optimize}>Optimize runs</button
    >
    <button class="primary" disabled={working || loading || (stageId === null) || (problem !== '')} onclick={start}>
      {confirmLabel(view.insufficient)}
    </button>
  {/snippet}
</Modal>
