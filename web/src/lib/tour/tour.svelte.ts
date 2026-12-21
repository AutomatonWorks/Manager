/* The web's guided tours (server/routes/Tours.py): which one runs and its current step. A tour is offered once per
   login user: finishing or skipping it marks it seen on the server, so no other device offers it again. Steps whose
   element is not on screen when the tour starts are left out. */

import { request } from '../api';

export interface TourStep {
  /** CSS selector of the element the step points at; the first one on screen wins */
  target: string;
  title: string;
  body: string;
}

export const MULTI_ACCOUNT_TOUR = 'multiAccount';

export const MULTI_ACCOUNT_STEPS: TourStep[] = [
  {
    target: '#notesSection .dropdown',
    title: 'Pick an account',
    body: 'With more than one HoYoLAB account, this filter shows the game notes of one account, or of all of them.',
  },
  {
    target: '#notes .note-drag',
    title: 'Arrange the cards',
    body: 'Drag a card by its title to move it. Drag the dots between two cards to change their widths, and the dots under a row to change its height.',
  },
  {
    target: '[data-tour="notes-manage"]',
    title: 'Manage the cards',
    body: "Manage picks which accounts' cards show and which trackers each one has. Its Reset layout undoes every move and resize.",
  },
  {
    target: '#eventsSection .dropdown',
    title: 'Events for one account',
    body: 'Tracking shows the events and reminders of one account, or of all of them. Done, snooze and reminders are kept for each account.',
  },
  {
    target: '[data-tour="events-manage"]',
    title: 'Which accounts a game tracks',
    body: "Each game's Manage chooses which of its accounts the card follows.",
  },
];

export const tour = $state({ id: '', steps: [] as TourStep[], index: 0 });

let seen: string[] | null = null;
let loadingSeen = false;

/** The first element matching the selector that takes up space on the page. */
export function findTarget(selector: string): HTMLElement | null {
  for (const element of document.querySelectorAll<HTMLElement>(selector)) {
    const box = element.getBoundingClientRect();
    if ((box.width > 0) && (box.height > 0)) {
      return element;
    }
  }
  return null;
}

async function loadSeen(): Promise<string[] | null> {
  if ((seen === null) && !loadingSeen) {
    loadingSeen = true;
    try {
      seen = (await request<{ seen: string[] }>('/api/tours')).seen;
    } catch {
      // offered again at the next chance: a tour is never worth an error
    } finally {
      loadingSeen = false;
    }
  }
  return seen;
}

/** Starts the tour unless one is running, this user has seen it, or none of its elements is on screen. */
export async function offerTour(id: string, steps: TourStep[]): Promise<void> {
  if (tour.id !== '') {
    return;
  }
  const done = await loadSeen();
  if ((done === null) || done.includes(id) || (tour.id !== '')) {
    return;
  }
  const shown = steps.filter((step) => findTarget(step.target) !== null);
  if (shown.length > 0) {
    tour.steps = shown;
    tour.index = 0;
    tour.id = id;
  }
}

export function endTour(): void {
  const id = tour.id;
  tour.id = '';
  tour.steps = [];
  seen = [...(seen ?? []), id];
  request(`/api/tours/${id}`, { method: 'PUT' }).catch(() => {
    // the tour shows once more on the next load: harmless
  });
}

export function nextStep(): void {
  if (tour.index >= (tour.steps.length - 1)) {
    endTour();
  } else {
    tour.index += 1;
  }
}

export function previousStep(): void {
  tour.index = Math.max(0, tour.index - 1);
}
