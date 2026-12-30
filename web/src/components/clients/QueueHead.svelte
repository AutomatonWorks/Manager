<script lang="ts">
  /* The column names over steps or schedules. Hidden from screen readers: every cell already says what it is. */
  let { switches = false, schedules = false }: { switches?: boolean; schedules?: boolean } = $props();

  function resize(handle: HTMLElement, column: string) {
    const cell = handle.parentElement!;
    const grid = cell.closest<HTMLElement>('.client-queue')!;
    let startX = 0;
    let columns: { key: string; width: number; minimum: number }[] = [];
    let index = 0;

    function measure() {
      const tracks = getComputedStyle(grid).gridTemplateColumns.split(' ').map(parseFloat);
      const cells = Array.from(cell.parentElement!.querySelectorAll<HTMLElement>('[data-column]'))
        .filter((item) => item.offsetWidth > 0);
      index = cells.indexOf(cell);
      columns = cells.map((item) => {
        const key = item.dataset.column!;
        const label = item.querySelector<HTMLElement>('.qs-txt')!;
        const style = getComputedStyle(item);
        const labelWidth = label.getBoundingClientRect().width + parseFloat(style.paddingLeft) + parseFloat(style.paddingRight);
        // Game spans the badge and account tracks. Only the account track resizes.
        const width = key === 'auto' ? tracks[2] : item.getBoundingClientRect().width;
        let minimum = Math.max(labelWidth, (key === 'time') || (key === 'days') ? 44 : 76);
        if (key === 'auto') {
          minimum = Math.max(grid.querySelector('.qs-account, .qs-auto select') ? 64 : 0, labelWidth - tracks[1]);
        }
        // A short name may already fit below the usual drag minimum.
        return { key, width, minimum: Math.min(minimum, width) };
      });
    }

    function start(event: PointerEvent): void {
      if ((event.button !== 0) || !event.isPrimary) {
        return;
      }
      startX = event.clientX;
      measure();
      handle.setPointerCapture(event.pointerId);
    }

    function redistribute(delta: number) {
      const widths = columns.map((item) => item.width);
      const current = columns[index];
      let remaining = Math.max(delta, current.minimum - current.width);
      // Trade space with the next column first, then work back from the right edge.
      const neighbors = columns.map((_, i) => i);
      for (const i of [...neighbors.slice(index + 1), ...neighbors.slice(0, index).reverse()]) {
        const change = Math.min(remaining, widths[i] - columns[i].minimum);
        widths[i] -= change;
        widths[index] += change;
        remaining -= change;
        if (remaining === 0) {
          break;
        }
      }
      // Fractions keep the table inside the pane even if a scrollbar appears or the card narrows.
      columns.forEach(({ key }, i) => grid.style.setProperty('--queue-' + key, widths[i] + 'fr'));
    }

    function drag(event: PointerEvent): void {
      if (!handle.hasPointerCapture(event.pointerId)) {
        return;
      }
      const delta = event.clientX - startX;
      if ((delta === 0) && !handle.classList.contains('dragging')) {
        return;
      }
      handle.classList.add('dragging');
      redistribute(delta);
    }

    function fit(): void {
      measure();
      grid.style.setProperty('--queue-' + column, 'max-content');
      const width = column === 'auto'
        ? parseFloat(getComputedStyle(grid).gridTemplateColumns.split(' ')[2])
        : cell.getBoundingClientRect().width;
      columns[index].minimum = Math.min(columns[index].minimum, width);
      redistribute(width - columns[index].width);
    }

    handle.onpointerdown = start;
    handle.onpointermove = drag;
    handle.onlostpointercapture = () => handle.classList.remove('dragging');
    handle.ondblclick = fit;
  }
</script>

{#snippet heading(column: string, label: string)}
  <span class="qs-{column}" data-column={column}>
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
