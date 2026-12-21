import { describe, expect, it } from 'vitest';
import { intentUrl } from './externalLinks';

describe('intentUrl', () => {
  it('keeps the address and falls back to it in the browser', () => {
    const url = new URL('https://act.hoyolab.com/app/zzz-game-record/index.html?lang=en-us');
    expect(intentUrl(url)).toBe(
      'intent://act.hoyolab.com/app/zzz-game-record/index.html?lang=en-us#Intent;scheme=https;action=android.intent.action.VIEW;'
        + `S.browser_fallback_url=${encodeURIComponent(url.href)};end`,
    );
  });

  it('keeps a port and a plain http scheme', () => {
    expect(intentUrl(new URL('http://wiki.example:8080/page'))).toMatch(/^intent:\/\/wiki\.example:8080\/page#Intent;scheme=http;/);
  });
});
