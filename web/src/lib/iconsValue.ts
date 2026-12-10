/* The value a calendar item stores as its icon, the same one the server accepts (automaton_manager/icons/IconValue.py): an
   Iconify name "prefix:icon-name", or "emoji:1f600" for a Unicode emoji written as its code points. */

export const EMOJI_PREFIX = 'emoji';

const ICON_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*:[a-z0-9]+(?:-[a-z0-9]+)*$/;
const CODEPOINT_RE = /^[0-9a-f]{1,6}$/;
const MAX_CODEPOINT = 0x10ffff;

/** what a notice falls back to when no icon was picked */
export const NOTICE_ICON = 'streamline-color:warning-triangle-flat';

// String.fromCodePoint throws on anything that is not a real code point
function validCodepoints(body: string): boolean {
  return body.split('-').every((part) => CODEPOINT_RE.test(part) && (parseInt(part, 16) <= MAX_CODEPOINT));
}

/** The stored form of a picked icon, or "" when it is not a valid one. */
export function cleanIcon(name: unknown): string {
  const text = (typeof name === 'string') ? name.trim().toLowerCase() : '';
  if (!ICON_RE.test(text)) {
    return '';
  }
  const [prefix, body] = text.split(':');
  if ((prefix === EMOJI_PREFIX) && !validCodepoints(body)) {
    return '';
  }
  return text;
}

export function isEmoji(value: string): boolean {
  return cleanIcon(value).startsWith(`${EMOJI_PREFIX}:`);
}

/** The text of an emoji value, "" for anything else. */
export function emojiGlyph(value: string): string {
  const icon = cleanIcon(value);
  if (!isEmoji(icon)) {
    return '';
  }
  return String.fromCodePoint(...icon.split(':')[1].split('-').map((part) => parseInt(part, 16)));
}

/** The pack an icon belongs to, "" for an invalid value. */
export function iconPack(value: string): string {
  const icon = cleanIcon(value);
  return icon ? icon.split(':')[0] : '';
}

/** Where the server serves the icon as an SVG; "" for an emoji or an invalid value. */
export function iconSvgUrl(value: string): string {
  const icon = cleanIcon(value);
  if (!icon || isEmoji(icon)) {
    return '';
  }
  const [prefix, name] = icon.split(':');
  return `/api/icons/svg/${prefix}/${name}`;
}
