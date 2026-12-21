<script lang="ts">
  /* Settings > Debug (Ultra's Debug tab): Dummy mode, raw upstream JSON downloads and a test push notification (the
     latter is not in Ultra; approved by the user). Nothing here goes through the modal's Save: Dummy mode is saved
     the moment it is switched. */
  import { onMount } from 'svelte';
  import { errorText, request } from '../../lib/api';
  import { toast } from '../../lib/dialogs/dialogs.svelte';
  import { downloadJson } from '../../lib/jsonDownload';
  import { sendTestPush } from '../../lib/notifications/push';

  let busy = $state(false);
  let sending = $state(false);
  /** null until the server answered */
  let dummyMode = $state<boolean | null>(null);

  onMount(() => {
    request<{ enabled: boolean }>('/api/debug/dummy_mode')
      .then((reply) => (dummyMode = reply.enabled))
      .catch((failure) => toast(`could not read Dummy mode: ${errorText(failure)}`));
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
      toast(reply.enabled ? 'Dummy mode on: runs use the dummy automaton' : 'Dummy mode off');
    } catch (failure) {
      input.checked = !wanted;
      toast(`could not switch Dummy mode: ${errorText(failure)}`);
    }
  }

  async function testPush(): Promise<void> {
    sending = true;
    try {
      const sent = await sendTestPush();
      toast(`test notification sent to ${sent} device${(sent === 1) ? '' : 's'}`);
    } catch (failure) {
      toast(`test notification failed: ${errorText(failure)}`);
    } finally {
      sending = false;
    }
  }

  async function exportJson(path: string, filename: string): Promise<void> {
    busy = true;
    try {
      await downloadJson(path, filename);
    } catch (failure) {
      toast(`export failed: ${errorText(failure)}`);
    } finally {
      busy = false;
    }
  }
</script>

<div class="settings-row">
  <div>
    <div>Dummy mode</div>
    <div class="desc">For quick testing without launching a game.</div>
  </div>
  <label class="switch"
    ><input type="checkbox" aria-label="Dummy mode" data-testid="dummy-mode" checked={dummyMode} disabled={dummyMode === null}
      onchange={(event) => void setDummyMode(event.currentTarget)} /><span class="track"></span></label
  >
</div>
<div class="settings-row">
  <div>Send a test notification</div>
  <button data-testid="test-push" disabled={sending} onclick={() => void testPush()}>Send</button>
</div>
<div class="settings-row">
  <div>Export HoYoLAB API JSON</div>
  <button data-testid="export-hoyo" disabled={busy} onclick={() => void exportJson('/api/debug/hoyo_export', 'hoyolab_export.json')}>Download</button>
</div>
<div class="settings-row">
  <div>Export ennead.cc API JSON</div>
  <button data-testid="export-ennead" disabled={busy} onclick={() => void exportJson('/api/debug/ennead_export', 'ennead_export.json')}>Download</button>
</div>
<div class="settings-row">
  <div>Export AutomatonWorks API JSON</div>
  <button data-testid="export-automatonworks" disabled={busy} onclick={() => void exportJson('/api/debug/automatonworks_export', 'automatonworks_export.json')}>Download</button>
</div>
