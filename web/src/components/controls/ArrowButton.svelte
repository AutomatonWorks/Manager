<script lang="ts">
  /* The one look of every up / down button. */
  import type { HTMLButtonAttributes } from 'svelte/elements';
  import Icon from '../icons/Icon.svelte';

  interface Props extends HTMLButtonAttributes {
    direction: 'up' | 'down';
  }

  let { direction, ...rest }: Props = $props();
</script>

<button type="button" {...rest}><Icon glyph={(direction === 'up') ? 'chevronUp' : 'chevronDown'} size="16px" /></button>

<style>
  button {
    display: flex;
    align-items: center;
    justify-content: center;
    flex: none;
    width: 36px;
    height: 32px;
    padding: 0;
  }

  @media (max-width: 640px) {
    button {
      width: 38px;
      height: 38px;
    }
  }
</style>
