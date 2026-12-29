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

  onMount(() => {
    fetchBackups()
      .then((list) => {
        backups = list;
      })
      .catch(() => {
        failed = true;
      });
  });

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
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    {#if failed}
      <div class="empty">Couldn't read the backups folder.</div>
    {:else if backups === null}
      <SkeletonRows />
    {:else}
      {#each backups as backup (backup.name)}
        <div class="sched-row" data-backup={backup.name}>
          <span class="when">{backupWhen(backup.at)}</span>
          <span class="info">
            <div class="link-name">{(backup.origin === 'auto') ? 'Automatic' : 'Manual'}</div>
            <div class="link-games"><span class="tag">{backupSize(backup.size)}</span></div>
          </span>
          <button class="quiet" title="Save a copy off this machine" onclick={() => void download(backup)}>Download</button>
          <button onclick={() => onpick(backup.name)}>Restore</button>
        </div>
      {:else}
        <div class="empty">No backups yet. "Back up now" makes one.</div>
      {/each}
    {/if}
  </div>
  {#snippet foot()}
    <button class="quiet" onclick={onfile}>Restore from file...</button>
    <button class="quiet" onclick={onclose}>Close</button>
  {/snippet}
</Modal>
