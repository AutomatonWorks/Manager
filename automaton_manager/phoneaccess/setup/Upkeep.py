"""What keeps a DDNS setup working after the wizard: the certificate renewed with RENEW_DAYS left (a failure retried a
day later, kept in renewError meanwhile), the record moved whenever this machine's LAN address changes (when the
name follows it), and the address sent again once it is ADDRESS_REFRESH_DAYS old."""

from __future__ import annotations

import datetime
import logging
from pathlib import Path

from automaton_manager.auth.SecretStore import SecretStore
from automaton_manager.phoneaccess.certificates import CertFiles
from automaton_manager.phoneaccess.certificates.AcmeClient import AcmeError
from automaton_manager.phoneaccess.certificates.CertIssue import IssueCertificate
from automaton_manager.phoneaccess.dns.DnsProvider import DnsProvider, ProviderFailed
from automaton_manager.phoneaccess.HttpsListener import HttpsListener
from automaton_manager.phoneaccess.PhoneAccessConfig import DDNS, TOKEN_SECRET, PhoneAccessConfig
from automaton_manager.phoneaccess.PhoneAccessDeps import PhoneAccessDeps
from automaton_manager.phoneaccess.setup.SetupJob import ExpiryDate

log = logging.getLogger("automaton_manager.phoneaccess")

RENEW_DAYS = 30
RETRY_SECONDS = 24 * 3600
DAY_SECONDS = 86400
# myaddr drops a name after 90 days without an address update (120 in its code); a Manager closed for months
# refreshes on its first start
ADDRESS_REFRESH_DAYS = 30


def DaysLeft(certExpires: str, now: float) -> float:
    if certExpires == "":
        return 0.0
    expires = datetime.datetime.fromisoformat(certExpires).replace(tzinfo=datetime.UTC)
    return (expires.timestamp() - now) / DAY_SECONDS


class Upkeep:
    def __init__(self, deps: PhoneAccessDeps, dataDir: Path, listener: HttpsListener) -> None:
        self._deps = deps
        self._dataDir = dataDir
        self._listener = listener

    def _Provider(self, config: PhoneAccessConfig) -> DnsProvider:
        token = SecretStore(self._dataDir).Get(TOKEN_SECRET)
        return self._deps.buildProvider(config.provider, config.name, str(token or ""), self._deps.send)

    async def CheckOnce(self, config: PhoneAccessConfig) -> bool:
        """Returns whether config changed (the caller saves it)."""
        if config.mode != DDNS:
            return False
        moved = await self._FollowLan(config)
        refreshed = await self._KeepAlive(config)
        renewed = await self._Renew(config)
        return moved or refreshed or renewed

    async def _FollowLan(self, config: PhoneAccessConfig) -> bool:
        if config.ip != "":
            return False
        lanIp = self._deps.lanIp()
        if (lanIp == "") or (lanIp == config.pointsAt):
            return False
        try:
            await self._Provider(config).SetAddress(lanIp)
        except ProviderFailed as error:
            log.warning("phone access: could not move %s to %s: %s", config.name, lanIp, error)
            return False
        log.info("phone access: %s now points at %s", config.name, lanIp)
        config.pointsAt, config.addressUpdated, config.addressFailedAt = lanIp, self._deps.clock(), 0.0
        return True

    async def _Renew(self, config: PhoneAccessConfig) -> bool:
        now = self._deps.clock()
        if DaysLeft(config.certExpires, now) > RENEW_DAYS:
            return False
        if (config.renewError != "") and ((now - config.renewFailedAt) < RETRY_SECONDS):
            return False
        provider = self._Provider(config)
        try:
            issued = await IssueCertificate(self._deps, self._dataDir, provider, config.name, config.pointsAt)
        except (AcmeError, ProviderFailed) as error:
            log.warning("phone access: certificate renewal failed: %s", error)
            config.renewError, config.renewFailedAt = str(error), now
            return True
        CertFiles.SaveCert(CertFiles.Folder(self._dataDir), issued.chainPem, issued.keyPem)
        self._listener.Reload()
        config.certExpires, config.renewError, config.renewFailedAt = ExpiryDate(issued.chainPem), "", 0.0
        log.info("phone access: certificate renewed until %s", config.certExpires)
        return True

    async def _KeepAlive(self, config: PhoneAccessConfig) -> bool:
        now = self._deps.clock()
        if (now - config.addressUpdated) < (ADDRESS_REFRESH_DAYS * DAY_SECONDS):
            return False
        if (now - config.addressFailedAt) < RETRY_SECONDS:
            return False
        try:
            await self._Provider(config).SetAddress(config.pointsAt)
        except ProviderFailed as error:
            log.warning("phone access: could not refresh %s: %s", config.name, error)
            config.addressFailedAt = now
            return True
        config.addressUpdated, config.addressFailedAt = now, 0.0
        return True
