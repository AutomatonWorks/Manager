<script lang="ts">
  /* The custom links strip in the header (Ultra's #hdrLinks): one icon per link, in Settings' order. A link with
     per-game URLs opens a menu (its general URL as "Home", then a row per game); the dashed "+" tile, always last,
     adds a link straight away. `generalOnly` is the header's wide-screen form: only links with a general URL, each
     opening it directly; their per-game pages are on the game notes and banner cards. The phone drawer shows everything. */
  import { calendar } from '../../lib/calendar/calendar.svelte';
  import { generalLinks, iconSrc, linkGameEntries } from '../../lib/links/linkDisplay';
  import { headerLinks } from '../../lib/links/links.svelte';

  let { onadd, generalOnly = false }: { onadd: () => void; generalOnly?: boolean } = $props();

  // a second, so a diagonal move from the icon down into its menu arrives before the fade starts
  const CLOSE_DELAY_MS = 1000;

  let openId = $state<string | null>(null);
  let closeTimer: ReturnType<typeof setTimeout> | undefined;
  const games = $derived(calendar.payload?.games ?? []);
  const shown = $derived(generalOnly ? generalLinks(headerLinks.links) : headerLinks.links);

  function gameLabel(key: string): string {
    return games.find((game) => game.key === key)?.label ?? key;
  }

  function openMenu(id: string): void {
    clearTimeout(closeTimer);
    openId = id;
  }

  function scheduleClose(id: string): void {
    clearTimeout(closeTimer);
    closeTimer = setTimeout(() => {
      if (openId === id) {
        openId = null;
      }
    }, CLOSE_DELAY_MS);
  }

  // hover opens and closes for a mouse only: a tap fires a pointerenter right before its click, which would open the
  // menu and let the click's toggle shut it again
  function onEnter(event: PointerEvent, id: string): void {
    if (event.pointerType === 'mouse') {
      openMenu(id);
    }
  }

  function onLeave(event: PointerEvent, id: string): void {
    if (event.pointerType === 'mouse') {
      scheduleClose(id);
    }
  }

  // touch has no hover, so the click toggle is the only way there
  function toggleMenu(event: MouseEvent, id: string): void {
    event.stopPropagation();
    if (openId === id) {
      clearTimeout(closeTimer);
      openId = null;
    } else {
      openMenu(id);
    }
  }

  function onDocumentClick(event: MouseEvent): void {
    if (!(event.target instanceof Element) || (event.target.closest('.hdr-link-group') === null)) {
      openId = null;
    }
  }
</script>

<svelte:document onclick={onDocumentClick} />

<div class="hdr-links" class:no-restyle={!headerLinks.style.restyle} style:--hdr-link-icon-size={`${headerLinks.style.size}px`} data-testid="header-links">
  {#each shown as link (link.id)}
    {@const entries = generalOnly ? [] : linkGameEntries(link, games.map((game) => game.key))}
    {#if !entries.length}
      <a class="hdr-link" href={link.url} target="_blank" rel="noopener" title={link.name} aria-label={link.name}
        ><img src={iconSrc(link) || undefined} alt="" referrerpolicy="no-referrer" /></a
      >
    {:else}
      <div class="hdr-link-group" class:open={openId === link.id} role="group" onpointerenter={(event) => onEnter(event, link.id)} onpointerleave={(event) => onLeave(event, link.id)}>
        <button class="hdr-link" title={link.name} aria-label={link.name} aria-expanded={openId === link.id} onclick={(event) => toggleMenu(event, link.id)}
          ><img src={iconSrc(link) || undefined} alt="" referrerpolicy="no-referrer" /></button
        >
        <div class="hdr-link-menu">
          <div class="hdr-link-menu-title">{link.name}</div>
          {#if link.url}
            <a class="hdr-link-menu-item" href={link.url} target="_blank" rel="noopener">Home</a>
          {/if}
          {#each entries as [game, url] (game)}
            <a class="hdr-link-menu-item" href={url} target="_blank" rel="noopener">{gameLabel(game)}</a>
          {/each}
        </div>
      </div>
    {/if}
  {/each}
  <button class="hdr-link hdr-link-add" title="Add a link" aria-label="Add a link" onclick={onadd}>
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14" /></svg>
  </button>
</div>
