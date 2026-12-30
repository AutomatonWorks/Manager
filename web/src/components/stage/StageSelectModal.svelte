<script lang="ts">
  /* The ZZZ stage-select modal (Ultra's zzz/stage_select.js): the shared one (StagePicker, StageModalFrame) with ZZZ's
     battery, coffee and cards.
       combat       amount sent, no coffee
       interactive  amount and coffee sent
       preset       the account's preset coffee is written too, where the automaton offers it; the preview uses the
                    battery HoYoLAB last reported */
  import { untrack } from 'svelte';
  import BatteryInputs from './BatteryInputs.svelte';
  import StageModalFrame from './StageModalFrame.svelte';
  import { errorText } from '../../lib/api';
  import { cachedPrefill, cachedStages } from '../../lib/clients/automatonCache';
  import { showMessage } from '../../lib/dialogs/dialogs.svelte';
  import { dailiesLocked } from '../../lib/locks/locks';
  import { coffeeValue, entrySchema, maxCardsField, presetCoffeeField, saveCards, savedCards, savedEspresso } from '../../lib/stages/stageAccount';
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
  import { amountSpec, clampAmount, coffeeView, macroPick, prefillNote, previewView } from '../../lib/stages/stageModal';
  import { StagePicker, type StageModalProps } from '../../lib/stages/stagePicker.svelte';

  const props: StageModalProps = $props();

  // what the modal was opened for does not change while it is open
  const { clientId, automaton, cardsKey, coffeeKey, flow, amountFlow } = untrack(() => {
    const schema = entrySchema(props.entry);
    return {
      clientId: props.clientId,
      automaton: props.entry.id,
      cardsKey: maxCardsField(schema)?.key,
      coffeeKey: presetCoffeeField(schema)?.key,
      flow: props.target.flow,
      amountFlow: (props.target.flow === 'preset' ? null : props.target.flow) as AmountFlow | null,
    };
  });

  // battery and runs are separate values: switching to Notorious Hunt and back must not swap one for the other
  let battery = $state(0);
  let runs = $state(1);
  let espresso = $state(false);
  let cards = $state(5);
  let cardsOptimized = $state(false);
  // why Optimize changed nothing; what it did change shows in the controls and the preview
  let optimizeNote = $state('');

  const picker: StagePicker<StageTypeInfo, Prefill, PickQuery, PreviewReply> = new StagePicker(untrack(() => props), {
    types: async () => {
      const types = await cachedStages(clientId, automaton);
      return amountFlow === null ? types.filter((type) => type.presetAllowed) : types;
    },
    reading: cachedPrefill,
    noReading: NO_PREFILL,
    query: () => ((amountFlow === null) && (!picker.reading.available) ? null : query()),
    preview: (request) => fetchPreview(clientId, request),
    // the reading lands in the battery field; Notorious Hunt's runs are never guessed from it
    fill: (reading) => {
      if (reading.available && (picker.type?.unit !== 'runs')) {
        setAmount(reading.batteryCurrent);
      }
    },
    pick: (picked) => macroPick({ typeId: picked.type, stageId: picked.stage, amount, espresso }, amountFlow ?? 'combat'),
    place: (values, saved) => {
      cards = savedCards(values, cardsKey);
      cardsOptimized = false;
      if (amountFlow === null) {
        espresso = savedEspresso(saved, coffeeKey);
      }
    },
    extra: () => (coffeeKey === undefined ? {} : { [coffeeKey]: coffeeValue(espresso) }),
    labelSuffix: () => (espresso ? ' + coffee' : ''),
    beforeStart: persistCards,
  });

  const type = $derived(picker.type);
  const amount = $derived(type?.unit === 'runs' ? runs : battery);
  // HoYoLAB lags behind the game, so the automaton's own Dailies lock counts too
  const dailiesDone = $derived((picker.reading.available && picker.reading.dailiesDone) || dailiesLocked(picker.locks));
  const coffee = $derived(coffeeView(flow, type?.coffee ?? 'choose', { espresso, dailiesDone, presetChoice: coffeeKey !== undefined }));

  function selectType(id: number): void {
    picker.selectType(id);
    if ((amountFlow !== null) && (picker.type?.coffee === 'off')) {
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
    const { typeId, stageId, reading } = picker;
    if ((typeId === null) || (stageId === null)) {
      return null;
    }
    const pickAmount = amountFlow === null ? (reading.available ? reading.batteryCurrent : 0) : amount;
    return { automaton, flow, typeId, stageId, amount: pickAmount, espresso, dailiesDone, cards };
  }

  // what Optimize said holds only for what it was asked about
  $effect(() => {
    query();
    optimizeNote = '';
  });

  // Fills the controls in and previews; deliberately does NOT start the run, so the user sees what it chose.
  async function optimize(): Promise<void> {
    const request = query();
    if (request === null) {
      return;
    }
    picker.working = true;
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
      picker.working = false;
    }
  }

  // A macro reads max cards per run from the account, so what Optimize chose only takes effect once it is saved
  // there. Best effort: a failure must not block the run the user asked for.
  async function persistCards(): Promise<void> {
    if ((!cardsOptimized) || (!type?.cardsAdjustable) || (cardsKey === undefined) || (picker.account === '')) {
      return;
    }
    const failure = await saveCards(clientId, automaton, picker.account, cardsKey, cards);
    if (failure) {
      await showMessage("Couldn't save max cards", failure);
    }
  }
</script>

<StageModalFrame
  {picker}
  game="zzz"
  energy="battery"
  view={previewView(picker.preview)}
  note={prefillNote(flow, type, picker.reading)}
  message={optimizeNote}
  onselecttype={selectType}
>
  {#snippet inputs()}
    <BatteryInputs
      preset={picker.preset}
      {type}
      {amount}
      {espresso}
      {coffee}
      onamount={setAmount}
      onespresso={(value) => (espresso = value)}
    />
  {/snippet}
  {#snippet buttons()}
    <button
      disabled={picker.working || picker.switching || (picker.stageId === null) || (type?.unit === 'runs')}
      title={type?.unit === 'runs' ? 'Notorious Hunt does not spend battery' : 'Pick the coffee and card count that need the fewest runs'}
      onclick={optimize}>Optimize runs</button
    >
  {/snippet}
</StageModalFrame>
