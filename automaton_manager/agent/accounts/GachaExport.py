"""A game's pull history through stardb.gg's published one-liner (Ultra's windows/gacha.py): the banner card's
"Export pull history".

The dashboard sends a game key, never a command: what runs is fixed here, so the manager cannot be talked into running
arbitrary PowerShell on a client. The script reads the game's own cached wish / signal / warp request and prints a
URL. The one failure that happens in practice (no cached request, because the in-game history screen was never
opened) is worded three ways by the three scripts; it is recognised and explained once. Anything else keeps the
script's own last lines, since a bug in the site's script is not something this file can explain better.

It takes tens of seconds, so it runs on a worker thread: Start answers at once and Result is polled, like the run log.
"""

from __future__ import annotations

import logging
import os
import re
import subprocess
import threading
from pathlib import Path

from automaton_manager.agent.automatons.LocalAutomatons import OrderRefused

log = logging.getLogger("automaton_manager.agent")

# the absolute path, never PATH: an "App execution alias" stub for a Store PowerShell answers CreateProcess with
# access denied, and there is no reason to let the resolution of a fixed Windows binary be ambiguous
SYSTEM_POWERSHELL = (Path(os.environ.get("SystemRoot", r"C:\Windows"))
                     / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe")

COMMANDS = {
    "genshin": "iwr -useb stardb.gg/wish | iex",
    "zzz": "iwr -useb stardb.gg/signal | iex",
    "hsr": "iwr -useb stardb.gg/warp | iex",
}
GAME_TERM = {"genshin": "wish", "zzz": "signal", "hsr": "warp"}
TIMEOUT = 240
# 0 off Windows, where subprocess refuses any creation flag
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
ACCESS_DENIED = 5
URL_PATTERN = re.compile(r"https?://\S+")
# each game's game_biz in its history URL: an unchanged clipboard is taken only when it holds this game's URL
GAME_BIZ = {"genshin": "hk4e", "zzz": "nap", "hsr": "hkrpg"}
# the wrapper's lines after the script's own output: the clipboard, and whether the script changed it
CLIPBOARD_MARK = "__AW_CLIPBOARD__"
CHANGED_MARK = "__AW_CHANGED__"

# each script's own wording for "no cached history request found"; the fix is the same for all three
NO_HISTORY_MARKERS = (
    "cannot find the wish history url",
    "could not locate signal url",
    "failed to locate log file",
)

IDLE = {"running": False, "game": "", "ok": None, "url": "", "output": "", "error": "", "hint": "", "command": "",
        "recognized": False}


def Wrapped(command: str) -> str:
    """genshin's script prints the URL; zzz's and hsr's only copy it to the clipboard. After the script, the clipboard
    is printed behind a marker, with whether the script changed it: ClipboardUrl decides whether it is the result."""
    return (f"$__before = Get-Clipboard -Raw -ErrorAction SilentlyContinue; {command}; "
            "$__after = Get-Clipboard -Raw -ErrorAction SilentlyContinue; "
            f"if ($__after) {{ Write-Output '{CLIPBOARD_MARK}'; "
            f"if ($__after -ne $__before) {{ Write-Output '{CHANGED_MARK}' }}; Write-Output $__after }}")


def SplitClipboard(stdout: str) -> tuple[str, str, bool]:
    """(the script's own output, the clipboard after it, whether the script changed the clipboard)."""
    script, mark, rest = stdout.partition(CLIPBOARD_MARK)
    if not mark:
        return stdout, "", False
    clipboard = rest.strip()
    changed = clipboard.startswith(CHANGED_MARK)
    if changed:
        clipboard = clipboard[len(CHANGED_MARK):].strip()
    return script, clipboard, changed


def ClipboardUrl(game: str, script: str, clipboard: str, changed: bool) -> str:
    """The URL zzz's and hsr's scripts copied: the clipboard when the script changed it, or, when the script says it
    saved it there and the clipboard already held that same URL (an export run twice), when it is this game's. A
    stale or unrelated clipboard is never taken."""
    urls = URL_PATTERN.findall(clipboard)
    if not urls:
        return ""
    if changed:
        return urls[-1]
    savedThere = "clipboard" in script.casefold()
    ownGame = f"game_biz={GAME_BIZ[game]}" in urls[-1]
    return urls[-1] if (savedThere and ownGame) else ""


def _LastLines(output: str) -> str:
    """The script's own last words, for a failure this file does not recognise."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    return "\n".join(lines[-3:])


def _Classify(output: str, term: str) -> tuple[str, str]:
    """(error, hint) for a script that printed no URL, or ("", "") when its output matches nothing known."""
    low = output.casefold()
    if any(marker in low for marker in NO_HISTORY_MARKERS):
        return (f"No cached {term} history request was found.",
                f"\nOpen the in-game {term} history screen, then try again.")
    return "", ""


def _ByHand(game: str) -> str:
    return f"Run it yourself in a PowerShell window on this PC:\n{COMMANDS[game]}"


def _StartFailure(error: OSError) -> str:
    # WinError 5 is Windows refusing the process, not the script failing: Defender's ASR rules stop a program
    # spawning a script host, and no argument gets around that, nor should it
    if getattr(error, "winerror", 0) == ACCESS_DENIED:
        return ("Windows refused to start PowerShell (access denied). Microsoft Defender flags a one-liner that "
                "downloads and runs a script as malware (Trojan:Win32/Commando.A!ml) - check Defender's protection "
                "history.")
    return f"could not run PowerShell: {error}"


class GachaExport:
    """One export at a time per PC; a second start while one runs answers with the one running."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._state = dict(IDLE)

    def Result(self) -> dict:
        with self._lock:
            return dict(self._state)

    def Start(self, game: object) -> dict:
        key = str(game or "").lower()
        if key not in COMMANDS:
            raise OrderRefused(f"no pull history export for '{game}'")
        with self._lock:
            if self._state["running"]:
                return dict(self._state)
            self._state = {**IDLE, "running": True, "game": key, "command": COMMANDS[key]}
        threading.Thread(target=self._Run, args=(key,), daemon=True).start()
        log.info("Pull history export started for %s.", key)
        return {"ok": True, "running": True, "game": key}

    def _Set(self, **fields) -> None:
        with self._lock:
            self._state.update(fields)

    def _Run(self, game: str) -> None:
        exe = str(SYSTEM_POWERSHELL) if SYSTEM_POWERSHELL.is_file() else "powershell"
        try:
            # no -ExecutionPolicy Bypass: the policy governs script files, not a string run through iex, and it is
            # the most malware-shaped token on the line for Defender's classifier
            process = subprocess.run(
                [exe, "-NoProfile", "-NonInteractive", "-Command", Wrapped(COMMANDS[game])],
                capture_output=True, text=True, errors="replace", timeout=TIMEOUT, creationflags=CREATE_NO_WINDOW,
                check=False)
        except subprocess.TimeoutExpired:
            self._Set(running=False, ok=False, hint=_ByHand(game), error=f"the export script did not finish in {TIMEOUT}s")
            return
        except OSError as error:
            self._Set(running=False, ok=False, hint=_ByHand(game), error=_StartFailure(error))
            log.warning("The pull history export for %s could not start: %s", game, error)
            return
        self._Finished(game, process)

    def _Finished(self, game: str, process: subprocess.CompletedProcess) -> None:
        script, clipboard, changed = SplitClipboard(process.stdout or "")
        # the clipboard never goes into what the dashboard shows: it can hold anything of the user's
        output = script + (process.stderr or "")
        printed = URL_PATTERN.findall(output)
        url = printed[-1] if printed else ClipboardUrl(game, script, clipboard, changed)
        if (process.returncode == 0) and url:
            # genshin prints the URL as its last line; it already shows on its own above the output
            trimmed = output.rstrip()
            if trimmed.endswith(url):
                trimmed = trimmed[:-len(url)].rstrip()
            self._Set(running=False, ok=True, url=url, output=trimmed)
            log.info("Pull history export for %s finished.", game)
            return
        error, hint = _Classify(output, GAME_TERM[game])
        recognized = bool(error)
        if not error:
            error = (process.stderr or "").strip() or f"the export script exited with code {process.returncode}"
            hint = _LastLines(script) or _ByHand(game)
        self._Set(running=False, ok=False, error=error, hint=hint, output=output.strip(), recognized=recognized)
        log.warning("The pull history export for %s failed: %s", game, error)


EXPORT = GachaExport()
