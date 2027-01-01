import { describe, expect, it } from 'vitest';
import { makeRow } from '../calendarFixture';
import {
  canLink,
  hiddenCount,
  linkCandidates,
  linkGroups,
  newRuleId,
  normalizedTitle,
  originBadge,
  ruleLike,
  ruleSummary,
  shownRows,
} from './calendarFilters';

const DAY = 86400;

describe('normalizedTitle', () => {
  it('matches the server: lowercase, every run of other characters one space', () => {
    expect(normalizedTitle('"Genius Invokation TCG" Heated Battle Mode: Sprinting Stratagems')).toBe(
      'genius invokation tcg heated battle mode sprinting stratagems',
    );
    expect(normalizedTitle('  --  ')).toBe('');
  });
});

describe('hidden rows', () => {
  const rows = [
    makeRow({ key: 'zzz:a', fileKey: 'zzz:a', hidden: true }),
    makeRow({ key: 'zzz:a:next', fileKey: 'zzz:a', hidden: true, preview: true }),
    makeRow({ key: 'zzz:b', fileKey: 'zzz:b' }),
  ];

  it('are left out unless shown on request', () => {
    expect(shownRows(rows, false).map((row) => row.key)).toEqual(['zzz:b']);
    expect(shownRows(rows, true)).toHaveLength(3);
  });

  it('are counted per item, not per row', () => {
    expect(hiddenCount(rows)).toBe(1);
  });
});

describe('ruleLike', () => {
  it('starts a HIDE rule on the game, category and normalized title, from any source', () => {
    const row = makeRow({ game: 'genshin', category: 'event', origin: 'automatonworks', name: 'TCG: Heated Battle' });
    expect(ruleLike(row)).toEqual({
      id: '', game: 'genshin', source: 'any', category: 'event', match: 'contains', text: 'tcg heated battle',
      action: 'hide',
    });
  });
});

describe('newRuleId', () => {
  it('is twelve hex digits, a fresh one each time', () => {
    expect(newRuleId()).toMatch(/^[0-9a-f]{12}$/);
    expect(newRuleId()).not.toBe(newRuleId());
  });
});

describe('linkCandidates', () => {
  const ennead = makeRow({ key: 'zzz:events:1:Clash', fileKey: 'zzz:events:1:Clash', origin: 'api', name: 'Clash',
    baseStart: 10 * DAY, baseEnd: 20 * DAY });
  const far = makeRow({ key: 'zzz:aw:events:far', fileKey: 'zzz:aw:events:far', origin: 'automatonworks',
    name: 'Far TCG', baseStart: 40 * DAY, baseEnd: 50 * DAY });
  const overlapping = makeRow({ key: 'zzz:aw:events:tcg', fileKey: 'zzz:aw:events:tcg', origin: 'automatonworks',
    name: 'TCG Clash', baseStart: 12 * DAY, baseEnd: 22 * DAY });
  const user = makeRow({ key: 'zzz:file:manual:User1', fileKey: 'zzz:file:manual:User1', name: 'Mine' });
  const taken = makeRow({ key: 'zzz:events:2:Taken', fileKey: 'zzz:events:2:Taken', origin: 'api', name: 'Taken',
    twin: { key: 'zzz:aw:events:x', name: 'X', origin: 'automatonworks', linked: true } });

  it('lists the other source only, overlapping windows first', () => {
    const rows = [ennead, far, overlapping, user, taken];
    expect(linkCandidates(ennead, rows, '').map((row) => row.key)).toEqual(['zzz:aw:events:tcg', 'zzz:aw:events:far']);
    expect(linkCandidates(far, rows, '').map((row) => row.key)).toEqual(['zzz:events:1:Clash']);
  });

  it('narrows by the search text, ignoring case and punctuation', () => {
    expect(linkCandidates(ennead, [far, overlapping], 'FAR-tcg').map((row) => row.key)).toEqual(['zzz:aw:events:far']);
  });

  it('splits into overlapping and other dates, keeping the order and leaving out an empty group', () => {
    const touching = makeRow({ ...far, key: 'zzz:aw:events:touching', fileKey: 'zzz:aw:events:touching',
      baseStart: 20 * DAY, baseEnd: 30 * DAY });
    const grouped = (query: string) => linkGroups(ennead, linkCandidates(ennead, [far, touching, overlapping], query))
      .map((group) => [group.title, group.rows.map((row) => row.key)]);
    expect(grouped('')).toEqual([
      ['Overlapping dates', ['zzz:aw:events:tcg']],
      ['Other dates', ['zzz:aw:events:touching', 'zzz:aw:events:far']],
    ]);
    expect(grouped('clash')).toEqual([['Overlapping dates', ['zzz:aw:events:tcg']]]);
    expect(grouped('far')).toEqual([['Other dates', ['zzz:aw:events:touching', 'zzz:aw:events:far']]]);
    expect(grouped('nothing')).toEqual([]);
  });

  it('only offers source items that are not previews', () => {
    expect(canLink(user)).toBe(false);
    expect(canLink({ ...far, preview: true })).toBe(false);
    expect(canLink(far)).toBe(true);
  });
});

describe('originBadge', () => {
  it('names the source, the twin and the edit pin', () => {
    expect(originBadge(null)).toEqual({ kind: 'local', tip: 'Custom, local only' });
    const ennead = makeRow({ origin: 'api', userEdited: true,
      twin: { key: 'zzz:aw:events:x', name: 'X', origin: 'automatonworks', linked: false } });
    expect(originBadge(ennead)).toEqual({
      kind: 'ennead',
      tip: "From Ennead (api.ennead.cc) and the AutomatonWorks API (\"X\", same title) (edited by you, so updates won't overwrite it)",
    });
    expect(originBadge(makeRow({ origin: 'automatonworks', userEdited: false }))).toEqual({
      kind: 'ours', tip: 'From the AutomatonWorks API' });
  });
});

describe('ruleSummary', () => {
  it('separates the action and title condition from the scope', () => {
    const rule = { ...ruleLike(makeRow({ category: 'event', name: 'TCG' })), source: 'automatonworks' as const };
    expect(ruleSummary(rule, { zzz: 'ZZZ' }, { event: 'Events' })).toEqual({
      action: 'Hide', condition: 'if title contains "tcg"', scope: 'ZZZ, Events, AutomatonWorks API',
    });
    expect(ruleSummary({ ...rule, game: 'any', category: 'any', match: 'regex', text: '^x', action: 'mute' }, {}, {}))
      .toEqual({ action: 'Mute', condition: 'if title matches /^x/', scope: 'Any game, Any type, AutomatonWorks API' });
  });
});
