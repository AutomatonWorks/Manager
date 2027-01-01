import { describe, expect, it } from 'vitest';
import { macIncomplete, macTyped } from './dialogs.svelte';

describe('the MAC field', () => {
  it('groups any typing or paste', () => {
    expect(macTyped('aa-bb-cc-00-11-22')).toBe('AA:BB:CC:00:11:22');
    expect(macTyped('aabbc')).toBe('AA:BB:C');
    expect(macTyped('zz')).toBe('');
  });

  it('takes a full address or none', () => {
    expect(macIncomplete('')).toBe(false);
    expect(macIncomplete('AA:BB:CC:00:11:22')).toBe(false);
    expect(macIncomplete('A')).toBe(true);
    expect(macIncomplete('AA:BB:CC:00:11:2')).toBe(true);
  });
});
