<script lang="ts">
  /* Create or edit a calendar item (Ultra's calendar/item-modal.js), tabbed like Settings: General, Recurrence,
     Alert thresholds and, for a saved item, Notify. Every item is edited the same way whoever created it; editing a
     source item pins the fields that changed, which show an "edited" mark and can be reverted. A new item can be
     prefilled from pasted JSON, a saved one shared as JSON. The origin badge and the foot name where the item came from;
     a saved one can start a filter rule ("Hide events like this...") and a source item can be linked by hand to its
     twin in the other source ("Mark as duplicate"). */
  import { tick, untrack } from 'svelte';
  import IconPicker from '../../icons/IconPicker.svelte';
  import Icon from '../../icons/Icon.svelte';
  import Modal from '../../modal/Modal.svelte';
  import ItemGeneralTab from './ItemGeneralTab.svelte';
  import ItemJsonPopup from './ItemJsonPopup.svelte';
  import ItemNotifyTab from './ItemNotifyTab.svelte';
  import ItemRecurrenceTab from './ItemRecurrenceTab.svelte';
  import ItemThresholdsTab from './ItemThresholdsTab.svelte';
  import OriginBadge from './OriginBadge.svelte';
  import LinkPickerModal from '../agenda/LinkPickerModal.svelte';
  import { errorText } from '../../../lib/api';
  import { slidingTabs } from '../../../lib/motion/slidingTabs';
  import { calendar, gameInfo, offsetHours, reloadCalendar, removeItem, revert, unlinkSame } from '../../../lib/calendar/calendar.svelte';
  import { itemAccountOptions, offersAccountChoice } from '../../../lib/calendar/accounts/calendarAccounts';
  import { createItem, editItem, setReminder } from '../../../lib/calendar/calendarApi';
  import { canLink, ruleLike, sourceLabel } from '../../../lib/calendar/editing/calendarFilters';
  import { THRESHOLD_FIELDS, accountField, buildFields, itemForm, type GeneralField, type Refusal, type ThresholdField } from '../../../lib/calendar/editing/calendarItemForm';
  import { notifyDays } from '../../../lib/calendar/editing/calendarItemNotify';
  import { applyImported, itemJson, parseItemJson } from '../../../lib/calendar/editing/calendarItemJson';
  import type { CalendarRow, GameKey } from '../../../lib/calendar/calendarTypes';
  import { NOTICE_ICON } from '../../../lib/icons/iconsValue';
  import { openSettings } from '../../../lib/settings/settingsLaunch.svelte';

  interface Props {
    game: GameKey;
    /** null for a new item; an edit carries the stored key, also for a preview row */
    item: CalendarRow | null;
    onmonth: () => void;
    onclose: () => void;
  }

  type Tab = 'general' | 'recurrence' | 'alerts' | 'notify';
  type Popup = 'none' | 'icon' | 'share' | 'import' | 'link';

  let { game, item, onmonth, onclose }: Props = $props();

  // only while the calendar has not loaded: the server's defaults (alerts/Thresholds.py)
  const FALLBACK_THRESHOLDS = { urgentPct: 15, warnPct: 40, leadH: 48 };
  // the share popup stays long enough to see its button say Copied
  const COPIED_HOLD_MS = 900;

  const gameLabel = $derived(gameInfo(game)?.label ?? game);
  const offset = untrack(() => offsetHours(game));
  const initial = untrack(() => itemForm(item, offset, Date.now() / 1000));
  let form = $state(structuredClone(initial));
  let tab = $state<Tab>('general');
  let popup = $state<Popup>('none');
  let error = $state('');
  let saving = $state(false);
  let refused = $state<GeneralField | null>(null);
  let generalTab = $state<ItemGeneralTab>();
  let recurrenceTab = $state<ItemRecurrenceTab>();
  let thresholdsTab = $state<ItemThresholdsTab>();
  let notifyTab = $state<ItemNotifyTab>();
  let clearedNotify = $state<string | null>(null);

  // a source item is for every account; a user item may be tied to one where the game tracks several
  const accountOptions = $derived.by(() => {
    const accounts = calendar.payload?.accounts[game] ?? [];
    const userItem = (item === null) || (item.origin === 'user');
    return (userItem && offersAccountChoice(accounts)) ? itemAccountOptions(gameLabel, accounts) : null;
  });

  const tabs = $derived<[Tab, string][]>([
    ['general', 'General'],
    ['recurrence', 'Recurrence'],
    ['alerts', 'Alert thresholds'],
    ...((item !== null) ? [['notify', 'Notify'] as [Tab, string]] : []),
  ]);

  function isThreshold(field: Refusal['field']): field is ThresholdField {
    return (THRESHOLD_FIELDS as readonly string[]).includes(field);
  }

  async function showRefused(field: Refusal['field']): Promise<void> {
    if ((field === 'name') || (field === 'start') || (field === 'end')) {
      refused = field;
      tab = 'general';
      await tick();
      generalTab?.focusField(field);
    } else if (isThreshold(field)) {
      tab = 'alerts';
      await tick();
      thresholdsTab?.focusField(field);
    } else if (field === 'notifyText') {
      tab = 'notify';
      await tick();
      notifyTab?.focusField();
    } else {
      tab = 'recurrence';
      await tick();
      recurrenceTab?.focusField(field);
    }
  }

  async function save(): Promise<void> {
    error = '';
    refused = null;
    const fields = buildFields(form, initial, item);
    if ('field' in fields) {
      await showRefused(fields.field);
      return;
    }
    saving = true;
    try {
      if (item === null) {
        await createItem({ ...fields, ...accountField(form, initial, item), game });
      } else {
        await editItem({ ...fields, ...accountField(form, initial, item), key: item.fileKey });
        const days = notifyDays(form, initial);
        if (days !== undefined) {
          await setReminder(item.fileKey, item.account, days);
        }
      }
    } catch (failure) {
      error = `Failed: ${errorText(failure)}`;
      return;
    } finally {
      saving = false;
    }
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

  async function unlink(): Promise<void> {
    if ((item !== null) && (await unlinkSame(item))) {
      onclose();
    }
  }

  function hideLikeThis(): void {
    if (item !== null) {
      const rule = ruleLike(item);
      onclose();
      openSettings('sources', rule);
    }
  }

  async function copyJson(text: string): Promise<string> {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      return "Couldn't copy. Select the JSON and copy it manually.";
    }
    setTimeout(() => {
      if (popup === 'share') {
        popup = 'none';
      }
    }, COPIED_HOLD_MS);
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
    return '';
  }
</script>

<Modal id="reminderModal" titleId="remTitle" {onclose}>
  {#snippet head()}
    <OriginBadge {item} />
    <h2 id="remTitle">{(item === null) ? 'New item' : 'Edit item'}</h2>
    {#if item?.hidden}
      <span class="rem-filter-mark" title="A filter rule hides it">hidden</span>
    {:else if item?.muted}
      <span class="rem-filter-mark" title="A filter rule mutes it: it never notifies">muted</span>
    {/if}
    <span class="spacer"></span>
    {#if item !== null}
      <button class="icon quiet" title="Hide events like this..." aria-label="Hide events like this..." onclick={hideLikeThis}><Icon glyph="hide" size="16px" /></button>
    {/if}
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
  <div class="tabs rem-tabs" role="tablist" {@attach slidingTabs}>
    {#each tabs as [key, label] (key)}
      <button type="button" class="tab-btn" class:active={tab === key} role="tab" aria-selected={tab === key} onclick={() => (tab = key)}>{label}</button>
    {/each}
  </div>
  <div class="modal-body">
    {#if tab === 'general'}
      <ItemGeneralTab bind:this={generalTab} bind:form offsetHours={offset} edited={item?.editedFields ?? []} onpickicon={() => (popup = 'icon')} {accountOptions} {refused} />
    {:else if tab === 'recurrence'}
      <ItemRecurrenceTab bind:this={recurrenceTab} bind:form />
    {:else if tab === 'alerts'}
      <ItemThresholdsTab bind:this={thresholdsTab} bind:form {initial} {item} defaults={gameInfo(game)?.eventThresholds ?? FALLBACK_THRESHOLDS} />
    {:else}
      <ItemNotifyTab bind:this={notifyTab} bind:form bind:cleared={clearedNotify} {initial} {item} />
    {/if}
    <p class="rem-error" role="alert">{error}</p>
  </div>
  {#snippet foot()}
    <span class="rem-source" data-testid="item-source">{sourceLabel(item)}</span>
    {#if (item !== null) && canLink(item)}
      {#if item.twin?.linked}
        <button class="quiet" title='Linked to "{item.twin.name}"' onclick={() => void unlink()}>Unmark duplicate</button>
      {:else}
        <button class="quiet" title="Link it to the same item in the other source" onclick={() => (popup = 'link')}>Mark as duplicate</button>
      {/if}
    {/if}
    <span class="spacer"></span>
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
  <ItemJsonPopup title="Share event JSON" {gameLabel} value={JSON.stringify(itemJson(item, Date.now() / 1000), null, 2)} readonly actionLabel="Copy JSON" onaction={copyJson} onclose={() => (popup = 'none')} />
{:else if (popup === 'link') && (item !== null)}
  <LinkPickerModal row={item} rows={calendar.payload?.items[game] ?? []} onlinked={onclose} onclose={() => (popup = 'none')} />
{:else if popup === 'import'}
  <ItemJsonPopup title="Import event JSON" {gameLabel} value="" readonly={false} actionLabel="Fill form" onaction={importJson} onclose={() => (popup = 'none')} />
{/if}
