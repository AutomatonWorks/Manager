"""Everything the routes share. Built once in App.CreateApp and reached from a request or a socket."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from fastapi import Request, WebSocket

from automaton_manager.auth.LoginThrottle import LoginThrottle
from automaton_manager.auth.SessionStore import SessionStore
from automaton_manager.eventcalendar.CalendarService import CalendarService
from automaton_manager.hoyolab.NotesService import NotesService
from automaton_manager.phoneaccess.PhoneAccessService import PhoneAccessService
from automaton_manager.server.access.PairRequests import PairRequests
from automaton_manager.server.clients.AgentLinks import AgentLinks
from automaton_manager.server.clients.ClientRegistry import ClientRegistry
from automaton_manager.server.DashboardState import DashboardState
from automaton_manager.server.media.VideoStreams import VideoStreams
from automaton_manager.server.ServerConfig import ServerConfig
from automaton_manager.updates.AutomatonUpdates import AutomatonUpdates
from automaton_manager.updates.ServerUpdates import ServerUpdates
from automaton_manager.webpush.PushSender import PushSender


@dataclass
class ServerContext:
    config: ServerConfig
    registry: ClientRegistry
    links: AgentLinks
    # where the server keeps its files (server.json, the settings audit, the stores)
    dataDir: Path
    calendar: CalendarService
    # dashboard logins; see server.AuthGate and routes.Auth
    sessions: SessionStore
    throttle: LoginThrottle
    # browser push notifications; see webpush.PushSender and routes.Push
    push: PushSender
    # HoYoLAB accounts, the notes poller's last result and its pushes; see hoyolab.NotesService and routes.Notes
    notes: NotesService
    # PCs asking to join with a PIN; see server.PairRequests and routes.Pair
    pairing: PairRequests
    # what each client card remembers: its dropdowns and its staged queue; see server.DashboardState
    dashboard: DashboardState
    # sends a Wake-on-LAN magic packet (server.WakeOnLan.Broadcast; the tests record it instead)
    sendPacket: Callable[[bytes], None]
    # the open video streams and which agents can send one; see server.VideoStreams and routes.Video
    video: VideoStreams
    # whether a newer image of this server is out (in a container); see updates.ServerUpdates and routes.Updates
    updates: ServerUpdates
    # newer releases of the automatons the PCs have; see updates.AutomatonUpdates and routes.Updates
    automatonUpdates: AutomatonUpdates
    # HTTPS for phones: an address of the user's or a DDNS name with its own certificate and listener; see
    # phoneaccess.PhoneAccessService and routes.PhoneAccess
    phoneAccess: PhoneAccessService


def FromRequest(request: Request) -> ServerContext:
    return request.app.state.context


def FromSocket(socket: WebSocket) -> ServerContext:
    return socket.app.state.context
