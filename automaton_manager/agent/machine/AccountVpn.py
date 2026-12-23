"""Which accounts log in through Windscribe, for the one PC whose agent.json says so (no setting shows it):

  "vpn": {"ZZZ-Automaton": {"1": "Prado", "2": "Prado"}}     automaton -> {account slot: windscribe-cli location}

An account that is not listed, of an automaton that is, logs in from the PC's own address. An automaton that is not
listed never touches the VPN. StepRunner only asks while its game has no account logged in: before it opens a closed
game, or when the automaton waits at the login form. An account logged in through the VPN never loses it: another
game's switch closes that account's game first, and the end of a run leaves the VPN on until that game closes.
"""

from __future__ import annotations

import logging
import socket
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from automaton_manager.shared.WindowLog import SHOWN_IN_WINDOW

CLI = Path("C:/Program Files/Windscribe/windscribe-cli.exe")
SWITCH_SECONDS = 60
# windscribe-cli says it is done while connections still drop: this many checks in a row must work before a game goes on
STEADY_CHECKS = 10
CHECK_SECONDS = 1.0
SETTLE_SECONDS = 60
GAME_SITE = ("www.hoyoverse.com", 443)
CLOSED_CHECK_SECONDS = 2.0

log = logging.getLogger("automaton_manager.run")


def RunCli(*args: str) -> tuple[int, str]:
    """windscribe-cli's exit code and output; connect and disconnect return once they are done."""
    done = subprocess.run([str(CLI), *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=SWITCH_SECONDS, creationflags=subprocess.CREATE_NO_WINDOW, check=False)
    return done.returncode, (done.stdout + done.stderr).strip()


def IsOnline() -> bool:
    try:
        socket.create_connection(GAME_SITE, timeout=3).close()
    except OSError:
        return False
    return True


def _Routes(raw: object) -> dict[str, dict[str, str]]:
    if not isinstance(raw, dict):
        return {}
    return {automaton: {str(slot): place for slot, place in accounts.items()
                        if isinstance(place, str) and place and (not place.startswith("-"))}
            for automaton, accounts in raw.items() if isinstance(accounts, dict)}


@dataclass(frozen=True)
class AccountGame:
    """The game an account logs into. Close says why it is still open, "" when it closed."""

    IsOpen: Callable[[], bool]
    Close: Callable[[], str]


class AccountVpn:
    def __init__(self, routes: object = None, runCli: Callable[..., tuple[int, str]] = RunCli,
                 isOnline: Callable[[], bool] = IsOnline) -> None:
        self._routes = _Routes(routes)
        self._runCli = runCli
        self._isOnline = isOnline
        # a switch whose connection has not been seen steady yet
        self._isSettling = False
        # the location this run connected to, "" when it did not
        self._connectedTo = ""
        # automaton -> (location, game) for every account that logged in through the VPN
        self._games: dict[str, tuple[str, AccountGame]] = {}
        self._lock = threading.Lock()
        # goes up with every switch and release: a release still waiting for a game gives up when it is not the last
        self._turn = 0

    def Covers(self, automatonId: str) -> bool:
        return automatonId in self._routes

    def SwitchFor(self, automatonId: str, account: str, game: AccountGame) -> str:
        """The connection that account logs in from, asked for while `game` has no account logged in. Why it could not
        be set, "" when it is."""
        location = self._routes[automatonId].get(account, "")
        with self._lock:
            self._turn += 1
            self._games.pop(automatonId, None)
            problem = self._CloseGamesOutside(location) or self._Switch(location) or self._Settle()
            if location and (not problem):
                self._games[automatonId] = (location, game)
            return problem

    def Release(self) -> None:
        """The run is over: a VPN it connected goes off once no game has an account logged in through it."""
        with self._lock:
            self._turn += 1
            turn = self._turn
        if self._TryRelease(turn):
            return
        log.info("VPN: stays connected to %s until %s's game closes.", self._connectedTo, ", ".join(self._games),
                 extra=SHOWN_IN_WINDOW)
        threading.Thread(target=self._ReleaseOnceClosed, args=(turn,), name="vpn-release", daemon=True).start()

    def _ReleaseOnceClosed(self, turn: int) -> None:
        while not self._TryRelease(turn):
            time.sleep(CLOSED_CHECK_SECONDS)

    def _TryRelease(self, turn: int) -> bool:
        """False while a game still needs the VPN."""
        with self._lock:
            if turn != self._turn:
                return True
            if any(game.IsOpen() for _location, game in self._games.values()):
                return False
            self._games.clear()
            if self._connectedTo:
                self._Switch("")
            return True

    def _CloseGamesOutside(self, location: str) -> str:
        """Closes the games whose account logged in through another location, which would lose it now."""
        for automatonId, (used, game) in list(self._games.items()):
            if used == location:
                continue
            if game.IsOpen():
                log.info("VPN: closing %s's game, its account is logged in through %s.", automatonId, used,
                         extra=SHOWN_IN_WINDOW)
                problem = game.Close()
                if problem:
                    return f"the VPN is still in use by {automatonId}: {problem}"
            del self._games[automatonId]
        return ""

    def _Switch(self, location: str) -> str:
        try:
            if self._IsAlready(location):
                return ""
            exitCode, output = self._runCli(*(("connect", location) if location else ("disconnect",)))
        except (OSError, subprocess.SubprocessError) as error:
            exitCode, output = 1, str(error)
        if exitCode != 0:
            problem = f"the VPN could not {f'connect to {location}' if location else 'disconnect'}"
            log.warning("%s: %s", problem, output, extra=SHOWN_IN_WINDOW)
            return problem
        self._connectedTo = location
        self._isSettling = True
        log.info("VPN: %s.", f"connected to {location}" if location else "disconnected", extra=SHOWN_IN_WINDOW)
        return ""

    def _Settle(self) -> str:
        if not self._isSettling:
            return ""
        steady = 0
        deadline = time.monotonic() + SETTLE_SECONDS
        while steady < STEADY_CHECKS:
            if time.monotonic() >= deadline:
                problem = "the connection did not settle after the VPN switch"
                log.warning("%s", problem, extra=SHOWN_IN_WINDOW)
                return problem
            time.sleep(CHECK_SECONDS)
            steady = (steady + 1) if self._isOnline() else 0
        self._isSettling = False
        log.info("VPN: the connection is steady.", extra=SHOWN_IN_WINDOW)
        return ""

    def _IsAlready(self, location: str) -> bool:
        _exitCode, status = self._runCli("status")
        connection = next((line.partition(":")[2].strip() for line in status.splitlines()
                           if line.startswith("Connection:")), "")
        if location:
            # status names the city, not the server: only a connection made here is known to be the right one
            return (location == self._connectedTo) and connection.startswith("Connected to")
        return connection == "Disconnected"
