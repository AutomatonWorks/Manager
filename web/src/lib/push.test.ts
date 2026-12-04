import { describe, expect, it } from 'vitest';
import { base64UrlToBytes, bellTitle } from './push';

describe('base64UrlToBytes', () => {
  it('decodes URL-safe base64 without padding', () => {
    expect(Array.from(base64UrlToBytes('-_8'))).toEqual([0xfb, 0xff]);
    expect(Array.from(base64UrlToBytes('AQID'))).toEqual([1, 2, 3]);
  });
});

describe('bellTitle', () => {
  it("tells on from off with Ultra's titles", () => {
    expect(bellTitle(true)).toBe('Push notifications ON. Click to disable');
    expect(bellTitle(false)).toBe('Enable push notifications');
  });
});
