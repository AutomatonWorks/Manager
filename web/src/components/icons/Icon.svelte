<script lang="ts">
  /* Draws a stored icon value (see lib/iconsValue.ts): a library icon as inline SVG that follows the text colour,
     an emoji as text in the OS emoji font, or one of the calendar's built-in glyphs when `glyph` is given.
     An empty or invalid value draws nothing. */
  import './icons.css';
  import { builtinGlyph, type BuiltinName } from '../../lib/icons/iconsBuiltin';
  import { loadIconSvg } from '../../lib/icons/iconsSvgCache';
  import { cleanIcon, emojiGlyph, isEmoji } from '../../lib/icons/iconsValue';

  interface Props {
    /** the stored value: "prefix:name" or "emoji:1f600" */
    value?: string;
    /** a built-in glyph instead of a stored value */
    glyph?: BuiltinName;
    /** CSS size of the square box */
    size?: string;
    class?: string;
  }

  let { value = '', glyph, size = '1.2em', class: className = '' }: Props = $props();

  const icon = $derived(cleanIcon(value));
  let svg = $state('');

  $effect(() => {
    const wanted = icon;
    svg = '';
    if ((wanted === '') || isEmoji(wanted)) {
      return;
    }
    let current = true;
    void loadIconSvg(wanted).then((markup) => {
      if (current) {
        svg = markup;
      }
    });
    return () => {
      current = false;
    };
  });
</script>

{#if glyph}
  {@const shapes = builtinGlyph(glyph)}
  <svg
    class="icon-glyph {className}"
    style:width={size}
    style:height={size}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width={shapes.strokeWidth}
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <!-- eslint-disable-next-line svelte/no-at-html-tags -- constant markup from iconsBuiltin.ts -->
    {@html shapes.body}
  </svg>
{:else if isEmoji(icon)}
  <span class="emoji-icon {className}" style:width={size} style:height={size} style:font-size={size} aria-hidden="true">{emojiGlyph(icon)}</span>
{:else if icon !== ''}
  <!-- eslint-disable-next-line svelte/no-at-html-tags -- the manager's own SVG, which refuses unsafe bodies -->
  <span class="library-icon {className}" style:width={size} style:height={size} aria-hidden="true">{@html svg}</span>
{/if}
