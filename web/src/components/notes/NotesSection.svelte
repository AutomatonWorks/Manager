<script lang="ts">
  /* Game notes (Ultra's #notesSection): the HoYoLAB notes cards. Empty until phase 5 ports them; Manage and Refresh
     are there so the layout matches Ultra. */
  import Icon from '../icons/Icon.svelte';
  import PendingFeature from '../shell/PendingFeature.svelte';
</script>

<section id="notesSection">
  <div class="section-head">
    <h2>Game notes</h2>
    <span class="spacer"></span>
    <button title="Show / hide individual note lines" disabled>Manage</button>
    <button class="btn-refresh" disabled><Icon glyph="refresh" size="15px" /> Refresh</button>
  </div>
  <div id="notes">
    <PendingFeature what="HoYoLAB notes" phase="phase 5" />
  </div>
</section>
