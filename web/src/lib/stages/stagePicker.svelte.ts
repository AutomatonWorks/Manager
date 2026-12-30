/* What the stage modals of every game share (components/stage/StageSelectModal, HsrStageModal; StageModalFrame draws
   it): the picked stage, the account and its HoYoLAB reading, the locks, the preview, and starting or queueing.
   A game adds its own amount and rules through StageRules.
     combat, interactive  a macro with a stage picker: sent with a pick
     preset               a launch mode that needs a stage: the account's preset stage is written first, then the mode
                          launches; no amount, the run spends everything
   Opened with `queue` (preset only: macros are never queued), confirming stages the pick for a queued step. */

import { onMount, untrack } from 'svelte';
import { errorText, type AutomatonEntry } from '../api';
import { cachedAccounts, cachedLocks, cachedValues } from '../clients/automatonCache';
import type { PickedStage, StageQueue, StageTarget } from '../clients/clients';
import { showMessage } from '../dialogs/dialogs.svelte';
import type { AccountLocks } from '../locks/locks';
import { askPastLock } from '../locks/locksApi';
import { dispatchRun } from '../runs/commands/runCommand';
import { accountUid, type Account, type ItemCounts } from '../settings/settingsSession';
import type { SettingValues, StagePick } from '../settings/settingsSchema';
import { entrySchema, loadStageAccounts, presetStageField, runPreset, savedStage } from './stageAccount';
import { startingStage } from './stageModal';

export interface StageModalProps {
  clientId: string;
  hostname: string;
  entry: AutomatonEntry;
  target: StageTarget;
  onFinish: string;
  launchAccount?: string;
  queue?: StageQueue;
  onclose: () => void;
}

export interface PickerStage {
  id: number;
  name: string;
  image?: string;
  burnout?: boolean;
}

export interface PickerType {
  id: number;
  name: string;
  stages: PickerStage[];
}

export interface StageRules<Type extends PickerType, Reading, Query, Preview> {
  /** the types this flow may pick from */
  types: () => Promise<Type[]>;
  /** what HoYoLAB last read for the account with this UID */
  reading: (uid: string) => Promise<Reading>;
  noReading: Reading;
  /** null while there is nothing to preview; everything it reads re-runs the preview */
  query: () => Query | null;
  preview: (query: Query) => Promise<Preview>;
  /** a macro's modal opened: the reading becomes its amount */
  fill?: (reading: Reading) => void;
  pick: (picked: StagePick) => Record<string, number>;
  /** the account's settings arrived; `saved` are the queued step's where it has some, else the same */
  place?: (values: SettingValues, saved: SettingValues) => void;
  /** other settings a preset run writes along with its stage */
  extra?: () => SettingValues;
  /** what the queue adds to the stage's name */
  labelSuffix?: () => string;
  /** right before a run or a queued step goes out */
  beforeStart?: () => Promise<void>;
}

export class StagePicker<Type extends PickerType, Reading, Query, Preview> {
  readonly props: StageModalProps;
  readonly automaton: string;
  readonly preset: boolean;
  readonly stageKey: string | undefined;

  types = $state.raw<Type[]>([]);
  loading = $state(true);
  typeId = $state<number | null>(null);
  stageId = $state<number | null>(null);
  accounts = $state.raw<Account[]>([]);
  account = $state('');
  values = $state.raw<SettingValues>({});
  /** what the automaton last read in game for the account */
  counts = $state.raw<ItemCounts>({});
  reading: Reading = $state.raw() as Reading;
  locks = $state.raw<AccountLocks | null>(null);
  preview = $state.raw<Preview | null>(null);
  previewError = $state('');
  // what shows is still the previous pick's
  #previewing = $state(false);
  #readingLocks = $state(false);
  working = $state(false);
  // another account's settings are on their way: what is picked is still the previous one's
  switching = $state(false);
  #accountProblem = $state('');

  readonly type = $derived(this.types.find((type) => type.id === this.typeId));
  readonly stage = $derived(this.type?.stages.find((stage) => stage.id === this.stageId));
  /** why the run cannot start; a macro needs neither the account nor its preset stage */
  readonly problem = $derived.by(() => {
    if (!this.preset) {
      return '';
    }
    return this.#accountProblem || (this.stageKey === undefined ? 'This automaton has no preset stage setting.' : '');
  });
  readonly ready = $derived(!this.working && !this.loading && !this.switching && !this.#previewing && !this.#readingLocks
    && (this.stageId !== null) && (this.problem === ''));

  readonly #rules: StageRules<Type, Reading, Query, Preview>;
  #previewSeq = 0;
  #locksSeq = 0;
  #readSeq = 0;
  #settled = false;

  /** Made while the modal's component is set up: it loads on mount and follows the component's life. */
  constructor(props: StageModalProps, rules: StageRules<Type, Reading, Query, Preview>) {
    this.props = props;
    this.#rules = rules;
    // what the modal was opened for does not change while it is open
    const { entry, target } = untrack(() => ({ entry: props.entry, target: props.target }));
    this.automaton = entry.id;
    this.preset = target.flow === 'preset';
    this.stageKey = presetStageField(entrySchema(entry))?.key;
    this.reading = rules.noReading;
    onMount(() => this.#load());
    $effect(() => this.#watchLocks());
    $effect(() => this.#watchPreview());
  }

  /** A queue caller is always answered, a cancel included. */
  close(picked: PickedStage | null = null): void {
    const { queue, onclose } = this.props;
    if ((queue !== undefined) && !this.#settled) {
      this.#settled = true;
      queue.resolve(picked);
    }
    onclose();
  }

  selectType(id: number): void {
    this.typeId = id;
    this.stageId = this.type?.stages[0]?.id ?? null;
  }

  async chooseAccount(id: string): Promise<void> {
    const seq = ++this.#readSeq;
    this.account = id;
    this.switching = true;
    try {
      const [read, reading] = await Promise.all([
        cachedValues(this.props.clientId, this.automaton, id),
        this.#rules.reading(accountUid(this.accounts, id)),
      ]);
      if (seq === this.#readSeq) {
        this.reading = reading;
        this.#placeStage(read.values);
        this.counts = read.counts ?? {};
        this.#placeValues(read.values, read.values);
        this.#accountProblem = '';
        this.switching = false;
      }
    } catch (error) {
      if (seq === this.#readSeq) {
        this.typeId = null;
        this.stageId = null;
        this.reading = this.#rules.noReading;
        this.counts = {};
        this.#placeValues({}, {});
        this.switching = false;
        await showMessage("Couldn't read the account", errorText(error));
      }
    }
  }

  async start(): Promise<void> {
    if ((this.typeId === null) || (this.stageId === null)) {
      return;
    }
    const picked = { type: this.typeId, stage: this.stageId };
    if ((this.props.queue !== undefined) && (this.stageKey !== undefined)) {
      // in words: the queue has no stage list to look the ids up in
      const label = (this.stage?.name ?? '') + (this.#rules.labelSuffix?.() ?? '');
      const values = { ...this.#rules.extra?.(), [this.stageKey]: picked };
      const step = { label, preset: { account: this.account, values } };
      await this.#rules.beforeStart?.();
      this.close(step);
      return;
    }
    this.working = true;
    const accepted = await this.#send(picked);
    this.working = false;
    if (accepted) {
      this.props.onclose();
    }
  }

  async #send(picked: StagePick): Promise<boolean> {
    const { clientId, entry, target, onFinish, launchAccount } = this.props;
    const account = this.account;
    const extra = this.#rules.extra?.() ?? {};
    await this.#rules.beforeStart?.();
    if (this.preset) {
      return (this.stageKey !== undefined)
        && (await runPreset(clientId, this.automaton, account, this.stageKey, picked, target.key, extra, onFinish, launchAccount));
    }
    const answer = await askPastLock(this.locks, entry, { kind: 'macro', id: target.key });
    if (answer === 'cancel') {
      return false;
    }
    const lockOverride = answer === 'runAnyway' ? { ignoreLocks: true } : {};
    return dispatchRun(clientId, [{ automaton: this.automaton, macro: target.key, pick: this.#rules.pick(picked), ...lockOverride, onFinish }]);
  }

  #load(): () => void {
    let closed = false;
    Promise.all([this.#rules.types(), this.#loadAccount()])
      .then(async ([types, { identified, saved }]) => {
        const { reading: read, noReading } = this.#rules;
        const reading = identified ? await read(accountUid(this.accounts, this.account)) : noReading;
        if (closed) {
          return;
        }
        this.types = types;
        this.reading = reading;
        this.#placeStage(this.preset ? saved : null);
        if (!this.preset) {
          this.#rules.fill?.(reading);
        }
        this.loading = false;
      })
      .catch(async (error: unknown) => {
        if (!closed) {
          await showMessage("Couldn't open the stage picker", errorText(error));
          this.close();
        }
      });
    return () => {
      closed = true;
      this.#readSeq += 1;
    };
  }

  /** `saved` is where the stage comes from: the queued step's settings, else the account's; null when they cannot be
      read. `identified`: the account is known, with or without its settings. */
  async #loadAccount(): Promise<{ identified: boolean; saved: SettingValues | null }> {
    const { clientId, launchAccount, queue } = this.props;
    let identified = false;
    try {
      const list = await cachedAccounts(clientId, this.automaton);
      const isListed = (id: string) => list.accounts.some((option) => option.id === id);
      const staged = queue?.initial?.preset;
      const isStaged = (staged !== undefined) && isListed(staged.account);
      this.accounts = list.accounts;
      this.account = launchAccount ?? (isStaged ? staged.account : list.active);
      identified = (list.accounts.length === 0) || isListed(this.account);
      const { values, counts } = await loadStageAccounts(clientId, this.automaton, this.account);
      const saved = staged?.values ?? values;
      this.counts = counts ?? {};
      this.#placeValues(values, saved);
      if ((list.accounts.length === 0) && (staged === undefined)) {
        this.#accountProblem = 'This automaton has no accounts yet.';
      }
      return { identified, saved };
    } catch (error) {
      // a macro only loses the account's settings; the preset flow cannot write without an account
      this.#accountProblem = errorText(error);
      return { identified, saved: null };
    }
  }

  #placeValues(values: SettingValues, saved: SettingValues): void {
    this.values = values;
    this.#rules.place?.(values, saved);
  }

  #placeStage(values: SettingValues | null): void {
    const saved = (values === null) || (this.stageKey === undefined) ? null : savedStage(values, this.stageKey);
    const start = startingStage(this.types, saved);
    this.typeId = start?.typeId ?? null;
    this.stageId = start?.stageId ?? null;
  }

  // The locks of whichever account is picked; until they arrive (or when they can't be read) there is no lock info.
  // Only the account may re-run this: the client poll hands the modal a new entry every few seconds, and refetching
  // on that blanked the locks each time, so the coffee flipped between claimed and selectable.
  #watchLocks(): void {
    const account = this.account;
    const seq = ++this.#locksSeq;
    this.locks = null;
    this.#readingLocks = true;
    void untrack(() => cachedLocks(this.props.clientId, this.props.entry, account)).then((found) => {
      if (seq === this.#locksSeq) {
        this.locks = found;
        this.#readingLocks = false;
      }
    });
  }

  #watchPreview(): void {
    const query = this.#rules.query();
    const seq = ++this.#previewSeq;
    this.previewError = '';
    this.#previewing = query !== null;
    if (query === null) {
      this.preview = null;
      return;
    }
    this.#rules
      .preview(query)
      .then((reply) => {
        if (seq === this.#previewSeq) {
          this.preview = reply;
          this.#previewing = false;
        }
      })
      .catch((error: unknown) => {
        if (seq === this.#previewSeq) {
          this.preview = null;
          this.previewError = errorText(error);
          this.#previewing = false;
        }
      });
  }
}
