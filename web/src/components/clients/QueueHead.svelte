<script lang="ts">
  /* The column names over steps or schedules. Hidden from screen readers: every cell already says what it is. */
  let { switches = false, schedules = false }: { switches?: boolean; schedules?: boolean } = $props();

  function resize(handle: HTMLElement, column: string) {
    const cell = handle.parentElement!;
    const grid = cell.closest<HTMLElement>('.client-queue')!;
    const header = cell.querySelector<HTMLElement>('.qs-txt')!;
    const stage = grid.querySelector<HTMLElement>('.queue-head > .qs-stage');
    let startX = 0;
    let startWidth = 0;
    let minimum = 0;

    function start(event: PointerEvent): void {
      if ((event.button !== 0) || !event.isPrimary) {
        return;
      }
      startX = event.clientX;
      // Only the account track grows when dragging the combined Game header.
      startWidth = column === 'auto'
        ? parseFloat(getComputedStyle(grid).gridTemplateColumns.split(' ')[2])
        : cell.getBoundingClientRect().width;
      const style = getComputedStyle(cell);
      const labelWidth = header.getBoundingClientRect().width + parseFloat(style.paddingLeft) + parseFloat(style.paddingRight);
      // Game spans the badge and account tracks. Reserve room for a name only when one is present.
      if (column === 'auto') {
        const badgeWidth = cell.getBoundingClientRect().width - startWidth;
        minimum = Math.max(grid.querySelector('.qs-account, .qs-auto select') ? 64 : 0, labelWidth - badgeWidth);
      } else {
        const compact = (column === 'time') || (column === 'days');
        minimum = Math.max(labelWidth, compact ? 44 : 76);
      }
      handle.setPointerCapture(event.pointerId);
    }

    function setWidth(width: string): void {
      if (column === 'auto') {
        grid.classList.add('sized-game');
      }
      const stacked = (column === 'mode') && (stage?.offsetWidth === 0);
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
      if ((column === 'finish') && stage && !handle.classList.contains('dragging')) {
        const stacked = stage.offsetWidth === 0;
        const flexible = stacked ? grid.querySelector<HTMLElement>('.queue-head > .qs-mode')! : stage;
        grid.style.setProperty(stacked ? '--queue-stacked' : '--queue-stage', flexible.getBoundingClientRect().width + 'px');
      }
      handle.classList.add('dragging');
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
  {#if schedules}
    {@render heading('time', 'Time')}
    {@render heading('days', 'Days')}
    {@render heading('run', 'Run')}
  {:else}
    <span class="qs-num">#</span>
    {@render heading('auto', 'Game')}
    {@render heading('mode', 'Launch mode')}
    {@render heading('stage', 'Stage')}
    {@render heading('finish', 'End action')}
  {/if}
  <span class="qs-on">{#if switches}<span class="on-label">On</span>{/if}</span>
  <span class="qs-del"></span>
</div>

<style>
  .on-label {
    width: 30px;
    text-align: center;
  }

  .divider {
    display: none;
  }

  @media (width > 640px) {
    @container (width > 430px) {
      .queue-head > span:has(.divider) {
        padding-right: 10px;
        min-width: max-content;
      }

      .queue-head .qs-txt {
        width: max-content;
        flex: none;
        white-space: nowrap;
      }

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
