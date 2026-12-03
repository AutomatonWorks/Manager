"""Settings > Links: the custom links in the header, their display order, the icon size and restyle switch, and the
manager's own copy of each favicon.

  GET    /api/links                -> {links: [{id, name, url, favicon, type, gameLinks, icon}], types: {key: label},
                                      defaultType}
  POST   /api/links                LinkBody  -> the link
  PUT    /api/links/order          OrderBody -> {links}
  GET    /api/links/settings       -> {size, restyle}
  PUT    /api/links/settings       IconSettingsBody -> {size, restyle}
  PUT    /api/links/{linkId}       LinkBody  -> the link
  DELETE /api/links/{linkId}       -> {ok}
  GET    /api/links/{linkId}/icon  -> the cached favicon (404 while there is none)

`icon` is the manager's copy of the favicon; the page falls back to the remote `favicon` only while it is missing.
"""

from __future__ import annotations

import logging
import secrets
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from automaton_manager.headerlinks import FaviconProbe, LinkIconCache
from automaton_manager.headerlinks.LinkIconFill import IconFiller
from automaton_manager.headerlinks.PageFetch import IsSafeUrl
from automaton_manager.server import ServerContext

log = logging.getLogger("automaton_manager.server")

router = APIRouter()

# What a link is. The key is stored, the label only shown, so a label can be reworded without touching a saved link.
LINK_TYPE_LABELS = {"pull_tracker": "Pull tracker", "map": "Map", "information": "Information",
                    "content_creator": "Content creator", "social_network": "Social network"}
DEFAULT_LINK_TYPE = "information"
MIN_ICON_SIZE = 10
MAX_ICON_SIZE = 64
# a third-party SVG opened directly must not run script as the dashboard
ICON_HEADERS = {
    "Cache-Control": "max-age=86400",
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
    "X-Content-Type-Options": "nosniff",
}


class LinkBody(BaseModel):
    name: str = Field(min_length=1)
    # "" is allowed when gameLinks has at least one entry
    url: str = ""
    # "" finds one from the URL
    favicon: str = ""
    # "" is untyped
    type: Literal["", *LINK_TYPE_LABELS] = ""
    # {game: url}: per-game variants; the header icon then opens a menu
    gameLinks: dict[str, str] = {}


class OrderBody(BaseModel):
    order: list[str]


class IconSettingsBody(BaseModel):
    size: int
    restyle: bool


def _Filler(request: Request) -> IconFiller:
    return request.app.state.linkIcons


def _CheckScheme(url: str) -> None:
    if url and not IsSafeUrl(url):
        raise HTTPException(422, "links must start with http:// or https://")


def _LinkFields(body: LinkBody, request: Request) -> dict:
    if (not body.url) and (not body.gameLinks):
        raise HTTPException(422, "need a URL or at least one per-game link")
    for url in (body.url, body.favicon, *body.gameLinks.values()):
        _CheckScheme(url)
    favicon = body.favicon.strip()
    if not favicon:
        # a link with only per-game URLs still needs one to find a favicon from; the first is as good as any
        favicon = FaviconProbe.FindFavicon(_Filler(request).fetcher, body.url or next(iter(body.gameLinks.values())))
        if not favicon:
            raise HTTPException(422, "couldn't find a favicon for that URL. Set one manually.")
    # every key a link has, rebuilt from the request: a key left out here is lost on the next edit
    return {"name": body.name, "url": body.url, "favicon": favicon, "type": body.type,
            "gameLinks": dict(body.gameLinks)}


def _WithIcon(request: Request, link: dict) -> dict:
    return {**link, "icon": LinkIconCache.IconSrc(ServerContext.FromRequest(request).dataDir, link)}


def _Settings(request: Request) -> dict:
    config = ServerContext.FromRequest(request).config
    return {"size": config.linkIconSize, "restyle": config.linkIconRestyle}


def _SaveLinks(request: Request, links: list[dict]) -> None:
    context = ServerContext.FromRequest(request)
    context.config.customLinks = links
    context.config.Save(context.dataDir)


def _StoreIcon(request: Request, link: dict) -> None:
    filler = _Filler(request)
    LinkIconCache.StoreIcon(filler.dataDir, filler.fetcher, link["id"], link["favicon"])


@router.get("/api/links")
def GetLinks(request: Request) -> dict:
    links = ServerContext.FromRequest(request).config.customLinks
    _Filler(request).FillMissing(links)
    return {"links": [_WithIcon(request, link) for link in links], "types": LINK_TYPE_LABELS,
            "defaultType": DEFAULT_LINK_TYPE}


@router.post("/api/links")
def AddLink(body: LinkBody, request: Request) -> dict:
    link = {"id": secrets.token_hex(4), **_LinkFields(body, request)}
    _SaveLinks(request, [*ServerContext.FromRequest(request).config.customLinks, link])
    _StoreIcon(request, link)
    log.info("header link %s added", link["id"])
    return _WithIcon(request, link)


# registered before /api/links/{linkId}: routes match in order, and {linkId} would take "order" and "settings"
@router.put("/api/links/order")
def ReorderLinks(body: OrderBody, request: Request) -> dict:
    links = ServerContext.FromRequest(request).config.customLinks
    byId = {link["id"]: link for link in links}
    # unknown ids are ignored; a link the request left out goes last instead of being dropped
    reordered = [byId[linkId] for linkId in body.order if linkId in byId]
    reordered += [link for link in links if link["id"] not in body.order]
    _SaveLinks(request, reordered)
    return {"links": [_WithIcon(request, link) for link in reordered]}


@router.get("/api/links/settings")
def GetIconSettings(request: Request) -> dict:
    return _Settings(request)


@router.put("/api/links/settings")
def SetIconSettings(body: IconSettingsBody, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    context.config.linkIconSize = max(MIN_ICON_SIZE, min(MAX_ICON_SIZE, body.size))
    context.config.linkIconRestyle = body.restyle
    context.config.Save(context.dataDir)
    return _Settings(request)


@router.put("/api/links/{linkId}")
def EditLink(linkId: str, body: LinkBody, request: Request) -> dict:
    links = ServerContext.FromRequest(request).config.customLinks
    if not any(link["id"] == linkId for link in links):
        raise HTTPException(404, "no such link")
    updated = {"id": linkId, **_LinkFields(body, request)}
    _SaveLinks(request, [updated if (link["id"] == linkId) else link for link in links])
    # fetched again even when the URL is the same: the edit may well have been "that icon is wrong"
    _StoreIcon(request, updated)
    return _WithIcon(request, updated)


@router.delete("/api/links/{linkId}")
def DeleteLink(linkId: str, request: Request) -> dict:
    context = ServerContext.FromRequest(request)
    _SaveLinks(request, [link for link in context.config.customLinks if link["id"] != linkId])
    LinkIconCache.DropIcon(context.dataDir, linkId)
    return {"ok": True}


@router.get("/api/links/{linkId}/icon")
def LinkIcon(linkId: str, request: Request) -> FileResponse:
    path = LinkIconCache.CachedIcon(ServerContext.FromRequest(request).dataDir, linkId)
    if path is None:
        raise HTTPException(404, "no cached icon for that link")
    return FileResponse(path, media_type=LinkIconCache.TYPE_BY_EXT.get(path.suffix, "image/png"), headers=ICON_HEADERS)
