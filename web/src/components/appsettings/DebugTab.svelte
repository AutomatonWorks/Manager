<script lang="ts">
  /* Settings > Debug (Ultra's Debug tab): raw upstream JSON downloads. Dummy mode has no backend yet, so it shows
     disabled. Nothing here goes through the modal's Save. */
  import { errorText } from '../../lib/api';
  import { toast } from '../../lib/dialogs.svelte';
  import { downloadJson } from '../../lib/jsonDownload';

  let busy = $state(false);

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
    <div class="desc">Runs a dummy window to save time debugging. Not ported yet.</div>
  </div>
  <label class="switch"><input type="checkbox" aria-label="Dummy mode" disabled /><span class="track"></span></label>
</div>
<div class="settings-row">
  <div>
    <div>Export HoYoLAB API JSON</div>
    <div class="desc">The raw HoYoLAB response for the visible games, the data the notes card is built from.</div>
  </div>
  <button data-testid="export-hoyo" disabled={busy} onclick={() => void exportJson('/api/debug/hoyo_export', 'hoyolab_export.json')}>Download</button>
</div>
<div class="settings-row">
  <div>
    <div>Export ennead.cc API JSON</div>
    <div class="desc">The raw api.ennead.cc response for the visible games, fetched now. The events and banner cards are built from it.</div>
  </div>
  <button data-testid="export-ennead" disabled={busy} onclick={() => void exportJson('/api/debug/ennead_export', 'ennead_export.json')}>Download</button>
</div>
<div class="settings-row">
  <div>
    <div>Export AutomatonWorks API JSON</div>
    <div class="desc">The raw AutomatonWorks API calendar files for the visible games, fetched now. The events cards are built from them alongside Ennead's.</div>
  </div>
  <button data-testid="export-automatonworks" disabled={busy} onclick={() => void exportJson('/api/debug/automatonworks_export', 'automatonworks_export.json')}>Download</button>
</div>
