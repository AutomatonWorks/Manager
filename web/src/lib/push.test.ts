import { describe, expect, it } from 'vitest';
import { base64UrlToBytes, bellTitle } from './push';

describe('base64UrlToBytes', () => {
  it('decodes URL-safe base64 without padding', () => {
    expect(Array.from(base64UrlToBytes('-_8'))).toEqual([0xfb, 0xff]);
    expect(Array.from(base64UrlToBytes('AQID'))).toEqual([1, 2, 3]);
  });
});

describe('bellTitle', () => {
  it('says plainly why push cannot work here', () => {
    expect(bellTitle('insecure', false)).toContain('HTTPS');
    expect(bellTitle('unsupported', false)).toContain('does not support');
  });

  it('tells on from off', () => {
    expect(bellTitle('ok', true)).toContain('ON');
    expect(bellTitle('ok', false)).toBe('Enable push notifications');
  });
});
