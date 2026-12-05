<script lang="ts" module>
  export interface GeneralDraft {
    /** the notes refresh interval; null when the route did not answer, and then it is not saved */
    notesMinutes: number | null;
    pollHours: number;
    backupAuto: boolean;
    backupIntervalHours: number;
    backupKeep: number;
    /** the run timeouts in seconds, as typed: the server checks them on Save */
    launchTimeout: string;
    stallTimeout: string;
  }
</script>

<script lang="ts">
  /* Settings > General (Ultra's General tab): the refresh intervals, the run timeouts (the old desktop window's
     Timeouts dialog) and the backups.
     The fields edit the draft the modal's Save sends; Back up now, Restore and Clear act at once, as in Ultra. */
  import BackupActions from './BackupActions.svelte';
  import {
    clampWhole,
    coverageText,
    MAX_BACKUP_HOURS,
    MAX_KEEP,
    MAX_POLL_HOURS,
    MIN_BACKUP_HOURS,
    MIN_KEEP,
    MIN_POLL_HOURS,
  } from '../../lib/backupsApi';
  import { MIN_NOTES_MINUTES } from '../../lib/notesApi';

  let { draft = $bindable() }: { draft: GeneralDraft } = $props();

  // the coverage line follows the inputs as they are typed, before they are clamped on change
  let typedInterval = $state(String(draft.backupIntervalHours));
  let typedKeep = $state(String(draft.backupKeep));
  const coverage = $derived(
    coverageText(clampWhole(typedInterval, MIN_BACKUP_HOURS, MAX_BACKUP_HOURS, MIN_BACKUP_HOURS), clampWhole(typedKeep, MIN_KEEP, MAX_KEEP, MIN_KEEP)),
  );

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
    typedInterval = input.value;
  }

  function setKeep(input: HTMLInputElement): void {
    draft.backupKeep = clampWhole(input.value, MIN_KEEP, MAX_KEEP, draft.backupKeep);
    input.value = String(draft.backupKeep);
    typedKeep = input.value;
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
    <div class="desc">How often the manager re-queries api.ennead.cc for game events.</div>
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
    <div>Max wait per game</div>
    <div class="desc">Counted from launch. If a game doesn't reach its end screen within this many seconds, it's given up on.</div>
  </div>
  <div class="number-field">
    <input
      id="launchTimeoutInput"
      type="number"
      aria-label="Max wait per game (s)"
      min="0"
      step="1"
      value={draft.launchTimeout}
      oninput={(event) => (draft.launchTimeout = event.currentTarget.value)}
    />
    <span class="sub">s</span>
  </div>
</div>
<div class="settings-row">
  <div>
    <div>Stall timeout</div>
    <div class="desc">If a running game's log goes quiet for this long, it's declared stuck: its on_finish action runs and the queue halts. 0 disables the watchdog.</div>
  </div>
  <div class="number-field">
    <input
      id="stallTimeoutInput"
      type="number"
      aria-label="Stall timeout (s)"
      min="0"
      step="1"
      value={draft.stallTimeout}
      oninput={(event) => (draft.stallTimeout = event.currentTarget.value)}
    />
    <span class="sub">s</span>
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
      oninput={(event) => (typedInterval = event.currentTarget.value)}
      onchange={(event) => setBackupInterval(event.currentTarget)}
    />
    <span class="sub">h</span>
  </div>
</div>
<div class="settings-row last-row">
  <div>
    <div>Keep</div>
    <div class="desc">Oldest are deleted past this. <span data-testid="backup-coverage">{coverage}</span></div>
  </div>
  <div class="number-field">
    <input
      id="backupKeepInput"
      type="number"
      aria-label="Keep"
      min={MIN_KEEP}
      max={MAX_KEEP}
      step="1"
      value={draft.backupKeep}
      oninput={(event) => (typedKeep = event.currentTarget.value)}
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
