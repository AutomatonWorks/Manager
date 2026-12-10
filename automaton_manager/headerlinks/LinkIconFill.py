"""Caches, in the background, the favicon of every header link that has no copy yet: its site was down when the link
was saved, or the copy was deleted. Never blocks a request: the page shows the remote URL until the copy lands and
picks it up on its next load. The page asks often, so a failure backs off instead of knocking on a dead site forever."""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path

from automaton_manager.headerlinks import LinkIconCache
from automaton_manager.headerlinks.PageFetch import PageFetcher

log = logging.getLogger("automaton_manager.server")

RETRY_AFTER = 30 * 60


class IconFiller:
    def __init__(self, dataDir: Path, fetcher: PageFetcher) -> None:
        self.dataDir = dataDir
        self.fetcher = fetcher
        self._filling: set[str] = set()
        self._failed: dict[str, float] = {}
        self._lock = threading.Lock()

    def _Due(self, link: dict, now: float) -> bool:
        linkId = link.get("id", "")
        # -inf, not 0.0: monotonic() counts from boot, so 0.0 would mean "failed at boot" and hold back every
        # never-tried link for the host's first RETRY_AFTER seconds
        return (bool(linkId) and bool(link.get("favicon")) and (linkId not in self._filling)
                and ((now - self._failed.get(linkId, float("-inf"))) > RETRY_AFTER)
                and (LinkIconCache.CachedIcon(self.dataDir, linkId) is None))

    def FillMissing(self, links: list[dict]) -> threading.Thread | None:
        """The started thread, or None when nothing needed fetching."""
        now = time.monotonic()
        with self._lock:
            todo = [(link["id"], link["favicon"]) for link in links if self._Due(link, now)]
            self._filling.update(linkId for linkId, _ in todo)
        if not todo:
            return None
        thread = threading.Thread(target=self._Run, args=(todo,), name="link-icons", daemon=True)
        thread.start()
        return thread

    def _Run(self, todo: list[tuple[str, str]]) -> None:
        try:
            for linkId, url in todo:
                self._FillOne(linkId, url)
        finally:
            with self._lock:
                self._filling.difference_update(linkId for linkId, _ in todo)

    def _FillOne(self, linkId: str, url: str) -> None:
        try:
            stored = LinkIconCache.StoreIcon(self.dataDir, self.fetcher, linkId, url)
        except OSError as error:   # e.g. a full disk: back off like a failed fetch
            log.warning("caching the favicon of link %s failed: %s", linkId, error)
            stored = None
        with self._lock:
            if stored is not None:
                self._failed.pop(linkId, None)
            else:
                self._failed[linkId] = time.monotonic()
        if stored is not None:
            log.info("cached the favicon of link %s", linkId)
        else:
            log.debug("could not cache the favicon of link %s (%s), retrying in %d min", linkId, url,
                      RETRY_AFTER // 60)
