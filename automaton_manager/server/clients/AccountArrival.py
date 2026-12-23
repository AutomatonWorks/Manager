"""What a HoYoLAB account brings when a client adds it, or turns one of its games on: each new (account, game) pair
starts on everywhere the dashboard can switch it off. Its note card shows and notifies, the game's Events & Reminders
card tracks it, and the game itself is switched on in Settings > Games. A choice made for the same pair before it was deleted does
not survive its return.

The accounts' merge and the turn-on run under one lock, so two clients pushing at once never see each other's pairs
as their own new ones.
"""

from __future__ import annotations

import logging
import threading

from automaton_manager.eventcalendar.accounts import CalendarAccounts
from automaton_manager.eventcalendar.sources import Games
from automaton_manager.hoyolab.NoteCards import AllowedPairs, NotePair
from automaton_manager.server.ServerContext import ServerContext

log = logging.getLogger("automaton_manager.server")

_lock = threading.Lock()


def MergeFromClient(context: ServerContext, clientId: str, accounts: list, saved: bool) -> bool:
    """AccountStore.MergeFromClient, then every pair it added turned on. True when the stored accounts changed."""
    store = context.notes.accounts
    with _lock:
        before = {pair.key for pair in AllowedPairs(store.Load())}
        changed = store.MergeFromClient(clientId, accounts, saved)
        if changed:
            added = [pair for pair in AllowedPairs(store.Load()) if pair.key not in before]
            if added:
                _TurnOn(context, added)
    return changed


def _TurnOn(context: ServerContext, pairs: list[NotePair]) -> None:
    config = context.config
    turnedOn = {pair.key: True for pair in pairs}
    config.notesCards = {**config.notesCards, **turnedOn}
    config.notesNotify = {**config.notesNotify, **turnedOn}
    for pair in pairs:
        # one at a time: each switch starts from the choices the previous one stored
        config.calendarAccounts = CalendarAccounts.SetTracked(context.calendar.Tracking(), config.calendarAccounts,
                                                              pair.game, pair.accountId, True)
    games = {pair.game for pair in pairs}
    if any(not config.games[game]["enabled"] for game in games):
        context.calendar.SetGameLayout([(game, config.games[game]["enabled"] or (game in games))
                                        for game in Games.OrderedGames(config.games)])
    config.Save(context.dataDir)
    log.info("new HoYoLAB account games turned on: %s", ", ".join(sorted(games)))
