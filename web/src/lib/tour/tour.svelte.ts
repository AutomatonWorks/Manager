/* The web's guided tours (server/routes/Tours.py): which one runs and its current step. A tour is offered once per
   login user: finishing or skipping it marks it seen on the server, so no other device offers it again. Steps whose
   element is not on screen when the tour starts are left out, and those whose element goes later are skipped for as
   long as it is away. With none left the tour waits, unseen, until one is back. */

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
    title: 'Game notes',
    body: 'Choose one HoYoLAB account or show them all.',
  },
  {
    target: '#notes .note-drag',
    title: 'Arrange cards',
    body: 'Drag titles to move cards. Drag the dots between cards to resize them or below a row to adjust its height.',
  },
  {
    target: '[data-tour="notes-manage"]',
    title: 'Manage cards',
    body: 'Choose cards and trackers. Reset sizes restores default widths and heights on this device.',
  },
  {
    target: '#eventsSection .dropdown',
    title: 'Filter events',
    body: "Choose whose events you see. This filter won't change your reminders.",
  },
  {
    target: '[data-tour="events-manage"]',
    title: 'Track accounts',
    body: 'Use Manage to choose which accounts send reminders for this game.',
  },
];

/** `shown` says, step by step, whether its element is on screen now */
export const tour = $state({ id: '', steps: [] as TourStep[], shown: [] as boolean[], index: 0 });

let seen: string[] | null = null;
let loadingSeen = false;

/** The first element matching the selector that can be seen on the page. */
export function findTarget(selector: string): HTMLElement | null {
  for (const element of document.querySelectorAll<HTMLElement>(selector)) {
    const box = element.getBoundingClientRect();
    if ((box.width > 0) && (box.height > 0) && (getComputedStyle(element).visibility === 'visible')) {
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
    tour.shown = shown.map(() => true);
    tour.index = 0;
    tour.id = id;
  }
}

export function endTour(): void {
  const id = tour.id;
  tour.id = '';
  tour.steps = [];
  tour.shown = [];
  seen = [...(seen ?? []), id];
  request(`/api/tours/${id}`, { method: 'PUT' }).catch(() => {
    // the tour shows once more on the next load: harmless
  });
}

/** The step to show, or null while none of the elements is on screen. */
export function currentStep(): TourStep | null {
  return tour.shown[tour.index] ? (tour.steps[tour.index] ?? null) : null;
}

/** Where the current step stands among those whose element is on screen, from 1. */
export function tourProgress(): { position: number; count: number } {
  return {
    position: tour.shown.slice(0, tour.index + 1).filter(Boolean).length,
    count: tour.shown.filter(Boolean).length,
  };
}

function checkTargets(): void {
  const shown = tour.steps.map((step) => findTarget(step.target) !== null);
  if (shown.some((here, index) => here !== tour.shown[index])) {
    tour.shown = shown;
  }
}

/** Looks again at which elements are on screen. A current step that lost its own gives way to the next one, or to the
 * one before when it was the last. */
export function followTargets(): void {
  checkTargets();
  if (!tour.shown[tour.index]) {
    const after = tour.shown.indexOf(true, tour.index + 1);
    const nearest = (after === -1) ? tour.shown.lastIndexOf(true, tour.index) : after;
    if (nearest !== -1) {
      tour.index = nearest;
    }
  }
}

export function nextStep(): void {
  checkTargets();
  const next = tour.shown.indexOf(true, tour.index + 1);
  if (next === -1) {
    endTour();
  } else {
    tour.index = next;
  }
}

export function previousStep(): void {
  checkTargets();
  const before = tour.shown.slice(0, tour.index).lastIndexOf(true);
  if (before !== -1) {
    tour.index = before;
  }
}
