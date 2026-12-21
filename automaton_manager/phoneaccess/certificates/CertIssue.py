"""One Let's Encrypt certificate for the DDNS name, with the provider holding the challenge's TXT record: what the
setup job's certificate step and every renewal run."""

from __future__ import annotations

import logging
from functools import partial
from pathlib import Path

from automaton_manager.phoneaccess.certificates import CertFiles
from automaton_manager.phoneaccess.certificates.AcmeClient import AcmeClient, Issued, TxtRecord
from automaton_manager.phoneaccess.dns import TxtLookup
from automaton_manager.phoneaccess.dns.DnsProvider import DnsProvider, ProviderFailed
from automaton_manager.phoneaccess.PhoneAccessDeps import PhoneAccessDeps

log = logging.getLogger("automaton_manager.phoneaccess")


async def IssueCertificate(deps: PhoneAccessDeps, dataDir: Path, provider: DnsProvider, name: str,
                           ip: str) -> Issued:
    """ip: the address the name points at now. Raises AcmeError, or ProviderFailed when the TXT record cannot be
    set."""
    async def ClearQuietly() -> None:
        # a leftover TXT harms nothing; failing over it would hide why the certificate failed
        try:
            await provider.ClearTxt()
        except ProviderFailed as error:
            log.warning("could not remove the challenge TXT record: %s", error)

    async def SetTxt(value: str) -> None:
        await provider.SetTxt(value, ip)

    txt = TxtRecord(set=SetTxt, clear=ClearQuietly,
                    visible=partial(TxtLookup.WaitForTxt, deps.send, deps.sleep))
    client = AcmeClient(CertFiles.AccountKey(dataDir), deps.send, deps.sleep, deps.directoryUrl)
    return await client.Issue(name, txt)
