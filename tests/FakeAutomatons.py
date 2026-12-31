"""Fake automatons for the agent tests: a manifest on disk and a fake platform (pipe, processes) that records calls."""

from __future__ import annotations

import json
import time
from pathlib import Path
from types import SimpleNamespace

from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.runs.RunEngine import RunEngine

PIPE = r"\\.\pipe\AutomatonWorks.Fake-Automaton.remote"


def ManifestJson(version: int = 5) -> dict:
    return {
        "manifest_version": version, "app": "Fake-Automaton", "app_version": "1.2.3", "commons_version": "2.52.0",
        "launch_modes": [{"key": "open_game", "label": "Open the game", "needs_stage": False, "ends_in_game": True},
                         {"key": "dailies", "label": "Do dailies", "needs_stage": False, "ends_in_game": False}],
        "macros": [{"id": "claim", "label": "Claim", "section": "Daily", "needs_gui": False, "stage_picker": None},
                   {"id": "fishing", "label": "Fishing", "section": "Fun", "needs_gui": True, "stage_picker": None},
                   {"id": "farm", "label": "Farm", "section": "Fun", "needs_gui": True, "stage_picker": "combat"},
                   {"id": "auto", "label": "Auto", "section": "Daily", "needs_gui": False,
                    "stage_picker": "interactive"}],
        "locks": [],
        "remote_settings": {"groups": [{"title": "Run", "fields": [{"key": "fast", "type": "bool"}]}]},
        "remote_api": {"protocol": 1, "pipe": PIPE,
                       "ops": ["accounts", "schema", "read", "write", "status", "launch", "macro"]},
    }


def InstallFake(folder: Path, manifest: dict | None = None) -> Path:
    """A fake automaton exe and its manifest in `folder`; returns the exe path."""
    folder.mkdir(parents=True, exist_ok=True)
    exe = folder / "Fake-Automaton.exe"
    exe.write_bytes(b"MZ")
    (folder / "Fake-Automaton.manifest.json").write_text(json.dumps(manifest or ManifestJson()), encoding="utf-8")
    return exe


class FakePlatform(SimpleNamespace):
    """`running` = the app is open (the pipe answers with `pipeReplies`); every call lands in `calls`.

    The PC's processes and windows are invented too: `processes` {pid: exe name}, `windows` [FakeWindow] with
    `foreground` the hwnd in front and `minimized` the minimized hwnds, and a process listed in `unkillable` survives
    every kill (an anti-cheat protected game)."""

    def __init__(self, running: bool = False) -> None:
        super().__init__(running=running, calls=[], pipeReplies={}, processes={}, windows=[], foreground=None,
                         minimized=set(), unkillable=set(), nextPid=4242, mixer={})

    def SendRequest(self, pipeName, request, timeoutMs=5000):
        self.calls.append(("pipe", pipeName, request))
        if not self.running:
            return None
        reply = self.pipeReplies.get(request["op"], {"ok": True, "state": "idle", "run": None, "lastEnd": None})
        return reply(request) if callable(reply) else reply

    def ExportManifest(self, exe, timeoutSeconds=60):
        self.calls.append(("export", exe))

    def StartRun(self, exe, kind, target, runId, pick=None, ignoreLocks=False, account=None, confirmLogin=False,
                 waitForUser=False):
        self.calls.append(("start", exe, kind, target, runId, pick, *(("ignoreLocks",) if ignoreLocks else ()),
                           *(("account", account) if (account is not None) else ()),
                           *(("confirmLogin",) if confirmLogin else ()), *(("waitForUser",) if waitForUser else ())))
        self.processes[self.nextPid] = Path(exe).name
        return self.nextPid

    def SettingsCli(self, exe, request, timeoutSeconds=60):
        self.calls.append(("cli", exe, request))
        return {"ok": True, "applied": "now"}

    def StartPlain(self, exe):
        self.calls.append(("plain", exe))
        self.processes[self.nextPid + 1] = Path(exe).name
        return self.nextPid + 1

    def NamesByPid(self):
        return dict(self.processes)

    def ImagesWithWindow(self, names):
        return {names[window.pid].casefold() for window in self.windows if window.pid in names}

    def PidsByName(self, image):
        return {pid for pid, name in self.processes.items() if name.casefold() == image.casefold()}

    def AnyProcessByName(self, image):
        return bool(self.PidsByName(image))

    def IsAlive(self, pid):
        return pid in self.processes

    def WindowsByProcess(self, image):
        return [window for window in self.windows if self.processes.get(window.pid, "").casefold() == image.casefold()]

    def ForegroundWindow(self):
        return self.foreground

    def IsWindowMinimized(self, hwnd):
        return hwnd in self.minimized

    def MinimizeWindow(self, hwnd):
        self.calls.append(("minimize", hwnd))

    def _Kill(self, pid) -> None:
        if pid not in self.unkillable:
            self.processes.pop(pid, None)
            self.windows = [window for window in self.windows if window.pid != pid]

    def ForceCloseGame(self, window):
        self.calls.append(("close", window.hwnd))
        self._Kill(window.pid)
        return window.pid not in self.processes

    def KillProcessesByName(self, image):
        victims = self.PidsByName(image)
        for pid in victims:
            self._Kill(pid)
        return len(victims)

    def PowerAction(self, mode):
        self.calls.append(("power", mode))

    def GameMuted(self, pids):
        """The volume mixer: `mixer` {pid: muted} lists the processes that have an entry."""
        sessions = [self.mixer[pid] for pid in pids if pid in self.mixer]
        return all(sessions) if sessions else None

    def SetGameMuted(self, pids, mute):
        owned = [pid for pid in pids if pid in self.mixer]
        for pid in owned:
            self.mixer[pid] = mute
        return mute if owned else None


class FakeWindow(SimpleNamespace):
    def __init__(self, hwnd: int, title: str, pid: int) -> None:
        super().__init__(hwnd=hwnd, title=title, pid=pid)


def SetGameExe(exe: Path, gameExe: str) -> None:
    """The fake automaton's conf, naming the game it launches."""
    (exe.parent / "Fake-Automaton.conf").write_text(f"[General]\ngame_exe={gameExe}\n", encoding="utf-8")


class ScriptedAutomaton:
    """The open fake automaton taking runs through its pipe and ending each one as the endings say, in order:
    "completed" or "error" (its end screen's status), "silent" (over without an end screen), "never" (it keeps
    running) or "halt:<who>" (it ended the whole queue).
    asked is the end screen's action, which the manager must ignore."""

    def __init__(self, platform: FakePlatform, endings: list[str], asked: str = "") -> None:
        self.endings = list(endings)
        self.asked = asked
        self.account: dict = {}
        self.runs: list[str] = []
        platform.running = True
        platform.pipeReplies["launch"] = self._Take
        platform.pipeReplies["status"] = self._Status
        platform.pipeReplies["stop"] = self._Stop
        # the fights a Stop still finds open, one per time it asks
        self.fights: list[str] = []
        self.stops: list[str] = []
        # the run a Stop ended
        self.stopped = ""
        # what the manager answered at the login form, None until it did
        self.loginAnswer: bool | None = None
        platform.pipeReplies["login"] = self._Login
        # the runs it was told another one of its game follows
        self.followed: list[str] = []
        platform.pipeReplies["follow"] = self._Follow
        # the runs it was told to open no report window for
        self.hidden: list[str] = []
        platform.pipeReplies["hideReport"] = self._HideReport

    def _Login(self, request: dict) -> dict:
        self.loginAnswer = request["allowed"]
        return {"ok": True}

    def _Follow(self, request: dict) -> dict:
        self.followed.append(request["runId"])
        return {"ok": True}

    def _HideReport(self, request: dict) -> dict:
        self.hidden.append(request["runId"])
        return {"ok": True}

    def _Stop(self, request: dict) -> dict:
        self.stops.append(request["runId"])
        busy = self.fights.pop(0) if self.fights else None
        if busy is None:
            self.stopped = request["runId"]
        return {"ok": True, "stopped": True, "busy": busy}

    def _Take(self, request: dict) -> dict:
        self.runs.append(request["runId"])
        self.asksLogin = request.get("confirmLogin") is True
        self.loginAnswer = None
        account = request.get("account")
        self.account = {} if (account is None) else {"account": account, "accountVerified": True}
        return {"ok": True, "runId": request["runId"]}

    def _Status(self, _request: dict) -> dict:
        if not self.runs:
            return {"ok": True, "state": "idle", "run": None, "lastEnd": None}
        runId = self.runs[-1]
        ending = self.endings[len(self.runs) - 1]
        if self.asksLogin and (self.loginAnswer is None):
            return {"ok": True, "state": "running", "lastEnd": None,
                    "run": {"id": runId, "endedAt": None, "waitingForLogin": True, **self.account}}
        if self.loginAnswer is False:
            ending = "error"
        if runId == self.stopped:
            ending = "silent"
        if ending == "never":
            return {"ok": True, "state": "running", "run": {"id": runId, "endedAt": None, **self.account}, "lastEnd": None}
        if ending.startswith("halt:"):
            return {"ok": True, "state": "idle", "lastEnd": None,
                    "run": {"id": runId, "endedAt": 2.0, "haltedBy": ending.removeprefix("halt:"), **self.account}}
        lastEnd = None if (ending == "silent") else {"runId": runId, "status": ending, "action": self.asked, "at": 2.0}
        return {"ok": True, "state": "idle", "run": {"id": runId, "endedAt": 2.0, **self.account}, "lastEnd": lastEnd}


def RefreshedAutomatons(tmp_path, running):
    exe = InstallFake(tmp_path / "fake")
    platform = FakePlatform(running)
    automatons = LocalAutomatons([{"exe": str(exe)}], platform)
    automatons.Refresh()
    return automatons, platform, exe


def WaitIdle(engine: RunEngine, seconds: float = 5.0) -> dict:
    deadline = time.monotonic() + seconds
    while engine.IsRunning():
        assert time.monotonic() < deadline, "the run never ended"
        time.sleep(0.02)
    return engine.State()
