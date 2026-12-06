<script lang="ts">
  /* The guided tours (lib/tour.svelte.ts): a ring around the element the step points at, the page dimmed around it,
     and a popover beside it with the step, Back / Next and Skip. The page stays usable underneath. The ring follows
     the element while the page scrolls or reflows. Escape skips the tour, like closing a dialog.

     The multi-account tour starts the first time Game notes has cards from more than one account. */
  import { registerDialog } from '../../lib/modalStack';
  import { calendar } from '../../lib/calendar.svelte';
  import { hasSeveralAccounts } from '../../lib/noteAccounts';
  import { notes } from '../../lib/notes.svelte';
  import {
    MULTI_ACCOUNT_STEPS,
    MULTI_ACCOUNT_TOUR,
    endTour,
    findTarget,
    nextStep,
    offerTour,
    previousStep,
    tour,
  } from '../../lib/tour.svelte';
  import { placePopover, type Box } from '../../lib/tourPlacement';

  // under the modals (styles/modals.css), so a Manage opened mid-tour shows on top
  const LAYER = 28;
  // the ring stands this far outside the element
  const RING = 4;

  let viewportWidth = $state(0);
  let viewportHeight = $state(0);
  let popoverWidth = $state(300);
  let popoverHeight = $state(160);
  let target = $state<Box | null>(null);
  let nextButton = $state<HTMLButtonElement | null>(null);

  const step = $derived(tour.steps[tour.index] ?? null);
  const last = $derived(tour.index === (tour.steps.length - 1));
  const placement = $derived(
    (target === null) ? null
      : placePopover(target, { width: popoverWidth, height: popoverHeight }, { width: viewportWidth, height: viewportHeight }),
  );

  $effect(() => {
    if (notes.loaded && calendar.loaded && hasSeveralAccounts(notes.payload?.cards ?? [])) {
      void offerTour(MULTI_ACCOUNT_TOUR, MULTI_ACCOUNT_STEPS);
    }
  });

  $effect(() => {
    if (tour.id === '') {
      return undefined;
    }
    return registerDialog(LAYER, endTour);
  });

  function sameBox(a: Box | null, b: Box | null): boolean {
    return (a !== null) && (b !== null) && (a.top === b.top) && (a.left === b.left) && (a.width === b.width)
      && (a.height === b.height);
  }

  $effect(() => {
    if (step !== null) {
      findTarget(step.target)?.scrollIntoView({ block: 'center', behavior: 'smooth' });
    }
  });

  $effect(() => {
    if ((step !== null) && (nextButton !== null)) {
      nextButton.focus({ preventScroll: true });
    }
  });

  $effect(() => {
    if (step === null) {
      target = null;
      return undefined;
    }
    const selector = step.target;
    // the box last drawn, kept here: reading `target` would make this effect start over on every move
    let drawn: Box | null = null;
    let frame = 0;
    const follow = (): void => {
      const box = findTarget(selector)?.getBoundingClientRect() ?? null;
      const next = (box === null) ? null : { top: box.top, left: box.left, width: box.width, height: box.height };
      if (!sameBox(drawn, next)) {
        drawn = next;
        target = next;
      }
      frame = requestAnimationFrame(follow);
    };
    follow();
    return () => cancelAnimationFrame(frame);
  });
</script>

<svelte:window bind:innerWidth={viewportWidth} bind:innerHeight={viewportHeight} />

{#if step !== null}
  {#if target !== null}
    <div
      class="tour-ring"
      aria-hidden="true"
      style:top={`${target.top - RING}px`}
      style:left={`${target.left - RING}px`}
      style:width={`${target.width + (2 * RING)}px`}
      style:height={`${target.height + (2 * RING)}px`}
    ></div>
  {/if}
  <div
    class="tour-pop"
    class:centred={placement === null}
    role="dialog"
    aria-labelledby="tourTitle"
    aria-describedby="tourBody"
    data-side={placement?.side ?? 'below'}
    style:top={(placement === null) ? null : `${placement.top}px`}
    style:left={(placement === null) ? null : `${placement.left}px`}
    bind:offsetWidth={popoverWidth}
    bind:offsetHeight={popoverHeight}
  >
    {#if placement !== null}
      <span class="tour-arrow" style:left={`${placement.arrowLeft}px`}></span>
    {/if}
    <div class="tour-head">
      <span class="tour-count">{tour.index + 1} of {tour.steps.length}</span>
      <button class="icon quiet" aria-label="Close the tour" onclick={endTour}>&times;</button>
    </div>
    <h3 id="tourTitle">{step.title}</h3>
    <p id="tourBody">{step.body}</p>
    <div class="tour-actions">
      <button class="quiet" onclick={endTour}>Skip tour</button>
      <span class="spacer"></span>
      {#if tour.index > 0}
        <button onclick={previousStep}>Back</button>
      {/if}
      <button class="primary" bind:this={nextButton} onclick={nextStep}>{last ? 'Done' : 'Next'}</button>
    </div>
  </div>
{/if}
