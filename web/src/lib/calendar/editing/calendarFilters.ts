/* The calendar's source switches, filter rules and "Mark as duplicate" links as the web shows them: which rows a list
   shows, the rule a "Hide events like this..." starts from, the items a link can pair with, the origin badge's text
   and a rule's summary. No I/O here; calendarFiltersApi.ts has the routes. */

import type { CalendarRow, Category, FilterRule, GameKey, Origin, SourceName } from '../calendarTypes';

/** The server's SourceMatcher.NormalizedTitle: lowercase, every run of other characters one space. */
export function normalizedTitle(name: string): string {
  return name.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
}

/** What a list shows: rows a HIDE rule catches only while hidden items are being shown. */
export function shownRows(rows: CalendarRow[], showHidden: boolean): CalendarRow[] {
  return showHidden ? rows : rows.filter((row) => !row.hidden);
}

/** How many items (not rows: a preview is the same item) a HIDE rule keeps out of these rows. */
export function hiddenCount(rows: CalendarRow[]): number {
  return new Set(rows.filter((row) => row.hidden).map((row) => row.fileKey)).size;
}

export const SOURCE_LABELS: Record<SourceName, string> = {
  ennead: 'Ennead',
  automatonworks: 'AutomatonWorks API',
};

export const RULE_SOURCE_LABELS: Record<FilterRule['source'], string> = {
  any: 'Any source',
  ennead: 'Ennead',
  automatonworks: 'AutomatonWorks API',
  user: 'Created by you',
};

const ORIGIN_SOURCES: Partial<Record<Origin, SourceName>> = { api: 'ennead', automatonworks: 'automatonworks' };

/** A new rule's starting point: id '' until saved. */
export function blankRule(): FilterRule {
  return { id: '', game: 'any', source: 'any', category: 'any', match: 'contains', text: '', action: 'hide' };
}

/** Picked once when the editor opens, so a Save retried after a lost answer cannot add the rule twice.
    getRandomValues, not randomUUID: the dashboard is served over plain http on the LAN. */
export function newRuleId(): string {
  return Array.from(crypto.getRandomValues(new Uint8Array(6)), (byte) => byte.toString(16).padStart(2, '0')).join('');
}

/** "Hide events like this...": this game and category, the normalized title, HIDE, any source (a title rule
    catches the event whichever source brought it). */
export function ruleLike(row: CalendarRow): FilterRule {
  return { ...blankRule(), game: row.game, category: row.category, text: normalizedTitle(row.name) };
}

export function canLink(row: CalendarRow): boolean {
  return (ORIGIN_SOURCES[row.origin] !== undefined) && !row.preview;
}

function overlaps(first: CalendarRow, second: CalendarRow): boolean {
  return (first.baseStart < second.baseEnd) && (second.baseStart < first.baseEnd);
}

/** The other source's items of the same game that a "Mark as duplicate" can pair this one with: those whose windows
    overlap first, then by how close they start; narrowed by the search text. */
export function linkCandidates(row: CalendarRow, rows: CalendarRow[], query: string): CalendarRow[] {
  const wanted = normalizedTitle(query);
  const seen = new Set<string>();
  const candidates = rows.filter((other) => {
    const fits = canLink(other) && (other.origin !== row.origin) && (other.game === row.game)
      && (other.twin?.linked !== true) && !seen.has(other.fileKey) && normalizedTitle(other.name).includes(wanted);
    if (fits) {
      seen.add(other.fileKey);
    }
    return fits;
  });
  const rank = (other: CalendarRow): [number, number] => [
    overlaps(row, other) ? 0 : 1,
    Math.abs(other.baseStart - row.baseStart),
  ];
  return candidates.sort((first, second) => {
    const [firstOverlap, firstGap] = rank(first);
    const [secondOverlap, secondGap] = rank(second);
    return (firstOverlap - secondOverlap) || (firstGap - secondGap);
  });
}

export interface LinkGroup {
  title: string;
  rows: CalendarRow[];
}

/** The candidates under their headings, each group in the order given; a group with nothing in it is left out. */
export function linkGroups(row: CalendarRow, candidates: CalendarRow[]): LinkGroup[] {
  const groups = [
    { title: 'Overlapping dates', rows: candidates.filter((other) => overlaps(row, other)) },
    { title: 'Other dates', rows: candidates.filter((other) => !overlaps(row, other)) },
  ];
  return groups.filter((group) => group.rows.length > 0);
}

export interface OriginBadge {
  /** the badge's colour class */
  kind: 'ennead' | 'ours' | 'local';
  tip: string;
}

const ORIGIN_LABELS: Record<Origin, string> = {
  api: 'Ennead (api.ennead.cc)',
  automatonworks: 'the AutomatonWorks API',
  user: 'you',
};

const ORIGIN_SOURCE_LABELS: Record<Origin, string> = {
  api: 'Ennead API',
  automatonworks: 'AutomatonWorks API',
  user: 'Custom',
};

/** "AutomatonWorks API", "Ennead API (edited)", "Custom": where the item comes from, for the item modal's foot */
export function sourceLabel(row: CalendarRow | null): string {
  if ((row === null) || (row.origin === 'user')) {
    return ORIGIN_SOURCE_LABELS.user;
  }
  return row.userEdited ? `${ORIGIN_SOURCE_LABELS[row.origin]} (edited)` : ORIGIN_SOURCE_LABELS[row.origin];
}

/** Ultra's origin badge (calendar/origin.js), naming the twin from the other source too. null is a new item. */
export function originBadge(row: CalendarRow | null): OriginBadge {
  if ((row === null) || (row.origin === 'user')) {
    return { kind: 'local', tip: 'Custom, local only' };
  }
  let tip = `From ${ORIGIN_LABELS[row.origin]}`;
  if (row.twin !== null) {
    const how = row.twin.linked ? 'linked by you' : 'same title';
    tip += ` and ${ORIGIN_LABELS[row.twin.origin]} ("${row.twin.name}", ${how})`;
  }
  if (row.userEdited) {
    tip += " (edited by you, so updates won't overwrite it)";
  }
  return { kind: (row.origin === 'api') ? 'ennead' : 'ours', tip };
}

/** Keep the title condition separate from the games, categories and sources it applies to. */
export function ruleSummary(rule: FilterRule, gameLabels: Partial<Record<GameKey, string>>,
  categoryLabels: Partial<Record<Category, string>>): { action: string; condition: string; scope: string } {
  const game = (rule.game === 'any') ? 'Any game' : (gameLabels[rule.game] ?? rule.game);
  const category = (rule.category === 'any') ? 'Any type' : (categoryLabels[rule.category] ?? rule.category);
  return {
    action: (rule.action === 'hide') ? 'Hide' : 'Mute',
    condition: (rule.match === 'contains') ? `if title contains "${rule.text}"` : `if title matches /${rule.text}/`,
    scope: `${game}, ${category}, ${RULE_SOURCE_LABELS[rule.source]}`,
  };
}
