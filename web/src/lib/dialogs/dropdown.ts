/* The custom dropdown's model (components/controls/Dropdown.svelte): its options and the keyboard moves of its
   listbox, kept apart from the markup so they can be tested. */

export interface DropdownOption {
  id: string;
  label: string;
  /** a second, dimmer line */
  description?: string;
  badges?: string[];
  /** right-aligned, e.g. "2 cards" */
  count?: string;
  /** a rule after this option */
  separator?: boolean;
}

/** Where the highlight goes for a key, or null for a key the list does not handle. */
export function moveHighlight(key: string, current: number, total: number): number | null {
  if (total === 0) {
    return null;
  }
  switch (key) {
    case 'ArrowDown':
      return Math.min(total - 1, current + 1);
    case 'ArrowUp':
      return Math.max(0, current - 1);
    case 'Home':
      return 0;
    case 'End':
      return total - 1;
    default:
      return null;
  }
}
