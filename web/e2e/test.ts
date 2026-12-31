import { readFileSync } from 'node:fs';
import { test as base } from '@playwright/test';

// The specs' own `test`: every page draws its text in the bundled DejaVu Sans, so a layout that fits on Windows also
// fits on the Linux runner. DejaVu is wider than the fonts people have, so what fits here fits for them.

/** The first name in the app's font stack (tokens.css), which the bundled font takes over. */
const APP_FONT = 'Segoe UI Variable Text';

const readFont = (file: string): string => readFileSync(new URL(`./fonts/${file}`, import.meta.url)).toString('base64');
const FONTS = [
  { weight: 'normal', data: readFont('DejaVuSans.ttf') },
  { weight: 'bold', data: readFont('DejaVuSans-Bold.ttf') },
];

export const test = base.extend({
  context: async ({ context }, use) => {
    // from bytes, not a URL: the font is there before the page measures anything
    await context.addInitScript(({ family, fonts }) => {
      for (const { weight, data } of fonts) {
        const bytes = Uint8Array.fromBase64(data);
        document.fonts.add(new FontFace(family, bytes, { weight }));
      }
    }, { family: APP_FONT, fonts: FONTS });
    await use(context);
  },
});

export { expect } from '@playwright/test';
export type { APIRequestContext, BrowserContext, Locator, Page, Request, Route } from '@playwright/test';
