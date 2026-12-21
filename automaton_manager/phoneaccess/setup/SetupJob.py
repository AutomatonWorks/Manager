"""The DDNS setup the wizard starts: account check, the name's address, a certificate and the HTTPS listener, in
that order. A failed step stops the job. Nothing of an earlier working setup is replaced until the listener runs on
the new certificate: the caller saves the token and the settings only when Run returns a result."""

from __future__ import annotations

import logging
import os
from collections.abc import Awaitable
from dataclasses import dataclass
from pathlib import Path

from automaton_manager.phoneaccess.certificates import CertFiles
from automaton_manager.phoneaccess.certificates.AcmeClient import ACME_FAILED, AcmeError, Issued
from automaton_manager.phoneaccess.certificates.CertIssue import IssueCertificate
from automaton_manager.phoneaccess.dns.DnsProvider import (
    PROVIDER_ERROR,
    PROVIDER_UNREACHABLE,
    DnsProvider,
    ProviderFailed,
)
from automaton_manager.phoneaccess.HttpsListener import HttpsListener, PortsBusy
from automaton_manager.phoneaccess.PhoneAccessDeps import PhoneAccessDeps
from automaton_manager.phoneaccess.setup.SetupProgress import (
    ACCOUNT,
    ADDRESS,
    CERTIFICATE,
    SERVER,
    STEPS,
    SetupProgress,
)

log = logging.getLogger("automaton_manager.phoneaccess")

PORTS_BUSY = "portsBusy"
PORT_443_TAKEN = "port443Taken"
STANDARD_PORT = 443
BACKUP_SUFFIX = ".previous"


class StepFailed(Exception):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


@dataclass
class SetupResult:
    # the full name: the one asked for, or the one the provider's key holds
    name: str
    pointsAt: str
    port: int
    certExpires: str


def ExpiryDate(chainPem: bytes) -> str:
    return CertFiles.Expires(chainPem).date().isoformat()


class SetupJob:
    def __init__(self, deps: PhoneAccessDeps, dataDir: Path, listener: HttpsListener, provider: DnsProvider,
                 name: str, ip: str) -> None:
        self._deps = deps
        self._dataDir = dataDir
        self._listener = listener
        self._provider = provider
        self._name = name
        self._ip = ip
        self.progress = SetupProgress(STEPS)

    async def Run(self) -> SetupResult | None:
        try:
            self._name = await self._Step(ACCOUNT, PROVIDER_UNREACHABLE, self._provider.CheckAccount())
            self.progress.name = self._name
            pointsAt = await self._Step(ADDRESS, PROVIDER_ERROR, self._PointAddress())
            issued = await self._Step(CERTIFICATE, ACME_FAILED,
                                      IssueCertificate(self._deps, self._dataDir, self._provider, self._name,
                                                       pointsAt))
            port = await self._Step(SERVER, PORTS_BUSY, self._Serve(issued))
        except StepFailed:
            return None
        return SetupResult(self._name, pointsAt, port, ExpiryDate(issued.chainPem))

    async def _Step[Result](self, key: str, fallbackCode: str, work: Awaitable[Result]) -> Result:
        self.progress.Begin(key)
        try:
            result = await work
        except (ProviderFailed, AcmeError, StepFailed) as error:
            self.progress.Fail(key, error.code, error.detail)
            log.warning("phone access setup, step %s failed: %s", key, error)
            raise StepFailed(error.code, error.detail) from error
        except Exception as error:
            log.exception("phone access setup, step %s broke", key)
            self.progress.Fail(key, fallbackCode, str(error))
            raise StepFailed(fallbackCode, str(error)) from error
        note = PORT_443_TAKEN if ((key == SERVER) and (result != self._listener.firstPort)) else ""
        self.progress.Done(key, note)
        return result

    async def _PointAddress(self) -> str:
        ip = self._ip or self._deps.lanIp()
        if ip == "":
            raise StepFailed(PROVIDER_ERROR, "this machine has no LAN address to point the name at")
        await self._provider.SetAddress(ip)
        return ip

    async def _Serve(self, issued: Issued) -> int:
        folder = CertFiles.Folder(self._dataDir)
        hadCert = CertFiles.HasCert(folder)
        wasRunning = self._listener.running
        paths = CertFiles.CertPaths(folder)
        if hadCert:
            for path in paths:
                os.replace(path, _Backup(path))
        CertFiles.SaveCert(folder, issued.chainPem, issued.keyPem)
        try:
            port = await self._listener.Start(*paths)
        except PortsBusy as error:
            await self._Restore(paths, hadCert, wasRunning)
            raise StepFailed(PORTS_BUSY, str(error)) from error
        for path in paths:
            _Backup(path).unlink(missing_ok=True)
        return port

    async def _Restore(self, paths: tuple[Path, Path], hadCert: bool, wasRunning: bool) -> None:
        if not hadCert:
            CertFiles.DeleteCert(paths[0].parent)
            return
        for path in paths:
            os.replace(_Backup(path), path)
        if wasRunning:
            try:
                await self._listener.Start(*paths)
            except PortsBusy:
                log.warning("the earlier HTTPS listener could not start again")


def _Backup(path: Path) -> Path:
    return path.with_name(path.name + BACKUP_SUFFIX)
