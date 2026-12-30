<script lang="ts">
  /* The column names over a list of steps. Hidden from screen readers: every cell already says what it is. */
  let { switches = false }: { switches?: boolean } = $props();

  function resize(handle: HTMLElement, column: string) {
    const cell = handle.parentElement!;
    const grid = cell.closest<HTMLElement>('.client-queue')!;
    const stage = grid.querySelector<HTMLElement>('.queue-head > .qs-stage')!;
    const mode = grid.querySelector<HTMLElement>('.queue-head > .qs-mode')!;
    let startX = 0;
    let startWidth = 0;

    function start(event: PointerEvent): void {
      if ((event.button !== 0) || !event.isPrimary) {
        return;
      }
      startX = event.clientX;
      // Only the account track grows when dragging the combined Game header.
      startWidth = column === 'auto'
        ? parseFloat(getComputedStyle(grid).gridTemplateColumns.split(' ')[2])
        : cell.getBoundingClientRect().width;
      handle.setPointerCapture(event.pointerId);
    }

    function setWidth(width: string): void {
      if (column === 'auto') {
        grid.classList.add('sized-game');
      }
      const stacked = (column === 'mode') && (stage.offsetWidth === 0);
      grid.style.setProperty(stacked ? '--queue-stacked' : '--queue-' + column, width);
    }

    function drag(event: PointerEvent): void {
      if (!handle.hasPointerCapture(event.pointerId)) {
        return;
      }
      const delta = event.clientX - startX;
      if ((delta === 0) && !handle.classList.contains('dragging')) {
        return;
      }
      // Freeze the flexible column so the end action's right edge follows the drag.
      if ((column === 'finish') && !handle.classList.contains('dragging')) {
        const stacked = stage.offsetWidth === 0;
        const flexible = stacked ? mode : stage;
        grid.style.setProperty(stacked ? '--queue-stacked' : '--queue-stage', flexible.getBoundingClientRect().width + 'px');
      }
      handle.classList.add('dragging');
      const minimum = column === 'auto' ? 0 : 48;
      setWidth(Math.max(minimum, startWidth + delta) + 'px');
    }

    function fit(): void {
      setWidth('max-content');
      if (column !== 'auto') {
        setWidth(cell.getBoundingClientRect().width + 'px');
      }
    }

    handle.onpointerdown = start;
    handle.onpointermove = drag;
    handle.onlostpointercapture = () => handle.classList.remove('dragging');
    handle.ondblclick = fit;
  }
</script>

{#snippet heading(column: string, label: string)}
  <span class="qs-{column}">
    <span class="qs-txt">{label}</span>
    {#if switches}
      <span class="divider" use:resize={column} title="Drag to resize, double-click to fit"></span>
    {/if}
  </span>
{/snippet}

<div class="queue-head" aria-hidden="true">
  <span class="qs-num">#</span>
  {@render heading('auto', 'Game')}
  {@render heading('mode', 'Launch mode')}
  {@render heading('stage', 'Stage')}
  {@render heading('finish', 'End action')}
  <span class="qs-on">{switches ? 'On' : ''}</span>
  <span class="qs-del"></span>
</div>

<style>
  .divider {
    display: none;
  }

  @media (width > 640px) {
    @container (width > 430px) {
      .divider {
        display: grid;
        place-items: center;
        position: absolute;
        inset: 0 0 0 auto;
        width: 9px;
        cursor: col-resize;
        touch-action: none;
        user-select: none;
      }

      .divider::before {
        content: '';
        width: 1px;
        height: 70%;
        background: var(--line2);
      }

      .divider:hover::before,
      .divider:global(.dragging)::before {
        background: var(--accent);
      }
    }
  }
</style>
