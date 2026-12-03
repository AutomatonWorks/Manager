"""Shared fake npm registry for the icon tests: in-memory tarballs, never the network."""

from __future__ import annotations

import io
import json
import tarfile

from automaton_manager.icons import NpmSource

REG = NpmSource.REGISTRY

EMOJI = {"\U0001f600": {"name": "grinning face"}, "❤️": {"name": "red heart"}}
PACKS = {"mdi": {"name": "Material Design Icons", "total": 3},
         "tabler": {"name": "Tabler Icons", "total": 1},
         "secret": {"name": "Hidden pack", "total": 1, "hidden": True}}


def _Tarball(files: dict) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, content in files.items():
            data = json.dumps(content).encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


class FakeRegistry:
    """Stands in for NpmSource.Fetch. A url missing from `answers` is a network failure; one mapped to None is a 404."""

    def __init__(self) -> None:
        self.answers: dict = {}
        self.asked: list[str] = []
        self.Release("1.0.0")
        self.Publish(NpmSource.EMOJI_PACKAGE, "0.9.0", {"package/data-by-emoji.json": EMOJI})
        self.Pack("mdi", "1.0.0", {"sword": {"body": "<path d='s'/>"}, "shield": {"body": "<path/>"},
                                   "old": {"body": "<path/>", "hidden": True}},
                  {"blade": {"parent": "sword"}, "knife": {"parent": "blade", "rotate": 1}})
        self.Pack("tabler", "1.0.0", {"sword-off": {"body": "<path/>"}})
        self.Pack("secret", "1.0.0", {"x": {"body": "<path/>"}})

    def __call__(self, url: str, limit: int) -> bytes | None:
        self.asked.append(url)
        if url not in self.answers:
            raise OSError(f"unreachable: {url}")
        return self.answers[url]

    def Publish(self, package: str, version: str, files: dict | None = None) -> None:
        tarball = f"{REG}/{package}/-/{version}.tgz"
        manifest = {"name": package, "version": version, "dist": {"tarball": tarball}}
        self.answers[f"{REG}/{package}/latest"] = json.dumps(manifest).encode()
        if files is not None:
            self.answers[tarball] = _Tarball(files)

    def Release(self, version: str, packs: dict = PACKS) -> None:
        self.Publish(NpmSource.RELEASE_PACKAGE, version)
        self.Publish(NpmSource.COLLECTIONS_PACKAGE, version, {"package/collections.json": packs})

    def Pack(self, prefix: str, version: str, icons: dict, aliases: dict | None = None) -> None:
        self.Publish(NpmSource.PACK_PACKAGE + prefix, version, {"package/icons.json": {
            "prefix": prefix, "icons": icons, "aliases": aliases or {}, "width": 24, "height": 24}})

    def Downloads(self) -> list[str]:
        return [url for url in self.asked if url.endswith(".tgz")]
