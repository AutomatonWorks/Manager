<script lang="ts">
  /* Settings > Debug (Ultra's Debug tab): Dummy mode, raw upstream JSON downloads and a test push notification (the
     latter is not in Ultra; approved by the user). Nothing here goes through the modal's Save: Dummy mode is saved
     the moment it is switched. */
  import { onMount } from 'svelte';
  import { ApiError, errorText, request } from '../../lib/api';
  import { showMessage } from '../../lib/dialogs/dialogs.svelte';
  import { downloadJson } from '../../lib/jsonDownload';
  import { sendTestPush } from '../../lib/notifications/push';

  const exportsList = [
    { key: 'hoyo', source: 'HoYoLAB', content: 'Game Notes', filename: 'hoyolab_export.json' },
    { key: 'ennead', source: 'Ennead', content: 'Calendar events', filename: 'ennead_export.json' },
    { key: 'automatonworks', source: 'AutomatonWorks', content: 'Calendar events', filename: 'automatonworks_export.json' },
  ];

  let downloading = $state<string | null>(null);
  let sending = $state(false);
  /** null until the server answered */
  let dummyMode = $state<boolean | null>(null);
  let dummyProblem = $state('');
  /** how the last test notification went, '' before one is sent */
  let sentNote = $state('');
  let sendFailed = $state(false);

  onMount(() => {
    request<{ enabled: boolean }>('/api/debug/dummy_mode')
      .then((reply) => (dummyMode = reply.enabled))
      .catch((failure) => (dummyProblem = `Couldn't load Dummy mode. ${errorText(failure)}`));
  });

  async function setDummyMode(input: HTMLInputElement): Promise<void> {
    const wanted = input.checked;
    try {
      const reply = await request<{ enabled: boolean }>('/api/debug/dummy_mode', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: wanted }),
      });
      dummyMode = reply.enabled;
    } catch (failure) {
      input.checked = !wanted;
      await showMessage("Couldn't switch Dummy mode", errorText(failure));
    }
  }

  async function testPush(): Promise<void> {
    sending = true;
    sentNote = '';
    sendFailed = false;
    try {
      const sent = await sendTestPush();
      sentNote = `Sent to ${sent} device${(sent === 1) ? '' : 's'}.`;
    } catch (failure) {
      sendFailed = true;
      sentNote = ((failure instanceof ApiError) && (failure.status === 400))
        ? 'Not sent. Check the notification bell and browser permissions.'
        : `Not sent. ${errorText(failure)}`;
    } finally {
      sending = false;
    }
  }

  async function exportJson(key: string, filename: string): Promise<void> {
    downloading = key;
    try {
      await downloadJson(`/api/debug/${key}_export`, filename);
    } catch (failure) {
      await showMessage('Export failed', errorText(failure));
    } finally {
      downloading = null;
    }
  }
</script>

<h3>Tests</h3>
<div class="debug-row">
  <div>
    <div>Dummy mode</div>
    <div class="sub" class:problem={!!dummyProblem} role="status">{dummyProblem || 'Simulate runs without opening games. Applies immediately.'}</div>
  </div>
  <label class="switch"
    ><input type="checkbox" aria-label="Dummy mode" data-testid="dummy-mode" checked={dummyMode} disabled={dummyMode === null}
      onchange={(event) => void setDummyMode(event.currentTarget)} /><span class="track"></span></label
  >
</div>
<div class="debug-row">
  <div>
    <div>Push notifications</div>
    <div class="sub" class:problem={sendFailed} role="status">{sentNote}</div>
  </div>
  <button data-testid="test-push" disabled={sending} onclick={() => void testPush()}>{sending ? 'Sending...' : 'Send test'}</button>
</div>
<hr class="settings-sep" />
<h3>API exports (JSON)</h3>
{#each exportsList as item (item.key)}
  {@const active = downloading === item.key}
  <div class="debug-row">
    <div class="source">
      <span>{item.source}</span>
      <span class="sub">{item.content}</span>
    </div>
    <button data-testid="export-{item.key}" class:active aria-busy={active} disabled={downloading !== null}
      aria-label={`${active ? 'Downloading' : 'Download'} ${item.source} JSON`}
      onclick={() => void exportJson(item.key, item.filename)}>{active ? 'Downloading...' : 'Download'}</button>
  </div>
{/each}

<style>
  h3 {
    margin: 0;
  }

  .debug-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 8px 0;
    overflow-wrap: anywhere;
  }

  .debug-row + .debug-row {
    border-top: 1px solid var(--line);
  }

  .source {
    flex: 1;
    display: grid;
    grid-template-columns: 1fr 1fr;
    align-items: baseline;
    gap: 8px;
  }

  .problem {
    color: var(--urgent);
  }

  button {
    flex: none;
    width: 125px;
    padding-inline: 4px;
  }

  button.active:disabled {
    opacity: 1;
    color: var(--heading);
  }

  @media (max-width: 540px) {
    .source {
      grid-template-columns: 1fr;
      gap: 0;
    }

    button {
      width: 108px;
    }
  }
</style>
