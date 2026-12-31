"""The automatons of this PC as the agent sees them: their manifests, whether they are open, and the orders the
manager may give them (start a mode or a macro, read or write account settings, read an account's locks).

The agent only ever reaches an automaton through its manifest's remote API: its pipe while it runs, its
command line while it is closed. Nothing here reads or writes an automaton's conf, accounts or save files; the one
exception, its game exe, is GamePresence's.
The Windows calls come in through `platform` (agent.windows by default), so the logic is testable anywhere.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

from automaton_manager.agent.automatons import AutomatonManifest
from automaton_manager.agent.automatons.AutomatonManifest import OUTDATED, Manifest, ManifestError, ManifestMissing
from automaton_manager.agent.games import GamePresence

SETTINGS_OPS = ("accounts", "schema", "read", "write", "locks")
RUN_KINDS = ("launch", "macro")

log = logging.getLogger("automaton_manager.agent")


class OrderRefused(Exception):
    """An order the agent will not pass on; its message goes back to the dashboard as is."""


@dataclass
class LocalAutomaton:
    exe: Path
    dataDir: Path
    manifest: Manifest | None = None
    problem: str = ""
    # the manifest file as it was last read
    manifestStamp: tuple[Path, int] | None = None
    gameExeCache: tuple[tuple[Path, int, int, int], str] | None = None

    @property
    def automatonId(self) -> str:
        return self.manifest.app if (self.manifest is not None) else self.exe.stem


def DefaultPlatform() -> SimpleNamespace:
    # imported here: the Windows modules load pywin32, and the server side (Linux) imports this module too
    from automaton_manager.agent.windows import (
        AutomatonPipe,
        AutomatonProcess,
        ErrorCapture,
        GameAudio,
        GameWindows,
        Power,
        Processes,
    )

    return SimpleNamespace(
        SendRequest=AutomatonPipe.SendRequest, ExportManifest=AutomatonProcess.ExportManifest,
        StartRun=AutomatonProcess.StartRun, SettingsCli=AutomatonProcess.RemoteSettingsCli,
        StartPlain=AutomatonProcess.StartPlain, NamesByPid=Processes.NamesByPid,
        PidsByName=Processes.PidsByName, AnyProcessByName=Processes.AnyProcessByName, IsAlive=Processes.IsAlive,
        KillProcessesByName=Processes.KillProcessesByName, ImagesWithWindow=GameWindows.ImagesWithWindow,
        WindowsByProcess=GameWindows.WindowsByProcess, ForegroundWindow=GameWindows.ForegroundWindow,
        IsWindowMinimized=GameWindows.IsWindowMinimized, MinimizeWindow=GameWindows.MinimizeWindow,
        ForceCloseGame=GameWindows.ForceCloseGame, GameMuted=GameAudio.GameMuted, SetGameMuted=GameAudio.SetGameMuted,
        CaptureError=ErrorCapture.Capture, PowerAction=Power.PowerAction)


class LocalAutomatons:
    def __init__(self, entries: list[dict], platform: SimpleNamespace | None = None) -> None:
        self._platform = platform
        self.automatons = [self._Entry(entry) for entry in entries]
        self._loaded = False

    # loaded on first use: a standalone with no automatons (the Linux e2e run) never touches pywin32
    @property
    def platform(self) -> SimpleNamespace:
        if self._platform is None:
            self._platform = DefaultPlatform()
        return self._platform

    @staticmethod
    def _Entry(entry: dict) -> LocalAutomaton:
        exe = Path(str(entry.get("exe", "")))
        dataDir = Path(str(entry["dataDir"])) if entry.get("dataDir") else exe.parent
        return LocalAutomaton(exe, dataDir)

    # Rewrites a manifest older than its exe (the exe was updated), then reads every manifest again.
    def Refresh(self) -> None:
        for automaton in self.automatons:
            self._Refresh(automaton)
        self._loaded = True

    def RefreshChanged(self) -> None:
        """Reads again only the manifests written since the last read: an updated automaton writes its own at start."""
        for automaton in self.automatons:
            if self._ManifestStamp(automaton) != automaton.manifestStamp:
                self._Refresh(automaton)

    # A run started from the desktop window before the agent ever connected still needs the manifests.
    def EnsureLoaded(self) -> None:
        if not self._loaded:
            self.Refresh()

    def _Refresh(self, automaton: LocalAutomaton) -> None:
        automaton.manifest = None
        if not automaton.exe.is_file():
            automaton.problem = "the exe is missing"
            return
        try:
            if self._ManifestIsStale(automaton):
                self.platform.ExportManifest(str(automaton.exe))
            automaton.manifestStamp = self._ManifestStamp(automaton)
            automaton.manifest = AutomatonManifest.Load(AutomatonManifest.FindIn(automaton.dataDir))
            automaton.problem = ""
        except ManifestMissing as error:
            automaton.problem = OUTDATED.format(app=automaton.exe.stem)
            log.warning("automaton %s: %s", automaton.exe.name, error)
        except (ManifestError, OSError, TimeoutError) as error:
            automaton.problem = str(error)
            log.warning("automaton %s: %s", automaton.exe.name, error)

    @staticmethod
    def _ManifestStamp(automaton: LocalAutomaton) -> tuple[Path, int] | None:
        try:
            manifestPath = AutomatonManifest.FindIn(automaton.dataDir)
            return manifestPath, manifestPath.stat().st_mtime_ns
        except (ManifestError, OSError):
            return None

    @staticmethod
    def _ManifestIsStale(automaton: LocalAutomaton) -> bool:
        try:
            manifestPath = AutomatonManifest.FindIn(automaton.dataDir)
        except ManifestError:
            return True
        return os.path.getmtime(automaton.exe) > os.path.getmtime(manifestPath)

    def Find(self, automatonId: str) -> LocalAutomaton:
        for automaton in self.automatons:
            if (automaton.manifest is not None) and (automaton.automatonId == automatonId):
                return automaton
        raise OrderRefused(f"no automaton {automatonId} on this PC")

    def Lookup(self, automatonId: str) -> LocalAutomaton | None:
        """The automaton by id, a broken one included (its id is then its exe's name)."""
        return next((automaton for automaton in self.automatons if automaton.automatonId == automatonId), None)

    def _Ask(self, automaton: LocalAutomaton, request: dict) -> dict | None:
        """The running app's reply, or None when it is closed."""
        reply = self.platform.SendRequest(automaton.manifest.remoteApi.pipe, {"v": 1, **request})
        # status is asked every few seconds; StepRunner and the agent log its changes instead
        if request.get("op") != "status":
            outcome = "closed" if (reply is None) else f"ok={reply.get('ok')} {reply.get('error') or ''}"
            log.debug("%s pipe %s: %s", automaton.automatonId, request.get("op"), outcome.rstrip())
        return reply

    def Status(self, automaton: LocalAutomaton) -> dict:
        if automaton.manifest is None:
            return {"state": "broken", "problem": automaton.problem}
        reply = self._Ask(automaton, {"op": "status"})
        if reply is None:
            return {"state": "closed"}
        return {key: reply.get(key) for key in ("state", "macro", "step", "run", "lastEnd", "busy")}

    def Hold(self, automaton: LocalAutomaton) -> str:
        """Past the run time limit: the running app starts no new uninterruptible stretch (a combat, a Hollow Zero
        run). The stretch still open, "" when none is or the app cannot hold (closed, or older than the hold op)."""
        reply = self._Ask(automaton, {"op": "hold"})
        if (reply is None) or (not reply.get("ok")):
            return ""
        return str(reply.get("busy") or "")

    def Stop(self, automaton: LocalAutomaton, runId: str) -> dict | None:
        """Stop: the running app ends that run ({ok, stopped, busy}); None when it is closed."""
        return self._Ask(automaton, {"op": "stop", "runId": runId})

    def AnswerLogin(self, automaton: LocalAutomaton, runId: str, allowed: bool) -> None:
        self._Ask(automaton, {"op": "login", "runId": runId, "allowed": allowed})

    def Follow(self, automaton: LocalAutomaton, runId: str) -> None:
        """The queue goes on with this same game after that run, so the app opens no end screen. An app older than the
        op refuses it and opens its end screen as always."""
        self._Ask(automaton, {"op": "follow", "runId": runId})

    def HideReport(self, automaton: LocalAutomaton, runId: str) -> None:
        """The dashboard shows that run's report, so the app does not open its own window."""
        self._Ask(automaton, {"op": "hideReport", "runId": runId})

    def Reports(self, automaton: LocalAutomaton, runId: str) -> list:
        """The end reports of a run that is over, [] from an app that is closed or older than the op."""
        reply = self._Ask(automaton, {"op": "report", "runId": runId})
        reports = (reply or {}).get("reports")
        return reports if isinstance(reports, list) else []

    def QueueWait(self, automaton: LocalAutomaton, runId: str, nextGame: str, nextAccount: str | None) -> dict | None:
        request = {"op": "queueWait", "runId": runId, "nextGame": nextGame}
        if nextAccount is not None:
            request["nextAccount"] = nextAccount
        return self._Ask(automaton, request)

    def GameIsOpen(self, automaton: LocalAutomaton) -> bool:
        image = GamePresence.GameImage(automaton)
        return bool(image) and self.platform.AnyProcessByName(image)

    def Snapshot(self) -> list[dict]:
        """Every automaton with its status, its manifest and its game: open, stuck or closed, the exe it watches,
        and whether the game is open without the automaton (missing)."""
        # the platform loads pywin32: a PC with no automatons (the Linux e2e agent) must never ask for it
        if not self.automatons:
            return []
        games = GamePresence.Inspect(self.platform, self.automatons)
        snapshot = []
        for automaton, game in zip(self.automatons, games, strict=True):
            status = self.Status(automaton)
            missing = (game.state == GamePresence.OPEN) and not game.automatonRunning and (status["state"] in ("closed", "broken"))
            entry = {"id": automaton.automatonId, "status": status,
                     "game": {"state": game.state, "exe": game.exe, "image": game.image},
                     "missing": missing}
            if automaton.manifest is not None:
                entry["manifest"] = automaton.manifest.ToJson()
            snapshot.append(entry)
        return snapshot

    def Run(self, automatonId: str, kind: str, target: str, runId: str, pick: dict[str, int] | None = None,
            ignoreLocks: bool = False, account: str | None = None, confirmLogin: bool = False,
            waitForUser: bool = False) -> dict:
        """ignoreLocks: the automaton treats every lock as open for this run only. confirmLogin: with an account, it
        waits at the login form for AnswerLogin."""
        if kind not in RUN_KINDS:
            raise OrderRefused(f"unknown run kind {kind}")
        if (pick is not None) and (kind != "macro"):
            raise OrderRefused("only a macro takes a stage pick")
        automaton = self.Find(automatonId)
        field = "mode" if (kind == "launch") else "id"
        request = {"op": kind, field: target, "runId": runId}
        if waitForUser:
            request["waitForUser"] = True
        if pick is not None:
            request["pick"] = pick
        if account is not None:
            if (kind != "launch") or not automaton.manifest or (target not in automaton.manifest.accountModes):
                raise OrderRefused("Unsupported account launch")
            request["account"] = account
            if confirmLogin:
                request["confirmLogin"] = True
        if ignoreLocks:
            request["ignoreLocks"] = True
        reply = self._Ask(automaton, request)
        if reply is not None:
            return reply
        self._CheckClosedRun(automaton.manifest, kind, target, pick)
        accountArgs = {"account": account} if account is not None else {}
        if waitForUser:
            accountArgs["waitForUser"] = True
        if request.get("confirmLogin"):
            accountArgs["confirmLogin"] = True
        pid = self.platform.StartRun(str(automaton.exe), kind, target, runId, pick, ignoreLocks, **accountArgs)
        log.info("started %s for run %s (%s %s), pid %d", automaton.automatonId, runId, kind, target, pid)
        return {"ok": True, "runId": runId, "started": True, "pid": pid}

    # The app checks a run itself when it is open; a closed app is checked against its manifest before it starts.
    @staticmethod
    def _CheckClosedRun(manifest: Manifest, kind: str, target: str, pick: dict[str, int] | None) -> None:
        if kind == "launch":
            if target not in [mode.key for mode in manifest.launchModes]:
                raise OrderRefused(OUTDATED.format(app=manifest.app))
            return
        for macro in manifest.macros:
            if macro.macroId.lower() == target.lower():
                LocalAutomatons._CheckClosedMacro(macro, pick)
                return
        raise OrderRefused(OUTDATED.format(app=manifest.app))

    @staticmethod
    def _CheckClosedMacro(macro, pick: dict[str, int] | None) -> None:
        if (pick is not None) and (macro.stagePicker is None):
            raise OrderRefused(f"{macro.label} takes no stage pick")
        if macro.needsGui and (macro.stagePicker is None):
            raise OrderRefused(f"{macro.label} can't be started remotely.")
        if macro.needsGui and (pick is None):
            raise OrderRefused(f"Pick a stage for {macro.label} first.")

    def Settings(self, automatonId: str, request: dict) -> dict:
        """A settings or locks request (SETTINGS_OPS), answered by the open app's pipe or by the closed app's CLI."""
        if (not isinstance(request, dict)) or (request.get("op") not in SETTINGS_OPS):
            raise OrderRefused("only settings requests go this way")
        automaton = self.Find(automatonId)
        reply = self._Ask(automaton, request)
        if reply is not None:
            return reply
        return self.platform.SettingsCli(str(automaton.exe), {"v": 1, **request})
