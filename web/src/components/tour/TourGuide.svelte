<script lang="ts">
  /* The guided tours (lib/tour.svelte.ts): a ring around the element the step points at, the page dimmed around it,
     and a popover beside it with the step, Back / Next and Skip. The page stays usable underneath. The ring follows
     the element while the page scrolls or reflows, and a step whose element goes is skipped. Escape skips the tour,
     like closing a dialog.

     The multi-account tour starts the first time Game notes has cards from more than one account. */
  import { untrack } from 'svelte';
  import { errorBarHeight } from '../../lib/dialogs/errorBar';
  import { registerDialog } from '../../lib/dialogs/modalStack';
  import { calendar } from '../../lib/calendar/calendar.svelte';
  import { notes } from '../../lib/notes/notes.svelte';
  import {
    MULTI_ACCOUNT_STEPS,
    MULTI_ACCOUNT_TOUR,
    currentStep,
    endTour,
    findTarget,
    followTargets,
    nextStep,
    offerTour,
    previousStep,
    tour,
    tourProgress,
  } from '../../lib/tour/tour.svelte';
  import { placePopover, type Box } from '../../lib/tour/tourPlacement';

  // under the modals (styles/modals.css), so a Manage opened mid-tour shows on top
  const LAYER = 28;
  // the ring stands this far outside the element
  const RING = 4;

  let viewportWidth = $state(0);
  let viewportHeight = $state(0);
  let coveredTop = $state(0);
  let popoverWidth = $state(300);
  let popoverHeight = $state(160);
  let target = $state<Box | null>(null);
  let popover = $state<HTMLDivElement | null>(null);
  let nextButton = $state<HTMLButtonElement | null>(null);

  const step = $derived(currentStep());
  const progress = $derived(tourProgress());
  const first = $derived(progress.position === 1);
  const last = $derived(progress.position === progress.count);
  const open = $derived(step !== null);
  const placement = $derived(
    (target === null) ? null
      : placePopover(target, { width: popoverWidth, height: popoverHeight }, { width: viewportWidth, height: viewportHeight }, coveredTop),
  );

  $effect(() => {
    if (notes.loaded && calendar.loaded && (calendar.payload?.multiAccount === true)) {
      void offerTour(MULTI_ACCOUNT_TOUR, MULTI_ACCOUNT_STEPS);
    }
  });

  $effect(() => {
    if (!open) {
      return undefined;
    }
    return registerDialog(LAYER, endTour);
  });

  function sameBox(a: Box | null, b: Box | null): boolean {
    if ((a === null) || (b === null)) {
      return a === b;
    }
    return (a.top === b.top) && (a.left === b.left) && (a.width === b.width) && (a.height === b.height);
  }

  $effect(() => {
    if (step !== null) {
      findTarget(step.target)?.scrollIntoView({ block: 'center', behavior: 'smooth' });
    }
  });

  $effect(() => {
    nextButton?.focus({ preventScroll: true });
  });

  function focusIsElsewhere(): boolean {
    const focused = document.activeElement;
    return (focused !== null) && (focused !== document.body) && (popover?.contains(focused) !== true);
  }

  // Back and Skip tour can go while focused; a step skipped by itself must not take the focus from the page
  $effect(() => {
    void [step, first, last];
    if (!focusIsElsewhere()) {
      nextButton?.focus({ preventScroll: true });
    }
  });

  function follow(): void {
    followTargets();
    coveredTop = errorBarHeight();
    const shown = currentStep();
    const box = (shown === null) ? null : (findTarget(shown.target)?.getBoundingClientRect() ?? null);
    const next = (box === null) ? null : { top: box.top, left: box.left, width: box.width, height: box.height };
    if (!sameBox(target, next)) {
      target = next;
    }
  }

  $effect(() => {
    if (tour.id === '') {
      target = null;
      return undefined;
    }
    let frame = 0;
    const everyFrame = (): void => {
      follow();
      frame = requestAnimationFrame(everyFrame);
    };
    untrack(everyFrame);
    return () => cancelAnimationFrame(frame);
  });
</script>

<svelte:window bind:innerWidth={viewportWidth} bind:innerHeight={viewportHeight} />

{#if (step !== null) && (target !== null) && (placement !== null)}
  <div
    class="tour-ring"
    aria-hidden="true"
    style:top={`${target.top - RING}px`}
    style:left={`${target.left - RING}px`}
    style:width={`${target.width + (2 * RING)}px`}
    style:height={`${target.height + (2 * RING)}px`}
  ></div>
  <div
    class="tour-pop"
    role="dialog"
    aria-labelledby="tourTitle"
    aria-describedby="tourBody"
    data-side={placement.side}
    style:top={`${placement.top}px`}
    style:left={`${placement.left}px`}
    bind:this={popover}
    bind:offsetWidth={popoverWidth}
    bind:offsetHeight={popoverHeight}
  >
    {#if placement.arrowLeft !== null}
      <span class="tour-arrow" style:left={`${placement.arrowLeft}px`}></span>
    {/if}
    <div class="tour-head">
      <h3 id="tourTitle">{step.title}</h3>
      <span class="tour-count">{progress.position} of {progress.count}</span>
      <button class="icon quiet" aria-label="Close the tour" onclick={endTour}>&times;</button>
    </div>
    <p id="tourBody">{step.body}</p>
    <div class="tour-actions">
      {#if !last}
        <button onclick={endTour}>Skip tour</button>
      {/if}
      <span class="spacer"></span>
      {#if !first}
        <button onclick={previousStep}>Back</button>
      {/if}
      <button class="primary" bind:this={nextButton} onclick={nextStep}>{last ? 'Done' : 'Next'}</button>
    </div>
  </div>
{/if}
