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
  import BackupActions from './BackupActions.svelte';
  import {
    clampWhole,
    MAX_BACKUP_HOURS,
    MAX_KEEP,
    MAX_POLL_HOURS,
    MIN_BACKUP_HOURS,
    MIN_KEEP,
    MIN_POLL_HOURS,
  } from '../../lib/backupsApi';
  import { MIN_NOTES_MINUTES } from '../../lib/notesApi';

  let { draft = $bindable() }: { draft: GeneralDraft } = $props();

  function setNotesMinutes(input: HTMLInputElement): void {
    draft.notesMinutes = clampWhole(input.value, MIN_NOTES_MINUTES, Number.MAX_SAFE_INTEGER, MIN_NOTES_MINUTES);
    input.value = String(draft.notesMinutes);
  }

  function setPollHours(input: HTMLInputElement): void {
    draft.pollHours = clampWhole(input.value, MIN_POLL_HOURS, MAX_POLL_HOURS, draft.pollHours);
    input.value = String(draft.pollHours);
  }

  function setBackupInterval(input: HTMLInputElement): void {
    draft.backupIntervalHours = clampWhole(input.value, MIN_BACKUP_HOURS, MAX_BACKUP_HOURS, draft.backupIntervalHours);
    input.value = String(draft.backupIntervalHours);
  }

  function setKeep(input: HTMLInputElement): void {
    draft.backupKeep = clampWhole(input.value, MIN_KEEP, MAX_KEEP, draft.backupKeep);
    input.value = String(draft.backupKeep);
  }
</script>

<div class="settings-row">
  <div>
    <div>Game notes refresh interval</div>
    <div class="desc">How often the manager re-polls HoYoLAB for notes.</div>
  </div>
  <div class="number-field">
    <input
      id="pollIntervalInput"
      type="number"
      aria-label="Game notes refresh interval"
      min={MIN_NOTES_MINUTES}
      step="1"
      value={draft.notesMinutes ?? ''}
      onchange={(event) => setNotesMinutes(event.currentTarget)}
    />
    <span class="sub">min</span>
  </div>
</div>
<div class="settings-row">
  <div>
    <div>Event calendar refresh interval</div>
    <div class="desc">How often the manager queries the APIs for game events.</div>
  </div>
  <div class="number-field">
    <input
      id="calIntervalInput"
      type="number"
      aria-label="Event calendar refresh interval"
      min={MIN_POLL_HOURS}
      max={MAX_POLL_HOURS}
      step="1"
      value={draft.pollHours}
      onchange={(event) => setPollHours(event.currentTarget)}
    />
    <span class="sub">h</span>
  </div>
</div>
<div class="settings-row">
  <div>
    <div>Run time limit</div>
    <div class="desc">A safeguard for each game in a run. If its macro is still going after this long, the game and the macro are closed and the queue moves on; a step set to sleep still sleeps. 0 turns this off.</div>
  </div>
  <div class="number-field">
    <input
      id="launchTimeoutInput"
      type="number"
      aria-label="Run time limit (min)"
      min="0"
      max="1440"
      step="1"
      value={draft.launchMinutes}
      oninput={(event) => (draft.launchMinutes = event.currentTarget.value)}
    />
    <span class="sub">min</span>
  </div>
</div>
<div class="settings-row">
  <div>
    <div>Stall timeout</div>
    <div class="desc">Same safeguard, for a macro whose log has gone quiet this long. 0 turns this off.</div>
  </div>
  <div class="number-field">
    <input
      id="stallTimeoutInput"
      type="number"
      aria-label="Stall timeout (min)"
      min="0"
      max="1440"
      step="1"
      value={draft.stallMinutes}
      oninput={(event) => (draft.stallMinutes = event.currentTarget.value)}
    />
    <span class="sub">min</span>
  </div>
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
  <div class="number-field">
    <input
      id="backupIntervalInput"
      type="number"
      aria-label="Back up every"
      min={MIN_BACKUP_HOURS}
      max={MAX_BACKUP_HOURS}
      step="1"
      value={draft.backupIntervalHours}
      onchange={(event) => setBackupInterval(event.currentTarget)}
    />
    <span class="sub">h</span>
  </div>
</div>
<div class="settings-row last-row">
  <div><div>Keep</div></div>
  <div class="number-field">
    <input
      id="backupKeepInput"
      type="number"
      aria-label="Keep"
      min={MIN_KEEP}
      max={MAX_KEEP}
      step="1"
      value={draft.backupKeep}
      onchange={(event) => setKeep(event.currentTarget)}
    />
    <span class="sub">files</span>
  </div>
</div>
<BackupActions />

<style>
  .number-field {
    display: flex;
    align-items: center;
    gap: 6px;
  }

  .number-field input {
    width: 70px;
  }

  .last-row {
    border-bottom: none;
  }
</style>
