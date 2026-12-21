"""The per-account part of the calendar backup: each item's {accountId: state} (eventcalendar.ItemShape), which
accounts each game's card tracks (ServerConfig.calendarAccounts), the order Manage gives them (calendarAccountOrder)
and the Tracking filter (calendarTracking). A bundle is untrusted input: a state, a game's account list or a filter of
the wrong shape is skipped with a warning. A bundle with no calendarAccounts, calendarAccountOrder or calendarTracking
at all (Ultra's export) leaves the manager's own as they are."""

from __future__ import annotations

from automaton_manager.backups.BundleFormat import IsInt, IsNumber
from automaton_manager.eventcalendar.items.ItemShape import STATE_DEFAULTS
from automaton_manager.eventcalendar.sources import Games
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
            "calendarAccountOrder": {game: list(accounts)
                                     for game, accounts in context.config.calendarAccountOrder.items()},
            "calendarTracking": context.config.calendarTracking}


def _AccountLists(section: dict, key: str, what: str) -> tuple[dict[str, list], list[str]]:
    """{game: [account ids]} under `key`, the malformed games left out with a warning each."""
    submitted = section.get(key) or {}
    if not isinstance(submitted, dict):
        return {}, [f"{what} skipped: not an object"]
    lists = {game: list(accounts) for game, accounts in submitted.items()
             if (game in Games.GAME_KEYS) and isinstance(accounts, list)
             and all(isinstance(account, str) for account in accounts)}
    return lists, [f"{what} of {game!r} skipped: not a game with a list of account ids"
                   for game in submitted if game not in lists]


def ApplyChoices(context: ServerContext, section: dict, dryRun: bool) -> list[str]:
    choices, warnings = _AccountLists(section, "calendarAccounts", "tracked calendar accounts")
    order, orderWarnings = _AccountLists(section, "calendarAccountOrder", "calendar account order")
    warnings += orderWarnings
    tracking = section.get("calendarTracking") or ""
    if not isinstance(tracking, str):
        warnings.append("calendar Tracking filter skipped: not an account id")
        tracking = ""
    if not dryRun:
        if "calendarAccounts" in section:
            context.config.calendarAccounts = choices
        if "calendarAccountOrder" in section:
            context.config.calendarAccountOrder = order
        if "calendarTracking" in section:
            context.config.calendarTracking = tracking
        context.config.Save(context.dataDir)
    return warnings
