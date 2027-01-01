/** How much of the window's top the runtime error bar (index.html) covers, 0 without it. For popups placed in script;
    the rest moves in CSS (styles/errorBarSpace.css). */
export function errorBarHeight(): number {
  return Number.parseFloat(document.documentElement.style.getPropertyValue('--err-h')) || 0;
}
