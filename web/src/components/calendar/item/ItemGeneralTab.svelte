<script lang="ts">
  /* The item modal's General tab: category, icon + message, the accounts a user item is for (only where its game
     tracks several) and the window in the game's server time. Start and End
     each have a button that snaps the time to the daily reset (End to the minute before it). A recurring item's End
     is derived from the Recurrence tab, so it is disabled rather than hidden (hiding would jump the layout). */
  import Dropdown from '../../controls/Dropdown.svelte';
  import DateField from '../../ui/datefield/DateField.svelte';
  import Icon from '../../icons/Icon.svelte';
  import { settledEnd, snapToReset, type ItemForm } from '../../../lib/calendar/editing/calendarItemForm';
  import type { DropdownOption } from '../../../lib/dialogs/dropdown';
  import type { Category } from '../../../lib/calendar/calendarTypes';
  import { NOTICE_ICON } from '../../../lib/icons/iconsValue';

  interface Props {
    form: ItemForm;
    offsetHours: number;
    /** store field names ("start_time") the user changed from what the source says */
    edited: string[];
    onpickicon: () => void;
    /** the Accounts field's options; null where the item is for every account whatever the user says */
    accountOptions: DropdownOption[] | null;
  }

  let { form = $bindable(), offsetHours, edited, onpickicon, accountOptions }: Props = $props();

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

{#snippet snapButton(onclick: () => void)}
  <button type="button" class="datefield-btn datefield-btn-icon" title="Snap to the server's daily reset" aria-label="Snap to the server's daily reset" {onclick}
    ><Icon glyph="refresh" size="15px" /></button
  >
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
    <input type="text" id="remName" aria-label="Message" placeholder="e.g. New patch out, macros may break" bind:value={form.name} />
  </div>
</div>
{#if accountOptions !== null}
  <div class="field" data-field="accounts">
    <Dropdown label="Accounts" options={accountOptions} value={form.forAccount} onchange={(account) => (form.forAccount = account)} wide />
  </div>
{/if}
<div class="field" data-field="start">
  <span>Start (server time){@render editedMark('start_time')}</span>
  <DateField value={form.start} utcOffsetHours={offsetHours} onchange={setStart}>
    {#snippet timeActions()}{@render snapButton(snapStart)}{/snippet}
  </DateField>
</div>
<div class="field" data-field="end">
  <span>End (server time){@render editedMark('end_time')}</span>
  <DateField value={form.end} utcOffsetHours={offsetHours} disabled={form.recurring} onchange={(value) => (form.end = value)}>
    {#snippet timeActions()}{@render snapButton(snapEnd)}{/snippet}
  </DateField>
</div>
