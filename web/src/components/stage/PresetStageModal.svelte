<script lang="ts">
  /* The preset stage picker for an automaton with no stage macros (HSR): the stage the launch mode farms is
     chosen from the automaton's own catalog, written to the account's preset stage, then the mode launches.
     It has no battery preview: the run spends whatever the game shows. */
  import { onMount, untrack } from 'svelte';
  import Modal from '../modal/Modal.svelte';
  import StageSelect from '../settings/StageSelect.svelte';
  import { errorText, type AutomatonEntry } from '../../lib/api';
  import type { StageTarget } from '../../lib/clients';
  import { showMessage } from '../../lib/dialogs.svelte';
  import { readAccount, type Account } from '../../lib/settingsSession';
  import type { StagePick } from '../../lib/settingsSchema';
  import { entrySchema, loadStageAccounts, presetStageField, runPreset, savedStage } from '../../lib/stageAccount';

  interface Props {
    clientId: string;
    hostname: string;
    entry: AutomatonEntry;
    target: StageTarget;
    onclose: () => void;
  }

  let { clientId, hostname, entry, target, onclose }: Props = $props();

  const { automaton, schema, stageKey } = untrack(() => {
    const parsed = entrySchema(entry);
    return { automaton: entry.id, schema: parsed, stageKey: presetStageField(parsed)?.key };
  });

  let accounts = $state<Account[]>([]);
  let account = $state('');
  let value = $state<StagePick | null>(null);
  let message = $state(untrack(() => (stageKey === undefined ? 'This automaton has no preset stage setting.' : `Reading settings from ${hostname}...`)));
  let loaded = $state(false);
  let working = $state(false);
  let readSeq = 0;

  onMount(() => {
    const seq = ++readSeq;
    if (stageKey === undefined) {
      return;
    }
    loadStageAccounts(clientId, automaton)
      .then((found) => {
        if (seq !== readSeq) {
          return;
        }
        accounts = found.accounts;
        account = found.account;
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
        value = savedStage(read.values, stageKey, schema?.stages);
      }
    } catch (error) {
      await showMessage("Couldn't read the account", errorText(error));
    }
  }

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
    {/if}
  </div>
  {#snippet foot()}
    <button class="quiet" onclick={onclose}>Cancel</button>
    <button class="primary" disabled={!loaded || (value === null) || working} onclick={start}>Run</button>
  {/snippet}
</Modal>
