"""What a run is made of for the run engine (Ultra's AutomatonEntry and Settings as client/orchestrator.py read
them): the steps, the timeouts the manager sends with the run, each step's result, and the preflight that refuses a
run before anything starts.

A step is an automaton and a launch mode key, or a macro. A macro runs only on its own, from the dashboard's Run
tab: the automaton does not open the game for a macro, so a queue cannot promise one. A launch mode that needs a stage
only runs with the preset stage the step carries, and one that ends in the game always leaves its game alone.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass

from automaton_manager.agent.automatons.AutomatonManifest import LaunchMode
from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomaton, LocalAutomatons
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
# the automaton ended the whole queue, see StepResult.haltedBy
HALT = "halt"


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
    account: str | None = None
    waitForUser: bool = False


@dataclass(frozen=True)
class RunSettings:
    # seconds a step may run before it is failed (its automaton closed, the queue going on); 0 turns the limit off
    launchTimeout: int = RunTimeouts.DEFAULT_LAUNCH_TIMEOUT
    # seconds of a quiet automaton log before the step is failed the same way; 0 turns the watchdog off
    stallTimeout: int = RunTimeouts.DEFAULT_STALL_TIMEOUT
    # how often the automaton is asked how the run goes
    pollInterval: float = 1.0
    # Dummy mode (Settings > Debug): every step goes to the dummy automaton (DummyRun)
    dummy: bool = False
    source: str = "Manual"


@dataclass(frozen=True)
class StepResult:
    step: RunStep
    outcome: str
    detail: str = ""
    # who ended the whole queue on a HALT: "user" (the panic button at the PC) or "login_limit"
    haltedBy: str = ""
    # the automaton's end reports (RunReports.Clean); empty when it only logged in, or ended with no end
    # screen and nobody stopped it
    reports: tuple[dict, ...] = ()


def _LaunchMode(step: RunStep, automaton: LocalAutomaton) -> LaunchMode | None:
    """The manifest's entry for a launch step's mode; None for a macro, or a mode the automaton does not have."""
    if (step.kind != "launch") or (automaton.manifest is None):
        return None
    return next((mode for mode in automaton.manifest.launchModes if mode.key == step.target), None)


def TargetLabel(step: RunStep, automatons: LocalAutomatons) -> str:
    """The step's launch mode or macro as the automaton words it, its key when the manifest cannot tell."""
    automaton = automatons.Lookup(step.automaton)
    if (automaton is None) or (automaton.manifest is None):
        return step.target
    if step.kind == "macro":
        labels = {macro.macroId.lower(): macro.label for macro in automaton.manifest.macros}
        return labels.get(step.target.lower(), step.target)
    mode = _LaunchMode(step, automaton)
    return step.target if (mode is None) else mode.label


def WithFinishRules(step: RunStep, automatons: LocalAutomatons) -> RunStep:
    """A mode that ends in the game opens it for the player on purpose: closing it afterwards would undo the run, so
    such a step sent with close leaves the game alone instead. Minimize and sleep stay as sent."""
    automaton = automatons.Lookup(step.automaton)
    mode = None if (automaton is None) else _LaunchMode(step, automaton)
    if (mode is not None) and mode.endsInGame and (step.onFinish == "close"):
        return dataclasses.replace(step, onFinish="none")
    return step


def _StepProblem(step: RunStep, automatons: LocalAutomatons) -> str:
    name = step.automaton or "(unnamed)"
    automaton = automatons.Lookup(step.automaton)
    if automaton is None:
        return f"{name}: not on this PC"
    if not automaton.exe.is_file():
        return f"{name}: executable not found: {automaton.exe}"
    if automaton.manifest is None:
        return f"{name}: {automaton.problem}"
    if step.waitForUser and ("queueWait" not in automaton.manifest.remoteApi.ops):
        return f"{name}: this version cannot verify the overworld for Wait for user"
    # the launch menu would hang an unattended queue
    if (step.kind == "launch") and (step.target in ("", LAUNCH_MENU)):
        return f"{name}: no launch mode chosen - pick a launch mode for this entry"
    mode = _LaunchMode(step, automaton)
    if step.account is not None:
        if (mode is None) or (step.target not in automaton.manifest.accountModes):
            return f"{name}: verified account switching is unavailable for this mode"
        if (step.preset is not None) and (step.preset.get("account") != step.account):
            return f"{name}: preset and launch accounts differ"
    # without its preset the automaton would farm whatever stage the account last had
    if (mode is not None) and mode.needsStage and (step.preset is None):
        return f"{name}: {mode.label} needs a stage - pick one for this entry"
    if step.onFinish not in FINISH_ACTIONS:
        return f"{name}: invalid on_finish '{step.onFinish}' (expected none, minimize, close or sleep)"
    return ""


def AccountProblem(automaton: str, targets: set[str], automatons: LocalAutomatons) -> str:
    try:
        reply = automatons.Settings(automaton, {"op": "accounts"})
    except Exception as error:
        return f"{automaton}: could not check launch accounts: {error}"
    if not reply.get("ok"):
        return f"{automaton}: could not check launch accounts"
    ready = {item["id"] for item in reply.get("accounts", []) if item.get("canLogin") is True}
    missing = targets - ready
    if missing:
        return f"{automaton}: check credentials and UID for account(s) {', '.join(sorted(missing))}"
    return ""


def _UnnamedAccountProblem(step: RunStep, automatons: LocalAutomatons) -> str:
    """With several accounts a step has to name one: it would run on whoever is logged in, such as the queue's last alt."""
    mode = _LaunchMode(step, automatons.Lookup(step.automaton))
    if (step.account is not None) or (mode is None) or (mode.key not in automatons.Lookup(step.automaton).manifest.accountModes):
        return ""
    try:
        reply = automatons.Settings(step.automaton, {"op": "accounts"})
    except Exception as error:
        return f"{step.automaton}: could not check launch accounts: {error}"
    return f"{step.automaton}: choose an account for {mode.label}" if (len(reply.get("accounts", [])) > 1) else ""


def Preflight(steps: list[RunStep], automatons: LocalAutomatons) -> list[str]:
    """The problems to fix before the run can start; none means it may."""
    problems = [problem for step in steps if (problem := _StepProblem(step, automatons))]
    if steps and steps[-1].waitForUser:
        problems.append("Wait for user needs a following step")
    # the automaton does not open the game for a macro, so nothing before or after it can be promised
    if (len(steps) > 1) and any(step.kind == "macro" for step in steps):
        problems.append("a macro runs on its own, never in a queue")
    if problems:
        return problems
    problems = [problem for step in steps if (problem := _UnnamedAccountProblem(step, automatons))]
    targets: dict[str, set[str]] = {}
    for step in steps:
        if step.account is not None:
            targets.setdefault(step.automaton, set()).add(step.account)
    for name, slots in targets.items():
        if problem := AccountProblem(name, slots, automatons):
            problems.append(problem)
    return problems
