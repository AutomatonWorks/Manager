/* The phone layout's navigation: which view <main> shows (styles/phone.css hides the other sections) and whether
   the side drawer is open. Above the phone breakpoint neither has any effect: every section shows. */

import { storageGet, storageSet } from '../storage';

export const PHONE = '(max-width: 640px)';

export type PhoneView = 'overview' | 'control' | 'banners';

export const PHONE_VIEWS: { key: PhoneView; label: string }[] = [
  { key: 'overview', label: 'Overview' },
  { key: 'control', label: 'Control' },
  { key: 'banners', label: 'Banners' },
];

const VIEW_KEY = 'ua_phone_view';

function savedView(): PhoneView {
  const saved = storageGet(VIEW_KEY);
  return PHONE_VIEWS.find((view) => view.key === saved)?.key ?? 'overview';
}

export const phoneNav = $state({ view: savedView(), drawerOpen: false });

export function viewLabel(view: PhoneView): string {
  return PHONE_VIEWS.find((entry) => entry.key === view)?.label ?? '';
}

export function showView(view: PhoneView): void {
  phoneNav.view = view;
  phoneNav.drawerOpen = false;
  storageSet(VIEW_KEY, view);
  window.scrollTo(0, 0);
}

export function setDrawerOpen(open: boolean): void {
  phoneNav.drawerOpen = open;
}
