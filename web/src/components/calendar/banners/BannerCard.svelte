<script lang="ts">
  /* One game's current banners (Ultra's bannerCard): the version, a countdown coloured by the game's banner
     thresholds, then the 5-star and 4-star characters, the 5-star weapons and a special banner with its own
     countdown. One ball per line (gold 5-star, purple 4-star), names split by "|". A game between versions keeps
     its card, with a placeholder, so the row does not go lopsided. "Export pull history" runs on the PC that plays
     the game (lib/gachaExport). */
  import { bannerTimer, LIMITED_BANNER_NAME } from '../../../lib/calendar/banners/calendarBanners';
  import type { BannerCharacter, GameBanners } from '../../../lib/calendar/calendarTypes';
  import { GACHA_TERM, exportGacha } from '../../../lib/gacha/gachaExport.svelte';
  import { clock } from '../../../lib/dashboard/live.svelte';

  interface Props {
    game: string;
    label: string;
    banners: GameBanners | null;
  }

  let { game, label, banners }: Props = $props();

  const timer = $derived(banners === null ? null : bannerTimer(banners.endTime, banners.redH, banners.amberH, clock.now));
  const specialTimer = $derived(
    banners?.special ? bannerTimer(banners.special.endTime, banners.redH, banners.amberH, clock.now) : null,
  );

  function names(items: (BannerCharacter | string)[]): string[] {
    return items.map((item) => (typeof item === 'string' ? item : item.name));
  }
</script>

{#snippet bannerRow(items: (BannerCharacter | string)[], tier: number)}
  <div class="banner-row tier-{tier}">
    <span class="ball"></span>
    {#each names(items) as name, index (index)}
      {#if index > 0}<span class="banner-sep">|</span>{/if}
      <span class="banner-name">{name}</span>
    {/each}
  </div>
{/snippet}

<div class="card banner-card" data-testid="banner-card">
  <h3>
    {label}
    <span class="banner-ver">Banners{banners?.version ? ` ${banners.version}` : ''}</span>
    {#if GACHA_TERM[game]}
      <button
        class="quiet banner-export"
        title="Export your {GACHA_TERM[game]} history through stardb.gg (runs on the client PC)"
        onclick={() => void exportGacha(game, label)}>Export pull history</button
      >
    {/if}
  </h3>
  {#if banners === null}
    <div class="banner-empty">No limited banners available</div>
  {:else}
    <div class="note-body">
      {#if timer !== null}
        <div class="cal-section">
          {LIMITED_BANNER_NAME[game] ?? 'Limited banners'}
          <span class="banner-timer {timer.level}">{timer.text}</span>
        </div>
      {/if}
      {#if (banners.characters.five.length > 0) || (banners.characters.four.length > 0)}
        <div class="cal-section">Characters</div>
        {#if banners.characters.five.length > 0}{@render bannerRow(banners.characters.five, 5)}{/if}
        {#if banners.characters.four.length > 0}{@render bannerRow(banners.characters.four, 4)}{/if}
      {/if}
      {#if banners.weapons.five.length > 0}
        <div class="cal-section">Weapons</div>
        {@render bannerRow(banners.weapons.five, 5)}
      {/if}
      {#if banners.special !== null}
        <div class="cal-section">
          {banners.special.name || 'Special'}
          {#if specialTimer !== null}<span class="banner-timer {specialTimer.level}">{specialTimer.text}</span>{/if}
        </div>
        {#if banners.special.characters.length > 0}{@render bannerRow(banners.special.characters, 5)}{/if}
        {#if banners.special.weapons.length > 0}{@render bannerRow(banners.special.weapons, 5)}{/if}
      {/if}
    </div>
  {/if}
</div>
