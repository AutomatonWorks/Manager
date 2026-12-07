<script lang="ts">
  /* The player's two sound buttons. Headphones: the stream's sound on this device (the <video> starts muted, the
     only way a browser autoplays it; remembered per device, like FPS and Bitrate). Speaker: the game's mute in the
     PC's volume mixer, the automaton's mute hotkey from afar; shown while the game has an entry there, read again every
     few seconds since the hotkey can change it on the PC too. The stream carries everything the PC plays, so a muted
     game is silent here as well. */
  import { onMount, untrack } from 'svelte';
  import { toast } from '../../lib/dialogs.svelte';
  import { errorText } from '../../lib/api';
  import { storageGet, storageSet } from '../../lib/storage';
  import { gameMuted } from '../../lib/video/gameAudio';
  import { SOUND_KEY } from '../../lib/video/quality';
  import type { VideoTarget } from '../../lib/video/session';

  interface Props {
    video: HTMLVideoElement | undefined;
    /** the stream has the PC's sound (a client from before it sends only the picture) */
    hasAudio: boolean;
    target: VideoTarget;
  }

  let { video, hasAudio, target }: Props = $props();

  const MUTE_POLL_MS = 5000;

  let soundOn = $state(storageGet(SOUND_KEY) === '1');
  let muted = $state<boolean | null>(null);
  let switching = $state(false);

  // the sound arriving (a new connection included) takes the saved choice; a browser that still refuses to play
  // it unmuted gets the picture muted, and the button says so
  $effect(() => {
    if ((video === undefined) || !hasAudio) {
      return;
    }
    const element = video;
    element.muted = !untrack(() => soundOn);
    element.play().catch(() => {
      element.muted = true;
      soundOn = false;
      void element.play().catch(() => {});
    });
  });

  function toggleSound(): void {
    soundOn = !soundOn;
    storageSet(SOUND_KEY, soundOn ? '1' : '0');
    if (video !== undefined) {
      video.muted = !soundOn;
      void video.play().catch(() => {});
    }
  }

  async function readMute(): Promise<void> {
    if (!target.automaton || switching) {
      return;
    }
    try {
      muted = await gameMuted(target.clientId, target.automaton);
    } catch {
      muted = null;
    }
  }

  async function toggleMute(): Promise<void> {
    if (muted === null) {
      return;
    }
    switching = true;
    try {
      muted = await gameMuted(target.clientId, target.automaton, !muted);
    } catch (error) {
      toast(`could not change the game's sound: ${errorText(error)}`);
    } finally {
      switching = false;
    }
  }

  onMount(() => {
    void readMute();
    const timer = setInterval(() => void readMute(), MUTE_POLL_MS);
    return () => clearInterval(timer);
  });
</script>

{#if muted !== null}
  <button
    class="vbtn"
    class:muted
    id="videoGameMute"
    title={muted ? 'The game is muted on the PC: unmute it' : 'Mute the game on the PC'}
    aria-label={muted ? 'Unmute the game on the PC' : 'Mute the game on the PC'}
    disabled={switching}
    onclick={() => void toggleMute()}
  >
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"
      ><path d="M11 5 6 9H2v6h4l5 4z" />{#if muted}<path d="m22 9-6 6M16 9l6 6" />{:else}<path
          d="M15.5 8.5a5 5 0 0 1 0 7M19 5a10 10 0 0 1 0 14"
        />{/if}</svg
    >
  </button>
{/if}
{#if hasAudio}
  <button
    class="vbtn"
    class:on={soundOn}
    id="videoSound"
    title={soundOn ? 'Sound on this device: on' : 'Sound on this device: off'}
    aria-label="Sound on this device"
    aria-pressed={soundOn}
    onclick={toggleSound}
  >
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"
      ><path d="M3 18v-6a9 9 0 0 1 18 0v6" /><path
        d="M21 19a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3zM3 19a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2H3z"
      />{#if !soundOn}<path d="M3 3l18 18" />{/if}</svg
    >
  </button>
{/if}
