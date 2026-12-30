/* The account settings an automaton lets the manager change, as its manifest describes them
   (automaton_commons.remote.RemoteSchema.ManifestJson, schema version 1):

   {"version": 1, "groups": [group, ...], "stages"?: {"types": [{id, name, stages: [{id, name, image?}], preset_allowed?: false,
                                                    quick_farm?: true}]}}
   group: {"title", "fields": [field, ...], "tab"?: the tab by its shown name, "toggle"?: key of a bool field shown in the header}
   field: {"key", "type", "label", "default", "help"?, "disabled_by"?, "enabled_by"?, "shown_when"?: [key, value],
           "fixed_when"?: [key, value, text], "choice_when"?: [option, key, value]}
     bool         true / false
     number       an int, "min" and "max" (null = no bound); "not_below"? / "not_above"?: key of a number it may not pass
     choice       one of "choices": [{"value", "label"}] (ints or strings, sent back with their own type)
     multi_choice a list of enabled values from "choices"
     stage        {"type": id, "stage": id} from "stages", or null for none

   The automaton checks every value it is sent and refuses the write with the key that failed. */

export const SCHEMA_VERSION = 1;

export interface Choice {
  value: string | number;
  label: string;
}

export interface FieldDef {
  key: string;
  type: string;
  /** Generic control using the same JSON values when this widget is unknown. */
  fallback?: string;
  label: string;
  default: unknown;
  help?: string;
  min?: number | null;
  max?: number | null;
  not_below?: string;
  not_above?: string;
  choices?: Choice[];
  disabled_by?: string;
  enabled_by?: string;
  shown_when?: [string, unknown];
  fixed_when?: [string, unknown, string];
  choice_when?: [string | number, string, unknown];
}

export interface SettingsGroup {
  title: string;
  fields: FieldDef[];
  /** the tab the group goes on, by its shown name; none = General */
  tab?: string;
  /** a bool field shown as a switch in the group's header; while it is off the rest of the group is greyed out */
  toggle?: string;
  team?: { id: number; default_key: string; slot_key: string; mindscape_key: string; labels: string[] };
}

export interface SettingsTab {
  key: string;
  label: string;
  groups: SettingsGroup[];
}

export interface StageRef {
  id: number;
  name: string;
}

export interface StageItem extends StageRef {
  /** key of the stage's picture, for the games the Manager has pictures of */
  image?: string;
}

export interface StageType extends StageRef {
  stages: StageItem[];
  /** false: the preset run cannot farm it, and the automaton refuses it as the preset stage */
  preset_allowed?: boolean;
  /** coupons can replace its fights (HSR's Quick Farm) */
  quick_farm?: boolean;
}

export interface StageCatalog {
  types: StageType[];
}

export interface SettingsSchema {
  version: number;
  groups: SettingsGroup[];
  stages?: StageCatalog;
}

export interface StagePick {
  type: number;
  stage: number;
}

export type SettingValues = Record<string, unknown>;

const CONTROLS = new Set(['bool', 'number', 'choice', 'stage', 'multi_choice']);

export function controlType(field: FieldDef): string | undefined {
  if (CONTROLS.has(field.type)) {
    return field.type;
  }
  return field.fallback && CONTROLS.has(field.fallback) ? field.fallback : undefined;
}

/** The schema, or why it cannot be shown. */
export function readSchema(raw: Record<string, unknown> | undefined): { schema: SettingsSchema } | { problem: string } {
  if ((raw === undefined) || (Object.keys(raw).length === 0)) {
    return { problem: 'Nothing configurable for this game yet.' };
  }
  if (raw.version !== SCHEMA_VERSION) {
    return { problem: `Settings schema version ${String(raw.version)} is not supported by this Automaton Manager.` };
  }
  if (!Array.isArray(raw.groups)) {
    return { problem: 'The automaton sent a settings schema without groups.' };
  }
  const schema = raw as unknown as SettingsSchema;
  if (schema.groups.every((group) => group.fields.length === 0)) {
    return { problem: 'Nothing configurable for this game yet.' };
  }
  return { schema };
}

function sameValue(left: unknown, right: unknown): boolean {
  return JSON.stringify(left) === JSON.stringify(right);
}

/** A row tied to a choice (shown_when) is hidden unless that choice holds its value. */
export function isShown(field: FieldDef, values: SettingValues): boolean {
  if (field.shown_when === undefined) {
    return true;
  }
  const [key, wanted] = field.shown_when;
  return sameValue(values[key], wanted);
}

/** The text a fixed_when row shows, greyed out, while its choice holds the value; undefined otherwise. */
export function fixedText(field: FieldDef, values: SettingValues): string | undefined {
  if (field.fixed_when === undefined) {
    return undefined;
  }
  const [key, wanted, text] = field.fixed_when;
  return sameValue(values[key], wanted) ? text : undefined;
}

/** The field without the option it offers only while another choice holds a value (choice_when). */
export function offeredField(field: FieldDef, values: SettingValues): FieldDef {
  if (field.choice_when === undefined) {
    return field;
  }
  const [option, key, wanted] = field.choice_when;
  if (sameValue(values[key], wanted)) {
    return field;
  }
  return { ...field, choices: field.choices?.filter((choice) => choice.value !== option) };
}

/** The defaults of the fields whose picked option went away because `changedKey` changed. */
export function withdrawnChoices(groups: SettingsGroup[], values: SettingValues, changedKey: string): SettingValues {
  const withdrawn: SettingValues = {};
  for (const field of groups.flatMap((group) => group.fields)) {
    if ((field.choice_when === undefined) || (field.choice_when[1] !== changedKey)) {
      continue;
    }
    const [option, key, wanted] = field.choice_when;
    if ((values[field.key] === option) && !sameValue(values[key], wanted)) {
      withdrawn[field.key] = field.default;
    }
  }
  return withdrawn;
}

/** A row tied to a switch is greyed out while that switch is on (disabled_by) or off (enabled_by). */
export function isDisabled(field: FieldDef, values: SettingValues): boolean {
  return ((field.disabled_by !== undefined) && (values[field.disabled_by] === true))
    || ((field.enabled_by !== undefined) && (values[field.enabled_by] === false));
}

/** The field with its range narrowed to the numbers it may not pass, as they are set right now. */
export function boundedField(field: FieldDef, values: SettingValues): FieldDef {
  const low = field.not_below === undefined ? undefined : values[field.not_below];
  const high = field.not_above === undefined ? undefined : values[field.not_above];
  return {
    ...field,
    ...(typeof low === 'number' ? { min: low } : {}),
    ...(typeof high === 'number' ? { max: high } : {}),
  };
}

/** Only what the user changed goes out: the write is all or nothing on the automaton's side. */
export function changedValues(original: SettingValues, current: SettingValues): SettingValues {
  const changes: SettingValues = {};
  for (const [key, value] of Object.entries(current)) {
    if (!sameValue(original[key], value)) {
      changes[key] = value;
    }
  }
  return changes;
}

/** Team order can change with the selected account's mindscape, even after the manifest was written. */
export function accountGroups(groups: SettingsGroup[], values: SettingValues): SettingsGroup[] {
  const defaultKey = groups.find((group) => group.team)?.team?.default_key;
  if (!defaultKey) {
    return groups;
  }
  const enabled: Choice[] = [];
  const titled = groups.map((group) => {
    const { team, toggle } = group;
    if (!team || !toggle) {
      return group;
    }
    const title = team.labels[Number(values[team.mindscape_key])] ?? group.title;
    if (values[toggle] === true) {
      enabled.push({ value: team.id, label: title });
    }
    return { ...group, title };
  });
  return titled.map((group) => {
    if (!group.fields.some((field) => field.key === defaultKey)) {
      return group;
    }
    const fields = group.fields.map((field) => {
      if (field.key !== defaultKey) {
        return field;
      }
      const none = field.choices?.filter((choice) => choice.value === 0) ?? [];
      const choices = values[defaultKey] ? enabled : [...none, ...enabled];
      return { ...field, choices };
    });
    return { ...group, fields };
  });
}

/** The groups split by tab, General first, the others in the order the schema first names them. */
export function settingsTabs(groups: SettingsGroup[]): SettingsTab[] {
  const tabs: SettingsTab[] = [{ key: '', label: 'General', groups: [] }];
  for (const group of groups) {
    const key = group.tab ?? '';
    let tab = tabs.find((candidate) => candidate.key === key);
    if (tab === undefined) {
      tab = { key, label: key, groups: [] };
      tabs.push(tab);
    }
    tab.groups.push(group);
  }
  return tabs.filter((tab) => tab.groups.length > 0);
}

/** The groups in two columns, the first half (the larger one when odd) on the left, so each column keeps the
    schema's order; a single group gets one column. */
export function settingsColumns(groups: SettingsGroup[]): SettingsGroup[][] {
  if (groups.length < 2) {
    return [groups];
  }
  const half = Math.ceil(groups.length / 2);
  return [groups.slice(0, half), groups.slice(half)];
}

/** A group whose toggle is off: its other rows grey out. */
export function isToggledOff(group: SettingsGroup, values: SettingValues): boolean {
  return (group.toggle !== undefined) && (values[group.toggle] !== true);
}

export function stageType(catalog: StageCatalog | undefined, typeId: number): StageType | undefined {
  return catalog?.types.find((entry) => entry.id === typeId);
}

/** The types a preset stage may be picked from; a saved one that no longer may be stays listed until it is changed. */
export function presetTypes(catalog: StageCatalog | undefined, saved: StagePick | null): StageType[] {
  return (catalog?.types ?? []).filter((type) => (type.preset_allowed !== false) || (type.id === saved?.type));
}

/** A number field's text as the automaton should get it: an int when it reads as one, else as typed, so the
    automaton's refusal names the field instead of the dashboard quietly fixing it. */
export function numberValue(text: string): number | string {
  const trimmed = text.trim();
  if (/^-?\d+$/.test(trimmed)) {
    return Number(trimmed);
  }
  return text;
}

export function appliedNotice(applied: unknown): string {
  if (applied === 'next_run') {
    return 'A macro is running on that PC, so the change takes effect on the next run.';
  }
  return '';
}
