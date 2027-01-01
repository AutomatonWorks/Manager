import { afterEach, describe, expect, it, vi } from 'vitest';
import { randomIcons } from './iconsBrowse';
import { forgetIconSvgs, loadIconSvg } from './iconsSvgCache';
import { allPacksLabel, clampPage, countLabel, pageCount, pageSlice, perPackShare, shuffled, sortedPacks } from './iconsPaging';
import { cleanIcon, emojiGlyph, iconPack, iconSvgUrl, isEmoji } from './iconsValue';

describe('cleanIcon', () => {
  it.each([
    ['mdi:sword', 'mdi:sword'],
    ['  MDI:Sword-Off ', 'mdi:sword-off'],
    ['emoji:1f600', 'emoji:1f600'],
    ['emoji:1f469-200d-1f467', 'emoji:1f469-200d-1f467'],
    ['emoji:110000', ''],
    ['emoji:1234567', ''],
    ['emoji:zz', ''],
    ['mdi:', ''],
    ['sword', ''],
    ['a:b:c', ''],
    ['mdi:x" onload="y', ''],
    ['', ''],
  ])('%j -> %j', (given, stored) => {
    expect(cleanIcon(given)).toBe(stored);
  });

  it('refuses a value that is not text', () => {
    expect(cleanIcon(undefined)).toBe('');
    expect(cleanIcon(42)).toBe('');
  });
});

describe('icon values', () => {
  it('turns code points into the emoji text', () => {
    expect(emojiGlyph('emoji:1f600')).toBe('\u{1f600}');
    expect(emojiGlyph('emoji:2764-fe0f')).toBe('❤️');
    expect(emojiGlyph('mdi:sword')).toBe('');
  });

  it('tells emoji from library icons and names the pack', () => {
    expect(isEmoji('emoji:1f600')).toBe(true);
    expect(isEmoji('mdi:sword')).toBe(false);
    expect(iconPack('MDI:sword')).toBe('mdi');
    expect(iconPack('nonsense')).toBe('');
  });

  it('points a library icon at the server and gives an emoji no url', () => {
    expect(iconSvgUrl('mdi:sword-off')).toBe('/api/icons/svg/mdi/sword-off');
    expect(iconSvgUrl('emoji:1f600')).toBe('');
    expect(iconSvgUrl('bad')).toBe('');
  });
});

describe('countLabel', () => {
  it.each([
    [0, 'result', '0 results'],
    [1, 'result', '1 result'],
    [1, 'icon', '1 icon'],
    [1000, 'icon', '1,000 icons'],
  ])('%i %s -> %s', (count, noun, label) => {
    expect(countLabel(count, noun)).toBe(label);
  });
});

describe('paging', () => {
  it('counts at least one page and keeps the page inside the list', () => {
    expect(pageCount(0, 80)).toBe(1);
    expect(pageCount(161, 80)).toBe(3);
    expect(clampPage(5, 100, 80)).toBe(1);
    expect(clampPage(-1, 100, 80)).toBe(0);
  });

  it('slices one page', () => {
    expect(pageSlice([1, 2, 3, 4, 5], 1, 2)).toEqual([3, 4]);
  });

  it('shuffles into a permutation without touching the input', () => {
    const input = [1, 2, 3, 4, 5, 6];
    const out = shuffled(input, () => 0.3);
    expect([...out].sort()).toEqual(input);
    expect(input).toEqual([1, 2, 3, 4, 5, 6]);
  });

  it('puts emoji first and the rest by name', () => {
    const order = sortedPacks({ zz: { name: 'Alpha' }, mdi: { name: 'Material' }, emoji: { name: 'Unicode emoji' } });
    expect(order.map(([prefix]) => prefix)).toEqual(['emoji', 'zz', 'mdi']);
  });

  it('labels the empty pack option by whether a query narrows things', () => {
    expect(allPacksLabel('')).toBe('Random selection');
    expect(allPacksLabel('gift')).toBe('All');
    expect(perPackShare(1000)).toBe(167);
  });
});

describe('randomIcons', () => {
  const loadFrom = (packs: Record<string, string[]>) => async (prefix: string): Promise<string[]> => {
    if (!(prefix in packs)) {
      throw new Error('no such pack');
    }
    return packs[prefix];
  };

  it('takes a slice from each pack until it has enough, skipping a pack that fails', async () => {
    const packs = { a: ['a:1', 'a:2', 'a:3'], b: ['b:1', 'b:2', 'b:3'], c: ['c:1'] };
    const out = await randomIcons(['a', 'missing', 'b', 'c'], 3, loadFrom(packs), () => 0.5);
    expect(out).toHaveLength(3);
    expect(new Set(out).size).toBe(3);
  });

  it('fails with the reason when no pack loads', async () => {
    await expect(randomIcons(['a', 'b'], 3, loadFrom({}))).rejects.toThrow('no such pack');
  });

  it('stops asking once it has the count', async () => {
    const load = vi.fn(async () => ['x:1', 'x:2', 'x:3', 'x:4', 'x:5', 'x:6']);
    await randomIcons(['a', 'b', 'c', 'd'], 1, load, () => 0.5);
    expect(load).toHaveBeenCalledTimes(1);
  });
});

describe('loadIconSvg', () => {
  afterEach(() => {
    forgetIconSvgs();
    vi.unstubAllGlobals();
  });

  it('fetches an icon once and gives an emoji nothing to fetch', async () => {
    const fetchMock = vi.fn(async () => new Response('<svg/>', { status: 200 }));
    vi.stubGlobal('fetch', fetchMock);
    expect(await loadIconSvg('mdi:sword')).toBe('<svg/>');
    expect(await loadIconSvg('MDI:sword')).toBe('<svg/>');
    expect(await loadIconSvg('emoji:1f600')).toBe('');
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('answers empty for an unknown icon or a network failure', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('', { status: 404 })));
    expect(await loadIconSvg('mdi:nope')).toBe('');
    vi.stubGlobal('fetch', vi.fn(async () => {
      throw new TypeError('offline');
    }));
    expect(await loadIconSvg('mdi:other')).toBe('');
  });
});
