<script lang="ts">
  /* The item modal's Recurrence tab. Two separate ideas: "Reset completion daily" (form.repeatable) keeps one window
     but lets the task be done again each game day within it; "Repeat on a schedule" (form.recurring) moves the whole
     window forward by a fixed interval or on a day of the month, with the End derived from Duration (blank = one full
     cycle). A wrong value says why under its field, and Save refuses it. */
  import { UNREADABLE_DURATION, fieldError, maxDuration, recurringEnd, settledEnd, type ItemForm, type RecurrenceField } from '../../../lib/calendar/editing/calendarItemForm';
  import { shake } from '../../../lib/motion/feedback';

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

  const problems = $derived<Record<RecurrenceField, string>>({
    interval: fieldError(form, 'interval'),
    monthlyDay: fieldError(form, 'monthlyDay'),
    duration: fieldError(form, 'duration'),
  });
  const fullCycle = $derived(form.durationDays.trim() === '');

  const errorId = (field: RecurrenceField): string | undefined => ((problems[field] === '') ? undefined : `rem-error-${field}`);

  export function focusField(field: RecurrenceField): void {
    document.getElementById(`rem-${field}`)?.focus();
    shake(document.getElementById(`rem-error-${field}`));
  }

  // every recurrence field moves a recurring End; turning the schedule off leaves End where it was, nudged if needed
  function change(fields: Partial<ItemForm>): void {
    Object.assign(form, fields);
    if (form.start > 0) {
      form.end = form.recurring ? recurringEnd(form) : settledEnd(form);
    }
  }

  function setDuration(input: HTMLInputElement): void {
    change({ durationDays: input.validity.badInput ? UNREADABLE_DURATION : input.value });
  }

  // unreadable text is gone once the tab was left: the empty field that comes back has nothing to clear
  function leaveDuration(input: HTMLInputElement): void {
    if (form.durationDays === UNREADABLE_DURATION) {
      setDuration(input);
    }
  }
</script>

{#snippet fieldMessage(field: RecurrenceField)}
  {#if problems[field] !== ''}<p class="rem-error" role="alert" id={errorId(field)}>{problems[field]}</p>{/if}
{/snippet}

<div class="settings-row rem-switch-row">
  <div>
    <div>Reset completion daily</div>
    <div class="desc" id="remRepeatableDesc">Mark it done again after the daily reset.</div>
  </div>
  <label class="switch"
    ><input type="checkbox" id="remRepeatable" aria-label="Reset completion daily" aria-describedby="remRepeatableDesc" bind:checked={form.repeatable} /><span class="track"
    ></span></label
  >
</div>
{#if form.repeatable}
  <label class="settings-row rem-limit-row">
    <span>Weekly limit</span>
    <select aria-label="Weekly limit" bind:value={form.daysPerWeek}>
      {#each RATES as [rate, label] (rate)}
        <option value={rate}>{label}</option>
      {/each}
    </select>
  </label>
{/if}
<div class="settings-row rem-switch-row">
  <div>
    <div>Repeat on a schedule</div>
    <div class="desc" id="remRecurringDesc">Start a new occurrence at regular intervals.</div>
  </div>
  <label class="switch"
    ><input
      type="checkbox"
      id="remRecurring"
      aria-label="Repeat on a schedule"
      aria-describedby="remRecurringDesc"
      bind:checked={() => form.recurring, (recurring) => change({ recurring })}
    /><span class="track"></span></label
  >
</div>
{#if form.recurring}
  <div class="seg" role="group" aria-label="Schedule">
    <button type="button" class="seg-btn" class:active={!form.monthly} aria-pressed={!form.monthly} onclick={() => change({ monthly: false })}>Fixed interval</button>
    <button type="button" class="seg-btn" class:active={form.monthly} aria-pressed={form.monthly} onclick={() => change({ monthly: true })}>Monthly</button>
  </div>
  <div class="field-row">
    {#if form.monthly}
      <div class="field">
        <span>Day of month</span>
        <input
          type="number"
          id="rem-monthlyDay"
          aria-label="Day of month"
          aria-invalid={problems.monthlyDay !== ''}
          aria-describedby={errorId('monthlyDay')}
          min="1"
          max="31"
          step="1"
          bind:value={() => form.monthlyDay, (monthlyDay) => change({ monthlyDay })}
        />
        {@render fieldMessage('monthlyDay')}
      </div>
    {:else}
      <div class="field">
        <span>Interval (days)</span>
        <input
          type="number"
          id="rem-interval"
          aria-label="Interval (days)"
          aria-invalid={problems.interval !== ''}
          aria-describedby={errorId('interval')}
          min="1"
          step="1"
          bind:value={() => form.cadenceDays, (cadenceDays) => change({ cadenceDays })}
        />
        {@render fieldMessage('interval')}
      </div>
    {/if}
    <div class="field">
      <span>Duration (days)</span>
      <input
        type="number"
        id="rem-duration"
        aria-label="Duration (days)"
        aria-invalid={problems.duration !== ''}
        aria-describedby={fullCycle ? 'rem-duration-hint' : errorId('duration')}
        min="1"
        max={maxDuration(form)}
        step="1"
        placeholder="Full cycle"
        value={(form.durationDays === UNREADABLE_DURATION) ? '' : form.durationDays}
        oninput={(event) => setDuration(event.currentTarget)}
        onblur={(event) => leaveDuration(event.currentTarget)}
      />
      {@render fieldMessage('duration')}
    </div>
  </div>
  {#if fullCycle}<p class="sub rem-note" id="rem-duration-hint">Leave duration blank for the full cycle.</p>{/if}
{/if}
