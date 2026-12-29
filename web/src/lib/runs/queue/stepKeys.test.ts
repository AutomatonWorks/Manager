import { describe, expect, it } from 'vitest';
import type { QueueStep } from '../../dashboard/dashboardState.svelte';
import { StepKeys } from './stepKeys';

function step(mode: string, onFinish = 'none'): QueueStep {
  return { automaton: 'Test-Automaton', mode, onFinish };
}

describe('StepKeys', () => {
  it('keeps every key when a poll sends the same steps again', () => {
    const keys = new StepKeys();
    const first = keys.of([step('a'), step('b')]);
    expect(new Set(first).size).toBe(2);
    expect(keys.of([step('a'), step('b')])).toEqual(first);
  });

  it('gives only an added step a new key', () => {
    const keys = new StepKeys();
    const [a, b] = keys.of([step('a'), step('b')]);
    const after = keys.of([step('a'), step('b'), step('c')]);
    expect(after.slice(0, 2)).toEqual([a, b]);
    expect([a, b]).not.toContain(after[2]);
  });

  it('keeps the key of an edited step', () => {
    const keys = new StepKeys();
    const before = keys.of([step('a'), step('b')]);
    expect(keys.of([step('a'), step('c')])).toEqual(before);
  });

  it('follows steps another device removed or moved', () => {
    const keys = new StepKeys();
    const [a, b, c] = keys.of([step('a'), step('b'), step('c')]);
    expect(keys.of([step('c'), step('a'), step('b')])).toEqual([c, a, b]);
    expect(keys.of([step('a'), step('b')])).toEqual([a, b]);
  });

  it('tells steps that say the same apart once told what moved or went', () => {
    const keys = new StepKeys();
    const [a, b, c] = keys.of([step('a'), step('a'), step('a')]);
    keys.move(0, 2);
    expect(keys.of([step('a'), step('a'), step('a')])).toEqual([b, c, a]);
    keys.remove(0);
    expect(keys.of([step('a'), step('a')])).toEqual([c, a]);
  });

  it('keeps the moved order when the move also changes an end action', () => {
    const keys = new StepKeys();
    const [a, b] = keys.of([step('a'), step('b', 'close')]);
    keys.move(0, 1);
    expect(keys.of([step('b'), step('a', 'close')])).toEqual([b, a]);
  });
});
