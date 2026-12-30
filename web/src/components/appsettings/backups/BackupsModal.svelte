<script lang="ts">
  /* The stored backups (Ultra's #backupsModal), newest first: each can be downloaded off the machine or restored. */
  import { onMount } from 'svelte';
  import Modal from '../../modal/Modal.svelte';
  import SkeletonRows from '../../ui/loading/SkeletonRows.svelte';
  import { errorText } from '../../../lib/api';
  import { backupPath, backupSize, backupWhen, fetchBackups, type StoredBackup } from '../../../lib/settings/backupsApi';
  import { showMessage } from '../../../lib/dialogs/dialogs.svelte';
  import { downloadJson } from '../../../lib/jsonDownload';

  interface Props {
    onpick: (name: string) => void;
    onfile: () => void;
    onclose: () => void;
  }

  let { onpick, onfile, onclose }: Props = $props();

  let backups = $state<StoredBackup[] | null>(null);
  let failed = $state(false);
  let closeButton: HTMLButtonElement;

  async function load(): Promise<void> {
    failed = false;
    try {
      backups = await fetchBackups();
    } catch {
      failed = true;
    }
  }

  function retry(): void {
    // Retry disappears while loading: focus must stay inside the dialog
    closeButton.focus();
    void load();
  }

  onMount(() => void load());

  async function download(backup: StoredBackup): Promise<void> {
    try {
      await downloadJson(backupPath(backup.name), backup.name);
    } catch (failure) {
      await showMessage('Download failed', errorText(failure));
    }
  }
</script>

<Modal id="backupsModal" titleId="backupsTitle" {onclose}>
  {#snippet head()}
    <h2 id="backupsTitle">Restore a backup</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" bind:this={closeButton} onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    {#if failed}
      <div class="backups-failed" role="alert">
        <span class="empty">Couldn't read the backups folder.</span>
        <button onclick={retry}>Retry</button>
      </div>
    {:else if backups === null}
      <SkeletonRows />
    {:else if backups.length === 0}
      <div class="empty">No backups yet. Use "Restore from file" below, or "Back up now" in Settings.</div>
    {:else}
      <div class="backup-list">
        {#each backups as backup (backup.name)}
          <div class="sched-row" data-backup={backup.name}>
            <span class="when">{backupWhen(backup.at)}</span>
            <span class="link-name">{(backup.origin === 'auto') ? 'Automatic' : 'Manual'}</span>
            <span class="size">{backupSize(backup.size)}</span>
            <button class="quiet download" title="Save a copy off this machine" onclick={() => void download(backup)}>
              Download
            </button>
            <button class="restore" onclick={() => onpick(backup.name)}>Restore</button>
          </div>
        {/each}
      </div>
    {/if}
  </div>
  {#snippet foot()}
    <button class="from-file" onclick={onfile}>Restore from file</button>
  {/snippet}
</Modal>
