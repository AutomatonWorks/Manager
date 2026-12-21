"""The icon library's routes. Open to the page like the rest of the API: an icon is page furniture, and everything
is served by the manager itself, so the page never reaches a third-party origin.

  GET /api/icons/status                      -> {ready, packs, release, updated, due, scheduled, syncing, lastError}
  GET /api/icons/packs                       -> {prefix: {name, total, category, ...}}
  GET /api/icons/pack/{prefix}               -> {"prefix", "names": [name, ...]}
  GET /api/icons/search?query=&limit=&prefix -> {"icons": ["prefix:name", ...]}
  GET /api/icons/svg/{prefix}/{name}         -> the icon as an SVG image (404 for an emoji or an unknown icon)
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response

from automaton_manager.icons import IconQuery, IconStore, IconSvg, IconUpdater
from automaton_manager.icons.IconValue import ICON_RE
from automaton_manager.server import ServerContext

router = APIRouter()

MAX_RESULTS = 999
# what a browser may keep: icons never change under one name in practice, and a sandboxed SVG opened directly
# cannot run script as the dashboard
SVG_HEADERS = {
    "Cache-Control": "max-age=86400",
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
    "X-Content-Type-Options": "nosniff",
}


def _Root(request: Request):
    return IconStore.LibraryDir(ServerContext.FromRequest(request).dataDir)


@router.get("/api/icons/status")
def Status(request: Request) -> dict:
    return IconUpdater.Status(_Root(request))


@router.get("/api/icons/packs")
def Packs(request: Request) -> dict:
    return IconQuery.Collections(_Root(request))


@router.get("/api/icons/pack/{prefix}")
def PackNames(prefix: str, request: Request) -> dict:
    return {"prefix": prefix, "names": IconQuery.PackNames(_Root(request), prefix)}


@router.get("/api/icons/search")
def Search(request: Request, query: str, limit: int = Query(MAX_RESULTS, ge=1, le=MAX_RESULTS),
           prefix: str = "") -> dict:
    return {"icons": IconQuery.Search(_Root(request), query, limit, prefix)}


@router.get("/api/icons/svg/{prefix}/{name}")
def Svg(prefix: str, name: str, request: Request) -> Response:
    if not ICON_RE.match(f"{prefix}:{name}"):
        raise HTTPException(404, "no such icon")
    found = IconQuery.LoadIcon(_Root(request), prefix, name)
    svg = IconSvg.RenderSvg(*found) if (found is not None) else None
    if svg is None:
        raise HTTPException(404, "no such icon")
    return Response(svg, media_type="image/svg+xml", headers=SVG_HEADERS)
