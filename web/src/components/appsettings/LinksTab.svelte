<script lang="ts">
  /* Settings > Links (Ultra's Links tab): the header and game notes icon sizes and the restyle switch, previewed live,
     and the links, dragged by name or moved with up / down, with edit and delete. Everything edits a draft the modal's Save commits. */
  import NumberStepper from '../settings/NumberStepper.svelte';
  import Icon from '../icons/Icon.svelte';
  import DragGrip from '../controls/DragGrip.svelte';
  import DragName from '../controls/DragName.svelte';
  import MoveButtons from '../controls/MoveButtons.svelte';
  import { calendar } from '../../lib/calendar/calendar.svelte';
  import { askConfirm } from '../../lib/dialogs/dialogs.svelte';
  import { clampIconSize, iconSrc, MAX_ICON_SIZE, MIN_ICON_SIZE, sortGameKeys } from '../../lib/links/linkDisplay';
  import { previewStyle } from '../../lib/links/links.svelte';
  import type { IconSettings } from '../../lib/links/linksApi';
  import { moveLink, removeLink, type DraftLink, type LinksDraft } from '../../lib/links/linksDraft';

  interface Props {
    draft: LinksDraft;
    style: IconSettings;
    types: Record<string, string>;
    onedit: (link: DraftLink | null) => void;
  }

  let { draft = $bindable(), style = $bindable(), types, onedit }: Props = $props();

  const games = $derived(calendar.payload?.games ?? []);
  const headerSample = $derived(draft.links.find((link) => link.url && iconSrc(link)));
  const noteSample = $derived(draft.links.find((link) => Object.keys(link.gameLinks).length && iconSrc(link)));

  function useDefaultIcon(event: Event): void {
    const image = event.currentTarget as HTMLImageElement;
    if (image.getAttribute('src') !== '/icon.svg') {
      image.src = '/icon.svg';
    }
  }

  function shortLabel(key: string): string {
    return games.find((game) => game.key === key)?.shortLabel ?? key;
  }

  // the sizes are kept as typed so a half-typed number is not overwritten; the header shows them clamped, and the
  // server clamps them on Save
  function preview(): void {
    previewStyle({ ...style, size: clampIconSize(style.size), noteSize: clampIconSize(style.noteSize) });
  }

  function setSize(field: 'size' | 'noteSize', value: number | string): void {
    const parsed = parseInt(String(value), 10);
    if (Number.isNaN(parsed)) {
      return;
    }
    style[field] = parsed;
    preview();
  }

  function setRestyle(restyle: boolean): void {
    style.restyle = restyle;
    preview();
  }

  function move(from: number, to: number): void {
    moveLink(draft, from, to);
  }

  async function remove(link: DraftLink): Promise<void> {
    if (await askConfirm('Delete?', `Delete "${link.name}"?`, 'Delete')) {
      removeLink(draft, link.id);
    }
  }
</script>

{#snippet sizeField(field: 'size' | 'noteSize', id: string, label: string, sample: DraftLink | undefined)}
  {@const pixels = clampIconSize(style[field])}
  <div class="size-field">
    <label for={id}>{label}</label>
    <img class:grayscale-preview={(field === 'size') && style.restyle} alt="" referrerpolicy="no-referrer"
      src={sample ? iconSrc(sample) : '/icon.svg'} width={pixels} height={pixels} onerror={useDefaultIcon} />
    <NumberStepper {id} label={`${label} icon size`} value={style[field]} min={MIN_ICON_SIZE} max={MAX_ICON_SIZE} unit="px" disabled={false}
      onchange={(value) => setSize(field, value)} />
  </div>
{/snippet}

<h3>Icon size</h3>
<div class="icon-sizes">
  {@render sizeField('size', 'linkIconSize', 'Header', headerSample)}
  {@render sizeField('noteSize', 'noteLinkIconSize', 'Game Notes', noteSample)}
</div>
<div class="settings-row">
  <label for="linkIconRestyle">Grayscale icons in header and mobile menu</label>
  <label class="switch"
    ><input type="checkbox" id="linkIconRestyle" checked={style.restyle} onchange={(event) => setRestyle(event.currentTarget.checked)} /><span
      class="track"
    ></span></label
  >
</div>
<hr class="settings-sep" />
<div class="sched-form">
  <h3>Links</h3>
  <button class="primary" onclick={() => onedit(null)}>Add link</button>
</div>
<div class="links-list">
  {#each draft.links as link, index (link.id)}
    <div class="sched-row drag-row" data-key={link.id} data-link={link.name}>
      <DragGrip onmove={move} />
      <span class="when"><img src={iconSrc(link) || undefined} alt="" referrerpolicy="no-referrer" /></span>
      <span class="info">
        <div class="link-name"><DragName name={link.name} onmove={move} /></div>
        <div class="link-games">
          {#if link.url}<span class="tag">Header</span>{/if}
          {#each sortGameKeys(Object.keys(link.gameLinks), games.map((game) => game.key)) as game (game)}
            <span class="tag">{shortLabel(game)}</span>
          {/each}
        </div>
      </span>
      <span class="link-type">{types[link.type] ?? ''}</span>
      <MoveButtons label={link.name} first={index === 0} last={index === draft.links.length - 1} onmove={(delta) => move(index, index + delta)} />
      <button class="icon cal-edit" title="Edit link" aria-label={`Edit ${link.name}`} onclick={() => onedit(link)}><Icon glyph="pencil" size="14px" /></button>
      <button class="icon cal-del" title="Delete" aria-label={`Delete ${link.name}`} onclick={() => void remove(link)}><Icon glyph="trash" size="14px" /></button>
    </div>
  {:else}
    <div class="empty">No custom links yet.</div>
  {/each}
</div>

<style>
  h3 {
    margin: 0;
  }

  .sched-form {
    justify-content: space-between;
  }

  .icon-sizes {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 270px), 1fr));
    gap: 8px 16px;
    padding: 10px 0;
    border-bottom: 1px solid var(--line);
  }

  .size-field {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 64px auto;
    align-items: center;
    gap: 6px;
  }

  .size-field img {
    justify-self: center;
    border-radius: 3px;
  }
</style>
