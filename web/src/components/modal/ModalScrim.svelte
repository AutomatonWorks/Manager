<script lang="ts">
  /* Dims the page behind the modals, once however many are open (lib/dialogs/modalCover.svelte.ts). It outlives them,
     so one modal replacing another does not flash the page. */
  import { anyModalOpen } from '../../lib/dialogs/modalCover.svelte';
</script>

<div class="modal-scrim" class:on={anyModalOpen()} aria-hidden="true"></div>
