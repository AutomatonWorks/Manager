/* Which digits of a text roll when it changes: "60/200 (9h 20m)" to "61/200 (9h 12m)" rolls the 1, the 1 and the 2,
   each up or down as its whole number went. */

export interface RollPart {
  text: string;
  /** the digit it replaces, '' for a digit the number just gained; null for text that stays still */
  old: string | null;
  up: boolean;
}

const TOKENS = /\d+|\D+/g;

function still(text: string): RollPart {
  return { text, old: null, up: false };
}

function rollNumber(previous: string, next: string): RollPart[] {
  const up = Number(next) > Number(previous);
  const aligned = previous.padStart(next.length).slice(-next.length);
  return [...next].map((digit, index) => {
    const old = aligned[index].trim();
    return (old === digit) ? still(digit) : { text: digit, old, up };
  });
}

function joinStill(parts: RollPart[]): RollPart[] {
  const joined: RollPart[] = [];
  for (const part of parts) {
    const last = joined.at(-1);
    if ((part.old === null) && (last !== undefined) && (last.old === null)) {
      last.text += part.text;
    } else {
      joined.push({ ...part });
    }
  }
  return joined;
}

export function rollParts(previous: string, next: string): RollPart[] {
  const before = previous.match(TOKENS) ?? [];
  const after = next.match(TOKENS) ?? [];
  const parts = after.flatMap((token, index) => {
    const old = before[index] ?? '';
    const bothNumbers = /^\d/.test(token) && /^\d/.test(old);
    return (bothNumbers && (old !== token)) ? rollNumber(old, token) : [still(token)];
  });
  return joinStill(parts);
}
