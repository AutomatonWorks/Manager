<script lang="ts">
  import { toastState } from '../../lib/dialogs/dialogs.svelte';
</script>

<div class="toast" class:show={toastState.show} role="status" aria-live="polite">{toastState.text}</div>
