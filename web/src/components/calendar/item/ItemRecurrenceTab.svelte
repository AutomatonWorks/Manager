<script lang="ts">
  /* The item modal's Recurrence tab. Two separate ideas: Repeatable keeps one window but lets the task be done again
     each game day within it; Recurring moves the whole window forward every N days or on a day of the month, with
     the End derived from Duration (blank = one full cycle). */
  import { cycleDays, recurringEnd, settledEnd, type ItemForm } from '../../../lib/calendar/editing/calendarItemForm';

  let { form = $bindable() }: { form: ItemForm } = $props();

  const RATES: [number, string][] = [
    [7, 'Every day'],
    [6, '6 days a week'],
    [5, '5 days a week'],
    [4, '4 days a week'],
    [3, '3 days a week'],
    [2, '2 days a week'],
    [1, '1 day a week'],
  ];

  const cycle = $derived(cycleDays(form.start, form.monthly, Math.max(1, form.cadenceDays || 7)));

  // every recurrence field moves a recurring End; turning Recurring off leaves End where it was, nudged if needed
  function changed(): void {
    if (form.start > 0) {
      form.end = form.recurring ? recurringEnd(form) : settledEnd(form);
    }
  }

  function setMonthly(monthly: boolean): void {
    form.monthly = monthly;
    changed();
  }
</script>

<div class="settings-row rem-switch-row">
  <div>
    <div>Repeatable</div>
    <div class="desc">Can be done again each game day, until its end date</div>
  </div>
  <label class="switch"><input type="checkbox" id="remRepeatable" aria-label="Repeatable" bind:checked={form.repeatable} /><span class="track"></span></label>
</div>
{#if form.repeatable}
  <label class="field"
    ><span>How often</span>
    <select bind:value={form.daysPerWeek}>
      {#each RATES as [rate, label] (rate)}
        <option value={rate}>{label}</option>
      {/each}
    </select></label
  >
{/if}
<div class="settings-row rem-switch-row">
  <div>
    <div>Recurring</div>
    <div class="desc">Repeats on a fixed cadence</div>
  </div>
  <label class="switch"><input type="checkbox" id="remRecurring" aria-label="Recurring" bind:checked={form.recurring} onchange={changed} /><span class="track"></span></label>
</div>
{#if form.recurring}
  <div class="field">
    <span>Repeat</span>
    <div class="seg" role="group" aria-label="Repeat">
      <button type="button" class="seg-btn" class:active={!form.monthly} aria-pressed={!form.monthly} onclick={() => setMonthly(false)}>Every N days</button>
      <button type="button" class="seg-btn" class:active={form.monthly} aria-pressed={form.monthly} onclick={() => setMonthly(true)}>Day of month</button>
    </div>
    {#if form.monthly}
      <input type="number" aria-label="Day of month" min="1" max="31" step="1" bind:value={form.monthlyDay} oninput={changed} />
    {:else}
      <input type="number" aria-label="Every N days" min="1" step="1" bind:value={form.cadenceDays} oninput={changed} />
    {/if}
  </div>
  <label class="field"
    ><span>Duration (days)</span>
    <input
      type="number"
      aria-label="Duration (days)"
      min="1"
      max={cycle}
      step="1"
      placeholder={String(cycle)}
      value={form.durationDays}
      oninput={(event) => {
        form.durationDays = event.currentTarget.value;
        changed();
      }}
    /></label
  >
{/if}
