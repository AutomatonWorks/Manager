"""The per-account part of the calendar backup: each item's {accountId: state} (eventcalendar.ItemShape), which
accounts each game's card tracks (ServerConfig.calendarAccounts) and the Tracking filter (calendarTracking). A bundle
is untrusted input: a state, a game's account list or a filter of the wrong shape is skipped with a warning. A bundle
with no calendarAccounts or calendarTracking at all (Ultra's export) leaves the manager's own as they are."""

from __future__ import annotations

from automaton_manager.backups.BundleFormat import IsInt, IsNumber
from automaton_manager.eventcalendar import Games
from automaton_manager.eventcalendar.ItemShape import STATE_DEFAULTS
from automaton_manager.server.ServerContext import ServerContext

_STATE_CHECKS = {"done": lambda value: isinstance(value, bool), "done_count": IsInt}


def _ValidStateValue(field: str, value: object) -> bool:
    if field in _STATE_CHECKS:
        return _STATE_CHECKS[field](value)
    return (value is None) or IsNumber(value)


def AccountsAreValid(accounts: object) -> bool:
    """{accountId: {state field: value}} with known fields of the right types only."""
    if not isinstance(accounts, dict):
        return False
    for account, state in accounts.items():
        if (not isinstance(account, str)) or (not isinstance(state, dict)):
            return False
        if any((field not in STATE_DEFAULTS) or not _ValidStateValue(field, value) for field, value in state.items()):
            return False
    return True


def CollectChoices(context: ServerContext) -> dict:
    return {"calendarAccounts": {game: list(accounts) for game, accounts in context.config.calendarAccounts.items()},
            "calendarTracking": context.config.calendarTracking}


def _Choices(section: dict) -> tuple[dict[str, list], list[str]]:
    submitted = section.get("calendarAccounts") or {}
    if not isinstance(submitted, dict):
        return {}, ["tracked calendar accounts skipped: not an object"]
    choices = {game: list(accounts) for game, accounts in submitted.items()
               if (game in Games.GAME_KEYS) and isinstance(accounts, list)
               and all(isinstance(account, str) for account in accounts)}
    return choices, [f"tracked calendar accounts of {game!r} skipped: not a game with a list of account ids"
                     for game in submitted if game not in choices]


def ApplyChoices(context: ServerContext, section: dict, dryRun: bool) -> list[str]:
    choices, warnings = _Choices(section)
    tracking = section.get("calendarTracking") or ""
    if not isinstance(tracking, str):
        warnings.append("calendar Tracking filter skipped: not an account id")
        tracking = ""
    if not dryRun:
        if "calendarAccounts" in section:
            context.config.calendarAccounts = choices
        if "calendarTracking" in section:
            context.config.calendarTracking = tracking
        context.config.Save(context.dataDir)
    return warnings
