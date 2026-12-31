<script lang="ts">
  /* The "?" beside a setting's label: a press opens a short explanation under the label's line, which must be
     position: relative. The "?" again, Escape, Tab or a press elsewhere closes it. */
  interface Props {
    /** the label it explains, for the button's accessible name */
    subject: string;
    text: string;
  }

  let { subject, text }: Props = $props();

  const panelId = $props.id();
  let open = $state(false);
  let root: HTMLSpanElement;

  function onWindowKey(event: KeyboardEvent): void {
    if (!open) {
      return;
    }
    if (event.key === 'Escape') {
      // the dialog underneath must not close with it
      event.preventDefault();
      event.stopPropagation();
      open = false;
    } else if (event.key === 'Tab') {
      open = false;
    }
  }

  function onWindowDown(event: PointerEvent): void {
    if (open && !root.contains(event.target as Node)) {
      open = false;
    }
  }

  function reveal(panel: HTMLElement): void {
    panel.scrollIntoView({ block: 'nearest' });
  }
</script>

<svelte:window onkeydowncapture={onWindowKey} onpointerdowncapture={onWindowDown} />

<span bind:this={root}>
  <button type="button" class="help-btn" aria-label="{subject} help" aria-expanded={open} aria-controls={panelId} onclick={() => (open = !open)}>?</button>
  <span id={panelId} role="status">
    {#if open}
      <span class="help-text" {@attach reveal}>{text}</span>
    {/if}
  </span>
</span>

<style>
  .help-btn {
    position: relative;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 20px;
    height: 20px;
    min-height: 0;
    padding: 0;
    border-radius: 50%;
    font-size: 12px;
    font-weight: 600;
    line-height: 1;
    color: var(--dim);
  }

  .help-btn:hover,
  .help-btn[aria-expanded='true'] {
    color: var(--fg);
    border-color: var(--accent);
  }

  /* a thumb-sized target around the small circle */
  .help-btn::after {
    content: '';
    position: absolute;
    inset: -10px;
  }

  .help-text {
    position: absolute;
    top: calc(100% + 6px);
    left: 0;
    z-index: 5;
    /* reveal() stops clear of the scroll area's edge, where a fractional scroll would shave the border */
    scroll-margin-block: 8px;
    width: min(300px, calc(100vw - 48px));
    padding: 8px 10px;
    font-size: 13px;
    line-height: 1.45;
    color: var(--fg);
    background: var(--panel3);
    border: 1px solid var(--line2);
    border-radius: var(--radius);
  }
</style>
