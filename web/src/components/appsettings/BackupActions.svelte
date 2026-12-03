<script lang="ts">
  /* Settings > General > Backup's buttons (Ultra's backup.js): Back up now stores a backup in the manager's own
     backups folder, Restore picks a stored one (or a file) and Clear empties the chosen sections. None of them wait
     for the modal's Save. */
  import BackupApplyModal from './BackupApplyModal.svelte';
  import BackupsModal from './BackupsModal.svelte';
  import { errorText } from '../../lib/api';
  import { backUpNow, readBackup } from '../../lib/backupsApi';
  import { showMessage, toast } from '../../lib/dialogs.svelte';

  type Applying = { mode: 'restore'; bundle: unknown } | { mode: 'clear' };

  let busy = $state(false);
  let listing = $state(false);
  let applying = $state<Applying | null>(null);
  let fileInput: HTMLInputElement;

  async function backUp(): Promise<void> {
    busy = true;
    try {
      toast(`backed up: ${await backUpNow()}`);
    } catch (failure) {
      await showMessage('Backup failed', errorText(failure));
    } finally {
      busy = false;
    }
  }

  async function pickStored(name: string): Promise<void> {
    try {
      const bundle = await readBackup(name);
      listing = false;
      applying = { mode: 'restore', bundle };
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
    let bundle: unknown;
    try {
      bundle = JSON.parse(await file.text());
    } catch (failure) {
      await showMessage('Not valid JSON', errorText(failure));
      return;
    }
    listing = false;
    applying = { mode: 'restore', bundle };
  }
</script>

<div class="sched-form">
  <button class="quiet" disabled={busy} onclick={() => void backUp()}>Back up now</button>
  <button class="quiet" onclick={() => (listing = true)}>Restore</button>
  <button class="danger-solid" onclick={() => (applying = { mode: 'clear' })}>Clear</button>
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
