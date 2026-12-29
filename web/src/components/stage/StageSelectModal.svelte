<script lang="ts">
  /* The ZZZ stage-select modal (Ultra's zzz/stage_select.js): one layout for every trigger that farms a picked
     stage.
       combat       a macro whose stage picker is "combat": amount sent, no coffee
       interactive  a macro whose stage picker is "interactive": amount and coffee sent
       preset       a launch mode that needs a stage: the account's preset stage (and preset coffee, where the
                    automaton offers it) is written first, then the mode launches; no amount, the run spends
                    everything, so the preview uses the battery HoYoLAB last reported
     Combat and interactive send the macro with a pick (typeId, stageId, amount, espresso). Opened with `queue` (the
     preset flow only: macros are never queued), confirming stages the pick for a queued step instead of running. */
  import { onMount, untrack } from 'svelte';
  import Modal from '../modal/Modal.svelte';
  import StageAmountPanel from './StageAmountPanel.svelte';
  import StageLists from './StageLists.svelte';
  import { errorText, type AutomatonEntry } from '../../lib/api';
  import { cachedLocks, cachedPrefill, cachedStages, cachedValues } from '../../lib/clients/automatonCache';
  import type { PickedStage, StageQueue, StageTarget } from '../../lib/clients/clients';
  import { showMessage } from '../../lib/dialogs/dialogs.svelte';
  import { dailiesLocked, type AccountLocks } from '../../lib/locks/locks';
  import { askPastLock } from '../../lib/locks/locksApi';
  import { dispatchRun } from '../../lib/runs/commands/runCommand';
  import { type Account } from '../../lib/settings/settingsSession';
  import type { SettingValues } from '../../lib/settings/settingsSchema';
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
  } from '../../lib/stages/stageAccount';
  import {
    fetchOptimize,
    fetchPreview,
    NO_PREFILL,
    type AmountFlow,
    type PickQuery,
    type Prefill,
    type PreviewReply,
    type StageTypeInfo,
  } from '../../lib/stages/stageApi';
  import { amountSpec, clampAmount, confirmLabel, macroPick, previewView, startingStage } from '../../lib/stages/stageModal';

  interface Props {
    clientId: string;
    hostname: string;
    entry: AutomatonEntry;
    target: StageTarget;
    onFinish: string;
    launchAccount?: string;
    queue?: StageQueue;
    onclose: () => void;
  }

  let { clientId, hostname, entry, target, onFinish, launchAccount, queue, onclose }: Props = $props();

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
  // another account's settings are on their way: what is picked is still the previous one's
  let reading = $state(false);
  let preview = $state<PreviewReply | null>(null);
  let previewError = $state('');
  // why Optimize changed nothing; what it did change shows in the controls and the preview
  let optimizeNote = $state('');
  let working = $state(false);
  let prefill = $state<Prefill>(NO_PREFILL);
  let locks = $state<AccountLocks | null>(null);
  let previewSeq = 0;
  let locksSeq = 0;
  let readSeq = 0;

  const types = $derived(amountFlow === null ? allTypes.filter((type) => type.presetAllowed) : allTypes);
  const type = $derived(types.find((candidate) => candidate.id === typeId));
  const amount = $derived(type?.unit === 'runs' ? runs : battery);
  // HoYoLAB lags behind the game, so the automaton's own Dailies lock counts too
  const dailiesDone = $derived((prefill.available && prefill.dailiesDone) || dailiesLocked(locks));
  const view = $derived(previewView(preview));
  let settled = false;

  // a queue caller is always answered, a cancel included
  function close(picked: PickedStage | null = null): void {
    if ((queue !== undefined) && !settled) {
      settled = true;
      queue.resolve(picked);
    }
    onclose();
  }

  const problem = $derived(amountFlow !== null ? '' : accountProblem || (stageKey === undefined ? 'This automaton has no preset stage setting.' : ''));

  function placeStage(saved: { type: number; stage: number } | null): void {
    const start = startingStage(types, saved);
    typeId = start?.typeId ?? null;
    stageId = start?.stageId ?? null;
  }

  async function loadAccount(): Promise<SettingValues | null> {
    try {
      const loaded = await loadStageAccounts(clientId, automaton, launchAccount);
      accounts = loaded.accounts;
      const staged = queue?.initial?.preset;
      account = launchAccount ?? (((staged !== undefined) && loaded.accounts.some((option) => option.id === staged.account)) ? staged.account : loaded.account);
      cards = savedCards(loaded.values, cardsKey);
      if (amountFlow === null) {
        espresso = savedEspresso(staged?.values ?? loaded.values, coffeeKey);
      }
      if (staged !== undefined) {
        return staged.values;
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
    Promise.all([cachedStages(clientId, automaton), loadAccount(), cachedPrefill()])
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
          close();
        }
      });
    return () => {
      closed = true;
      readSeq += 1;
    };
  });

  // The locks of whichever account is picked; until they arrive (or when they can't be read) there is no lock info.
  // Only the account may re-run this: the client poll hands the modal a new entry every few seconds, and refetching
  // on that blanked the locks each time, so the coffee flipped between claimed and selectable.
  $effect(() => {
    const picked = account;
    const seq = ++locksSeq;
    locks = null;
    void untrack(() => cachedLocks(clientId, entry, picked)).then((found) => {
      if (seq === locksSeq) {
        locks = found;
      }
    });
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
    optimizeNote = '';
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
    optimizeNote = '';
    const before = `${cards} ${espresso}`;
    try {
      const reply = await fetchOptimize(clientId, request);
      if (!reply.applies) {
        optimizeNote = 'Nothing to optimize for this stage type.';
      } else if (reply.runs.length === 0) {
        optimizeNote = 'Not enough battery for a run.';
      } else {
        // the coffee is the user's to pick only where it is drunk: inert in the combat flow's math
        if ((type?.coffee === 'choose') && (amountFlow !== 'combat') && ((amountFlow !== null) || (coffeeKey !== undefined))) {
          espresso = reply.espresso;
        }
        if (reply.cardsApply) {
          cards = reply.cards;
          cardsOptimized = true;
        }
        optimizeNote = (before === `${cards} ${espresso}`) ? 'Already the fewest runs.' : '';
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
      await showMessage("Couldn't save max cards", failure);
    }
  }

  async function chooseAccount(id: string): Promise<void> {
    const seq = ++readSeq;
    account = id;
    reading = true;
    try {
      const read = await cachedValues(clientId, automaton, id);
      if (seq === readSeq) {
        placeStage(stageKey === undefined ? null : savedStage(read.values, stageKey));
        placeExtras(read.values);
        reading = false;
      }
    } catch (error) {
      if (seq === readSeq) {
        typeId = null;
        stageId = null;
        placeExtras({});
        reading = false;
        await showMessage("Couldn't read the account", errorText(error));
      }
    }
  }

  function placeExtras(values: SettingValues): void {
    espresso = savedEspresso(values, coffeeKey);
    cards = savedCards(values, cardsKey);
    cardsOptimized = false;
  }

  async function start(): Promise<void> {
    if ((typeId === null) || (stageId === null)) {
      return;
    }
    if ((queue !== undefined) && (stageKey !== undefined)) {
      const picked = queuedStage(stageKey, typeId, stageId);
      await persistCards();
      close(picked);
      return;
    }
    working = true;
    const accepted = await sendStage(typeId, stageId);
    working = false;
    if (accepted) {
      onclose();
    }
  }

  // what the step farms, in words: the queue has no stage list to look the ids up in
  function queuedStage(key: string, pickedType: number, pickedStage: number): PickedStage {
    const name = types.find((candidate) => candidate.id === pickedType)?.stages.find((stage) => stage.id === pickedStage)?.name ?? '';
    const coffee = coffeeKey === undefined ? {} : { [coffeeKey]: coffeeValue(espresso) };
    return { label: name + (espresso ? ' + coffee' : ''), preset: { account, values: { ...coffee, [key]: { type: pickedType, stage: pickedStage } } } };
  }

  async function sendStage(pickedType: number, pickedStage: number): Promise<boolean> {
    const owner = account;
    const extra = coffeeKey === undefined ? {} : { [coffeeKey]: coffeeValue(espresso) };
    await persistCards();
    if (amountFlow === null) {
      return (stageKey !== undefined) && (await runPreset(clientId, automaton, owner, stageKey, { type: pickedType, stage: pickedStage }, target.key, extra, onFinish, launchAccount));
    }
    const answer = await askPastLock(locks, entry, { kind: 'macro', id: target.key });
    if (answer === 'cancel') {
      return false;
    }
    const pick = macroPick({ typeId: pickedType, stageId: pickedStage, amount, espresso }, amountFlow);
    const lockOverride = answer === 'runAnyway' ? { ignoreLocks: true } : {};
    return dispatchRun(clientId, [{ automaton, macro: target.key, pick, ...lockOverride, onFinish }]);
  }
</script>

<Modal id="stageSelectModal" titleId="stageModalTitle" onclose={() => close()}>
  {#snippet head()}
    <h2 id="stageModalTitle">{target.label}: {automaton} @ {hostname}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={() => close()}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <div class="zzz-cols">
      <StageLists {types} {typeId} {stageId} {loading} onselecttype={selectType} onselectstage={(id) => (stageId = id)} />
      <StageAmountPanel
        flow={target.flow}
        {type}
        image={type?.stages.find((stage) => stage.id === stageId)?.image ?? ''}
        {amount}
        {espresso}
        {dailiesDone}
        presetCoffee={coffeeKey !== undefined}
        {prefill}
        preview={view}
        previewError={previewError || optimizeNote}
        {problem}
        accounts={loading ? [] : (launchAccount ? accounts.filter((item) => item.id === launchAccount) : accounts)}
        {account}
        onamount={setAmount}
        onespresso={(value) => (espresso = value)}
        onaccount={(id) => void chooseAccount(id)}
      />
    </div>
  </div>
  {#snippet foot()}
    <button class="quiet" onclick={() => close()}>Cancel</button>
    <button
      disabled={working || reading || (stageId === null) || (type?.unit === 'runs')}
      title={type?.unit === 'runs' ? 'Notorious Hunt does not spend battery' : 'Pick the coffee and card count that need the fewest runs'}
      onclick={optimize}>Optimize runs</button
    >
    <button class="primary" disabled={working || loading || reading || (stageId === null) || (problem !== '')} onclick={start}>
      {queue === undefined ? confirmLabel(view.insufficient) : 'Add to Queue'}
    </button>
  {/snippet}
</Modal>
