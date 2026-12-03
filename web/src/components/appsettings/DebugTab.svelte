<script lang="ts">
  /* Settings > Debug (Ultra's Debug tab): raw upstream JSON downloads. Dummy mode and the HoYoLAB export have no
     backend yet, so they show disabled. Nothing here goes through the modal's Save. */
  import { errorText } from '../../lib/api';
  import { toast } from '../../lib/dialogs.svelte';
  import { downloadJson } from '../../lib/jsonDownload';

  let busy = $state(false);

  async function exportEnnead(): Promise<void> {
    busy = true;
    try {
      await downloadJson('/api/debug/ennead_export', 'ennead_export.json');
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
    <div class="desc">The raw HoYoLAB response for the visible games, the data the notes card is built from. Arrives with the notes (phase 5).</div>
  </div>
  <button disabled>Download</button>
</div>
<div class="settings-row">
  <div>
    <div>Export ennead.cc API JSON</div>
    <div class="desc">The raw api.ennead.cc response for the visible games, fetched now. The events and banner cards are built from it.</div>
  </div>
  <button data-testid="export-ennead" disabled={busy} onclick={() => void exportEnnead()}>Download</button>
</div>
