"""The header links' part of a backup: the links, the header and game notes icon sizes and the restyle switch (Ultra's
_apply_links).

A bundle is untrusted: a URL that is not http(s) is dropped (it lands in an <a href>), an unknown link type degrades
to untyped, and an id that could not name a file in link_icons/ drops the link.
"""

from __future__ import annotations

import re

from automaton_manager.backups.BundleFormat import IsInt
from automaton_manager.eventcalendar.sources import Games
from automaton_manager.headerlinks import LinkIconCache
from automaton_manager.headerlinks.LinkTypes import LINK_TYPE_LABELS, MAX_ICON_SIZE, MIN_ICON_SIZE
from automaton_manager.headerlinks.PageFetch import IsSafeUrl
from automaton_manager.server.ServerContext import ServerContext

# the id names the link's cached favicon file
LINK_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def Collect(context: ServerContext) -> dict:
    config = context.config
    return {"customLinks": [dict(link) for link in config.customLinks], "linkIconSize": config.linkIconSize,
            "noteLinkIconSize": config.noteLinkIconSize, "linkIconRestyle": config.linkIconRestyle}


def _SafeUrl(url: object) -> str:
    return url if (isinstance(url, str) and IsSafeUrl(url)) else ""


def _Sanitized(raw: object) -> dict | None:
    if (not isinstance(raw, dict)) or (not isinstance(raw.get("id"), str)) or (not LINK_ID_RE.match(raw["id"])):
        return None
    gameLinks = raw.get("gameLinks") if isinstance(raw.get("gameLinks"), dict) else {}
    name = raw.get("name")
    return {"id": raw["id"], "name": name if isinstance(name, str) else "", "url": _SafeUrl(raw.get("url")),
            "favicon": _SafeUrl(raw.get("favicon")),
            "type": raw["type"] if (raw.get("type") in LINK_TYPE_LABELS) else "",
            "gameLinks": {game: _SafeUrl(url) for game, url in gameLinks.items() if game in Games.GAME_KEYS}}


def _SanitizedLinks(rawLinks: list) -> list[dict]:
    links: list[dict] = []
    for raw in rawLinks:
        link = _Sanitized(raw)
        if (link is not None) and all(kept["id"] != link["id"] for kept in links):
            links.append(link)
    return links


def _DropStaleIcons(context: ServerContext, links: list[dict]) -> None:
    """A link that is gone, or now points at another favicon, loses its cached copy; the icon fill fetches the
    new one."""
    restored = {link["id"]: link["favicon"] for link in links}
    for link in context.config.customLinks:
        if restored.get(link["id"]) != link["favicon"]:
            LinkIconCache.DropIcon(context.dataDir, link["id"])


def Apply(context: ServerContext, section: dict, dryRun: bool) -> tuple[dict, list[str]]:
    rawLinks = section.get("customLinks") or []
    links = _SanitizedLinks(rawLinks)
    warnings = []
    if len(links) < len(rawLinks):
        warnings.append(f"{len(rawLinks) - len(links)} link(s) skipped: missing, malformed or repeated id")
    if not dryRun:
        _DropStaleIcons(context, links)
        config = context.config
        config.customLinks = links
        size = section.get("linkIconSize")
        if IsInt(size):
            config.linkIconSize = max(MIN_ICON_SIZE, min(MAX_ICON_SIZE, size))
        noteSize = section.get("noteLinkIconSize")
        if IsInt(noteSize):
            config.noteLinkIconSize = max(MIN_ICON_SIZE, min(MAX_ICON_SIZE, noteSize))
        restyle = section.get("linkIconRestyle")
        if isinstance(restyle, bool):
            config.linkIconRestyle = restyle
        config.Save(context.dataDir)
    return {"set": len(links)}, warnings
