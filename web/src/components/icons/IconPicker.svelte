<script lang="ts">
  /* The icon picker (Ultra's "Choose an icon" modal). It opens on a random spread across every pack, or on the pack
     of the current icon; from then on it lists whatever is searched or browsed. Emoji are a pack like the rest.
     There is deliberately no backdrop-click close: hunting through a grid means a lot of near-misses, and each
     one would throw away the search. */
  import './icons.css';
  import { onMount, untrack } from 'svelte';
  import Modal from '../modal/Modal.svelte';
  import IconGrid from './IconGrid.svelte';
  import { errorText } from '../../lib/api';
  import { fetchIconPacks, searchIcons, type PackMap } from '../../lib/icons/iconsApi';
  import { packIconsCached, randomIcons } from '../../lib/icons/iconsBrowse';
  import { RANDOM_COUNT, allPacksLabel, sortedPacks } from '../../lib/icons/iconsPaging';
  import { forgetIconSvgs } from '../../lib/icons/iconsSvgCache';
  import { cleanIcon, iconPack } from '../../lib/icons/iconsValue';

  interface Props {
    /** the stored value being replaced ("" for none) */
    value?: string;
    /** what a cleared pick really renders as, if anything (a notice always shows one): the clear button then reads
        "Reset to default" and picks this value instead of "" */
    fallback?: string;
    /** the user chose: a stored value ("prefix:name", "emoji:1f600"), or "" for no icon */
    onpick: (value: string) => void;
    /** the user backed out; nothing changed */
    onclose: () => void;
  }

  const SEARCH_DEBOUNCE_MS = 250;

  let { value = '', fallback = '', onpick, onclose }: Props = $props();

  // what the picker was opened on does not change while it is open
  const selected = untrack(() => cleanIcon(value));
  const fallbackIcon = untrack(() => cleanIcon(fallback));

  let packs: PackMap = $state({});
  let pack = $state(iconPack(selected));
  let query = $state('');
  let icons: string[] = $state([]);
  let hint = $state('Loading...');
  let searchBox: HTMLInputElement | undefined = $state();
  let latest = 0;
  let debounce: ReturnType<typeof setTimeout> | undefined;

  const packList = $derived(sortedPacks(packs));

  async function listIcons(): Promise<{ names: string[]; message: string }> {
    if (query) {
      const names = await searchIcons(query, pack);
      return { names, message: names.length ? `${names.length} results` : 'No icons match that.' };
    }
    if (pack) {
      const names = await packIconsCached(pack);
      return { names, message: `${names.length} icons in ${packs[pack]?.name ?? pack}` };
    }
    const names = await randomIcons(Object.keys(packs), RANDOM_COUNT);
    return { names, message: `${names.length} random icons - search, pick a pack, or shuffle again` };
  }

  // one entry point for every way the list changes; a newer request makes an older answer irrelevant
  async function load(): Promise<void> {
    const mine = ++latest;
    hint = 'Loading...';
    try {
      const { names, message } = await listIcons();
      if (mine === latest) {
        icons = names;
        hint = message;
      }
    } catch (error) {
      if (mine === latest) {
        icons = [];
        hint = `Couldn't load icons: ${errorText(error)}`;
      }
    }
  }

  async function loadPacks(): Promise<void> {
    try {
      packs = await fetchIconPacks();
    } catch (error) {
      hint = `Couldn't load icon packs: ${errorText(error)}`;
      return;
    }
    if (Object.keys(packs).length === 0) {
      hint = 'The manager is still downloading the icon library.';
      forgetIconSvgs();
      return;
    }
    await load();
  }

  onMount(() => {
    void loadPacks();
    const focusTimer = setTimeout(() => searchBox?.focus(), 50);
    return () => {
      clearTimeout(focusTimer);
      clearTimeout(debounce);
    };
  });

  function onSearchInput(event: Event): void {
    const text = (event.currentTarget as HTMLInputElement).value.trim();
    clearTimeout(debounce);
    debounce = setTimeout(() => {
      query = text;
      void load();
    }, SEARCH_DEBOUNCE_MS);
  }

  function onPackChange(event: Event): void {
    pack = (event.currentTarget as HTMLSelectElement).value;
    void load();
  }

  // re-roll: drops any pack or query filter so there is a fresh random spread to land on
  function shuffle(): void {
    clearTimeout(debounce);
    pack = '';
    query = '';
    if (searchBox) {
      searchBox.value = '';
    }
    void load();
  }
</script>

<Modal id="iconModal" titleId="iconModalTitle" {onclose}>
  {#snippet head()}
    <h2 id="iconModalTitle">Choose an icon</h2>
    <span class="spacer"></span>
    <button type="button" class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <div class="icon-toolbar">
      <input type="text" bind:this={searchBox} placeholder="Search icons: sword, calendar, gift..." oninput={onSearchInput}>
      <select title="Browse a single icon pack" value={pack} onchange={onPackChange}>
        <option value="">{allPacksLabel(query)}</option>
        {#each packList as [prefix, info] (prefix)}
          <option value={prefix}>{info.name ?? prefix} ({info.total ?? 0})</option>
        {/each}
      </select>
      <button type="button" class="quiet" title="Show a different random selection" onclick={shuffle}>Shuffle</button>
    </div>
    <IconGrid {icons} {selected} {onpick} />
    <p class="sub">{hint}</p>
  </div>
  {#snippet foot()}
    <button type="button" class="quiet" onclick={() => onpick(fallbackIcon)}>
      {fallbackIcon ? 'Reset to default' : 'No icon'}
    </button>
    <button type="button" class="quiet" onclick={onclose}>Cancel</button>
  {/snippet}
</Modal>
