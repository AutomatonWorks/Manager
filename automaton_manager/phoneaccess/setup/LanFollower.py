"""Moves the DDNS name when this machine's LAN address changes, waiting longer after each failure."""

from __future__ import annotations

import logging

from automaton_manager.phoneaccess.dns.DnsProvider import DnsProvider, ProviderFailed
from automaton_manager.phoneaccess.PhoneAccessConfig import PhoneAccessConfig
from automaton_manager.phoneaccess.PhoneAccessDeps import PhoneAccessDeps

log = logging.getLogger("automaton_manager.phoneaccess")

FIRST_RETRY_SECONDS = 5
MAX_RETRY_SECONDS = 60


class LanFollower:
    def __init__(self, deps: PhoneAccessDeps) -> None:
        self._deps = deps
        self._failedIp = ""
        self._failedAt = 0.0
        self._retrySeconds = 0

    def NewAddress(self, config: PhoneAccessConfig) -> str:
        """The address the name has to move to now, "" when it stays."""
        if config.ip != "":
            return ""
        lanIp = self._deps.lanIp()
        if (lanIp == "") or (lanIp == config.pointsAt):
            self._Forget()
            return ""
        if self._IsWaiting(lanIp):
            return ""
        # a VPN took the default route: phones reach this machine at its LAN address, not at the tunnel's
        return "" if self._deps.isTunnel(lanIp) else lanIp

    async def Move(self, config: PhoneAccessConfig, provider: DnsProvider, lanIp: str) -> bool:
        """Returns whether config changed."""
        try:
            await provider.SetAddress(lanIp)
        except ProviderFailed as error:
            self._NoteFailure(config.name, lanIp, error)
            return False
        self._Forget()
        log.info("phone access: %s now points at %s", config.name, lanIp)
        config.pointsAt, config.addressUpdated, config.addressFailedAt = lanIp, self._deps.clock(), 0.0
        return True

    def _IsWaiting(self, lanIp: str) -> bool:
        # below zero the clock was set back: try again rather than wait it out
        return (lanIp == self._failedIp) and (0 <= (self._deps.clock() - self._failedAt) < self._retrySeconds)

    def _NoteFailure(self, name: str, lanIp: str, error: ProviderFailed) -> None:
        if lanIp == self._failedIp:
            self._retrySeconds = min(self._retrySeconds * 2, MAX_RETRY_SECONDS)
        else:
            self._failedIp, self._retrySeconds = lanIp, FIRST_RETRY_SECONDS
            log.warning("phone access: could not move %s to %s, retrying: %s", name, lanIp, error)
        self._failedAt = self._deps.clock()

    def _Forget(self) -> None:
        self._failedIp, self._failedAt, self._retrySeconds = "", 0.0, 0
