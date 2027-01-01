"""Builds the FastAPI app: the shared context is assigned here, once, and every route module only reads it."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from automaton_manager import VERSION
from automaton_manager.auth.LoginThrottle import LoginThrottle
from automaton_manager.auth.SessionStore import SessionStore
from automaton_manager.backups import BackupSchedule
from automaton_manager.eventcalendar.accounts import CalendarAccounts
from automaton_manager.eventcalendar.CalendarService import CalendarService
from automaton_manager.eventcalendar.sources import CalendarPoller
from automaton_manager.eventcalendar.sources.SourceFetch import CalendarSources, NetworkSources
from automaton_manager.headerlinks.LinkIconFill import IconFiller
from automaton_manager.headerlinks.PageFetch import FetchPage, PageFetcher
from automaton_manager.hoyolab import NotesService
from automaton_manager.hoyolab.HoyolabApi import HoyolabApi
from automaton_manager.icons import IconUpdater
from automaton_manager.icons.NpmSource import Fetch, Fetcher
from automaton_manager.phoneaccess.PhoneAccessDeps import PhoneAccessDeps
from automaton_manager.phoneaccess.PhoneAccessService import PhoneAccessService
from automaton_manager.schedules import Scheduler
from automaton_manager.server.access.AuthGate import AuthGate
from automaton_manager.server.access.PairRequests import PairRequests
from automaton_manager.server.clients import CommandDispatch, HostProbe, WakeOnLan
from automaton_manager.server.clients.AgentLinks import AgentLinks
from automaton_manager.server.clients.ClientRegistry import ClientRegistry
from automaton_manager.server.DashboardState import DashboardState
from automaton_manager.server.media import VideoStreams
from automaton_manager.server.routes import Clients, Wake
from automaton_manager.server.routes.access import AgentSocket, Auth, Pair, PhoneAccess
from automaton_manager.server.routes.calendar import Calendar, CalendarFilters, CalendarTracking
from automaton_manager.server.routes.dashboard import (
    AlertThresholds,
    HeaderLinks,
    Hsr,
    Icons,
    NoteCards,
    Notes,
    Tours,
    Zzz,
)
from automaton_manager.server.routes.maintenance import Backups, Debug, Health, Updates
from automaton_manager.server.routes.media import Push, Video
from automaton_manager.server.routes.runs import Commands, RunReports, RunTimeouts, Schedules
from automaton_manager.server.ServerConfig import ServerConfig
from automaton_manager.server.ServerContext import ServerContext
from automaton_manager.updates import AutomatonUpdates, Published
from automaton_manager.updates.AutomatonUpdates import ReleaseLookup
from automaton_manager.updates.ServerUpdates import InContainer, LatestImage, ServerUpdates
from automaton_manager.webpush.PushSender import PostToPushService, PushPost, PushSender

# the built web app (pnpm build in web/); absent in a checkout that never built it
WEB_DIR = Path(__file__).resolve().parent.parent / "webui"


@asynccontextmanager
async def _Lifespan(app: FastAPI) -> AsyncIterator[None]:
    context = app.state.context
    iconSync = IconUpdater.StartWeeklySync(context.dataDir, app.state.iconFetcher)
    poller = asyncio.create_task(CalendarPoller.RunPoller(context.calendar, context.push.Notify,
                                                           context.push.Close))
    backups = asyncio.create_task(BackupSchedule.RunBackups(context))
    historyCleanup = asyncio.create_task(context.registry.history.RunCleanup())
    notes = asyncio.create_task(NotesService.RunPoller(context.notes)) if app.state.pollNotes else None
    def DispatchScheduled(clientId: str, action: str, data: dict, wake: bool) -> Awaitable[dict]:
        return CommandDispatch.Dispatch(context, clientId, action, data, wake=wake)

    scheduler = asyncio.create_task(Scheduler.RunScheduler(context.dataDir, DispatchScheduled))
    hostProbe = asyncio.create_task(HostProbe.RunHostProbe(context.registry, app.state.ping))
    videoSessions = asyncio.create_task(VideoStreams.RunSessionChecks(context.video))
    updateChecks = asyncio.create_task(context.updates.RunChecks()) if context.updates.inContainer else None
    automatonUpdateChecks = asyncio.create_task(context.automatonUpdates.RunChecks())
    phoneAccess = asyncio.create_task(context.phoneAccess.Run())
    try:
        yield
    finally:
        poller.cancel()
        backups.cancel()
        historyCleanup.cancel()
        scheduler.cancel()
        hostProbe.cancel()
        videoSessions.cancel()
        automatonUpdateChecks.cancel()
        phoneAccess.cancel()
        if notes is not None:
            notes.cancel()
        if updateChecks is not None:
            updateChecks.cancel()
        await context.phoneAccess.Shutdown()
        await asyncio.to_thread(iconSync.Stop)


def CreateApp(config: ServerConfig, dataDir: Path, webDir: Path = WEB_DIR,
              calendarSources: CalendarSources | None = None, iconFetcher: Fetcher = Fetch,
              pageFetcher: PageFetcher = FetchPage, pushPost: PushPost = PostToPushService,
              hoyolabApi: HoyolabApi | None = None, pollNotes: bool = True,
              sendPacket: Callable[[bytes], None] = WakeOnLan.Broadcast,
              ping: HostProbe.PingHost = HostProbe.Ping, latestImage: LatestImage = Published.LatestImage,
              inContainer: bool | None = None,
              automatonRelease: ReleaseLookup = AutomatonUpdates.LatestRelease,
              phoneAccessDeps: PhoneAccessDeps | None = None) -> FastAPI:
    # no /docs or /openapi.json: they would sit outside the login
    app = FastAPI(title="Automaton Manager", version=VERSION, lifespan=_Lifespan, docs_url=None, redoc_url=None,
                  openapi_url=None)
    push = PushSender(dataDir, pushPost)
    notes = NotesService.NotesService(dataDir, config, hoyolabApi or HoyolabApi(), push.Notify, push.Close)
    calendar = CalendarService(dataDir, config.games, lambda: config.Save(dataDir),
                               calendarSources or NetworkSources(), thresholdOverrides=config.thresholds,
                               sourceSwitches=config.calendarSources, pollHours=lambda: config.calendarPollHours,
                               tracking=lambda: CalendarAccounts.Track(notes.accounts.Load(), config.calendarAccounts,
                                                                       config.calendarTracking,
                                                                       config.calendarAccountOrder,
                                                                       config.notesCards, config.notesNotify))
    sessions = SessionStore(dataDir)
    links = AgentLinks()
    # inContainer None: what the environment says (the image sets it); the tests set it themselves
    updates = ServerUpdates(dataDir, latestImage, push.Notify, push.Close,
                            InContainer() if (inContainer is None) else inContainer)
    registry = ClientRegistry(dataDir)
    automatonUpdates = AutomatonUpdates.AutomatonUpdates(dataDir, registry.List, automatonRelease, push.Notify,
                                                         push.Close)
    app.state.context = ServerContext(config=config, registry=registry, links=links,
                                      dataDir=dataDir, calendar=calendar, sessions=sessions,
                                      throttle=LoginThrottle(), push=push, notes=notes,
                                      pairing=PairRequests(), dashboard=DashboardState(dataDir),
                                      sendPacket=sendPacket, video=VideoStreams.VideoStreams(links, sessions.IsValid),
                                      updates=updates, automatonUpdates=automatonUpdates,
                                      phoneAccess=PhoneAccessService(dataDir, app, phoneAccessDeps))
    # off in the tests that drive RefreshOnce themselves
    app.state.pollNotes = pollNotes
    app.state.iconFetcher = iconFetcher
    app.state.ping = ping
    app.state.linkIcons = IconFiller(dataDir, pageFetcher)
    app.middleware("http")(AuthGate)
    app.include_router(Health.router)
    app.include_router(Auth.router)
    app.include_router(Clients.router)
    app.include_router(Pair.router)
    app.include_router(AgentSocket.router)
    app.include_router(Commands.router)
    app.include_router(RunReports.router)
    app.include_router(RunTimeouts.router)
    app.include_router(Video.router)
    app.include_router(Schedules.router)
    app.include_router(Wake.router)
    app.include_router(Zzz.router)
    app.include_router(Hsr.router)
    app.include_router(Calendar.router)
    app.include_router(CalendarFilters.router)
    app.include_router(CalendarTracking.router)
    app.include_router(AlertThresholds.router)
    app.include_router(Notes.router)
    app.include_router(NoteCards.router)
    app.include_router(Icons.router)
    app.include_router(HeaderLinks.router)
    app.include_router(Debug.router)
    app.include_router(Backups.router)
    app.include_router(Push.router)
    app.include_router(Tours.router)
    app.include_router(Updates.router)
    app.include_router(PhoneAccess.router)
    if webDir.is_dir():
        app.mount("/", StaticFiles(directory=webDir, html=True), name="web")
    return app
