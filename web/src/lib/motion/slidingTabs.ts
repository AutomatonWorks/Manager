/* The line under the active tab of a .tabs bar, sliding from tab to tab ({@attach slidingTabs}). It is the bar's own
   ::after (styles/controls.css), placed from the active tab's box, so it also follows a tab that grows with its count
   and tabs wrapped onto a second row. */

const LINE_PX = 2;

export function slidingTabs(bar: HTMLElement): () => void {
  const watched = new WeakSet<Element>();
  const sizes = new ResizeObserver(place);
  let frame = 0;

  function place(): void {
    const active = bar.querySelector<HTMLElement>('.tab-btn.active');
    const visible = (active !== null) && (active.offsetWidth > 0);
    bar.classList.toggle('has-line', visible);
    if (!visible) {
      bar.classList.remove('line-slides');
      return;
    }
    bar.style.setProperty('--line-x', `${active.offsetLeft}px`);
    bar.style.setProperty('--line-y', `${active.offsetTop + active.offsetHeight - LINE_PX}px`);
    bar.style.setProperty('--line-w', `${active.offsetWidth}px`);
    // from the next frame on: the first placement must not slide in from the corner
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => bar.classList.add('line-slides'));
    for (const tab of bar.querySelectorAll('.tab-btn')) {
      if (!watched.has(tab)) {
        watched.add(tab);
        sizes.observe(tab);
      }
    }
  }

  // not the bar's own classes: place() writes them, and even a write that changes nothing is reported, which would loop
  const changes = new MutationObserver((records) => {
    if (records.some((record) => (record.type === 'childList') || (record.target !== bar))) {
      place();
    }
  });
  changes.observe(bar, { subtree: true, childList: true, attributes: true, attributeFilter: ['class'] });
  sizes.observe(bar);
  place();
  return () => {
    cancelAnimationFrame(frame);
    changes.disconnect();
    sizes.disconnect();
  };
}
