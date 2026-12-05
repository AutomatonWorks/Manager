/* Settings > Sources edits a draft, not the server: the source switches and the filter rules change in a working
   copy, and Settings' Save commits it. The calendar keeps following the saved ones until then. */

import type { FilterRule, GameKey, SourceName, SourceReport } from './calendarTypes';

export interface DraftRule extends FilterRule {
  /** never saved; its id is already the one the create sends, so a retried Save cannot add it twice */
  isNew: boolean;
  /** saved, and edited since */
  dirty: boolean;
}

export type Switches = Partial<Record<GameKey, Record<SourceName, boolean>>>;

export interface SourcesDraft {
  switches: Switches;
  /** what the server has, to send only the switches that changed */
  saved: Switches;
  rules: DraftRule[];
  /** ids of saved rules the draft deleted */
  deleted: string[];
}

/** The calls applySourcesDraft makes, so it can run against a fake. */
export interface SourcesWriter {
  setSource(game: GameKey, source: SourceName, enabled: boolean): Promise<unknown>;
  create(rule: FilterRule): Promise<unknown>;
  update(rule: FilterRule): Promise<unknown>;
  remove(id: string): Promise<void>;
}

function switchesOf(report: SourceReport): Switches {
  const switches: Switches = {};
  for (const [game, sources] of Object.entries(report) as [GameKey, SourceReport[GameKey]][]) {
    if (sources !== undefined) {
      switches[game] = { ennead: sources.ennead.enabled, automatonworks: sources.automatonworks.enabled };
    }
  }
  return switches;
}

export function beginSourcesDraft(report: SourceReport, rules: FilterRule[]): SourcesDraft {
  return {
    switches: switchesOf(report),
    saved: switchesOf(report),
    rules: rules.map((rule) => ({ ...rule, isNew: false, dirty: false })),
    deleted: [],
  };
}

export function ruleOf(rule: FilterRule): FilterRule {
  return { id: rule.id, game: rule.game, source: rule.source, category: rule.category, match: rule.match,
    text: rule.text, action: rule.action };
}

/** A rule whose id the draft does not hold yet is added at the end. */
export function putRule(draft: SourcesDraft, rule: FilterRule): void {
  const current = draft.rules.find((entry) => entry.id === rule.id);
  if (current === undefined) {
    draft.rules.push({ ...ruleOf(rule), isNew: true, dirty: false });
    return;
  }
  Object.assign(current, ruleOf(rule));
  current.dirty = !current.isNew;
}

export function removeRule(draft: SourcesDraft, id: string): void {
  const rule = draft.rules.find((entry) => entry.id === id);
  if ((rule !== undefined) && !rule.isNew) {
    draft.deleted.push(id);
  }
  draft.rules = draft.rules.filter((entry) => entry.id !== id);
}

/** Rules first (deletes, creates, updates), then the switches that changed. Each finished call leaves the draft, so
    a retry after a refused rule repeats only what is left. */
export async function applySourcesDraft(draft: SourcesDraft, writer: SourcesWriter): Promise<void> {
  for (const id of [...draft.deleted]) {
    await writer.remove(id);
    draft.deleted = draft.deleted.filter((other) => other !== id);
  }
  for (const rule of draft.rules) {
    if (rule.isNew) {
      await writer.create(ruleOf(rule));
      rule.isNew = false;
    } else if (rule.dirty) {
      await writer.update(ruleOf(rule));
      rule.dirty = false;
    }
  }
  for (const [game, sources] of Object.entries(draft.switches) as [GameKey, Record<SourceName, boolean>][]) {
    for (const [source, enabled] of Object.entries(sources) as [SourceName, boolean][]) {
      if (draft.saved[game]?.[source] !== enabled) {
        await writer.setSource(game, source, enabled);
        (draft.saved[game] ??= { ennead: true, automatonworks: true })[source] = enabled;
      }
    }
  }
}
