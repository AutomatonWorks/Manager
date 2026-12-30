<script lang="ts" generics="Type extends PickerType, Reading, Query, Preview">
  /* The stage modal every game with stage macros uses: a stage type, one of its stages, then the picture, the account
     of a preset run, the game's own inputs and the preview. The state is the StagePicker's. */
  import type { Snippet } from 'svelte';
  import Modal from '../modal/Modal.svelte';
  import StageAlerts from './StageAlerts.svelte';
  import StageLists from './StageLists.svelte';
  import { confirmLabel, type PrefillNote } from '../../lib/stages/stageModal';
  import type { PickerType, StagePicker } from '../../lib/stages/stagePicker.svelte';

  interface Props {
    picker: StagePicker<Type, Reading, Query, Preview>;
    /** whose stage pictures (GET /api/{game}/stage-image/{key}) */
    game: 'zzz' | 'hsr';
    /** what a preset run spends: "battery", "Trailblaze Power" */
    energy: string;
    view: { lines: { label: string; value: string; title?: string }[]; note: string; insufficient: boolean; blocked?: boolean };
    /** a word on the reading, under the inputs of a macro */
    note: PrefillNote | null;
    /** another message for the bottom of the pane, '' for none */
    message?: string;
    onselecttype?: (id: number) => void;
    inputs: Snippet;
    /** buttons between Cancel and the confirm button */
    buttons?: Snippet;
  }

  let { picker, game, energy, view, note, message = '', onselecttype = (id) => picker.selectType(id), inputs, buttons }: Props = $props();

  const image = $derived(picker.stage?.image ?? '');
  const { hostname, launchAccount, queue, target } = $derived(picker.props);
  const accounts = $derived(launchAccount ? picker.accounts.filter((item) => item.id === launchAccount) : picker.accounts);
</script>

<Modal id="stageSelectModal" titleId="stageModalTitle" onclose={() => picker.close()}>
  {#snippet head()}
    <h2 id="stageModalTitle">{target.label}: {picker.automaton} @ {hostname}</h2>
    <span class="spacer"></span>
    <button class="icon quiet" aria-label="Close" onclick={() => picker.close()}>&times;</button>
  {/snippet}
  <div class="modal-body">
    <div class="zzz-cols">
      <StageLists
        types={picker.types}
        typeId={picker.typeId}
        stageId={picker.stageId}
        loading={picker.loading}
        {onselecttype}
        onselectstage={(id) => (picker.stageId = id)}
      />
      <div class="zzz-col zzz-col-preview">
        {#if image !== ''}
          <div class="zzz-img-wrap"><img src={`/api/${game}/stage-image/${encodeURIComponent(image)}`} alt="" /></div>
        {/if}
        {#if picker.preset && !picker.loading && (accounts.length > 1)}
          <div class="zzz-field">
            <label for="stageAccount">Account</label>
            <select id="stageAccount" value={picker.account} onchange={(event) => void picker.chooseAccount(event.currentTarget.value)}>
              {#each accounts as option (option.id)}
                <option value={option.id}>{option.name}</option>
              {/each}
            </select>
          </div>
        {/if}
        <div class="zzz-inline">{@render inputs()}</div>
        {#if picker.preset}
          <p class="zzz-prefill-note">Spends all available {energy}.</p>
        {:else if note !== null}
          <p class="zzz-prefill-note" class:stale={note.stale}>{note.text}</p>
        {/if}
        <div class="zzz-preview" aria-live="polite">
          {#each view.lines as line (line.label)}
            <div class="zzz-preview-line" title={line.title}><span>{line.label}</span><span>{line.value}</span></div>
          {/each}
        </div>
        <StageAlerts messages={[picker.problem, view.note, picker.previewError || message]} />
      </div>
    </div>
  </div>
  {#snippet foot()}
    <button class="quiet" onclick={() => picker.close()}>Cancel</button>
    {@render buttons?.()}
    <button class="primary" disabled={!picker.ready || (view.blocked === true)} onclick={() => picker.start()}>
      {queue === undefined ? confirmLabel(view.insufficient) : 'Add to Queue'}
    </button>
  {/snippet}
</Modal>
