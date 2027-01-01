<script lang="ts">
  /* Add or edit one header link (Ultra's #linkModal). Opened from Settings > Links, where Save edits the draft, and
     from the header's "+" tile, where it writes through: the caller's onsave decides. A failed save keeps the modal
     open, since "couldn't find a favicon" is a fixable mistake and closing would throw the form away. */
  import { untrack } from 'svelte';
  import Icon from '../icons/Icon.svelte';
  import Modal from '../modal/Modal.svelte';
  import { calendar } from '../../lib/calendar/calendar.svelte';
  import { shake } from '../../lib/motion/feedback';
  import { buildLinkFields, gameUrlCount, linkErrors, linkForm, typeChoices } from '../../lib/links/linkForm';
  import type { LinkFields } from '../../lib/links/linksApi';

  interface Props {
    /** null adds a new link */
    link: LinkFields | null;
    types: Record<string, string>;
    defaultType: string;
    /** Save only edits the Settings draft, which the footer then says */
    staged?: boolean;
    /** resolves true once saved, which closes the modal */
    onsave: (fields: LinkFields) => Promise<boolean>;
    onclose: () => void;
  }

  let { link, types, defaultType, staged = false, onsave, onclose }: Props = $props();

  const games = $derived(calendar.payload?.games ?? []);
  let form = $state(untrack(() => linkForm(link, defaultType, (calendar.payload?.games ?? []).map((game) => game.key))));
  let saving = $state(false);
  // the fields the last Save refused, until each is corrected
  let nameRefused = $state(false);
  let urlRefused = $state(false);
  let nameInput: HTMLInputElement;
  let urlInput: HTMLInputElement;
  const errors = $derived(linkErrors(form));
  const gameCount = $derived(gameUrlCount(form));
  let gamesOpen = $state(untrack(() => (gameCount > 0) || (form.type === 'pull_tracker')));
  const choices = $derived(typeChoices(types, form.type));

  $effect(() => {
    if (errors.name === '') {
      nameRefused = false;
    }
    if (errors.url === '') {
      urlRefused = false;
    }
  });

  function openForTracker(type: string): void {
    if (type === 'pull_tracker') {
      gamesOpen = true;
    }
  }

  function gameLabel(key: string): string {
    return games.find((game) => game.key === key)?.label ?? key;
  }

  async function save(): Promise<void> {
    nameRefused = errors.name !== '';
    urlRefused = errors.url !== '';
    if (nameRefused || urlRefused) {
      (nameRefused ? nameInput : urlInput).focus();
      shake(nameRefused ? nameInput : null, urlRefused ? urlInput : null);
      return;
    }
    saving = true;
    try {
      if (await onsave(buildLinkFields(form))) {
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
    <div class="field-row">
      <div class="field name-field">
        <label for="linkModalName">Name</label>
        <input type="text" id="linkModalName" placeholder="e.g. Paimon.moe" aria-invalid={nameRefused} aria-describedby={nameRefused ? 'linkModalNameError' : undefined}
          bind:this={nameInput} bind:value={form.name} />
        {#if nameRefused}
          <p id="linkModalNameError" class="rem-error" role="alert">{errors.name}</p>
        {/if}
      </div>
      <div class="field type-field">
        <label for="linkModalType">Type</label>
        <select id="linkModalType" bind:value={form.type} onchange={(event) => openForTracker(event.currentTarget.value)}>
          {#each choices as [key, label] (key)}
            <option value={key}>{label}</option>
          {/each}
        </select>
      </div>
    </div>
    <div class="field">
      <label for="linkModalUrl">URL</label>
      <input type="text" id="linkModalUrl" placeholder="https://..." aria-invalid={urlRefused} aria-describedby={(urlRefused || (gameCount > 0)) ? 'linkModalUrlNote' : undefined}
        bind:this={urlInput} disabled={gameCount > 0} bind:value={form.url} />
      {#if gameCount > 0}
        <p id="linkModalUrlNote" class="sub">Per-game links are in use. Clear them to edit this URL.</p>
      {:else if urlRefused}
        <p id="linkModalUrlNote" class="rem-error" role="alert">{errors.url}</p>
      {/if}
    </div>
    <div class="field">
      <label for="linkModalFavicon">Favicon URL</label>
      <input type="text" id="linkModalFavicon" placeholder="Leave blank to auto-detect" bind:value={form.favicon} />
    </div>
    <hr class="settings-sep" />
    <details bind:open={gamesOpen}>
      <summary>
        <span class="turn"><Icon glyph="chevron" size="16px" /></span>
        <span class="games-title">Per-game links</span>
        {#if gameCount > 0}
          <span class="games-count" data-testid="game-links-count">{gameCount} {(gameCount === 1) ? 'link' : 'links'}</span>
        {/if}
      </summary>
      <p class="sub">Game links appear in {(form.type === 'pull_tracker') ? 'Current Banners' : 'Game Notes'} on desktop and in the menu on mobile.</p>
      {#if form.type === 'pull_tracker'}
        <p class="sub" data-testid="tracker-games-note">
          A pull tracker gets a Copy and open button in that game's pull history: on the games with their own URL here, or on every game when none has one.
        </p>
      {/if}
      {#each Object.keys(form.gameUrls) as game (game)}
        <label class="game-row"
          ><span>{gameLabel(game)}</span>
          <input type="text" placeholder="https://..." bind:value={form.gameUrls[game]} /></label
        >
      {:else}
        <div class="empty">No games watched yet.</div>
      {/each}
    </details>
  </div>
  {#snippet foot()}
    {#if staged}
      <span class="sub staged-note">Save in Settings to apply.</span>
    {/if}
    <button onclick={onclose}>Cancel</button>
    <button class="primary" disabled={saving} onclick={() => void save()}>{(link === null) ? 'Add link' : 'Save'}</button>
  {/snippet}
</Modal>

<style>
  .field > label,
  .games-title,
  .game-row > span {
    font-size: 14px;
    font-weight: 600;
    color: var(--heading);
  }

  .field-row .name-field {
    flex: 3 1 0;
  }

  .field-row .type-field {
    flex: 2 1 0;
  }

  /* a select ignores the line height that makes the input beside it taller */
  select {
    width: 100%;
    min-height: calc(1.55em + 16px);
  }

  .settings-sep {
    margin-bottom: 8px;
  }

  summary {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 6px 0;
    border-radius: var(--radius);
    cursor: pointer;
    list-style: none;
  }

  summary::-webkit-details-marker {
    display: none;
  }

  summary:focus-visible {
    outline: 2px solid var(--accent-line);
    outline-offset: 1px;
  }

  @media (hover: hover) {
    summary:hover {
      background: var(--panel2);
    }
  }

  .turn {
    display: flex;
    color: var(--dim);
  }

  details[open] .turn {
    transform: rotate(90deg);
  }

  .games-count {
    font-size: 13px;
    color: var(--dim);
  }

  .game-row {
    display: grid;
    grid-template-columns: 160px minmax(0, 1fr);
    align-items: center;
    gap: 4px 12px;
    margin-top: 8px;
  }

  .game-row > span {
    overflow-wrap: anywhere;
  }

  /* takes what the buttons leave and wraps inside it, so the footer never needs a second line of its own */
  .staged-note {
    flex: 1 1 0;
    min-width: 0;
    margin: 0;
    align-self: center;
    line-height: 1.3;
  }

  @media (max-width: 540px) {
    .field-row {
      flex-direction: column;
      gap: 0;
    }

    .field-row .name-field,
    .field-row .type-field {
      flex: none;
    }

    .game-row {
      grid-template-columns: minmax(0, 1fr);
    }
  }
</style>
