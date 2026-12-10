"""Favicon discovery for a header link that did not name one: the page's own <link> tags first, then a handful of
common paths off the site's root."""

from __future__ import annotations

import re
import urllib.parse

from automaton_manager.headerlinks.PageFetch import PageFetcher

FAVICON_CANDIDATES = (
    "/favicon.ico", "/favicon.png", "/apple-touch-icon.png",
    "/img/icons/favicon.ico", "/img/icons/favicon.png",
    "/img/favicon.ico", "/img/favicon.png",
    "/icon/favicon.ico", "/icon/favicon.png",
    "/images/favicon.ico", "/images/favicon.png",
)
PAGE_LIMIT = 200_000
ICON_LIMIT = 1_000_000

LINK_TAG_RE = re.compile(r"<link\b[^>]*>", re.IGNORECASE)
REL_ICON_RE = re.compile(r'rel=["\']?(?:shortcut\s+)?icon["\']?', re.IGNORECASE)
REL_APPLE_RE = re.compile(r'rel=["\']?apple-touch-icon["\']?', re.IGNORECASE)
HREF_RE = re.compile(r'href=["\']([^"\']+)["\']', re.IGNORECASE)


def _LooksLikeImage(contentType: str, candidate: str) -> bool:
    # A 200 alone proves nothing: SPA catch-all routing and "soft 404" pages answer every path with the homepage.
    # .ico is often served as application/octet-stream, missing from the server's mime.types.
    kind = contentType.split(";")[0].strip().lower()
    if kind.startswith("image/"):
        return True
    return candidate.endswith(".ico") and (kind == "application/octet-stream")


def _Probe(fetcher: PageFetcher, candidate: str) -> str | None:
    page = fetcher(candidate, ICON_LIMIT)
    if (page is not None) and _LooksLikeImage(page.contentType, candidate):
        return candidate
    return None


def _DeclaredIcons(html: str, pageUrl: str) -> list[str]:
    """apple-touch-icon first: it is nearly always a real square PNG, where a bare rel="icon" is often a tiny
    multi-size .ico that looks muddy at the header's size."""
    apple, icon = None, None
    for tag in LINK_TAG_RE.findall(html):
        href = HREF_RE.search(tag)
        if href is None:
            continue
        absolute = urllib.parse.urljoin(pageUrl, href.group(1))
        if (apple is None) and REL_APPLE_RE.search(tag):
            apple = absolute
        elif (icon is None) and REL_ICON_RE.search(tag):
            icon = absolute
    return [candidate for candidate in (apple, icon) if candidate]


def _FromPage(fetcher: PageFetcher, url: str) -> str | None:
    page = fetcher(url, PAGE_LIMIT)
    if page is None:
        return None
    html = page.body[:PAGE_LIMIT].decode("utf-8", "replace")
    for candidate in _DeclaredIcons(html, url):
        found = _Probe(fetcher, candidate)
        if found:
            return found
    return None


def FindFavicon(fetcher: PageFetcher, url: str) -> str | None:
    found = _FromPage(fetcher, url)
    if found:
        return found
    parsed = urllib.parse.urlparse(url)
    root = f"{parsed.scheme}://{parsed.netloc}"
    for path in FAVICON_CANDIDATES:
        found = _Probe(fetcher, root + path)
        if found:
            return found
    return None
