import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { withDeadline } from './deadline';

describe('withDeadline', () => {
  beforeEach(() => void vi.useFakeTimers());
  afterEach(() => void vi.useRealTimers());

  it('passes on an answer or a failure that lands in time', async () => {
    await expect(withDeadline(Promise.resolve('up'), 100)).resolves.toBe('up');
    await expect(withDeadline(Promise.reject(new Error('refused')), 100)).rejects.toThrow('refused');
    expect(vi.getTimerCount()).toBe(0);
  });

  it('rejects work that never settles', async () => {
    const outcome = expect(withDeadline(new Promise(() => {}), 100)).rejects.toThrow('no answer');
    await vi.advanceTimersByTimeAsync(100);
    await outcome;
  });
});
