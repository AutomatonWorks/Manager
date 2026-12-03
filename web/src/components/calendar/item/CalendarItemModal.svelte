<script lang="ts">
  /* Create or edit a calendar item (Ultra's calendar/item-modal.js), tabbed like Settings: General, Recurrence,
     Alert thresholds and, for a saved item, Notify. Every item is edited the same way whoever created it; editing a
     source item pins the fields that changed, which show an "edited" mark and can be reverted. A new item can be
     prefilled from pasted JSON, a saved one shared as JSON. */
  import { untrack } from 'svelte';
  import IconPicker from '../../icons/IconPicker.svelte';
  import Icon from '../../icons/Icon.svelte';
  import Modal from '../../modal/Modal.svelte';
  import ItemGeneralTab from './ItemGeneralTab.svelte';
  import ItemJsonPopup from './ItemJsonPopup.svelte';
  import ItemRecurrenceTab from './ItemRecurrenceTab.svelte';
  import ItemThresholdsTab from './ItemThresholdsTab.svelte';
  import { errorText } from '../../../lib/api';
  import { calendar, gameInfo, offsetHours, reloadCalendar, removeItem, revert } from '../../../lib/calendar.svelte';
  import { createItem, editItem, setReminder } from '../../../lib/calendarApi';
  import { buildFields, itemForm, notifyDays } from '../../../lib/calendarItemForm';
  import { applyImported, itemJson, parseItemJson } from '../../../lib/calendarItemJson';
  import type { CalendarRow, GameKey } from '../../../lib/calendarTypes';
  import { toast } from '../../../lib/dialogs.svelte';
  import { NOTICE_ICON } from '../../../lib/iconsValue';

  interface Props {
    game: GameKey;
    /** null for a new item; an edit carries the stored key, also for a preview row */
    item: CalendarRow | null;
    onmonth: () => void;
    onclose: () => void;
  }

  type Tab = 'general' | 'recurrence' | 'alerts' | 'notify';
  type Popup = 'none' | 'icon' | 'share' | 'import';

  let { game, item, onmonth, onclose }: Props = $props();

  // only while the calendar has not loaded: the server's defaults (alerts/Thresholds.py)
  const FALLBACK_THRESHOLDS = { urgentPct: 15, warnPct: 40, leadH: 36 };

  const offset = untrack(() => offsetHours(game));
  const initial = untrack(() => itemForm(item, offset, Date.now() / 1000));
  let form = $state(structuredClone(initial));
  let tab = $state<Tab>('general');
  let popup = $state<Popup>('none');
  let error = $state('');
  let saving = $state(false);

  const tabs = $derived<[Tab, string][]>([
    ['general', 'General'],
    ['recurrence', 'Recurrence'],
    ['alerts', 'Alert thresholds'],
    ...((item !== null) ? [['notify', 'Notify'] as [Tab, string]] : []),
  ]);

  async function save(): Promise<void> {
    error = '';
    const fields = buildFields(form, initial, item);
    if (typeof fields === 'string') {
      error = fields;
      return;
    }
    saving = true;
    try {
      if (item === null) {
        await createItem({ ...fields, game });
      } else {
        await editItem({ ...fields, key: item.fileKey });
        const days = notifyDays(form, initial);
        if (days !== undefined) {
          await setReminder(item.fileKey, days);
        }
      }
    } catch (failure) {
      error = `Failed: ${errorText(failure)}`;
      return;
    } finally {
      saving = false;
    }
    toast((item === null) ? 'added' : 'saved');
    onclose();
    await reloadCalendar();
  }

  async function remove(): Promise<void> {
    if ((item !== null) && (await removeItem(item))) {
      onclose();
    }
  }

  async function revertAll(): Promise<void> {
    if ((item !== null) && (await revert(item))) {
      onclose();
    }
  }

  async function copyJson(text: string): Promise<string> {
    try {
      await navigator.clipboard.writeText(text);
    } catch (failure) {
      return `Copy failed: ${errorText(failure)}`;
    }
    toast('Copied');
    popup = 'none';
    return '';
  }

  function importJson(text: string): string {
    const labels = Object.fromEntries((calendar.payload?.games ?? []).map((info) => [info.key, info.label]));
    const result = parseItemJson(text, game, labels, Date.now() / 1000);
    if (!result.ok) {
      return result.error;
    }
    form = applyImported(form, result.data);
    popup = 'none';
    toast('Imported. Review and Save.');
    return '';
  }
</script>

<Modal id="reminderModal" titleId="remTitle" {onclose}>
  {#snippet head()}
    <h2 id="remTitle">{(item === null) ? 'New item' : 'Edit item'}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" title="Month view" aria-label="Month view" onclick={onmonth}><Icon glyph="date" size="16px" /></button>
    {#if item?.revertable}
      <button class="icon quiet" title="Revert to the original" aria-label="Revert to the original" onclick={() => void revertAll()}><Icon glyph="undo" size="16px" /></button>
    {/if}
    {#if item !== null}
      <button class="icon quiet" title="Share (JSON)" aria-label="Share (JSON)" onclick={() => (popup = 'share')}><Icon glyph="share" size="16px" /></button>
      <button class="icon quiet danger" title="Delete" aria-label="Delete" onclick={() => void remove()}><Icon glyph="trash" size="16px" /></button>
    {:else}
      <button class="icon quiet" title="Import from JSON" aria-label="Import from JSON" onclick={() => (popup = 'import')}><Icon glyph="import" size="16px" /></button>
    {/if}
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="tabs rem-tabs" role="tablist">
    {#each tabs as [key, label] (key)}
      <button type="button" class="tab-btn" class:active={tab === key} role="tab" aria-selected={tab === key} onclick={() => (tab = key)}>{label}</button>
    {/each}
  </div>
  <div class="modal-body">
    {#if tab === 'general'}
      <ItemGeneralTab bind:form offsetHours={offset} edited={item?.editedFields ?? []} onpickicon={() => (popup = 'icon')} />
    {:else if tab === 'recurrence'}
      <ItemRecurrenceTab bind:form />
    {:else if tab === 'alerts'}
      <ItemThresholdsTab bind:form defaults={gameInfo(game)?.eventThresholds ?? FALLBACK_THRESHOLDS} />
    {:else}
      <label class="field"
        ><span>Notify me</span>
        <input
          type="number"
          aria-label="Notify me"
          min="0"
          step="1"
          placeholder="Days from now"
          value={form.notifyDays}
          oninput={(event) => (form.notifyDays = event.currentTarget.value)}
        /></label
      >
      <p class="sub rem-note">A push notification that many days from now. 0 or blank clears it.</p>
    {/if}
    <p class="rem-error" role="alert">{error}</p>
  </div>
  {#snippet foot()}
    <button class="quiet" onclick={onclose}>Cancel</button>
    <button class="primary" disabled={saving} onclick={() => void save()}>Save</button>
  {/snippet}
</Modal>

{#if popup === 'icon'}
  <IconPicker
    value={form.icon}
    fallback={(form.category === 'notice') ? NOTICE_ICON : ''}
    onpick={(value) => {
      form.icon = value;
      popup = 'none';
    }}
    onclose={() => (popup = 'none')}
  />
{:else if (popup === 'share') && (item !== null)}
  <ItemJsonPopup title="Share event JSON" value={JSON.stringify(itemJson(item, Date.now() / 1000), null, 2)} readonly actionLabel="Copy to clipboard" onaction={copyJson} onclose={() => (popup = 'none')} />
{:else if popup === 'import'}
  <ItemJsonPopup title="Import event JSON" value="" readonly={false} actionLabel="Save" onaction={importJson} onclose={() => (popup = 'none')} />
{/if}
