"""Where the icons come from: the npm registry, one package per pack (@iconify-json/<prefix>), each with its own
version, so an update only fetches the packs that changed. jsDelivr refuses @iconify/json, so it is not an option.

Every function that reaches the network takes a Fetcher, so tests hand in a fake and never touch the internet."""

from __future__ import annotations

import io
import json
import tarfile
import urllib.error
import urllib.request
from collections.abc import Callable

REGISTRY = "https://registry.npmjs.org"
RELEASE_PACKAGE = "@iconify/json"   # its version changes whenever any pack does; only the version is read
COLLECTIONS_PACKAGE = "@iconify/collections"
PACK_PACKAGE = "@iconify-json/"
EMOJI_PACKAGE = "unicode-emoji-json"
MANIFEST_LIMIT = 1_000_000
TARBALL_LIMIT = 64_000_000
FETCH_TIMEOUT = 30
NOT_FOUND = 404
USER_AGENT = "automaton-manager"

# (url, size limit in bytes) -> the body, or None when the registry says there is no such thing
Fetcher = Callable[[str, int], bytes | None]


def Fetch(url: str, limit: int) -> bytes | None:
    """None on a 404; any other failure raises, so an offline manager gives up the whole sync at the first request."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT) as response:
            data = response.read(limit + 1)
    except urllib.error.HTTPError as error:
        if error.code == NOT_FOUND:
            return None
        raise
    if len(data) > limit:
        raise ValueError(f"{url} is larger than {limit} bytes")
    return data


def Manifest(fetcher: Fetcher, package: str) -> dict | None:
    raw = fetcher(f"{REGISTRY}/{package}/latest", MANIFEST_LIMIT)
    return json.loads(raw) if (raw is not None) else None


def PackageFile(fetcher: Fetcher, manifest: dict, member: str) -> bytes:
    raw = fetcher(manifest["dist"]["tarball"], TARBALL_LIMIT)
    if raw is None:
        raise ValueError(f"{manifest['name']} {manifest['version']} has no tarball")
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
        return tar.extractfile(member).read()
