/* Settings > Sources edits a draft, not the server: the source switches and the filter rules change in a working
   copy, and Settings' Save commits it. The calendar keeps following the saved ones until then. */

import type { FilterRule, SourceName, SourceReport } from '../calendar/calendarTypes';

export interface DraftRule extends FilterRule {
  /** never saved; its id is already the one the create sends, so a retried Save cannot add it twice */
  isNew: boolean;
  /** saved, and edited since */
  dirty: boolean;
}

/** one switch per source, for every game */
export type Switches = Record<SourceName, boolean>;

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
  setSource(source: SourceName, enabled: boolean): Promise<unknown>;
  create(rule: FilterRule): Promise<unknown>;
  update(rule: FilterRule): Promise<unknown>;
  remove(id: string): Promise<void>;
}

function switchesOf(report: SourceReport): Switches {
  return { ennead: report.ennead?.enabled ?? true, automatonworks: report.automatonworks?.enabled ?? true };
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
  for (const [source, enabled] of Object.entries(draft.switches) as [SourceName, boolean][]) {
    if (draft.saved[source] !== enabled) {
      await writer.setSource(source, enabled);
      draft.saved[source] = enabled;
    }
  }
}
