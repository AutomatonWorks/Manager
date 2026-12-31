<script lang="ts">
  /* The item modal's Alert thresholds tab: how long before its start the row is promoted onto the compact card, and
     when it warns / turns urgent before its end. A blank field takes the game's threshold (Settings > Alert
     thresholds), which its placeholder shows for this item's own window. Text that is no duration stays in the field
     with the reason under it, and Save refuses it. */
  import DurationField from './DurationField.svelte';
  import { THRESHOLD_FIELDS, thresholdError, type ItemForm, type ThresholdField } from '../../../lib/calendar/editing/calendarItemForm';
  import { effectiveThresholds, hasOverrides, inheritedThresholds, isWarningSkipped } from '../../../lib/calendar/editing/calendarItemThresholds';
  import { durationText } from '../../../lib/calendar/editing/thresholdDuration';
  import type { CalendarRow, EventThresholds } from '../../../lib/calendar/calendarTypes';

  interface Props {
    form: ItemForm;
    /** the form as it opened */
    initial: ItemForm;
    item: CalendarRow | null;
    defaults: EventThresholds;
  }

  let { form = $bindable(), initial, item, defaults }: Props = $props();

  const fields = $state<Partial<Record<ThresholdField, DurationField>>>({});

  const inherited = $derived(inheritedThresholds(form, defaults, Date.now() / 1000));
  const effective = $derived(effectiveThresholds(form, initial, item, inherited));
  const problems = $derived<Record<ThresholdField, string>>({
    leadText: thresholdError(form, initial, 'leadText'),
    amberText: thresholdError(form, initial, 'amberText'),
    redText: thresholdError(form, initial, 'redText'),
  });
  const skipped = $derived((problems.amberText === '') && (problems.redText === '') && isWarningSkipped(effective));

  export function focusField(field: ThresholdField): void {
    fields[field]?.focus();
  }

  function reset(): void {
    for (const field of THRESHOLD_FIELDS) {
      form[field] = '';
    }
  }
</script>

{#snippet thresholdRow(field: ThresholdField, label: string, colour: string, inheritedHours: number, hours: number)}
  <DurationField
    bind:this={fields[field]}
    id={field}
    {label}
    {colour}
    text={form[field]}
    placeholder={durationText(inheritedHours)}
    {hours}
    problem={problems[field]}
    onchange={(text) => (form[field] = text)}
  />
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
