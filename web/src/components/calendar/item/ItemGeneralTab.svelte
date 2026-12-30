<script lang="ts">
  /* The item modal's General tab: category, icon + message, the accounts a user item is for (only where its game
     tracks several) and the window in the game's server time. Start and End
     each have a button that snaps the time to the daily reset (End to the minute before it). A recurring item's End
     is derived from the Recurrence tab, so it is disabled rather than hidden (hiding would jump the layout). A field
     Save refused says why under it until it is corrected. */
  import Dropdown from '../../controls/Dropdown.svelte';
  import DateField from '../../ui/datefield/DateField.svelte';
  import Icon from '../../icons/Icon.svelte';
  import { fieldError, settledEnd, snapToReset, type GeneralField, type ItemForm } from '../../../lib/calendar/editing/calendarItemForm';
  import { RESET_HOUR } from '../../../lib/calendar/calendarReset';
  import type { DropdownOption } from '../../../lib/dialogs/dropdown';
  import type { Category } from '../../../lib/calendar/calendarTypes';
  import { NOTICE_ICON } from '../../../lib/icons/iconsValue';
  import { shake } from '../../../lib/motion/feedback';

  interface Props {
    form: ItemForm;
    offsetHours: number;
    /** store field names ("start_time") the user changed from what the source says */
    edited: string[];
    onpickicon: () => void;
    /** the Accounts field's options; null where the item is for every account whatever the user says */
    accountOptions: DropdownOption[] | null;
    /** the field the last Save refused */
    refused: GeneralField | null;
  }

  let { form = $bindable(), offsetHours, edited, onpickicon, accountOptions, refused }: Props = $props();

  const clock = (hour: number, minute: string): string => `${String(hour).padStart(2, '0')}:${minute}`;
  const RESET_TIME = clock(RESET_HOUR, '00');
  const BEFORE_RESET_TIME = clock(RESET_HOUR - 1, '59');

  const zone = $derived(`UTC${(offsetHours < 0) ? '' : '+'}${offsetHours}`);
  const problem = $derived((refused === null) ? '' : fieldError(form, refused));

  let messageInput: HTMLInputElement;
  let startField: HTMLDivElement;
  let endField: HTMLDivElement;

  const errorId = (field: GeneralField): string | undefined => (((refused === field) && (problem !== '')) ? `rem-error-${field}` : undefined);

  export function focusField(field: GeneralField): void {
    if (field === 'name') {
      messageInput.focus();
    } else {
      const container = (field === 'start') ? startField : endField;
      const segments = [...container.querySelectorAll<HTMLInputElement | HTMLSelectElement>('[data-seg]')];
      const target = segments.find((segment) => segment.value === '') ?? segments[0];
      // the segment's grid popup would cover the message
      target?.setAttribute('data-quiet-focus', '');
      target?.focus();
      target?.removeAttribute('data-quiet-focus');
    }
    shake(document.getElementById(`rem-error-${field}`));
  }

  const CATEGORIES: [Category, string][] = [
    ['notice', 'Notice'],
    ['challenge', 'Challenge'],
    ['event', 'Event'],
    ['reminder', 'Reminder'],
  ];

  function setCategory(category: Category): void {
    form.category = category;
    if ((category === 'notice') && (form.icon === '')) {
      form.icon = NOTICE_ICON;
    }
  }

  function setStart(value: number): void {
    form.start = value;
    if (value > 0) {
      form.end = settledEnd(form);
    }
  }

  function snapStart(): void {
    if (form.start > 0) {
      setStart(snapToReset(form.start, offsetHours, 0));
    }
  }

  function snapEnd(): void {
    if (form.end > 0) {
      form.end = snapToReset(form.end, offsetHours, -1);
    }
  }
</script>

{#snippet editedMark(field: string)}
  {#if edited.includes(field)}<span class="rem-edited" title="Differs from what the source says">edited</span>{/if}
{/snippet}

{#snippet snapButton(time: string, description: string, onclick: () => void)}
  <button type="button" class="datefield-btn" title={description} aria-label="Set {time}, {description}" {onclick}>Set {time}</button>
{/snippet}

{#snippet fieldMessage(field: GeneralField)}
  {#if errorId(field) !== undefined}<p class="rem-error" role="alert" id={errorId(field)}>{problem}</p>{/if}
{/snippet}

<div class="seg" role="group" aria-label="Category">
  {#each CATEGORIES as [category, label] (category)}
    <button type="button" class="seg-btn" class:active={form.category === category} aria-pressed={form.category === category} onclick={() => setCategory(category)}
      >{label}</button
    >
  {/each}
</div>
{@render editedMark('category')}
<div class="field">
  <span>Message{@render editedMark('name')}</span>
  <div class="icon-field">
    <button
      type="button"
      class="icon icon-pick"
      class:set={form.icon !== ''}
      title={form.icon ? `Icon: ${form.icon} (click to change)` : 'Choose an icon'}
      aria-label="Choose an icon"
      onclick={onpickicon}
    >
      {#if form.icon}<Icon value={form.icon} size="18px" />{:else}<Icon glyph="face" size="18px" />{/if}
    </button>
    <input
      type="text"
      id="remName"
      aria-label="Message"
      aria-invalid={errorId('name') !== undefined}
      aria-describedby={errorId('name')}
      placeholder="e.g. New patch out, macros may break"
      bind:this={messageInput}
      bind:value={form.name}
    />
  </div>
  {@render fieldMessage('name')}
</div>
{#if accountOptions !== null}
  <div class="field" data-field="accounts">
    <Dropdown label="Accounts" options={accountOptions} value={form.forAccount} onchange={(account) => (form.forAccount = account)} wide />
  </div>
{/if}
<div class="field" data-field="start" bind:this={startField}>
  <span class="rem-label-line">
    <span>Start{@render editedMark('start_time')}</span>
    <span class="rem-label-note">Server time ({zone})</span>
  </span>
  <DateField value={form.start} utcOffsetHours={offsetHours} errorId={errorId('start')} onchange={setStart}>
    {#snippet timeActions()}{@render snapButton(RESET_TIME, "the server's daily reset", snapStart)}{/snippet}
  </DateField>
  {@render fieldMessage('start')}
</div>
{#snippet snapEndButton()}{@render snapButton(BEFORE_RESET_TIME, "the minute before the server's daily reset", snapEnd)}{/snippet}
<div class="field" data-field="end" bind:this={endField}>
  <span>End{@render editedMark('end_time')}{#if form.recurring}<span class="rem-label-note rem-derived">Set by Recurrence</span>{/if}</span>
  <DateField
    value={form.end}
    utcOffsetHours={offsetHours}
    disabled={form.recurring}
    errorId={errorId('end')}
    timeActions={form.recurring ? undefined : snapEndButton}
    onchange={(value) => (form.end = value)}
  />
  {@render fieldMessage('end')}
</div>
