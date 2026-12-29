<script lang="ts">
  /* A button that copies, and says "Copied" on itself once it has. */
  import AnswerButton from './AnswerButton.svelte';

  interface Props {
    label: string;
    /** resolves true once the text is on the clipboard */
    oncopy: () => Promise<boolean>;
  }

  let { label, oncopy }: Props = $props();
</script>

<AnswerButton {label} answer="Copied" glyph="copy" primary onpress={oncopy} />
