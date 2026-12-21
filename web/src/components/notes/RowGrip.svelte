<script lang="ts">
  /* The handle on a row's bottom edge (Ultra's ui/rowsize.js grip): drag, or Up / Down on the keyboard, to give
     the row more height. It can only add height; dragging back up stops at the natural size. */
  import GripDots from './GripDots.svelte';
  import { beginRowDrag, nudgeRow, type RowKey } from '../../lib/dashboard/rowSize';

  let { row }: { row: RowKey } = $props();

  let grip: HTMLDivElement;
</script>

<!-- a focusable separator is the ARIA window-splitter pattern; Svelte's checks only know it as non-interactive -->
<!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
<div
  class="row-grip"
  data-testid="row-grip"
  role="separator"
  aria-orientation="horizontal"
  aria-label="Drag to make this row taller"
  tabindex="0"
  bind:this={grip}
  onpointerdown={(event) => beginRowDrag(row, event, grip)}
  onkeydown={(event) => nudgeRow(row, event)}
>
  <GripDots />
</div>
