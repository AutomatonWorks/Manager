/* Who opens Settings and on what: the header's gear opens it on General; the calendar item modal's "Hide events like
   this..." opens it on Sources with the rule editor already holding a prefilled rule. */

import type { FilterRule } from '../calendar/calendarTypes';

export type SettingsTab = 'general' | 'games' | 'thresholds' | 'links' | 'sources' | 'access' | 'debug';

export const settingsLaunch = $state({
  open: false,
  tab: 'general' as SettingsTab,
  /** a new rule for the Sources tab's editor to open on */
  rule: null as FilterRule | null,
});

export function openSettings(tab: SettingsTab = 'general', rule: FilterRule | null = null): void {
  settingsLaunch.tab = tab;
  settingsLaunch.rule = rule;
  settingsLaunch.open = true;
}

export function closeSettings(): void {
  settingsLaunch.open = false;
  settingsLaunch.rule = null;
}
