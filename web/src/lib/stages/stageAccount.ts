/* The account side of the stage modals: which account's settings they read and write, the preset stage and the
   max cards per run in them, and the preset flow's two steps (write the stage, then launch).

   An account is the automaton's own idea: the modals start on the one the automaton names active (the one its runs
   use), and offer a choice when there are several. The reads go through automatonCache. */

import { errorText, type AutomatonEntry } from '../api';
import { cachedAccounts, cachedValues, forgetValues } from '../clients/automatonCache';
import { dispatchRun } from '../runs/commands/runCommand';
import {
  readSchema,
  stageType,
  type FieldDef,
  type SettingsSchema,
  type SettingValues,
  type StageCatalog,
  type StagePick,
} from '../settings/settingsSchema';
import { writeAccount, type Account, type ItemCounts } from '../settings/settingsSession';

const MAX_CARDS_KEY = 'max_cards_per_run';
const CARDS_MIN = 1;
const CARDS_MAX = 5;
// ZZZ's PresetModeCoffee: the coffee the preset launch modes drink, in battery (60 is Espresso, 80 Special)
const PRESET_COFFEE_SETTING = 'presetmodecoffee';
const ESPRESSO = 60;
const SPECIAL = 80;

export function entrySchema(entry: AutomatonEntry | undefined): SettingsSchema | undefined {
  const parsed = readSchema(entry?.manifest?.remoteSettings);
  return 'schema' in parsed ? parsed.schema : undefined;
}

function findField(schema: SettingsSchema | undefined, match: (field: FieldDef) => boolean): FieldDef | undefined {
  return schema?.groups.flatMap((group) => group.fields).find(match);
}

/** The setting the preset launch modes farm. */
export function presetStageField(schema: SettingsSchema | undefined): FieldDef | undefined {
  return findField(schema, (field) => field.type === 'stage');
}

export function maxCardsField(schema: SettingsSchema | undefined): FieldDef | undefined {
  return findField(schema, (field) => field.key.toLowerCase() === MAX_CARDS_KEY);
}

export function presetCoffeeField(schema: SettingsSchema | undefined): FieldDef | undefined {
  return findField(schema, (field) => field.key.toLowerCase() === PRESET_COFFEE_SETTING);
}

export function savedEspresso(values: SettingValues, key: string | undefined): boolean {
  return (key !== undefined) && (values[key] === ESPRESSO);
}

export function coffeeValue(espresso: boolean): number {
  return espresso ? ESPRESSO : SPECIAL;
}

/** The account's preset stage, or null when none is set, the catalog no longer has it or it may not be one. */
export function savedStage(values: SettingValues, key: string, catalog?: StageCatalog): StagePick | null {
  const value = values[key] as Partial<StagePick> | null | undefined;
  if ((typeof value?.type !== 'number') || (typeof value.stage !== 'number')) {
    return null;
  }
  const type = stageType(catalog, value.type);
  const inCatalog = (catalog === undefined)
    || ((type?.preset_allowed !== false) && (type?.stages.some((stage) => stage.id === value.stage) === true));
  return inCatalog ? { type: value.type, stage: value.stage } : null;
}

/** The cards a run takes: the account's setting when it is a card count, else the most (the game's own cap). */
export function savedCards(values: SettingValues, key: string | undefined): number {
  const value = key === undefined ? undefined : values[key];
  return (typeof value === 'number') && (value >= CARDS_MIN) && (value <= CARDS_MAX) ? value : CARDS_MAX;
}

export interface StageAccounts {
  accounts: Account[];
  account: string;
  values: SettingValues;
  counts?: ItemCounts;
}

/** The accounts and the one the modal starts on: the automaton's active account, the one its macros run on. */
export async function loadStageAccounts(clientId: string, automaton: string, target?: string): Promise<StageAccounts> {
  const { accounts, active } = await cachedAccounts(clientId, automaton);
  if (target && !accounts.some((option) => option.id === target)) {
    throw new Error('The selected launch account is no longer available.');
  }
  if (accounts.length === 0) {
    return { accounts, account: '', values: {} };
  }
  const account = target ?? active;
  const read = await cachedValues(clientId, automaton, account);
  return { accounts, account, values: read.values, counts: read.counts };
}

/** Writes the account's max cards per run. Optimize can change it, and a macro reads it from the account. */
export async function saveCards(clientId: string, automaton: string, account: string, key: string, cards: number): Promise<string> {
  try {
    await writeAccount(clientId, automaton, account, { [key]: cards });
    return '';
  } catch (error) {
    return errorText(error);
  } finally {
    forgetValues(clientId, automaton, account);
  }
}

/** The preset flow: the launch mode, carrying the account's preset stage (and the other preset settings in `extra`,
    such as the coffee) that the agent writes right before it starts, as for a queued step. False when refused. */
export async function runPreset(
  clientId: string,
  automaton: string,
  account: string,
  stageKey: string,
  stage: StagePick,
  mode: string,
  extra: SettingValues = {},
  onFinish = 'none',
  launchAccount?: string,
): Promise<boolean> {
  // the agent rewrites these settings: what is cached for the account goes stale
  forgetValues(clientId, automaton, account);
  const target = launchAccount ? { account: launchAccount } : {};
  return dispatchRun(clientId, [{ automaton, mode, onFinish, ...target, preset: { account, values: { ...extra, [stageKey]: stage } } }]);
}
