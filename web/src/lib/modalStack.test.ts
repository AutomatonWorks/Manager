import { describe, expect, it, vi } from 'vitest';
import { closeTopmost, registerDialog } from './modalStack';

describe('closeTopmost', () => {
  it('closes the highest layer first, whatever the opening order', () => {
    const confirm = vi.fn();
    const settings = vi.fn();
    const unregisterConfirm = registerDialog(60, confirm);
    const unregisterSettings = registerDialog(30, settings);

    expect(closeTopmost()).toBe(true);
    expect(confirm).toHaveBeenCalledOnce();
    expect(settings).not.toHaveBeenCalled();

    unregisterConfirm();
    closeTopmost();
    expect(settings).toHaveBeenCalledOnce();
    unregisterSettings();
  });

  it('closes the last opened of two dialogs on the same layer', () => {
    const first = vi.fn();
    const second = vi.fn();
    const unregisterFirst = registerDialog(30, first);
    const unregisterSecond = registerDialog(30, second);

    closeTopmost();
    expect(second).toHaveBeenCalledOnce();
    expect(first).not.toHaveBeenCalled();
    unregisterFirst();
    unregisterSecond();
  });

  it('reports when nothing is open', () => {
    expect(closeTopmost()).toBe(false);
  });
});
