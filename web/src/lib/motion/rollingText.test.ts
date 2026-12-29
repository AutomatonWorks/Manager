import { describe, expect, test } from 'vitest';
import { rollParts } from './rollingText';

function rolled(previous: string, next: string): [string, string, boolean][] {
  return rollParts(previous, next)
    .filter((part) => part.old !== null)
    .map((part) => [part.old ?? '', part.text, part.up]);
}

describe('rollParts', () => {
  test('the parts always spell the new text', () => {
    for (const [previous, next] of [['60/200 (9h 20m)', '61/200 (9h 12m)'], ['done', '3/4'], ['99/200', '100/200'], ['', '5']]) {
      expect(rollParts(previous, next).map((part) => part.text).join('')).toBe(next);
    }
  });

  test('only the digits that changed roll, each the way its number went', () => {
    expect(rolled('60/200 (9h 20m)', '61/200 (9h 12m)')).toEqual([['0', '1', true], ['2', '1', false], ['0', '2', false]]);
  });

  test('a number that gains a digit rolls it in with nothing before it', () => {
    expect(rolled('99/200', '100/200')).toEqual([['', '1', true], ['9', '0', true], ['9', '0', true]]);
  });

  test('the same text and a text with no number stay still', () => {
    expect(rolled('60/200', '60/200')).toEqual([]);
    expect(rolled('60/200', 'done')).toEqual([]);
  });
});
