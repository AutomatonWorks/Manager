"""The `run-queue` mode, what the daily task of the Schedule menu launches (Ultra's --headless): the whole queue of
the desktop window (its ticked rows, with their launch mode, end action and timeout), run once.

A running window takes it over through the control socket: it owns the screen, and two run engines must never drive
it at once. Only when none answers (or it could not take the run) does the queue run here, elevated like the window.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from automaton_manager.agent.AgentConfig import FILE_NAME, AgentConfig
from automaton_manager.agent.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.RunEngine import RunEngine
from automaton_manager.agent.RunSteps import RunStep
from automaton_manager.desktop import Elevation, SingleInstance

log = logging.getLogger("automaton_manager.desktop")


def _Steps(config: AgentConfig, automatons: LocalAutomatons) -> list[RunStep]:
    return [RunStep(automaton=automaton.automatonId, target=str(entry.get("launchMode") or ""),
                    onFinish=str(entry.get("onFinish") or "none"), timeout=int(entry.get("timeout") or 0))
            for entry, automaton in zip(config.automatons, automatons.automatons, strict=True)
            if entry.get("enabled", True)]


def _RunHere(dataDir: Path) -> int:
    if not (dataDir / FILE_NAME).is_file():
        print(f"Config not found: {dataDir / FILE_NAME}", file=sys.stderr)
        return 2
    config = AgentConfig.Load(dataDir)
    automatons = LocalAutomatons(config.automatons)
    automatons.EnsureLoaded()
    engine = RunEngine(lambda: automatons, config.ToRunSettings)
    problems = engine.StartLocal(_Steps(config, automatons))
    if problems:
        log.error("Scheduled run not started. %s", " ".join(problems))
        return 1
    engine.Wait()
    return 0 if (engine.State().get("outcome") == "completed") else 1


def RunQueue(dataDir: Path, argv: list[str]) -> int:
    reply = SingleInstance.SendVerb(SingleInstance.VERB_RUNQUEUE)
    # ERROR: the window could not take the run, so it goes ahead here instead
    if reply and (reply != SingleInstance.REPLY_ERROR):
        if reply == SingleInstance.REPLY_BUSY:
            print("The desktop app is already running something; queue run skipped.", file=sys.stderr)
        return 0
    if not Elevation.IsAdmin():
        return 0 if Elevation.RelaunchElevated(argv) else 1
    return _RunHere(dataDir)
