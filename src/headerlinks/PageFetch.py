"""How the header links reach other sites: their pages and favicons. Every function that goes to the network takes
a PageFetcher, so tests hand in a fake and never touch the internet."""

from __future__ import annotations

import http.client
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

# what a header link may point at, and all a fetch will follow: these land in an <a href>, and urllib would read
# a file: URL off the manager's own disk
SAFE_SCHEMES = ("http://", "https://")
FETCH_TIMEOUT = 8
# Cloudflare (and other WAFs) answer urllib's own "Python-urllib/3.x" with a 403, even for a static file
BROWSER_HEADERS = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) "
                                 "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148"}
OK_STATUS = 200
# what urllib raises for an unreachable site or a bad user-supplied URL; HTTPException (InvalidURL etc.) is not an
# OSError
FETCH_ERRORS = (OSError, ValueError, http.client.HTTPException)


@dataclass
class FetchedPage:
    # at most limit + 1 bytes, so the caller can tell a body that was too large
    body: bytes
    contentType: str


# (url, size limit in bytes) -> the page, or None for anything but a 200 (unreachable, refused, not found)
PageFetcher = Callable[[str, int], FetchedPage | None]


def IsSafeUrl(url: str) -> bool:
    return url.lower().startswith(SAFE_SCHEMES)


def FetchPage(url: str, limit: int) -> FetchedPage | None:
    if not IsSafeUrl(url):
        return None
    request = urllib.request.Request(url, headers=BROWSER_HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT) as response:
            if response.status != OK_STATUS:
                return None
            return FetchedPage(response.read(limit + 1), response.headers.get("Content-Type", ""))
    except FETCH_ERRORS:
        return None
