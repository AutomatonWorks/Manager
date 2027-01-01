<script lang="ts">
  /* One page of the picker's results and the pager under it. Page and page size are its own; a new list sends it
     back to the first page. */
  import './icons.css';
  import Icon from './Icon.svelte';
  import { PAGE_SIZES, clampPage, pageCount, pageSlice } from '../../lib/icons/iconsPaging';

  interface Props {
    /** every stored value to show, already narrowed to the pack */
    icons: string[];
    selected: string;
    onpick: (value: string) => void;
  }

  let { icons, selected, onpick }: Props = $props();

  let pageSize = $state(PAGE_SIZES[0]);
  let requestedPage = $state(0);
  let grid: HTMLDivElement | undefined = $state();

  const pages = $derived(pageCount(icons.length, pageSize));
  const page = $derived(clampPage(requestedPage, icons.length, pageSize));
  const shown = $derived(pageSlice(icons, page, pageSize));

  $effect(() => {
    void icons;
    requestedPage = 0;
  });

  $effect(() => {
    void shown;
    if (grid) {
      grid.scrollTop = 0;
    }
  });

  function onSizeChange(event: Event): void {
    pageSize = parseInt((event.currentTarget as HTMLSelectElement).value, 10);
    requestedPage = 0;
  }
</script>

{#if icons.length > 0}
  <div class="icon-grid" bind:this={grid}>
    {#each shown as name (name)}
      <button type="button" class={name === selected ? 'sel' : ''} title={name} onclick={() => onpick(name)}>
        <Icon value={name} size="1em" />
      </button>
    {/each}
  </div>
{/if}

{#if icons.length > PAGE_SIZES[0]}
  <div class="icon-pager">
    <select title="Icons per page" value={String(pageSize)} onchange={onSizeChange}>
      {#each PAGE_SIZES as size (size)}
        <option value={String(size)}>{size} / page</option>
      {/each}
    </select>
    {#if pages > 1}
      <div class="icon-pager-nav">
        <button type="button" disabled={page <= 0} onclick={() => (requestedPage = page - 1)}>Prev</button>
        <span class="icon-pager-at">{page + 1} / {pages}</span>
        <button type="button" disabled={page >= (pages - 1)} onclick={() => (requestedPage = page + 1)}>Next</button>
      </div>
    {/if}
  </div>
{/if}
