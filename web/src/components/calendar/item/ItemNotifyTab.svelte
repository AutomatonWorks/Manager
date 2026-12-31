<script lang="ts">
  /* The item modal's Notify tab: how long from now the reminder fires, and under it the moment that means. Nothing
     changes until Save, so a cleared reminder can be put back. */
  import DurationField from './DurationField.svelte';
  import type { ItemForm } from '../../../lib/calendar/editing/calendarItemForm';
  import { MAX_NOTIFY_HOURS, notifyDate, notifyError, notifyHours, notifyPlan } from '../../../lib/calendar/editing/calendarItemNotify';
  import type { CalendarRow } from '../../../lib/calendar/calendarTypes';
  import { clock } from '../../../lib/dashboard/live.svelte';

  interface Props {
    form: ItemForm;
    /** the form as it opened */
    initial: ItemForm;
    item: CalendarRow | null;
    /** the text Clear took away, null once the field was edited since; kept by the modal, as leaving the tab destroys this */
    cleared: string | null;
  }

  let { form = $bindable(), initial, item, cleared = $bindable() }: Props = $props();

  let field: DurationField;

  const plan = $derived(notifyPlan(form, initial, item, clock.now));
  const problem = $derived(notifyError(form, initial));
  const hours = $derived(notifyHours(form));
  const clearable = $derived((hours > 0) || (problem !== ''));

  export function focusField(): void {
    field.focus();
  }

  function change(text: string): void {
    cleared = null;
    form.notifyText = text;
  }

  function clear(): void {
    const before = form.notifyText;
    change('');
    if (initial.notifyText === '') {
      // Clear is about to be disabled, which would drop the focus
      field.focus();
    } else {
      cleared = before;
    }
  }

  function undo(): void {
    change(cleared ?? initial.notifyText);
  }
</script>

<DurationField
  bind:this={field}
  id="notifyText"
  label="Notify me in"
  stepLabel="delay"
  text={form.notifyText}
  placeholder="Off"
  {hours}
  maxHours={MAX_NOTIFY_HOURS}
  zeroText=""
  {problem}
  describedBy="rem-notify-when"
  onchange={change}
/>
<div class="rem-notify">
  <div class="rem-notify-when" id="rem-notify-when">
    {#if plan.kind === 'none'}
      <span class="rem-notify-state">No reminder set</span>
    {:else if plan.kind === 'clearing'}
      <span class="rem-notify-state">Clears on save</span>
    {:else}
      <span class="rem-notify-state"><span>{(plan.kind === 'scheduled') ? 'Scheduled' : 'After saving'}</span> <span>Local time</span></span>
      <span class="rem-notify-date">{notifyDate(plan.at, clock.now)}</span>
    {/if}
  </div>
  <!-- one button for both, so the focus stays on it -->
  <button type="button" disabled={(plan.kind !== 'clearing') && !clearable} onclick={() => ((plan.kind === 'clearing') ? undo() : clear())}
    >{(plan.kind === 'clearing') ? 'Undo' : 'Clear'}</button
  >
</div>
