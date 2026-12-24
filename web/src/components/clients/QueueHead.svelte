<script lang="ts">
  /* The column names over a list of steps. Hidden from screen readers: every cell already says what it is. */
  let { switches = false }: { switches?: boolean } = $props();
</script>

<div class="queue-head" aria-hidden="true">
  <span class="qs-num">#</span>
  <span class="qs-auto">Game</span>
  <span class="qs-mode">Launch mode</span>
  <span class="qs-stage">Stage</span>
  <span class="qs-finish">End action</span>
  <span class="qs-on">{switches ? 'On' : ''}</span>
  <span class="qs-del"></span>
</div>
