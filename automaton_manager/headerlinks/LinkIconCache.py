"""The manager's own copy of each header link's favicon, in link_icons/ inside the data folder, served by the manager
itself. The page then talks to one origin only: it renders on a phone with no route to the internet, and a content
blocker does not mistake a LAN dashboard reaching out to other domains for cross-site tracking."""

from __future__ import annotations

from pathlib import Path

from automaton_manager.headerlinks.PageFetch import PageFetcher

ICON_DIR = "link_icons"
MAX_ICON_BYTES = 1_000_000

EXT_BY_TYPE = {
    "image/png": ".png", "image/jpeg": ".jpg", "image/jpg": ".jpg",
    "image/gif": ".gif", "image/webp": ".webp", "image/svg+xml": ".svg",
    "image/x-icon": ".ico", "image/vnd.microsoft.icon": ".ico",
}
TYPE_BY_EXT = {".png": "image/png", ".jpg": "image/jpeg", ".gif": "image/gif",
               ".webp": "image/webp", ".svg": "image/svg+xml", ".ico": "image/x-icon"}
MAGIC_EXTS = ((b"\x89PNG\r\n\x1a\n", ".png"), (b"GIF8", ".gif"), (b"\xff\xd8\xff", ".jpg"), (b"\x00\x00\x01\x00", ".ico"))


def SniffExt(contentType: str, data: bytes) -> str | None:
    """The declared type first, then the bytes: favicons come as text/plain or application/octet-stream often enough
    that the header alone would refuse a good icon."""
    ext = EXT_BY_TYPE.get(contentType.split(";")[0].strip().lower())
    if ext:
        return ext
    for magic, magicExt in MAGIC_EXTS:
        if data.startswith(magic):
            return magicExt
    if data.startswith(b"RIFF") and (data[8:12] == b"WEBP"):
        return ".webp"
    head = data[:200].lstrip().lower()
    if head.startswith(b"<svg") or (head.startswith(b"<?xml") and (b"<svg" in data[:1000].lower())):
        return ".svg"
    return None


def _IconDir(dataDir: Path) -> Path:
    return dataDir / ICON_DIR


def _Copies(dataDir: Path, linkId: str) -> list[Path]:
    # compared by stem, not globbed: the id comes from the URL, and "*" or "..\" must not reach another file
    directory = _IconDir(dataDir)
    if (not linkId) or (not directory.is_dir()):
        return []
    return sorted(path for path in directory.iterdir() if path.is_file() and (path.stem == linkId))


def CachedIcon(dataDir: Path, linkId: str) -> Path | None:
    copies = _Copies(dataDir, linkId)
    return copies[0] if copies else None


def DropIcon(dataDir: Path, linkId: str) -> None:
    for path in _Copies(dataDir, linkId):
        path.unlink(missing_ok=True)


def StoreIcon(dataDir: Path, fetcher: PageFetcher, linkId: str, url: str) -> Path | None:
    """None when the site was unreachable or answered with something that is not an image: the page keeps the remote
    URL meanwhile and the background fill retries later."""
    if not (linkId and url):
        return None
    page = fetcher(url, MAX_ICON_BYTES)
    if (page is None) or (len(page.body) > MAX_ICON_BYTES):
        return None
    ext = SniffExt(page.contentType, page.body)
    if not ext:
        return None
    DropIcon(dataDir, linkId)
    directory = _IconDir(dataDir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{linkId}{ext}"
    path.write_bytes(page.body)
    return path


def IconSrc(dataDir: Path, link: dict) -> str:
    """The page's URL for a link's copy, or "" while there is none. The mtime query makes a re-fetched icon show up
    in a browser that cached the old one for a day."""
    path = CachedIcon(dataDir, link.get("id", ""))
    if path is None:
        return ""
    return f"/api/links/{link['id']}/icon?v={int(path.stat().st_mtime)}"
