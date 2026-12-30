r"""A fake automaton for the Manager's Dummy mode (Settings > Debug, Ultra's tests/dummy): it speaks the remote API a
real automaton gets from commons (manifest, pipe, command line), so a dummy run goes through the agent's real run
path, and it plays its run with a fake game window (DummyGame.exe) instead of a real game.

  DummyAutomaton.exe --export-manifest                       writes DummyAutomaton.manifest.json beside the exe
  DummyAutomaton.exe --remote-settings <request> <reply>     answers a settings request: no accounts, no settings
  DummyAutomaton.exe --remote-launch <mode> <runId> [...]    starts a run (--remote-macro <id> <runId> for a macro)
  DummyAutomaton.exe                                         a plain start: plays a run with no run id

While up it answers status, launch, macro and report on its pipe, stays resident after a run like a real automaton at its
end screen, writes a line a second to logs\DummyAutomaton.log (what the agent's stall watchdog reads) and opens the
game [General] game_exe of DummyAutomaton.conf names (BuildDummy.py writes it). A macro opens no game, as a real one.

Knobs, [Dummy] of the conf: run_seconds (5), end_status (completed | error), write_status (0: exits without an end
screen), log_stop_after (seconds of logging before it goes quiet; 0 logs throughout), skip_game (1: no game window).
"""

from __future__ import annotations

import configparser
import json
import queue
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import DummyPipe

APP = "DummyAutomaton"
TARGET = "run"
GAME_TITLE = "DummyGame"
FOLDER = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
CONF = FOLDER / f"{APP}.conf"
LOG = FOLDER / "logs" / f"{APP}.log"
SETTINGS_OPS = ("accounts", "schema", "read", "write", "locks")
RUN_ARGS = {"--remote-launch": "launch", "--remote-macro": "macro"}


def Manifest() -> dict:
    return {
        "manifest_version": 5, "app": APP, "app_version": "1.0.0", "commons_version": "1.0.0",
        "launch_modes": [{"key": TARGET, "label": "Dummy run", "ends_in_game": True}],
        "macros": [{"id": TARGET, "label": "Dummy macro"}],
        "remote_api": {"protocol": 1, "pipe": DummyPipe.PIPE_NAME, "ops": ["status", "launch", "macro", "report", *SETTINGS_OPS]},
        "remote_settings": {}, "locks": [],
    }


def Knob(key: str, default: str) -> str:
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.read(CONF, encoding="utf-8-sig")
    return parser.get("Dummy", key, fallback=default).strip() or default


def Report() -> dict:
    return {"account": "Dummy account", "error": None,
            "header": {"heading": "Dummy stage", "subheading": "Dummy combat", "rows": [{"label": "Runs", "value": "2"}]},
            "items": [{"status": "done", "name": "Combat", "detail": "2 runs"},
                      {"status": "nothing", "name": "Mail", "detail": "Nothing to claim"},
                      {"status": "locked", "name": "Battle Pass", "detail": "Already claimed"},
                      {"status": "failed", "name": "Support rewards", "detail": "Its screen did not open"}]}


def GameExe() -> str:
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.read(CONF, encoding="utf-8-sig")
    return parser.get("General", "game_exe", fallback="").strip().strip('"')


def Log(message: str) -> None:
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a", encoding="utf-8") as file:
        file.write(f"{datetime.now():%H:%M:%S} {message}\n")


def OpenGame() -> None:
    gameExe = GameExe()
    if (not gameExe) or (Knob("skip_game", "0") == "1"):
        return
    if DummyPipe.WindowOpen(GAME_TITLE):
        Log("the game is already open")
        return
    subprocess.Popen([gameExe], cwd=str(Path(gameExe).parent),
                     creationflags=(subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP))
    Log(f"launched the game {gameExe}")


class DummyRuns:
    """The run in progress and the last end screen, as commons' RemoteRuns keeps them. The runs play on the main
    thread (Loop): the built exe crashed (0xC0000005) whenever a thread of its own ended."""

    def __init__(self) -> None:
        self.exitEvent = threading.Event()
        self.lock = threading.Lock()
        self.run: dict | None = None
        self.lastEnd: dict | None = None
        self.pending = queue.Queue()

    def Busy(self) -> bool:
        return (self.run is not None) and (self.run["endedAt"] is None)

    def Start(self, kind: str, target: str, runId: str | None) -> dict:
        with self.lock:
            if self.Busy():
                return {"ok": False, "error": "busy", "detail": f"Dummy {self.run['kind']}"}
            self.run = {"id": runId, "kind": kind, "target": target, "ignoreLocks": False, "startedAt": time.time(),
                        "endedAt": None}
        self.pending.put((kind, runId))
        return {"ok": True, "runId": runId}

    def Loop(self) -> None:
        """Plays each run as it comes; resident between runs, like a real automaton at its end screen, until a run
        quits without an end screen."""
        while not self.exitEvent.is_set():
            kind, runId = self.pending.get()
            self.Play(kind, runId)

    def Status(self) -> dict:
        with self.lock:
            running = self.Busy()
            run = None if (self.run is None) else dict(self.run)
            lastEnd = None if (self.lastEnd is None) else dict(self.lastEnd)
        return {"ok": True, "state": "running" if running else "idle", "macro": "Dummy run" if running else "",
                "step": "playing" if running else "", "run": run, "lastEnd": lastEnd}

    def Play(self, kind: str, runId: str | None) -> None:
        Log(f"run {runId} started ({kind})")
        if kind == "launch":
            OpenGame()
        runSeconds = float(Knob("run_seconds", "5"))
        logStopAfter = float(Knob("log_stop_after", "0"))
        started = time.monotonic()
        while (elapsed := (time.monotonic() - started)) < runSeconds:
            if (logStopAfter == 0) or (elapsed < logStopAfter):
                Log(f"working... {elapsed:.0f}s")
            time.sleep(1)
        if Knob("write_status", "1") == "0":
            Log("exiting without an end screen (write_status=0)")
            self.exitEvent.set()
            return
        status = Knob("end_status", "completed")
        with self.lock:
            self.lastEnd = {"runId": runId, "status": status, "action": "", "at": time.time()}
            self.run["endedAt"] = time.time()
        Log(f"end screen (status={status})")

    def Answer(self, request: object) -> dict:
        if not isinstance(request, dict):
            return {"ok": False, "error": "bad_request", "detail": "not an object"}
        op = request.get("op")
        if op == "status":
            return self.Status()
        if op == "report":
            return {"ok": True, "reports": [Report()]}
        if op in ("launch", "macro"):
            return self.Start(op, TARGET, str(request.get("runId") or ""))
        if op in SETTINGS_OPS:
            return {"ok": True}
        return {"ok": False, "error": "bad_request", "detail": "op"}


def RunArguments(args: list[str]) -> tuple[str, str | None]:
    """(kind, run id) of the command line: a plain start has no run id."""
    if args and (args[0] in RUN_ARGS) and (len(args) >= 3):
        return RUN_ARGS[args[0]], args[2]
    return "launch", None


def Main(args: list[str]) -> int:
    if args[:1] == ["--export-manifest"]:
        (FOLDER / f"{APP}.manifest.json").write_text(json.dumps(Manifest(), indent=2), encoding="utf-8")
        return 0
    if (args[:1] == ["--remote-settings"]) and (len(args) >= 3):
        Path(args[2]).write_text(json.dumps({"ok": True}), encoding="utf-8")
        return 0
    runs = DummyRuns()
    DummyPipe.Serve(runs.Answer)
    kind, runId = RunArguments(args)
    runs.Start(kind, TARGET if (runId is not None) else "", runId)
    runs.Loop()
    return 0


if __name__ == "__main__":
    sys.exit(Main(sys.argv[1:]))
