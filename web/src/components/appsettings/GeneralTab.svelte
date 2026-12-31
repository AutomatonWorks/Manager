<script lang="ts" module>
  export interface GeneralDraft {
    /** the notes refresh interval; null when the route did not answer, and then it is not saved */
    notesMinutes: number | null;
    pollHours: number;
    backupAuto: boolean;
    backupIntervalHours: number;
    backupKeep: number;
    /** the run timeouts in minutes, as typed: checked on Save */
    launchMinutes: string;
    stallMinutes: string;
  }
</script>

<script lang="ts">
  /* Settings > General (Ultra's General tab): the refresh intervals, the run timeouts (the old desktop window's
     Timeouts dialog) and the backups.
     The fields edit the draft the modal's Save sends; Back up now, Restore and Clear data act at once, as in Ultra. */
  import BackupActions from './backups/BackupActions.svelte';
  import HelpTip from '../controls/HelpTip.svelte';
  import NumberStepper from '../settings/NumberStepper.svelte';
  import {
    clampWhole,
    MAX_BACKUP_HOURS,
    MAX_KEEP,
    MAX_POLL_HOURS,
    MIN_BACKUP_HOURS,
    MIN_KEEP,
    MIN_POLL_HOURS,
  } from '../../lib/settings/backupsApi';
  import { MIN_NOTES_MINUTES } from '../../lib/notes/notesApi';

  const MAX_TIMEOUT_MINUTES = 1440;

  let { draft = $bindable() }: { draft: GeneralDraft } = $props();

  function setNotesMinutes(value: number | string): void {
    draft.notesMinutes = clampWhole(value, MIN_NOTES_MINUTES, Number.MAX_SAFE_INTEGER, draft.notesMinutes ?? MIN_NOTES_MINUTES);
  }

  function setPollHours(value: number | string): void {
    draft.pollHours = clampWhole(value, MIN_POLL_HOURS, MAX_POLL_HOURS, draft.pollHours);
  }

  function setBackupInterval(value: number | string): void {
    draft.backupIntervalHours = clampWhole(value, MIN_BACKUP_HOURS, MAX_BACKUP_HOURS, draft.backupIntervalHours);
  }

  function setKeep(value: number | string): void {
    draft.backupKeep = clampWhole(value, MIN_KEEP, MAX_KEEP, draft.backupKeep);
  }
</script>

<div class="general-tab">
  <section aria-labelledby="refreshHeading">
    <h3 id="refreshHeading">Refresh intervals</h3>
    <div class="settings-row">
      <div>Game notes (HoYoLAB)</div>
      <NumberStepper
        id="pollIntervalInput"
        label="Game notes (HoYoLAB)"
        value={draft.notesMinutes ?? ''}
        min={MIN_NOTES_MINUTES}
        max={null}
        unit="min"
        disabled={false}
        onchange={setNotesMinutes}
      />
    </div>
    <div class="settings-row">
      <div>Event calendar</div>
      <NumberStepper
        id="calIntervalInput"
        label="Event calendar"
        value={draft.pollHours}
        min={MIN_POLL_HOURS}
        max={MAX_POLL_HOURS}
        unit="h"
        disabled={false}
        onchange={setPollHours}
      />
    </div>
  </section>
  <section aria-labelledby="limitsHeading">
    <h3 id="limitsHeading">Run limits</h3>
    <p>Reaching either limit closes the game and the macro, and the queue continues. 0 disables that limit.</p>
    <div class="settings-row">
      <div class="with-help">
        Max run time
        <HelpTip subject="Max run time" text="Maximum total duration of a run" />
      </div>
      <NumberStepper
        id="launchTimeoutInput"
        label="Max run time (min)"
        value={draft.launchMinutes}
        min={0}
        max={MAX_TIMEOUT_MINUTES}
        unit="min"
        disabled={false}
        onchange={(value) => (draft.launchMinutes = String(value))}
      />
    </div>
    <div class="settings-row">
      <div class="with-help">
        Stall timeout
        <HelpTip subject="Stall timeout" text="Time allowed without log activity. Any new activity resets the timer." />
      </div>
      <NumberStepper
        id="stallTimeoutInput"
        label="Stall timeout (min)"
        value={draft.stallMinutes}
        min={0}
        max={MAX_TIMEOUT_MINUTES}
        unit="min"
        disabled={false}
        onchange={(value) => (draft.stallMinutes = String(value))}
      />
    </div>
  </section>
  <section aria-labelledby="backupsHeading">
    <h3 id="backupsHeading">Backups</h3>
    <p>Calendar, links, games and settings</p>
    <div class="settings-row">
      <div>Automatic backups</div>
      <label class="switch"><input type="checkbox" id="backupAuto" aria-label="Automatic backups" bind:checked={draft.backupAuto} /><span class="track"></span></label>
    </div>
    <div class="settings-row" class:off={!draft.backupAuto}>
      <div>Back up every</div>
      <NumberStepper
        id="backupIntervalInput"
        label="Back up every"
        value={draft.backupIntervalHours}
        min={MIN_BACKUP_HOURS}
        max={MAX_BACKUP_HOURS}
        unit="h"
        disabled={!draft.backupAuto}
        onchange={setBackupInterval}
      />
    </div>
    <div class="settings-row" class:off={!draft.backupAuto}>
      <div>Keep automatic backups</div>
      <NumberStepper
        id="backupKeepInput"
        label="Keep automatic backups"
        value={draft.backupKeep}
        min={MIN_KEEP}
        max={MAX_KEEP}
        unit="files"
        disabled={!draft.backupAuto}
        onchange={setKeep}
      />
    </div>
  </section>
</div>
<BackupActions />

<style>
  /* one box width for every unit, so "h" and "files" line up with "min" */
  .general-tab {
    --num-value-width: 84px;
  }

  section + section {
    margin-top: 4px;
    padding-top: 14px;
    border-top: 2px solid var(--line2);
  }

  h3 {
    margin: 0;
    line-height: 1.3;
  }

  p {
    margin: 2px 0 0;
    font-size: 13px;
    color: var(--dim);
  }

  .with-help {
    position: relative;
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .off > :first-child,
  .off :global(.num-unit) {
    opacity: 0.45;
  }

  /* these labels are short enough to keep their stepper beside them on a phone */
  @media (max-width: 640px) {
    .general-tab .settings-row {
      flex-direction: row;
      align-items: center;
      gap: 12px;
    }

    .general-tab .settings-row > :global(:last-child) {
      align-self: center;
    }
  }
</style>
