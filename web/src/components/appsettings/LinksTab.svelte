<script lang="ts">
  /* Settings > Links (Ultra's Links tab): the icon size and restyle switch, previewed live on the header, and the
     links with up / down / edit / delete. Everything edits a draft the modal's Save commits. */
  import Icon from '../icons/Icon.svelte';
  import { calendar } from '../../lib/calendar.svelte';
  import { askConfirm } from '../../lib/dialogs.svelte';
  import { clampIconSize, iconSrc, MAX_ICON_SIZE, MIN_ICON_SIZE, sortGameKeys } from '../../lib/linkDisplay';
  import { previewStyle } from '../../lib/links.svelte';
  import type { IconSettings } from '../../lib/linksApi';
  import { moveLink, removeLink, type DraftLink, type LinksDraft } from '../../lib/linksDraft';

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

  function setSize(value: string): void {
    style.size = clampIconSize(value);
    previewStyle(style);
  }

  function setRestyle(restyle: boolean): void {
    style.restyle = restyle;
    previewStyle(style);
  }

  function move(index: number, delta: number): void {
    moveLink(draft, index, delta);
  }

  async function remove(link: DraftLink): Promise<void> {
    if (await askConfirm('Delete?', `Delete "${link.name}"?`, 'Delete')) {
      removeLink(draft, link.id);
    }
  }
</script>

<p class="sub settings-intro">Shown as small icons in the header.</p>
<div class="settings-row">
  <div>
    <div>Icon size</div>
    <div class="desc">Size of each header link icon.</div>
  </div>
  <div class="size-field">
    <input
      id="linkIconSize"
      type="number"
      aria-label="Icon size"
      min={MIN_ICON_SIZE}
      max={MAX_ICON_SIZE}
      step="1"
      value={style.size}
      onchange={(event) => setSize(event.currentTarget.value)}
    />
    <span class="sub">px</span>
  </div>
</div>
<div class="settings-row">
  <div>
    <div>Restyle icons</div>
    <div class="desc">Grayscale-filter favicons to match the header's plain-icon look.</div>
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
    <div class="sched-row" data-link={link.name}>
      <span class="when"><img src={iconSrc(link) || undefined} alt="" referrerpolicy="no-referrer" /></span>
      <span class="info">
        <div class="link-name">{link.name}</div>
        {#if Object.keys(link.gameLinks).length}
          <div class="link-games">
            {#each sortGameKeys(Object.keys(link.gameLinks), games.map((game) => game.key)) as game (game)}
              <span class="tag">{shortLabel(game)}</span>
            {/each}
          </div>
        {/if}
      </span>
      <span class="link-type">{types[link.type] ?? ''}</span>
      <button class="icon quiet" title="Move up" aria-label={`Move ${link.name} up`} disabled={index === 0} onclick={() => move(index, -1)}>&#9650;</button>
      <button class="icon quiet" title="Move down" aria-label={`Move ${link.name} down`} disabled={index === draft.links.length - 1} onclick={() => move(index, 1)}
        >&#9660;</button
      >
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
    gap: 6px;
  }

  .size-field input {
    width: 70px;
  }
</style>
