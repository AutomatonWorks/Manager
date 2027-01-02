<script lang="ts">
  /* One game's banners, running or next (Ultra's bannerCard): the version, a countdown coloured by the game's banner
     thresholds, then the 5-star and 4-star characters, the 5-star weapons and a special banner with its own
     countdown. Only running banners show timers. One rank per line (gold 5-star, purple 4-star),
     names split by "|". A game between versions keeps its card, with a placeholder, so the row does not go lopsided. "Export pull history" runs on the PC that plays
     the game (lib/gachaExport); the game's pull trackers sit beside the version, except on a phone,
     where they stay in the drawer. */
  import { MediaQuery } from 'svelte/reactivity';
  import GameLinkIcons from '../../links/GameLinkIcons.svelte';
  import { bannerRank, bannerTimer, bannerVersion, LIMITED_BANNER_NAME } from '../../../lib/calendar/banners/calendarBanners';
  import type { GameBanners } from '../../../lib/calendar/calendarTypes';
  import { GACHA_TERM, exportGacha } from '../../../lib/gacha/gachaExport.svelte';
  import { clock } from '../../../lib/dashboard/live.svelte';
  import { bannerLinksFor } from '../../../lib/links/linkDisplay';
  import { headerLinks } from '../../../lib/links/links.svelte';
  import { PHONE } from '../../../lib/mobile/phoneNav.svelte';

  interface Props {
    game: string;
    label: string;
    banners: GameBanners | null;
  }

  let { game, label, banners }: Props = $props();
  let upcoming = $state(false);

  const phone = new MediaQuery(PHONE);
  const trackers = $derived(phone.current ? [] : bannerLinksFor(headerLinks.links, game));
  const shown = $derived(upcoming ? (banners?.next ?? null) : banners);
  const version = $derived(bannerVersion(shown?.version ?? ''));
  const timer = $derived((banners === null) || upcoming ? null : bannerTimer(banners.endTime, banners.redH, banners.amberH, clock.now));
  const special = $derived(upcoming ? null : (banners?.special ?? null));
  const specialTimer = $derived((special !== null) && (banners !== null) ? bannerTimer(special.endTime, banners.redH, banners.amberH, clock.now) : null);
  const featured = $derived(
    (shown !== null) &&
      ((shown.characters.five.length > 0) || (shown.characters.four.length > 0) || (shown.weapons.five.length > 0) || (special !== null)),
  );
</script>

{#snippet bannerRow(listed: string[], tier: 4 | 5)}
  {@const rank = bannerRank(game, tier)}
  <div class="banner-row tier-{tier}">
    <span class="banner-rank" role="img" aria-label={rank.label}
      >{rank.text}{#if rank.star}<svg viewBox="0 0 24 24" aria-hidden="true"
          ><path d="M12 2l3 6.5 7 .8-5.2 4.8 1.4 7L12 17.6 5.8 21.1l1.4-7L2 9.3l7-.8z" /></svg
        >{/if}</span
    >
    <div class="banner-names">
      {#each listed as name, index (index)}
        <span class="banner-item">
          <span class="banner-name">{name}</span>
          {#if index < (listed.length - 1)}<span class="banner-sep">|</span>{/if}
        </span>
      {/each}
    </div>
  </div>
{/snippet}

<div class="card banner-card" data-testid="banner-card">
  <h3>
    <span class="banner-title">
      {label}
      {#if version !== ''}<span class="banner-ver">{version}</span>{/if}
    </span>
    {#if trackers.length > 0}
      <span class="banner-links" data-testid="banner-links"><GameLinkIcons entries={trackers} /></span>
    {/if}
    <span class="banner-actions">
      {#if GACHA_TERM[game]}
        <button
          class="quiet"
          title="Export your {GACHA_TERM[game]} history through stardb.gg (runs on the client PC)"
          onclick={() => void exportGacha(game, label)}>Export pull history</button
        >
      {/if}
      <button
        class="quiet banner-toggle"
        aria-label="{upcoming ? 'Show current' : 'Show next'} banners for {label}"
        onclick={() => (upcoming = !upcoming)}>{upcoming ? 'Show current' : 'Show next'}</button
      >
    </span>
  </h3>
  {#if (shown === null) || !featured}
    <div class="banner-empty">{upcoming ? 'No banners announced yet' : 'No limited banners available'}</div>
  {:else}
    <div class="note-body">
      {#if (timer !== null) || upcoming}
        <div class="cal-section">
          {LIMITED_BANNER_NAME[game] ?? 'Limited banners'}
          {#if timer !== null}<span class="banner-timer {timer.level}">{timer.text}</span>{/if}
        </div>
      {/if}
      {#if (shown.characters.five.length > 0) || (shown.characters.four.length > 0)}
        <div class="cal-section">Characters</div>
        {#if shown.characters.five.length > 0}{@render bannerRow(shown.characters.five, 5)}{/if}
        {#if shown.characters.four.length > 0}{@render bannerRow(shown.characters.four, 4)}{/if}
      {/if}
      {#if shown.weapons.five.length > 0}
        <div class="cal-section">Weapons</div>
        {@render bannerRow(shown.weapons.five, 5)}
      {/if}
      {#if special !== null}
        <div class="cal-section">
          {special.name || 'Special'}
          {#if specialTimer !== null}<span class="banner-timer {specialTimer.level}">{specialTimer.text}</span>{/if}
        </div>
        {#if special.characters.length > 0}{@render bannerRow(special.characters, 5)}{/if}
        {#if special.weapons.length > 0}{@render bannerRow(special.weapons, 5)}{/if}
      {/if}
    </div>
  {/if}
</div>
