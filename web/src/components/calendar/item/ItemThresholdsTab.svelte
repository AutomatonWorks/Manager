<script lang="ts">
  /* The item modal's Alert thresholds tab: how long before its start the row is promoted onto the compact card, and
     when it warns / turns urgent before its end. A blank field takes the game's threshold (Settings > Alert
     thresholds), which its placeholder shows for this item's own window. Text that is no duration stays in the field
     with the reason under it, and Save refuses it. */
  import { THRESHOLD_FIELDS, thresholdError, type ItemForm, type ThresholdField } from '../../../lib/calendar/editing/calendarItemForm';
  import { effectiveThresholds, hasOverrides, inheritedThresholds, isWarningSkipped } from '../../../lib/calendar/editing/calendarItemThresholds';
  import { MAX_THRESHOLD_HOURS, durationText, steppedDuration } from '../../../lib/calendar/editing/thresholdDuration';
  import type { CalendarRow, EventThresholds } from '../../../lib/calendar/calendarTypes';
  import { shake } from '../../../lib/motion/feedback';

  interface Props {
    form: ItemForm;
    /** the form as it opened */
    initial: ItemForm;
    item: CalendarRow | null;
    defaults: EventThresholds;
  }

  let { form = $bindable(), initial, item, defaults }: Props = $props();

  // the field being typed in: half a duration is no mistake yet
  let typing = $state<ThresholdField | null>(null);

  const inherited = $derived(inheritedThresholds(form, defaults, Date.now() / 1000));
  const effective = $derived(effectiveThresholds(form, initial, item, inherited));
  const problems = $derived<Record<ThresholdField, string>>({
    leadText: thresholdError(form, initial, 'leadText'),
    amberText: thresholdError(form, initial, 'amberText'),
    redText: thresholdError(form, initial, 'redText'),
  });
  const skipped = $derived((problems.amberText === '') && (problems.redText === '') && isWarningSkipped(effective));

  export function focusField(field: ThresholdField): void {
    typing = null;
    document.getElementById(`rem-${field}`)?.focus();
    shake(document.getElementById(`rem-error-${field}`));
  }

  function reset(): void {
    for (const field of THRESHOLD_FIELDS) {
      form[field] = '';
    }
  }

  function type(field: ThresholdField, text: string): void {
    typing = field;
    form[field] = text;
  }

  function step(field: ThresholdField, hours: number, direction: -1 | 1): void {
    form[field] = steppedDuration(hours, direction);
  }
</script>

{#snippet thresholdRow(field: ThresholdField, label: string, colour: string, inheritedHours: number, hours: number)}
  {@const invalid = problems[field] !== ''}
  {@const shownProblem = (typing === field) ? '' : problems[field]}
  <div class="rem-th-row">
    <label class="rem-th-name {colour}" for="rem-{field}">{label}</label>
    <span class="num-wrap rem-th-box" class:invalid={shownProblem !== ''}>
      <button
        type="button"
        class="num-btn num-minus"
        title="Decrease {label} by 12 hours"
        aria-label="Decrease {label} by 12 hours"
        disabled={invalid || (hours <= 0)}
        onclick={() => step(field, hours, -1)}>&minus;</button
      >
      <input
        type="text"
        id="rem-{field}"
        autocomplete="off"
        spellcheck="false"
        aria-invalid={shownProblem !== ''}
        aria-describedby={(shownProblem === '') ? undefined : `rem-error-${field}`}
        placeholder={durationText(inheritedHours)}
        value={form[field]}
        oninput={(event) => type(field, event.currentTarget.value)}
        onblur={() => (typing = null)}
      />
      <button
        type="button"
        class="num-btn num-plus"
        title="Increase {label} by 12 hours"
        aria-label="Increase {label} by 12 hours"
        disabled={invalid || (hours >= MAX_THRESHOLD_HOURS)}
        onclick={() => step(field, hours, 1)}>+</button
      >
    </span>
  </div>
  {#if shownProblem !== ''}<p class="rem-error rem-th-error" role="alert" id="rem-error-{field}">{shownProblem}</p>{/if}
{/snippet}

<section class="rem-th-group">
  <h3>Upcoming events</h3>
  {@render thresholdRow('leadText', 'Show before start', '', inherited.leadH, effective.leadH)}
</section>
<section class="rem-th-group">
  <h3>Ending events</h3>
  {@render thresholdRow('amberText', 'Warning', 'amber', inherited.amberH, effective.amberH)}
  {@render thresholdRow('redText', 'Urgent', 'red', inherited.redH, effective.redH)}
  <p class="rem-th-skipped" role="status">{skipped ? 'Warning skipped. Set Warning higher than Urgent.' : ''}</p>
</section>
<button type="button" disabled={!hasOverrides(form)} onclick={reset}>Use game defaults</button>
