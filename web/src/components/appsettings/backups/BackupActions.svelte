<script lang="ts">
  /* Settings > General > Backup's buttons (Ultra's backup.js): Back up now stores a backup in the manager's own
     backups folder, Restore picks a stored one (or a file) and Clear data empties the chosen sections. None of them wait
     for the modal's Save. */
  import BackupApplyModal from './BackupApplyModal.svelte';
  import BackupsModal from './BackupsModal.svelte';
  import AnswerButton from '../../controls/AnswerButton.svelte';
  import { errorText } from '../../../lib/api';
  import { backUpNow, readBackup } from '../../../lib/settings/backupsApi';
  import { showMessage } from '../../../lib/dialogs/dialogs.svelte';

  type Applying = { mode: 'restore'; bundle: unknown } | { mode: 'clear' };

  let busy = $state(false);
  let listing = $state(false);
  let applying = $state<Applying | null>(null);
  let fileInput: HTMLInputElement;
  let latestPick = 0;

  async function backUp(): Promise<boolean> {
    busy = true;
    try {
      await backUpNow();
      return true;
    } catch (failure) {
      await showMessage('Backup failed', errorText(failure));
      return false;
    } finally {
      busy = false;
    }
  }

  // the last backup picked wins, and none replaces the one already being previewed
  function offerRestore(pick: number, bundle: unknown): void {
    if ((pick !== latestPick) || (applying !== null)) {
      return;
    }
    listing = false;
    applying = { mode: 'restore', bundle };
  }

  async function pickStored(name: string): Promise<void> {
    const pick = ++latestPick;
    try {
      offerRestore(pick, await readBackup(name));
    } catch (failure) {
      await showMessage('Restore failed', errorText(failure));
    }
  }

  // still here for a bundle from another machine, or an old download
  async function pickFile(): Promise<void> {
    const file = fileInput.files?.[0];
    // let picking the same file again fire change again
    fileInput.value = '';
    if (!file) {
      return;
    }
    const pick = ++latestPick;
    let bundle: unknown;
    try {
      bundle = JSON.parse(await file.text());
    } catch (failure) {
      await showMessage('Not valid JSON', errorText(failure));
      return;
    }
    offerRestore(pick, bundle);
  }
</script>

<div class="sched-form">
  <AnswerButton label="Back up now" answer="Backed up" disabled={busy} onpress={backUp} />
  <button onclick={() => (listing = true)}>Restore</button>
  <button class="clear-data" onclick={() => (applying = { mode: 'clear' })}>Clear data...</button>
  <input type="file" accept=".json" hidden data-testid="backup-file" bind:this={fileInput} onchange={() => void pickFile()} />
</div>

{#if listing}
  <BackupsModal onpick={(name) => void pickStored(name)} onfile={() => fileInput.click()} onclose={() => (listing = false)} />
{/if}
{#if applying !== null}
  <BackupApplyModal
    mode={applying.mode}
    bundle={(applying.mode === 'restore') ? applying.bundle : null}
    onclose={() => (applying = null)}
  />
{/if}

<style>
  .clear-data {
    margin-left: auto;
    color: var(--danger);
    border-color: var(--danger);
    background: transparent;
  }

  .clear-data:hover {
    background: var(--danger-bg);
  }
</style>
