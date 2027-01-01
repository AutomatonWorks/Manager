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
  import { RANDOM_COUNT, allPacksLabel, countLabel, sortedPacks } from '../../lib/icons/iconsPaging';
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
  let count = $state('');
  let loading = $state(true);
  let problem = $state('');
  let searchBox: HTMLInputElement | undefined = $state();
  let latest = 0;
  let debounce: ReturnType<typeof setTimeout> | undefined;

  const packList = $derived(sortedPacks(packs));

  function listIcons(): Promise<string[]> {
    if (query) {
      return searchIcons(query, pack);
    }
    return pack ? packIconsCached(pack) : randomIcons(Object.keys(packs), RANDOM_COUNT);
  }

  async function fetchList(): Promise<string[]> {
    if (Object.keys(packs).length === 0) {
      packs = await fetchIconPacks();
    }
    if (Object.keys(packs).length === 0) {
      forgetIconSvgs();
      throw new Error('the manager is still downloading the icon library.');
    }
    return listIcons();
  }

  // one entry point for every way the list changes; a newer request makes an older answer irrelevant
  async function load(): Promise<void> {
    const mine = ++latest;
    loading = true;
    problem = '';
    try {
      const names = await fetchList();
      if (mine === latest) {
        icons = names;
        count = countLabel(names.length, query ? 'result' : 'icon');
        loading = false;
      }
    } catch (error) {
      if (mine === latest) {
        icons = [];
        count = '';
        problem = (error instanceof TypeError) ? "Couldn't reach the manager." : `Couldn't load icons: ${errorText(error)}`;
        loading = false;
      }
    }
  }

  onMount(() => {
    void load();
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

  function resetQuery(): void {
    clearTimeout(debounce);
    query = '';
    if (searchBox) {
      searchBox.value = '';
    }
  }

  // re-roll: drops any pack or query filter so there is a fresh random spread to land on
  function shuffle(): void {
    resetQuery();
    pack = '';
    void load();
  }

  function clearSearch(): void {
    resetQuery();
    searchBox?.focus();
    void load();
  }

  // the Retry button goes away with the error, so focus has to move or it would leave the modal
  function retry(): void {
    searchBox?.focus();
    void load();
  }
</script>

<Modal id="iconModal" titleId="iconModalTitle" {onclose}>
  {#snippet head()}
    <h2 id="iconModalTitle">Choose an icon</h2>
    <span class="spacer"></span>
    <span class="icon-count" role="status">{loading ? 'Loading...' : count}</span>
    <button type="button" class="icon quiet" aria-label="Close" onclick={onclose}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <div class="icon-toolbar">
      <input type="text" bind:this={searchBox} aria-label="Search icons" placeholder="Search icons" oninput={onSearchInput}>
      <select title="Browse a single icon pack" value={pack} onchange={onPackChange}>
        <option value="">{allPacksLabel(query)}</option>
        {#if pack && !(pack in packs)}<option value={pack}>{pack}</option>{/if}
        {#each packList as [prefix, info] (prefix)}
          <option value={prefix}>{info.name ?? prefix} ({info.total ?? 0})</option>
        {/each}
      </select>
      <button type="button" title="Show a different random selection" onclick={shuffle}>Shuffle</button>
    </div>
    {#if problem}
      <div class="icon-message" role="alert">
        <span class="icon-problem">{problem}</span>
        <button type="button" onclick={retry}>Retry</button>
      </div>
    {:else if (icons.length === 0) && !loading}
      <div class="icon-message">
        {#if query}
          <span>No matches</span>
          <button type="button" onclick={clearSearch}>Clear search</button>
        {:else}
          <span>No icons in this pack</span>
        {/if}
      </div>
    {/if}
    <IconGrid {icons} {selected} {onpick} />
  </div>
  {#snippet foot()}
    <button type="button" onclick={() => onpick(fallbackIcon)}>
      {fallbackIcon ? 'Reset to default' : 'No icon'}
    </button>
    <span class="spacer"></span>
    <button type="button" onclick={onclose}>Cancel</button>
  {/snippet}
</Modal>
