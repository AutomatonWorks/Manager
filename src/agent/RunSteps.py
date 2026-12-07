"""What a run is made of for the run engine (Ultra's AutomatonEntry and Settings as client/orchestrator.py read
them): the steps, the timeouts the manager sends with the run, each step's result, and the preflight that refuses a
run before anything starts.

A step is an automaton and a launch mode key, or a macro. A macro runs only on its own, from the dashboard's Run
tab: the automaton does not open the game for a macro, so a queue cannot promise one.
"""

from __future__ import annotations

from dataclasses import dataclass

from automaton_manager.agent import AutomatonConf
from automaton_manager.agent.LocalAutomatons import LocalAutomaton, LocalAutomatons
from automaton_manager.shared import RunTimeouts

FINISH_ACTIONS = ("none", "minimize", "close", "sleep")
LAUNCH_MENU = "launch_menu"
# outcomes of a step
COMPLETED = "completed"
ERROR = "error"
TIMEOUT = "timeout"
EXITED = "exited"
STALLED = "stalled"
ABORTED = "aborted"


@dataclass(frozen=True)
class RunStep:
    automaton: str
    kind: str = "launch"
    # the launch mode key, or the macro id
    target: str = ""
    # what happens to the game when the step ends; a step that names none leaves the game alone
    onFinish: str = "none"
    # a macro's stage pick (StagePick), sent with it
    pick: dict | None = None
    # a preset stage for the account, written through the settings API right before the step: {account, values}
    preset: dict | None = None
    # the automaton treats every lock as open for this step (the user chose "Run anyway")
    ignoreLocks: bool = False


@dataclass(frozen=True)
class RunSettings:
    # seconds a step may run before its finish action runs and the queue stops; 0 turns the limit off
    launchTimeout: int = RunTimeouts.DEFAULT_LAUNCH_TIMEOUT
    # seconds of a quiet log before the window is asked whether it hangs; 0 turns the watchdog off
    stallTimeout: int = RunTimeouts.DEFAULT_STALL_TIMEOUT
    # how often the automaton is asked how the run goes
    pollInterval: float = 1.0
    # Dummy mode (Settings > Debug): every step goes to the dummy automaton (DummyRun)
    dummy: bool = False


@dataclass(frozen=True)
class StepResult:
    step: RunStep
    outcome: str
    detail: str = ""


def _ConfOpensLaunchMenu(automaton: LocalAutomaton) -> bool:
    """"- don't change -" starts the exe as is, which runs its conf's launchMode: missing, the launch menu or a mode the
    automaton does not have, the automaton opens its launch menu."""
    launchMode = AutomatonConf.General(automaton, "launchMode")
    return launchMode not in [mode.key for mode in automaton.manifest.launchModes if mode.key != LAUNCH_MENU]


def _StepProblem(step: RunStep, automatons: LocalAutomatons) -> str:
    name = step.automaton or "(unnamed)"
    automaton = automatons.Lookup(step.automaton)
    if automaton is None:
        return f"{name}: not on this PC"
    if not automaton.exe.is_file():
        return f"{name}: executable not found: {automaton.exe}"
    if automaton.manifest is None:
        return f"{name}: {automaton.problem}"
    # the launch menu would hang an unattended queue
    if (step.kind == "launch") and (step.target == LAUNCH_MENU):
        return f"{name}: no launch mode chosen - pick a launch mode for this entry"
    if (step.kind == "launch") and (step.target == "") and _ConfOpensLaunchMenu(automaton):
        return (f"{name}: no launch mode chosen (its .conf opens the launch menu) - "
                "pick a launch mode for this entry or set one in the .conf")
    if step.onFinish not in FINISH_ACTIONS:
        return f"{name}: invalid on_finish '{step.onFinish}' (expected none, minimize, close or sleep)"
    return ""


def Preflight(steps: list[RunStep], automatons: LocalAutomatons) -> list[str]:
    """The problems to fix before the run can start; none means it may."""
    problems = [problem for step in steps if (problem := _StepProblem(step, automatons))]
    # the automaton does not open the game for a macro, so nothing before or after it can be promised
    if (len(steps) > 1) and any(step.kind == "macro" for step in steps):
        problems.append("a macro runs on its own, never in a queue")
    return problems
