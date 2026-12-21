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
     The fields edit the draft the modal's Save sends; Back up now, Restore and Clear act at once, as in Ultra. */
  import BackupActions from './backups/BackupActions.svelte';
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
  <div class="settings-row">
    <div>
      <div>Game notes refresh interval</div>
      <div class="desc">How often we poll HoYoLAB for updates.</div>
    </div>
    <NumberStepper
      id="pollIntervalInput"
      label="Game notes refresh interval"
      value={draft.notesMinutes ?? ''}
      min={MIN_NOTES_MINUTES}
      max={null}
      unit="min"
      disabled={false}
      onchange={setNotesMinutes}
    />
  </div>
  <div class="settings-row">
    <div>
      <div>Event calendar refresh interval</div>
      <div class="desc">How often we poll the APIs for new game events.</div>
    </div>
    <NumberStepper
      id="calIntervalInput"
      label="Event calendar refresh interval"
      value={draft.pollHours}
      min={MIN_POLL_HOURS}
      max={MAX_POLL_HOURS}
      unit="h"
      disabled={false}
      onchange={setPollHours}
    />
  </div>
  <div class="settings-row">
    <div>
      <div>Run time limit</div>
      <div class="desc">If a run is still going after this long, the game and the macro are closed and the queue continues. 0 to disable.</div>
    </div>
    <NumberStepper
      id="launchTimeoutInput"
      label="Run time limit (min)"
      value={draft.launchMinutes}
      min={0}
      max={MAX_TIMEOUT_MINUTES}
      unit="min"
      disabled={false}
      onchange={(value) => (draft.launchMinutes = String(value))}
    />
  </div>
  <div class="settings-row">
    <div>
      <div>Stall timeout</div>
      <div class="desc">If a game gets stuck, the game and the macro are closed and the queue continues. 0 to disable.</div>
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
  <hr class="settings-sep" />
  <div class="settings-row">
    <div>
      <div>Backup</div>
      <div class="desc">Backups the calendar, links, games and settings.</div>
    </div>
  </div>
  <div class="settings-row">
    <div><div>Automatic backups</div></div>
    <label class="switch"><input type="checkbox" id="backupAuto" aria-label="Automatic backups" bind:checked={draft.backupAuto} /><span class="track"></span></label>
  </div>
  <div class="settings-row">
    <div><div>Back up every</div></div>
    <NumberStepper
      id="backupIntervalInput"
      label="Back up every"
      value={draft.backupIntervalHours}
      min={MIN_BACKUP_HOURS}
      max={MAX_BACKUP_HOURS}
      unit="h"
      disabled={false}
      onchange={setBackupInterval}
    />
  </div>
  <div class="settings-row">
    <div><div>Keep</div></div>
    <NumberStepper
      id="backupKeepInput"
      label="Keep"
      value={draft.backupKeep}
      min={MIN_KEEP}
      max={MAX_KEEP}
      unit="files"
      disabled={false}
      onchange={setKeep}
    />
  </div>
</div>
<BackupActions />

<style>
  /* one box width for every unit, so "h" and "files" line up with "min" */
  .general-tab {
    --num-value-width: 84px;
  }
</style>
