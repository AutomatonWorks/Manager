<script lang="ts">
  /* The player's one sound button. A run the manager starts plays its game muted on the PC (agent.RunMute); on, the
     button unmutes the game there and plays the stream's sound here, and off mutes both again. The stream carries
     everything the PC plays, so the game is only heard here while it is unmuted there. The <video> starts muted, the
     only way a browser autoplays it. Closing the player with the sound on mutes the game again. The game's state is
     read again every few seconds: the mute hotkey on the PC can change it too. With no game making sound (closed,
     or not played a sound yet), the button only plays the stream's sound here. */
  import { onMount, untrack } from 'svelte';
  import { errorText } from '../../lib/api';
  import { gameMuted } from '../../lib/video/gameAudio';
  import type { VideoTarget } from '../../lib/video/session';

  interface Props {
    video: HTMLVideoElement | undefined;
    /** the stream has the PC's sound (a client from before it sends only the picture) */
    hasAudio: boolean;
    target: VideoTarget;
    /** why the sound could not change, '' on a new press */
    onproblem: (text: string) => void;
  }

  let { video, hasAudio, target, onproblem }: Props = $props();

  const MUTE_POLL_MS = 5000;

  let soundOn = $state(false);
  let switching = $state(false);
  // the game is (or is being) unmuted from here, even when the sound then fails to play: closing must mute it again
  let unmutedHere = false;
  let closed = false;

  function hearHere(on: boolean): void {
    if ((video === undefined) || closed) {
      return;
    }
    const element = video;
    element.muted = !on;
    element.play().catch(() => {
      // closing the player interrupts play() too, and has already muted the game
      if (closed) {
        return;
      }
      // a browser that still refuses unmuted playback keeps the picture going, silent
      element.muted = true;
      soundOn = false;
      if (on) {
        void setGameMuted(true).catch(() => {});
      }
      void element.play().catch(() => {});
    });
  }

  // a reconnect (a new FPS or Quality, Reconnect) brings a new sound track: it plays as the button says
  $effect(() => {
    if (hasAudio) {
      hearHere(untrack(() => soundOn));
    }
  });

  async function setGameMuted(mute: boolean): Promise<void> {
    unmutedHere = unmutedHere || !mute;
    await gameMuted(target.clientId, target.automaton, mute);
    unmutedHere = !mute;
  }

  async function toggle(): Promise<void> {
    const on = !soundOn;
    switching = true;
    onproblem('');
    try {
      await setGameMuted(!on);
      soundOn = on;
      hearHere(on);
    } catch (error) {
      unmutedHere = !on;
      onproblem(`Couldn't change the game's sound: ${errorText(error)}`);
    } finally {
      switching = false;
    }
  }

  // muted on the PC (its hotkey, a new game process of the run): nothing to hear here any more
  async function followPc(): Promise<void> {
    if (!soundOn || switching) {
      return;
    }
    try {
      if ((await gameMuted(target.clientId, target.automaton)) === true) {
        soundOn = false;
        unmutedHere = false;
        hearHere(false);
      }
    } catch {
      // the next read tries again
    }
  }

  onMount(() => {
    const timer = setInterval(() => void followPc(), MUTE_POLL_MS);
    return () => {
      closed = true;
      clearInterval(timer);
      if (unmutedHere) {
        void setGameMuted(true).catch(() => {});
      }
    };
  });
</script>

{#if hasAudio}
  <button
    class="vbtn"
    class:on={soundOn}
    id="videoSound"
    title={soundOn ? 'Sound on: mute the game here and on the PC' : 'Sound off: unmute the game and hear it here'}
    aria-label="Game sound"
    aria-pressed={soundOn}
    disabled={switching}
    onclick={() => void toggle()}
  >
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"
      ><path d="M11 5 6 9H2v6h4l5 4z" />{#if soundOn}<path d="M15.5 8.5a5 5 0 0 1 0 7M19 5a10 10 0 0 1 0 14" />{:else}<path
          d="m22 9-6 6M16 9l6 6"
        />{/if}</svg
    >
  </button>
{/if}
