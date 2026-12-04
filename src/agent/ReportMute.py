"""The automaton's own end-report popup, muted for a plain ("- don't change -") start (Ultra's show_report handling in
client/orchestrator.py). The popup BLOCKS until someone clicks it, which stalls an unattended queue; a run the manager
starts by run id never shows it (commons knows it as a remote run), but a plain start is a run by hand to commons. So
the conf's [General] show_report is 0 for the step and put back afterwards, so a manual launch still gets its popup.

The restore waits until the automaton has exited: it reads show_report only AFTER signalling EndScreen, so restoring
the moment the step returns can lose that race and pop the dialog anyway. The wait runs off the run thread, so a queue
never stalls on it, and gives up after RESTORE_TIMEOUT_SECONDS, since leaving it muted forever would be the worse
failure. A quit before then writes every owed value back at once (FlushPendingRestores).
"""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from types import SimpleNamespace

from automaton_manager.agent import AutomatonConf
from automaton_manager.agent.LocalAutomatons import LocalAutomaton

KEY = "show_report"
RESTORE_TIMEOUT_SECONDS = 120
RESTORE_POLL_SECONDS = 1.0

log = logging.getLogger("automaton_manager.run")

# conf path -> [token, value owed]. A queue can list the same automaton twice, and the second step would otherwise
# read the muted "0" as the value to restore while step one's pending thread put the popup back mid-run.
_pending: dict[str, list] = {}
_pendingLock = threading.Lock()


def Mute(automaton: LocalAutomaton) -> str | None:
    """Mutes the popup; the value to put back, or None when the automaton has no conf (nothing was touched)."""
    path = AutomatonConf.ConfPath(automaton)
    if (path is None) or (not path.is_file()):
        return None
    previous = AutomatonConf.General(automaton, KEY, "1")
    # inherited from a restore still pending for this conf, or it would read its predecessor's own "0"
    with _pendingLock:
        pending = _pending.pop(str(path), None)
    if pending is not None:
        previous = pending[1]
    AutomatonConf.WriteGeneral(path, KEY, "0")
    return previous


def RestoreLater(platform: SimpleNamespace, automaton: LocalAutomaton, previous: str | None) -> None:
    """Puts show_report back once the automaton can no longer read it."""
    if (previous is None) or (previous == "0"):
        # it was already off: nothing to put back
        return
    key, token = str(AutomatonConf.ConfPath(automaton)), object()
    with _pendingLock:
        _pending[key] = [token, previous]
    image = automaton.exe.name

    def WaitThenRestore() -> None:
        deadline = time.monotonic() + RESTORE_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            if not platform.AnyProcessByName(image):
                break
            time.sleep(RESTORE_POLL_SECONDS)
        with _pendingLock:
            owner = _pending.get(key)
            if (owner is None) or (owner[0] is not token):
                # a later step took this conf over; it restores instead
                return
            _pending.pop(key, None)
        _Write(key, previous)

    threading.Thread(target=WaitThenRestore, name="show-report-restore", daemon=True).start()


def FlushPendingRestores() -> None:
    """Writes every show_report still owed back right now. The restore threads are daemons, so quitting would
    otherwise leave the automaton's popup switched off for good."""
    with _pendingLock:
        owed = dict(_pending)
        _pending.clear()
    for path, (_token, value) in owed.items():
        _Write(path, value)


def _Write(path: str, value: str) -> None:
    try:
        AutomatonConf.WriteGeneral(Path(path), KEY, value)
    except (OSError, UnicodeDecodeError) as error:
        log.warning("Could not put %s=%s back in %s: %s", KEY, value, path, error)
