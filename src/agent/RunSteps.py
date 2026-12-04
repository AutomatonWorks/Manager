"""What a run is made of for the run engine (Ultra's AutomatonEntry and Settings as client/orchestrator.py read
them): the steps, the timeouts and power action from agent.json, each step's result, and the preflight that refuses a
run before anything starts.

A step is an automaton and a launch mode key. Macros run only from the dashboard's Run tab, one at a time: the
automaton does not open the game for a macro, so a queue cannot promise one.
"""

from __future__ import annotations

from dataclasses import dataclass

from automaton_manager.agent import AutomatonConf
from automaton_manager.agent.LocalAutomatons import LocalAutomaton, LocalAutomatons

FINISH_ACTIONS = ("none", "minimize", "close", "sleep")
WHEN_DONE_MODES = ("disable", "sleep", "hibernate", "shutdown")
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
    # seconds to wait for the end screen; 0 = RunSettings.launchTimeout
    timeout: int = 0
    # a macro's stage pick (StagePick), sent with it
    pick: dict | None = None
    # a preset stage for the account, written through the settings API right before the step: {account, values}
    preset: dict | None = None


@dataclass(frozen=True)
class RunSettings:
    launchTimeout: int = 1800
    # seconds of a quiet log before the window is asked whether it hangs; 0 turns the watchdog off
    stallTimeout: int = 600
    # after a fully successful queue: disable | sleep | hibernate | shutdown
    whenDone: str = "disable"
    # how often the automaton is asked how the run goes
    pollInterval: float = 1.0

    def TimeoutFor(self, step: RunStep) -> int:
        return step.timeout or self.launchTimeout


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
    if not steps:
        return ["No automatons are enabled."]
    return [problem for step in steps if (problem := _StepProblem(step, automatons))]
