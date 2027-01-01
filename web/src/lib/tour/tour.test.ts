import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { request } from '../api';

vi.mock('../api', () => ({ request: vi.fn() }));

const answer = vi.mocked(request);

type Look = 'shown' | 'collapsed' | 'invisible';

/** The page: how each step's element looks; one left out is not on the page at all. */
let page: Record<string, Look>;

const STEPS = ['a', 'b', 'c', 'd'].map((target) => ({ target, title: target, body: '' }));

describe('a guided tour', () => {
  let store: typeof import('./tour.svelte');

  function view(): string {
    const { position, count } = store.tourProgress();
    return `${store.currentStep()?.target ?? 'none'} ${position}/${count}`;
  }

  function marks(): number {
    return answer.mock.calls.filter(([, options]) => options?.method === 'PUT').length;
  }

  beforeEach(async () => {
    page = { a: 'shown', b: 'shown', c: 'shown', d: 'shown' };
    vi.stubGlobal('document', {
      querySelectorAll: (selector: string) => {
        const look = page[selector];
        const size = (look === 'collapsed') ? 0 : 10;
        return look ? [{ look, getBoundingClientRect: () => ({ width: size, height: size }) }] : [];
      },
    });
    vi.stubGlobal('getComputedStyle', (element: { look: Look }) => ({
      visibility: (element.look === 'invisible') ? 'hidden' : 'visible',
    }));
    vi.resetModules();
    answer.mockReset();
    answer.mockResolvedValue({ seen: [] });
    store = await import('./tour.svelte');
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('leaves out the steps that are not on screen when it starts', async () => {
    page = { b: 'shown', c: 'collapsed', d: 'invisible' };
    await store.offerTour('t', STEPS);
    expect(view()).toBe('b 1/1');
  });

  it('does not start, nor count as seen, with nothing to point at', async () => {
    page = {};
    await store.offerTour('t', STEPS);
    expect(store.tour.id).toBe('');
    page = { a: 'shown' };
    await store.offerTour('t', STEPS);
    expect(view()).toBe('a 1/1');
    expect(marks()).toBe(0);
  });

  it('Next and Back pass over an element that went, even before the next look at the page', async () => {
    await store.offerTour('t', STEPS);
    delete page.b;
    store.nextStep();
    expect(view()).toBe('c 2/3');
    page.b = 'invisible';
    store.previousStep();
    expect(view()).toBe('a 1/3');
  });

  it('moves on when the current element goes, or back when it was the last', async () => {
    await store.offerTour('t', STEPS);
    store.nextStep();
    page.b = 'collapsed';
    store.followTargets();
    expect(view()).toBe('c 2/3');
    delete page.d;
    delete page.c;
    store.followTargets();
    expect(view()).toBe('a 1/1');
  });

  it('keeps the current step when others go or come back', async () => {
    await store.offerTour('t', STEPS);
    store.nextStep();
    store.nextStep();
    delete page.a;
    store.followTargets();
    expect(view()).toBe('c 2/3');
    page.a = 'shown';
    store.followTargets();
    expect(view()).toBe('c 3/4');
  });

  it('waits, unseen, while no element is on screen and goes on where it was', async () => {
    await store.offerTour('t', STEPS);
    store.nextStep();
    const before = page;
    page = {};
    store.followTargets();
    expect(view()).toBe('none 0/0');
    expect(marks()).toBe(0);
    page = before;
    store.followTargets();
    expect(view()).toBe('b 2/4');
  });

  it('ends on Next when the steps left have gone, and is not offered again', async () => {
    await store.offerTour('t', STEPS);
    page = { a: 'shown' };
    store.nextStep();
    expect(store.tour.id).toBe('');
    expect(marks()).toBe(1);
    await store.offerTour('t', STEPS);
    expect(store.tour.id).toBe('');
  });
});
