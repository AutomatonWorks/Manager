<script lang="ts">
  /* The item modal's Alert thresholds tab: when the row turns urgent / warn before its end, and how long before its
     start it is promoted onto the compact card. Days here, hours in the store. A blank field takes the game's
     threshold (Settings > Alert thresholds), which the placeholder shows for this item's own window. */
  import { placeholders, type ItemForm } from '../../../lib/calendar/editing/calendarItemForm';
  import type { EventThresholds } from '../../../lib/calendar/calendarTypes';

  let { form = $bindable(), defaults }: { form: ItemForm; defaults: EventThresholds } = $props();

  const hints = $derived(placeholders(form.start, form.end, defaults));

  function reset(): void {
    form.redDays = '';
    form.amberDays = '';
    form.leadDays = '';
  }
</script>

{#snippet daysInput(label: string, placeholder: string, value: string, set: (text: string) => void)}
  <input type="number" aria-label={label} min="0" step="0.5" {placeholder} {value} oninput={(event) => set(event.currentTarget.value)} />
{/snippet}

<div class="field-row">
  <label class="field"
    ><span class="th-field red">Urgent (days)</span>{@render daysInput('Urgent (days)', hints.red, form.redDays, (text) => (form.redDays = text))}</label
  >
  <label class="field"
    ><span class="th-field amber">Warn (days)</span>{@render daysInput('Warn (days)', hints.amber, form.amberDays, (text) => (form.amberDays = text))}</label
  >
</div>
<div class="field-row">
  <label class="field"
    ><span class="th-field">Lead time (days)</span>{@render daysInput('Lead time (days)', hints.lead, form.leadDays, (text) => (form.leadDays = text))}</label
  >
</div>
<p class="sub rem-note">How far before the start this item is promoted from Upcoming onto the compact card.</p>
<button type="button" class="quiet" onclick={reset}>Reset to default</button>
