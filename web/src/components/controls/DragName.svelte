<script lang="ts">
  /* A row's name, which drags the row (lib/motion/listDrag.ts). MoveButtons beside it do the same from the keyboard. */
  import { startListDrag } from '../../lib/motion/listDrag';

  interface Props {
    name: string;
    onmove: (from: number, to: number) => void;
  }

  let { name, onmove }: Props = $props();
</script>

<span class="drag-handle" role="presentation" title="Drag to reorder" onpointerdown={(event) => startListDrag(event, event.currentTarget, onmove)}>{name}</span>
