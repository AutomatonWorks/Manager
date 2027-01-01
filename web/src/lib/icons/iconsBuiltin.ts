/* The calendar's own button glyphs, from Ultra's calendar/icons.js: line icons on a 24 grid that take their colour
   from the text around them. They are page furniture, never stored on an item. */

export interface BuiltinGlyph {
  strokeWidth: number;
  /** SVG shapes, trusted markup written here */
  body: string;
}

const GLYPHS = {
  check: { strokeWidth: 2.4, body: '<path d="M20 6 9 17l-5-5"/>' },
  pencil: { strokeWidth: 1.8, body: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>' },
  trash: { strokeWidth: 1.8, body: '<path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14"/>' },
  share: {
    strokeWidth: 1.8,
    body: '<path d="M12 16V4M7 9l5-5 5 5"/><path d="M5 14v4a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-4"/>',
  },
  copy: { strokeWidth: 1.8, body: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1"/>' },
  import: {
    strokeWidth: 1.8,
    body: '<path d="M12 4v12M7 11l5 5 5-5"/><path d="M5 14v4a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-4"/>',
  },
  // opens another site
  external: { strokeWidth: 1.8, body: '<path d="M7 17 17 7M8 7h9v9"/>' },
  plus: { strokeWidth: 2, body: '<path d="M12 5v14M5 12h14"/>' },
  undo: { strokeWidth: 1.8, body: '<path d="M9 14 4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-2"/>' },
  snooze: { strokeWidth: 2, body: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>' },
  // a recurring item (#10)
  repeat: {
    strokeWidth: 1.8,
    body: '<path d="m17 2 4 4-4 4"/><path d="M3 11v-1a4 4 0 0 1 4-4h14"/><path d="m7 22-4-4 4-4"/><path d="M21 13v1a4 4 0 0 1-4 4H3"/>',
  },
  date: { strokeWidth: 1.8, body: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>' },
  // an item from one of the calendar's sources (the origin badge)
  source: {
    strokeWidth: 1.8,
    body: '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6"/>'
      + '<path d="M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
  },
  // "Hide events like this..."
  hide: {
    strokeWidth: 1.8,
    body: '<path d="M3 3l18 18"/><path d="M10.6 6.1A9.8 9.8 0 0 1 12 6c5 0 9 6 9 6a17 17 0 0 1-2.8 3.4"/>'
      + '<path d="M6.6 6.6A16.6 16.6 0 0 0 3 12s4 6 9 6a9 9 0 0 0 4.4-1.1"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/>',
  },
  // the paired two-arrow refresh loop
  refresh: {
    strokeWidth: 1.9,
    body: '<path d="M21 5v6h-6"/><path d="M3 19v-6h6"/><path d="M19.4 11a7.5 7.5 0 0 0-12.6-3.3L3 11"/>'
      + '<path d="M4.6 13a7.5 7.5 0 0 0 12.6 3.3L21 13"/>',
  },
  bell: { strokeWidth: 1.8, body: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 8-3 8h18s-3-1-3-8"/><path d="M13.7 20a2 2 0 0 1-3.4 0"/>' },
  // a run's report
  report: { strokeWidth: 1.8, body: '<path d="M5 3h10l4 4v14H5z"/><path d="M14 3v5h5M8 13h8M8 17h6"/>' },
  chevron: { strokeWidth: 2, body: '<path d="m9 6 6 6-6 6"/>' },
  chevronLeft: { strokeWidth: 2, body: '<path d="m15 6-6 6 6 6"/>' },
  chevronsLeft: { strokeWidth: 2, body: '<path d="m11 6-6 6 6 6M18 6l-6 6 6 6"/>' },
  chevronsRight: { strokeWidth: 2, body: '<path d="m6 6 6 6-6 6M13 6l6 6-6 6"/>' },
  chevronUp: { strokeWidth: 2, body: '<path d="m6 15 6-6 6 6"/>' },
  chevronDown: { strokeWidth: 2, body: '<path d="m6 9 6 6 6-6"/>' },
  // the empty state of the "choose an icon" button
  face: {
    strokeWidth: 1.7,
    body: '<circle cx="12" cy="12" r="9"/><path d="M8.5 14.5a4.5 4.5 0 0 0 7 0"/>'
      + '<circle cx="9" cy="9.8" r=".9" fill="currentColor" stroke="none"/>'
      + '<circle cx="15" cy="9.8" r=".9" fill="currentColor" stroke="none"/>',
  },
} satisfies Record<string, BuiltinGlyph>;

export type BuiltinName = keyof typeof GLYPHS;

export function builtinGlyph(name: BuiltinName): BuiltinGlyph {
  return GLYPHS[name];
}
