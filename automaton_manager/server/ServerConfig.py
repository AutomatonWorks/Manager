"""The server's own settings, in server.json inside the data folder. A missing file starts from the defaults and gets
a fresh agent token."""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock

from automaton_manager.alerts import Thresholds
from automaton_manager.eventcalendar.sources import CalendarRefresh, Games, SourceSwitches
from automaton_manager.shared import RunTimeouts
from automaton_manager.shared.JsonConfig import ConfigUnreadable, ReadConfig, WriteConfig

FILE_NAME = "server.json"
DEFAULT_PORT = 8420
MIN_POLL_SECONDS = 30

_SAVE_LOCK = Lock()


@dataclass
class ServerConfig:
    host: str = "127.0.0.1"
    port: int = DEFAULT_PORT
    # what client agents present to connect; generated on the first start
    agentToken: str = ""
    # {game: {label, order, region}}; see eventcalendar.Games
    games: dict[str, dict] = field(default_factory=Games.DefaultGameSettings)
    # {game: {line: {field: value}}}: only the alert thresholds the user changed; see alerts.Thresholds
    thresholds: dict[str, dict] = field(default_factory=dict)
    # the header's custom links, in display order: [{id, name, url, favicon, type, gameLinks}]; see routes.HeaderLinks
    customLinks: list[dict] = field(default_factory=list)
    # the header link icons' size in px, the game notes cards' link icons' size in px, and whether they are
    # flattened to grayscale
    linkIconSize: int = 20
    noteLinkIconSize: int = 32
    linkIconRestyle: bool = True
    # hours between fetches of the calendar's sources (Ennead, the AutomatonWorks API)
    calendarPollHours: float = CalendarRefresh.DEFAULT_POLL_HOURS
    # {source: on}, one switch per calendar source for every game; see eventcalendar.SourceSwitches
    calendarSources: dict[str, bool] = field(default_factory=SourceSwitches.DefaultSources)
    # {game: [account ids]} each Events & Reminders card tracks; a game with no entry follows
    # eventcalendar.CalendarAccounts.Track
    calendarAccounts: dict[str, list] = field(default_factory=dict)
    # the Tracking filter of Events & Reminders: one account's id, "" for every account
    calendarTracking: str = ""
    # {game: [account ids]}: the order Manage gives each game's accounts; see eventcalendar.CalendarAccounts
    calendarAccountOrder: dict[str, list] = field(default_factory=dict)
    # scheduled backups into <data>/backups; see backups.BackupSchedule
    backupAuto: bool = True
    backupIntervalHours: float = 12
    # how many scheduled backups to keep; manual ones are never pruned
    backupKeep: int = 16
    # epoch of the last successful scheduled backup, so one missed while the manager was off runs at the next start
    backupAutoLast: float = 0.0
    # seconds between HoYoLAB notes polls, at least MIN_POLL_SECONDS; see hoyolab.NotesService
    managerPollInterval: int = 300
    # game keys left out of notes polling, the notes pane and their pushes
    mutedGames: list[str] = field(default_factory=list)
    # {game: [line labels]} hidden from the notes pane (and silenced in its pushes)
    notesHidden: dict[str, list] = field(default_factory=dict)
    # {cardKey: shown} the user chose in Game notes > Manage; a card with no entry follows hoyolab.NoteCards.IsShown
    notesCards: dict[str, bool] = field(default_factory=dict)
    # {cardKey: notify} chosen there too, for its tracker alerts and event reminders; see hoyolab.NoteCards.IsNotified
    notesNotify: dict[str, bool] = field(default_factory=dict)
    # the note cards' order the user dragged them into, as card keys; a card not listed goes after the listed ones
    notesOrder: list[str] = field(default_factory=list)
    # game-note cards per row on a wide screen (1-3)
    notesColumns: int = 2
    # {userId: [tour ids]}: the web's guided tours each login user has finished or skipped (routes.Tours)
    toursSeen: dict[str, list] = field(default_factory=dict)
    # sent with every run order (shared.RunTimeouts): seconds to wait for a step's end screen, and of a quiet log
    # before the game is checked for a hang (0 = no watchdog)
    launchTimeout: int = RunTimeouts.DEFAULT_LAUNCH_TIMEOUT
    stallTimeout: int = RunTimeouts.DEFAULT_STALL_TIMEOUT
    # run orders carry "dummy": the agent runs its test automaton instead of the real one (Settings > Debug)
    debugDummyMode: bool = False
    # {clientId: MAC} set on the dashboard; wins over the MAC the agent reports, which can be a virtual adapter that
    # never wakes the physical machine (server.WakeOnLan)
    wolMacs: dict[str, str] = field(default_factory=dict)
    # a coturn for watching a PC from outside its LAN (server.IceServers): its host, and the shared secret it checks
    # credentials against (use-auth-secret). Empty host: LAN only. Edited in this file only, as in Ultra.
    turnHost: str = ""
    turnSecret: str = ""

    @classmethod
    def Load(cls, dataDir: Path) -> ServerConfig:
        config = ReadConfig(cls, dataDir / FILE_NAME)
        try:
            config.games = Games.NormalizeGameSettings(config.games)
            config.calendarSources = SourceSwitches.NormalizeSources(config.calendarSources)
            config.thresholds = Thresholds.Overrides(config.thresholds)
            RunTimeouts.Check({"launchTimeout": config.launchTimeout, "stallTimeout": config.stallTimeout},
                              RunTimeouts.Defaults())
        except (Games.BadGameSettings, SourceSwitches.BadSource, Thresholds.BadThresholds,
                RunTimeouts.BadTimeouts) as error:
            raise ConfigUnreadable(f"{dataDir / FILE_NAME}: {error}") from error
        if config.agentToken == "":
            config.agentToken = secrets.token_urlsafe(32)
            config.Save(dataDir)
        if config.turnSecret == "":
            config.turnSecret = secrets.token_urlsafe(32)
            config.Save(dataDir)
        return config

    def Save(self, dataDir: Path) -> None:
        # A background save must not replace a newer route save with its older snapshot.
        with _SAVE_LOCK:
            WriteConfig(self, dataDir / FILE_NAME)
