"""Where a newer Automaton Manager is published: the GitHub release (the Windows exe) and the ghcr.io image tags (the
server in a container). Both read anonymously; a failure raises OSError or ValueError and the caller tries later.

The release lookup takes the repo and asset, so the same code serves the automatons' own exes once they update
themselves (each repo of the AutomatonWorks org publishes its exe as a release asset).

Each lookup takes the fetch as an argument (url, headers) -> parsed JSON, so tests never reach the network."""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable
from typing import NamedTuple

from automaton_manager.updates import Versions

RELEASE_URL = "https://api.github.com/repos/{repo}/releases/latest"
MANAGER_REPO = "AutomatonWorks/Manager"
MANAGER_EXE = "AutomatonManager.exe"
IMAGE_TOKEN_URL = "https://ghcr.io/token?scope=repository:automatonworks/automaton-manager:pull"
IMAGE_TAGS_URL = "https://ghcr.io/v2/automatonworks/automaton-manager/tags/list?n=1000"
TIMEOUT_SECONDS = 20
USER_AGENT = "AutomatonManager"

type FetchJson = Callable[[str, dict[str, str]], object]


class Release(NamedTuple):
    version: str
    pageUrl: str
    exeUrl: str
    exeSize: int
    # "sha256:<hex>" as GitHub reports it; "" when it reports none
    exeDigest: str


def Fetch(url: str, headers: dict[str, str]) -> object:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **headers})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.loads(response.read().decode("utf-8"))


def _Object(value: object) -> dict:
    if not isinstance(value, dict):
        raise ValueError("the answer is not a JSON object")  # noqa: TRY004
    return value


def LatestRelease(fetch: FetchJson = Fetch, repo: str = MANAGER_REPO, asset: str = MANAGER_EXE) -> Release | None:
    """The repo's latest GitHub release that carries that exe; None when it has none."""
    release = _Object(fetch(RELEASE_URL.format(repo=repo), {"Accept": "application/vnd.github+json"}))
    version = Versions.Plain(str(release.get("tag_name", "")))
    if Versions.Parse(version) is None:
        raise ValueError(f"the latest release tag is not a version: {version!r}")
    for entry in release.get("assets") or []:
        if isinstance(entry, dict) and (entry.get("name") == asset):
            return Release(version, str(release.get("html_url", "")), str(entry.get("browser_download_url", "")),
                           int(entry.get("size", 0)), str(entry.get("digest") or ""))
    return None


def LatestImage(fetch: FetchJson = Fetch) -> str | None:
    """The highest version tagged on the image; None when no tag is a version."""
    token = _Object(fetch(IMAGE_TOKEN_URL, {})).get("token", "")
    tags = _Object(fetch(IMAGE_TAGS_URL, {"Authorization": f"Bearer {token}"})).get("tags") or []
    return Versions.Newest([tag for tag in tags if isinstance(tag, str)])
