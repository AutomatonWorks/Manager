<script lang="ts">
  /* Per-automaton settings (Ultra's cogwheel modal, clients/automaton_settings.js). The fields come from the
     automaton's manifest; the values are read from and written straight back to that PC, per account. */
  import { onMount } from 'svelte';
  import Modal from '../modal/Modal.svelte';
  import { slidingTabs } from '../../lib/motion/slidingTabs';
  import SettingsGroupPanel from './SettingsGroupPanel.svelte';
  import { errorText, type ClientInfo } from '../../lib/api';
  import { versionLine } from '../../lib/clients/clients';
  import { showMessage } from '../../lib/dialogs/dialogs.svelte';
  import { accountGroups, appliedNotice, changedValues, readSchema, settingsColumns, settingsTabs, withdrawnChoices, type SettingValues } from '../../lib/settings/settingsSchema';
  import { writeAccount, type Account, type AccountValues } from '../../lib/settings/settingsSession';
  import { cachedValues, editorAccounts, forgetLocks, forgetValues } from '../../lib/clients/automatonCache';

  interface Props {
    clientId: string;
    automatonId: string;
    initialAccount?: string;
    /** the live client, undefined once it was removed */
    client: ClientInfo | undefined;
    onclose: () => void;
  }

  let { clientId, automatonId, initialAccount, client, onclose }: Props = $props();

  const entry = $derived(client?.automatons.find((candidate) => candidate.id === automatonId));
  const hostname = $derived(client?.name || clientId);
  const online = $derived(client?.online === true);
  let values = $state<SettingValues>({});
  const parsed = $derived(readSchema(entry?.manifest?.remoteSettings));
  const tabs = $derived('problem' in parsed ? [] : settingsTabs(accountGroups(parsed.schema.groups, values)));
  // the tab stays put when the account changes
  let tabKey = $state('');
  const shownTab = $derived(tabs.find((tab) => tab.key === tabKey) ?? tabs[0]);
  const columns = $derived(shownTab ? settingsColumns(shownTab.groups.filter((group) => group.title)) : []);
  // wide when any tab splits into two columns, so switching tabs never resizes the dialog
  const wide = $derived(tabs.some((tab) => settingsColumns(tab.groups.filter((group) => group.title)).length > 1));

  let message = $state('');
  let accounts = $state<Account[]>([]);
  let account = $state('');
  let original = $state<SettingValues>({});
  let pending = $state(false);
  let loaded = $state(false);
  let saving = $state(false);
  // a reply for an account (or a dialog) that is no longer the one shown is dropped
  let readSeq = 0;

  const changes = $derived(changedValues(original, values));
  const dirty = $derived(loaded && Object.keys(changes).length > 0);
  const accountName = $derived(accounts.find((item) => item.id === account)?.name || account);
  let switchTo = $state<Account>();
  let readFailed = $state(false);

  function chooseAccount(select: HTMLSelectElement): void {
    const id = select.value;
    if (dirty) {
      select.value = account;
      switchTo = accounts.find((item) => item.id === id && id !== account);
    } else if (id !== account) {
      void loadSettings(id);
    }
  }

  async function loadSettings(id = ''): Promise<void> {
    const seq = ++readSeq;
    switchTo = undefined;
    account = id;
    loaded = false;
    readFailed = false;
    message = `Reading settings from ${hostname}...`;
    try {
      let first: AccountValues | undefined;
      if (!id) {
        const result = await editorAccounts(clientId, automatonId, entry?.manifest?.remoteSettings?.includeFirst === true);
        if (seq !== readSeq) {
          return;
        }
        accounts = result.accounts;
        if (!accounts.length) {
          message = 'This automaton has no accounts yet.';
          return;
        }
        const selected = initialAccount || result.active;
        if (!accounts.some((item) => item.id === selected)) {
          message = 'The selected account is no longer available. Choose another account.';
          return;
        }
        account = selected;
        if (selected === accounts[0].id) {
          first = result.first;
        }
      }
      const read = first ?? await cachedValues(clientId, automatonId, account, true);
      if (seq !== readSeq) {
        return;
      }
      original = read.values;
      values = { ...read.values };
      pending = read.pending;
      loaded = true;
      message = '';
    } catch (error) {
      if (seq === readSeq) {
        readFailed = true;
        message = `Could not load ${accountName || 'accounts'}. ${errorText(error)}`;
      }
    }
  }

  onMount(() => {
    void loadSettings();
    return () => {
      readSeq += 1;
    };
  });

  function setValue(key: string, value: unknown): void {
    switchTo = undefined;
    values[key] = value;
    if ('problem' in parsed) {
      return;
    }
    Object.assign(values, withdrawnChoices(parsed.schema.groups, values, key));
    const team = parsed.schema.groups.find((group) => group.toggle === key)?.team;
    if (!team) {
      return;
    }
    if (value && !values[team.slot_key]) {
      values[team.slot_key] = 1;
    }
    if (!value) {
      values[team.slot_key] = original[team.slot_key];
    }
    if (!value && (values[team.default_key] === team.id)) {
      values[team.default_key] = 0;
    }
  }

  async function save(): Promise<void> {
    switchTo = undefined;
    if (!dirty) {
      onclose();
      return;
    }
    const saved = account;
    saving = true;
    try {
      const applied = await writeAccount(clientId, automatonId, saved, changes);
      // a setting can turn a lock check on or off (OutpostLockWeekly), so the kept locks go with the kept values
      forgetValues(clientId, automatonId, saved);
      forgetLocks(clientId, automatonId);
      onclose();
      const notice = appliedNotice(applied);
      if (notice) {
        await showMessage('Settings saved', notice);
      }
    } catch (error) {
      saving = false;
      await showMessage("Couldn't save", errorText(error));
    }
  }
</script>

<Modal id="automatonSettingsModal" titleId="autoSetTitle" {onclose}>
  {#snippet head()}
    <div class="settings-title">
      <h2 id="autoSetTitle">{automatonId} settings</h2>
      <span>{hostname}</span>
      {#if entry?.manifest}
        <span class="sub">{versionLine(entry.manifest)}</span>
      {/if}
    </div>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body" class:settings-wide={wide}>
    {#if !online}
      <p class="settings-notice" role="status">
        {hostname} is offline. Reconnect to edit settings.
      </p>
    {/if}
    {#if 'problem' in parsed}
      <div class="empty">{parsed.problem}</div>
    {:else}
      {#if (accounts.length > 0) || (tabs.length > 1)}
        <div class="settings-topbar">
          {#if accounts.length > 0}
            <label class="settings-account">
              <span>Account</span>
              <select value={account} disabled={!online || saving} onchange={(event) => chooseAccount(event.currentTarget)}>
                {#if !account}
                  <option value="" disabled>Choose account</option>
                {/if}
                {#each accounts as option (option.id)}
                  <option value={option.id}>{option.name}</option>
                {/each}
              </select>
            </label>
          {/if}
          {#if tabs.length > 1}
            <div class="tabs" role="tablist" {@attach slidingTabs}>
              {#each tabs as entry (entry.key)}
                <button type="button" class="tab-btn" class:active={entry.key === shownTab?.key} role="tab"
                  aria-selected={entry.key === shownTab?.key} onclick={() => (tabKey = entry.key)}>{entry.label}</button>
              {/each}
            </div>
          {/if}
        </div>
      {/if}
      {#if switchTo}
        {@const target = switchTo}
        <div class="settings-notice notice-actions">
          <span role="alert">Discard changes to {accountName} and switch to {target.name}?</span>
          <button onclick={() => (switchTo = undefined)}>Stay</button>
          <button class="discard" disabled={!online || saving} onclick={() => void loadSettings(target.id)}>Discard and switch</button>
        </div>
      {/if}
      {#if readFailed}
        <div class="settings-notice notice-actions">
          <span role="alert">{message}</span>
          <button disabled={!online || saving} onclick={() => void loadSettings(account)}>Retry</button>
        </div>
      {:else if message}
        <div class="empty">{message}</div>
      {/if}
      {#if loaded && shownTab}
        {#if pending}
          <p class="settings-notice">Saved changes apply on the next run.</p>
        {/if}
        <fieldset class="settings-groups" disabled={!online || saving}>
          {#each shownTab.groups.filter((group) => !group.title) as group, index (index)}
            <SettingsGroupPanel {group} stages={parsed.schema.stages} {values} onchange={setValue} />
          {/each}
          <div class="settings-columns">
            {#each columns as column, at (at)}
              <div class="settings-column">
                {#each column as group, index (index)}
                  <SettingsGroupPanel {group} stages={parsed.schema.stages} {values} onchange={setValue} />
                {/each}
              </div>
            {/each}
          </div>
        </fieldset>
      {/if}
    {/if}
  </div>
  {#snippet foot()}
    {#if dirty}
      <span class="unsaved" role="status">Unsaved changes</span>
    {/if}
    <button onclick={onclose}>Cancel</button>
    <button class="primary" disabled={!loaded || !online || saving} onclick={save}>Save</button>
  {/snippet}
</Modal>

<style>
  .settings-title, .notice-actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 12px;
    overflow-wrap: anywhere;
  }

  .settings-title {
    flex: 1;
    min-width: 0;
    color: var(--dim);
  }

  .settings-title h2 {
    color: var(--fg);
  }

  .settings-title .sub {
    margin-left: auto;
  }

  .notice-actions span, .unsaved {
    margin-right: auto;
  }

  .unsaved {
    align-self: center;
    color: var(--warn);
  }

  .discard {
    border-color: var(--danger);
    color: var(--danger);
  }

  .settings-groups {
    border: none;
    margin: 0;
    padding: 0;
    min-width: 0;
  }

  /* two columns on a desktop-wide modal: the first half of the groups on the left, in schema order */
  .settings-columns {
    display: grid;
    grid-auto-flow: column;
    grid-auto-columns: minmax(0, 1fr);
    column-gap: 14px;
    align-items: start;
  }

  .settings-topbar {
    display: flex;
    align-items: flex-end;
    flex-wrap: wrap;
    gap: 4px 24px;
    border-bottom: 1px solid var(--line);
    margin-bottom: 16px;
  }

  .settings-topbar .tabs {
    border-bottom: none;
  }

  .settings-account {
    max-width: 100%;
    display: flex;
    align-items: center;
    gap: 10px;
    padding-bottom: 8px;
    color: var(--dim);
  }

  :global(#automatonSettingsModal .modal:has(.settings-wide)) {
    max-width: 980px;
  }

  @media (max-width: 760px) {
    .settings-title .sub {
      flex-basis: 100%;
    }

    .settings-columns {
      grid-auto-flow: row;
    }
  }
</style>
