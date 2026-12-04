<script lang="ts">
  /* The preset stage picker for an automaton with no stage macros (HSR): the stage the launch mode farms is
     chosen from the automaton's own catalog, written to the account's preset stage, then the mode launches.
     The run spends whatever the game holds; for HSR the preview uses the Trailblaze Power HoYoLAB last reported,
     and Echo of War with no attempts left this week cannot be started. */
  import { onMount, untrack } from 'svelte';
  import Modal from '../modal/Modal.svelte';
  import StageSelect from '../settings/StageSelect.svelte';
  import { errorText, type AutomatonEntry } from '../../lib/api';
  import type { StageTarget } from '../../lib/clients';
  import { showMessage } from '../../lib/dialogs.svelte';
  import {
    fetchHsrPrefill,
    fetchHsrPreview,
    hsrPreviewView,
    isHsr,
    savedAttempts,
    type HsrPrefill,
    type HsrPreview,
  } from '../../lib/hsrPower';
  import { readAccount, type Account } from '../../lib/settingsSession';
  import type { SettingValues, StagePick } from '../../lib/settingsSchema';
  import { entrySchema, loadStageAccounts, presetStageField, runPreset, savedStage } from '../../lib/stageAccount';

  interface Props {
    clientId: string;
    hostname: string;
    entry: AutomatonEntry;
    target: StageTarget;
    onclose: () => void;
  }

  let { clientId, hostname, entry, target, onclose }: Props = $props();

  const { automaton, schema, stageKey, hsr } = untrack(() => {
    const parsed = entrySchema(entry);
    return { automaton: entry.id, schema: parsed, stageKey: presetStageField(parsed)?.key, hsr: isHsr(entry) };
  });

  let accounts = $state<Account[]>([]);
  let account = $state('');
  let value = $state<StagePick | null>(null);
  let values = $state<SettingValues>({});
  let prefill = $state<HsrPrefill>({ available: false });
  let preview = $state<HsrPreview | null>(null);
  let previewError = $state('');
  let message = $state(untrack(() => (stageKey === undefined ? 'This automaton has no preset stage setting.' : `Reading settings from ${hostname}...`)));
  let loaded = $state(false);
  let working = $state(false);
  let readSeq = 0;
  let previewSeq = 0;

  const view = $derived(hsrPreviewView(preview));

  onMount(() => {
    const seq = ++readSeq;
    if (stageKey === undefined) {
      return;
    }
    if (hsr) {
      void fetchHsrPrefill().then((reading) => (prefill = reading));
    }
    loadStageAccounts(clientId, automaton)
      .then((found) => {
        if (seq !== readSeq) {
          return;
        }
        accounts = found.accounts;
        account = found.account;
        values = found.values;
        value = savedStage(found.values, stageKey, schema?.stages);
        message = found.accounts.length === 0 ? 'This automaton has no accounts yet.' : '';
        loaded = found.accounts.length > 0;
      })
      .catch((error: unknown) => {
        if (seq === readSeq) {
          message = errorText(error);
        }
      });
    return () => {
      readSeq += 1;
    };
  });

  async function chooseAccount(id: string): Promise<void> {
    const seq = ++readSeq;
    account = id;
    try {
      const read = await readAccount(clientId, automaton, id);
      if ((seq === readSeq) && (stageKey !== undefined)) {
        values = read.values;
        value = savedStage(read.values, stageKey, schema?.stages);
      }
    } catch (error) {
      await showMessage("Couldn't read the account", errorText(error));
    }
  }

  // Without a HoYoLAB reading there is nothing to preview; the run still starts and reads the game's own.
  $effect(() => {
    const seq = ++previewSeq;
    const reading = prefill;
    const typeId = value?.type;
    const attempts = savedAttempts(values);
    previewError = '';
    if ((!hsr) || (!reading.available) || (typeId === undefined)) {
      preview = null;
      return;
    }
    fetchHsrPreview(typeId, reading, attempts)
      .then((reply) => {
        if (seq === previewSeq) {
          preview = reply;
        }
      })
      .catch((error: unknown) => {
        if (seq === previewSeq) {
          preview = null;
          previewError = errorText(error);
        }
      });
  });

  async function start(): Promise<void> {
    if ((value === null) || (stageKey === undefined)) {
      return;
    }
    working = true;
    const accepted = await runPreset(clientId, automaton, account, stageKey, value, target.key);
    working = false;
    if (accepted) {
      onclose();
    }
  }
</script>

<Modal id="presetStageModal" titleId="presetStageTitle" {onclose}>
  {#snippet head()}
    <h2 id="presetStageTitle">{target.label}: {automaton} @ {hostname}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    {#if message}
      <div class="empty">{message}</div>
    {/if}
    {#if loaded}
      {#if accounts.length > 1}
        <div class="settings-row">
          <div>Account</div>
          <select aria-label="Account" value={account} onchange={(event) => void chooseAccount(event.currentTarget.value)}>
            {#each accounts as option (option.id)}
              <option value={option.id}>{option.name}</option>
            {/each}
          </select>
        </div>
      {/if}
      <div class="settings-row">
        <div><label for="presetStage">{presetStageField(schema)?.label}</label></div>
        <StageSelect id="presetStage" stages={schema?.stages} {value} disabled={working} onchange={(next) => (value = next)} />
      </div>
      {#if hsr}
        <p class="zzz-prefill-note">Spends all available Trailblaze Power.</p>
        <div class="zzz-preview" aria-live="polite">
          {#each view.lines as line (line.label)}
            <div class="zzz-preview-line"><span>{line.label}</span><span>{line.value}</span></div>
          {/each}
          {#if view.note}
            <div class="zzz-preview-note">{view.note}</div>
          {/if}
          {#if previewError}
            <div class="zzz-preview-note">{previewError}</div>
          {/if}
        </div>
      {/if}
    {/if}
  </div>
  {#snippet foot()}
    <button class="quiet" onclick={onclose}>Cancel</button>
    <button class="primary" disabled={!loaded || (value === null) || working || view.blocked} onclick={start}>Run</button>
  {/snippet}
</Modal>
