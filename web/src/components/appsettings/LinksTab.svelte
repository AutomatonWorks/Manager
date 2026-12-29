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

<p class="sub settings-intro">Shown as small icons in the header.</p>
<div class="settings-row icon-sizes">
  <label class="size-field"
    ><span>Header icon size</span>
    <NumberStepper id="linkIconSize" value={style.size} min={MIN_ICON_SIZE} max={MAX_ICON_SIZE} unit="px" disabled={false}
      onchange={(value) => setSize('size', value)} /></label
  >
  <label class="size-field"
    ><span>Game note icon size</span>
    <NumberStepper id="noteLinkIconSize" value={style.noteSize} min={MIN_ICON_SIZE} max={MAX_ICON_SIZE} unit="px" disabled={false}
      onchange={(value) => setSize('noteSize', value)} /></label
  >
</div>
<div class="settings-row">
  <div>
    <div>Restyle icons</div>
    <div class="desc">Grayscale filter the favicons.</div>
  </div>
  <label class="switch"
    ><input type="checkbox" id="linkIconRestyle" aria-label="Restyle icons" checked={style.restyle} onchange={(event) => setRestyle(event.currentTarget.checked)} /><span
      class="track"
    ></span></label
  >
</div>
<hr class="settings-sep" />
<div class="sched-form">
  <button class="primary" onclick={() => onedit(null)}>Add link</button>
</div>
<div class="links-list">
  {#each draft.links as link, index (link.id)}
    <div class="sched-row drag-row" data-key={link.id} data-link={link.name}>
      <DragGrip onmove={move} />
      <span class="when"><img src={iconSrc(link) || undefined} alt="" referrerpolicy="no-referrer" /></span>
      <span class="info">
        <div class="link-name"><DragName name={link.name} onmove={move} /></div>
        {#if Object.keys(link.gameLinks).length}
          <div class="link-games">
            {#each sortGameKeys(Object.keys(link.gameLinks), games.map((game) => game.key)) as game (game)}
              <span class="tag">{shortLabel(game)}</span>
            {/each}
          </div>
        {/if}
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
  .settings-intro {
    margin: 0 0 10px;
  }

  .size-field {
    display: flex;
    align-items: center;
    gap: 10px;
  }
</style>
