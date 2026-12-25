"""Phone access on the server's side: the mode and its settings, the DDNS setup job, the HTTPS listener, the upkeep
loop and the nonces the desktop and the phones prove themselves with. Every coroutine runs on the server's loop."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI

from automaton_manager.auth.SecretStore import SecretStore
from automaton_manager.phoneaccess.certificates import CertFiles
from automaton_manager.phoneaccess.certificates.Nonces import Nonces
from automaton_manager.phoneaccess.dns.Providers import NAME_FROM_KEY, PROVIDERS
from automaton_manager.phoneaccess.HttpsListener import HttpsListener, PortsBusy
from automaton_manager.phoneaccess.PhoneAccessConfig import ADDRESS, DDNS, TOKEN_SECRET, PhoneAccessConfig
from automaton_manager.phoneaccess.PhoneAccessDeps import PhoneAccessDeps
from automaton_manager.phoneaccess.setup.SetupJob import STANDARD_PORT, SetupJob, SetupResult
from automaton_manager.phoneaccess.setup.SetupProgress import SetupProgress
from automaton_manager.phoneaccess.setup.Upkeep import Upkeep

log = logging.getLogger("automaton_manager.phoneaccess")

UPKEEP_SECONDS = 5 * 60
# a local lookup: nothing goes out unless the address changed
ADDRESS_CHECK_SECONDS = 5


class BadAddress(ValueError):
    pass


class BadSetup(ValueError):
    pass


class SetupRunning(Exception):
    pass


def DdnsUrl(name: str, port: int) -> str:
    return f"https://{name}/" if (port in (0, STANDARD_PORT)) else f"https://{name}:{port}/"


class PhoneAccessService:
    def __init__(self, dataDir: Path, app: FastAPI, deps: PhoneAccessDeps | None = None) -> None:
        self._dataDir = dataDir
        self._deps = deps or PhoneAccessDeps()
        self._config = PhoneAccessConfig.Load(dataDir)
        self._listener = HttpsListener(app, self._deps.httpsHost, self._deps.httpsPorts)
        self._upkeep = Upkeep(self._deps, dataDir, self._listener)
        self._nonces = Nonces()
        self._progress = SetupProgress()
        self._job: asyncio.Task | None = None

    def Status(self) -> dict:
        config = self._config
        ddns = config.mode == DDNS
        return {"mode": config.mode, "url": config.url, "provider": config.provider if ddns else "",
                "name": config.name if ddns else "", "ip": config.pointsAt if ddns else "",
                "port": self._listener.port, "certExpires": config.certExpires, "renewError": config.renewError,
                "setup": self._progress.AsJson()}

    def Health(self) -> dict:
        return {"mode": self._config.mode, "provider": self._config.provider, "url": self._config.url,
                "certExpires": self._config.certExpires,
                "renewError": self._config.renewError != ""}

    def _SetupRunning(self) -> bool:
        return (self._job is not None) and (not self._job.done())

    async def SaveAddress(self, url: str) -> None:
        url = url.strip()
        parts = urlsplit(url)
        if (parts.scheme != "https") or (not parts.hostname):
            raise BadAddress("the address has to start with https:// and name a host")
        await self._Clear()
        self._config = PhoneAccessConfig(mode=ADDRESS, url=url)
        self._config.Save(self._dataDir)

    async def StartDdns(self, provider: str, name: str, token: str, ip: str) -> None:
        if self._SetupRunning():
            raise SetupRunning("a setup is already running")
        name = name.strip().lower().rstrip(".")
        nameGiven = (name.count(".") >= 1) or (provider in NAME_FROM_KEY)
        if (provider not in PROVIDERS) or (not nameGiven) or (token.strip() == ""):
            raise BadSetup("provider, name and token are required")
        dnsProvider = self._deps.buildProvider(provider, name, token.strip(), self._deps.send)
        job = SetupJob(self._deps, self._dataDir, self._listener, dnsProvider, name, ip.strip())
        self._progress = job.progress
        self._job = asyncio.create_task(self._RunSetup(job, provider, token.strip(), ip.strip()))

    async def _RunSetup(self, job: SetupJob, provider: str, token: str, ip: str) -> None:
        result = await job.Run()
        if result is not None:
            self._Adopt(result, provider, token, ip)
            # only now: the wizard reads "finished" as the new config being in place
            job.progress.Finish()

    def _Adopt(self, result: SetupResult, provider: str, token: str, ip: str) -> None:
        name = result.name
        SecretStore(self._dataDir).Set(TOKEN_SECRET, token)
        self._config = PhoneAccessConfig(mode=DDNS, url=DdnsUrl(name, result.port), provider=provider, name=name,
                                         ip=ip, pointsAt=result.pointsAt, port=result.port,
                                         certExpires=result.certExpires, addressUpdated=self._deps.clock())
        self._config.Save(self._dataDir)
        log.info("phone access ready at %s", self._config.url)

    async def _Clear(self) -> None:
        if self._SetupRunning() and (self._job is not None):
            self._job.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._job
        self._job = None
        self._progress = SetupProgress()
        await self._listener.Stop()
        CertFiles.DeleteCert(CertFiles.Folder(self._dataDir))
        secrets = SecretStore(self._dataDir)
        if secrets.Get(TOKEN_SECRET) is not None:
            secrets.Set(TOKEN_SECRET, None)

    async def TurnOff(self) -> None:
        await self._Clear()
        self._config = PhoneAccessConfig()
        self._config.Save(self._dataDir)

    async def NewNonce(self) -> str:
        return self._nonces.New()

    def NonceKnown(self, nonce: str) -> bool:
        return self._nonces.Known(nonce)

    def MarkNonceSeen(self, nonce: str) -> bool:
        return self._nonces.MarkSeen(nonce)

    def NonceSeen(self, nonce: str) -> bool:
        return self._nonces.Seen(nonce)

    async def _StartSaved(self) -> None:
        folder = CertFiles.Folder(self._dataDir)
        if (self._config.mode != DDNS) or (not CertFiles.HasCert(folder)):
            return
        try:
            port = await self._listener.Start(*CertFiles.CertPaths(folder))
        except PortsBusy as error:
            log.warning("phone access: no HTTPS listener: %s", error)
            return
        if port != self._config.port:
            self._config.port, self._config.url = port, DdnsUrl(self._config.name, port)
            self._config.Save(self._dataDir)

    async def CheckOnce(self) -> None:
        """One upkeep pass; skipped while a setup runs."""
        if self._SetupRunning():
            return
        if await self._upkeep.CheckOnce(self._config):
            self._config.Save(self._dataDir)

    async def CheckAddress(self) -> None:
        """Only the LAN address part of the upkeep; skipped while a setup runs."""
        if self._SetupRunning():
            return
        if await self._upkeep.FollowLan(self._config):
            self._config.Save(self._dataDir)

    async def Run(self) -> None:
        """The lifespan's task: the saved listener, then the upkeep and, more often, the LAN address."""
        await self._StartSaved()
        nextUpkeep = time.monotonic()
        while True:
            try:
                if time.monotonic() >= nextUpkeep:
                    nextUpkeep = time.monotonic() + UPKEEP_SECONDS
                    await self.CheckOnce()
                else:
                    await self.CheckAddress()
            except Exception:
                log.exception("phone access upkeep broke")
            await asyncio.sleep(ADDRESS_CHECK_SECONDS)

    async def Shutdown(self) -> None:
        if self._SetupRunning() and (self._job is not None):
            self._job.cancel()
        await self._listener.Stop()
