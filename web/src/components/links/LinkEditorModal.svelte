<script lang="ts">
  /* Add or edit one header link (Ultra's #linkModal). Opened from Settings > Links, where Save edits the draft, and
     from the header's "+" tile, where it writes through: the caller's onsave decides. A failed save keeps the modal
     open, since "couldn't find a favicon" is a fixable mistake and closing would throw the form away. */
  import { untrack } from 'svelte';
  import Modal from '../modal/Modal.svelte';
  import { calendar } from '../../lib/calendar/calendar.svelte';
  import { shake } from '../../lib/motion/feedback';
  import { buildLinkFields, hasGameUrls, linkForm, typeChoices } from '../../lib/links/linkForm';
  import type { LinkFields } from '../../lib/links/linksApi';

  interface Props {
    /** null adds a new link */
    link: LinkFields | null;
    types: Record<string, string>;
    defaultType: string;
    /** resolves true once saved, which closes the modal */
    onsave: (fields: LinkFields) => Promise<boolean>;
    onclose: () => void;
  }

  let { link, types, defaultType, onsave, onclose }: Props = $props();

  const games = $derived(calendar.payload?.games ?? []);
  let form = $state(untrack(() => linkForm(link, defaultType, (calendar.payload?.games ?? []).map((game) => game.key))));
  let saving = $state(false);
  /** why the last Save was refused */
  let refused = $state('');
  let nameInput: HTMLInputElement;
  let urlInput: HTMLInputElement;
  const noName = $derived(form.name.trim() === '');
  const noUrl = $derived((form.url.trim() === '') && !hasGameUrls(form));
  const choices = $derived(typeChoices(types, form.type));

  function gameLabel(key: string): string {
    return games.find((game) => game.key === key)?.label ?? key;
  }

  async function save(): Promise<void> {
    const fields = buildLinkFields(form);
    if (typeof fields === 'string') {
      refused = fields;
      shake(noName ? nameInput : null, noUrl ? urlInput : null);
      return;
    }
    saving = true;
    try {
      if (await onsave(fields)) {
        onclose();
      }
    } finally {
      saving = false;
    }
  }
</script>

<Modal id="linkModal" titleId="linkModalTitle" {onclose}>
  {#snippet head()}
    <h2 id="linkModalTitle">{(link === null) ? 'Add link' : 'Edit link'}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <label class="field" for="linkModalName"
      ><span>Name</span>
      <input type="text" id="linkModalName" placeholder="e.g. Paimon.moe" aria-invalid={(refused !== '') && noName} bind:this={nameInput} bind:value={form.name} /></label
    >
    <label class="field" for="linkModalUrl"
      ><span>URL</span>
      <input type="text" id="linkModalUrl" placeholder="https://..." aria-invalid={(refused !== '') && noUrl} bind:this={urlInput} disabled={hasGameUrls(form)} bind:value={form.url} /></label
    >
    {#if (refused !== '') && (noName || noUrl)}
      <p class="rem-error link-refused" role="alert">{refused}</p>
    {/if}
    <label class="field" for="linkModalFavicon"
      ><span>Favicon URL</span>
      <input type="text" id="linkModalFavicon" placeholder="Leave blank to auto-detect" bind:value={form.favicon} /></label
    >
    <label class="field" for="linkModalType"
      ><span>Type</span>
      <select id="linkModalType" bind:value={form.type}>
        {#each choices as [key, label] (key)}
          <option value={key}>{label}</option>
        {/each}
      </select></label
    >
    <hr class="settings-sep" />
    <div class="field link-games-field">
      <span>Per-game links</span>
      <p class="sub link-games-note">Game links appear in {(form.type === 'pull_tracker') ? 'Current Banners' : 'Game Notes'} on desktop and in the menu on mobile.</p>
      {#if form.type === 'pull_tracker'}
        <p class="sub link-games-note" data-testid="tracker-games-note">
          A pull tracker gets a Copy and open button in that game's pull history: on the games with their own URL here, or on every game when none has one.
        </p>
      {/if}
      {#each Object.keys(form.gameUrls) as game (game)}
        <label class="field link-game-field"
          ><span>{gameLabel(game)}</span>
          <input type="text" placeholder="https://..." bind:value={form.gameUrls[game]} /></label
        >
      {:else}
        <div class="empty">No games watched yet.</div>
      {/each}
    </div>
  </div>
  {#snippet foot()}
    <button class="quiet" onclick={onclose}>Cancel</button>
    <button class="primary" disabled={saving} onclick={() => void save()}>{(link === null) ? 'Add' : 'Save'}</button>
  {/snippet}
</Modal>

<style>
  .link-refused {
    margin: -6px 0 10px;
  }

  .link-games-field {
    margin-bottom: 0;
  }

  .link-games-note {
    margin: 0 0 2px;
  }

  .link-game-field {
    margin: 10px 0 0;
  }

  select {
    width: 100%;
  }
</style>
