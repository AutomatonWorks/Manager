"""The ACME client against an in-memory Let's Encrypt (FakeAcme): signed requests, the dns-01 TXT value, the TXT
cleared whatever happens, and the codes a failure carries. No network."""

from __future__ import annotations

import asyncio

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from FakeAcme import DIRECTORY_URL, FakeAcme

from automaton_manager.phoneaccess.certificates import CertFiles
from automaton_manager.phoneaccess.certificates.AcmeClient import (
    ACME_FAILED,
    ACME_UNREACHABLE,
    AcmeClient,
    AcmeError,
    TxtRecord,
)
from automaton_manager.phoneaccess.dns.TxtLookup import WaitForTxt

NAME = "invented-name.duckdns.org"
FQDN = f"_acme-challenge.{NAME}"


async def _NoSleep(seconds: float) -> None:
    pass


class _Txt:
    def __init__(self, acme: FakeAcme) -> None:
        self.acme = acme
        self.cleared = 0

    async def Set(self, value: str) -> None:
        self.acme.dns[FQDN] = [value]

    async def Clear(self) -> None:
        self.cleared += 1
        self.acme.dns.pop(FQDN, None)

    def Record(self) -> TxtRecord:
        async def Visible(fqdn: str, value: str) -> bool:
            return await WaitForTxt(self.acme, _NoSleep, fqdn, value)

        return TxtRecord(set=self.Set, clear=self.Clear, visible=Visible)


def _Issue(acme: FakeAcme, txt: _Txt):
    client = AcmeClient(CertFiles.NewKey(), acme, _NoSleep, DIRECTORY_URL)
    return asyncio.run(client.Issue(NAME, txt.Record()))


def test_ACertificateForTheNameComesBackWithItsKeyAndTheTxtIsCleared():
    acme = FakeAcme()
    txt = _Txt(acme)
    issued = _Issue(acme, txt)
    leaf = x509.load_pem_x509_certificate(issued.chainPem)
    assert leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(
        x509.DNSName) == [NAME]
    assert issued.chainPem.count(b"BEGIN CERTIFICATE") == 2
    key = x509.load_pem_x509_certificate(issued.chainPem).public_key()
    assert key.public_numbers() == serialization.load_pem_private_key(
        issued.keyPem, password=None).public_key().public_numbers()
    assert (txt.cleared, FQDN in acme.dns) == (1, False)


def test_ABadNonceIsRetriedWithTheFreshOne():
    acme = FakeAcme()
    acme.staleNonceOnce = True
    assert _Issue(acme, _Txt(acme)).chainPem


def test_AWrongTxtFailsTheChallengeAndStillClearsIt():
    acme = FakeAcme()
    txt = _Txt(acme)

    async def WrongValue(value: str) -> None:
        acme.dns[FQDN] = ["not-the-key-authorization"]

    async def Shown(fqdn: str, value: str) -> bool:
        return True

    client = AcmeClient(CertFiles.NewKey(), acme, _NoSleep, DIRECTORY_URL)
    with pytest.raises(AcmeError) as failure:
        asyncio.run(client.Issue(NAME, TxtRecord(set=WrongValue, clear=txt.Clear, visible=Shown)))
    assert failure.value.code == ACME_FAILED
    assert "wrong TXT value" in failure.value.detail
    assert txt.cleared == 1


def test_ATxtThatNeverShowsOnPublicDnsIsNeverAnswered():
    acme = FakeAcme()
    acme.txtHidden = True
    txt = _Txt(acme)
    with pytest.raises(AcmeError) as failure:
        _Issue(acme, txt)
    assert failure.value.code == ACME_FAILED
    assert (acme.checkedTxt, txt.cleared) == ([], 1)


def test_ARefusedOrderIsAcmeFailedAndNoAnswerIsAcmeUnreachable():
    acme = FakeAcme()
    acme.refuseOrders = True
    with pytest.raises(AcmeError) as refused:
        _Issue(acme, _Txt(acme))
    assert refused.value.code == ACME_FAILED
    acme.unreachable = True
    with pytest.raises(AcmeError) as unreachable:
        _Issue(acme, _Txt(acme))
    assert unreachable.value.code == ACME_UNREACHABLE


def test_ANameStillAuthorizedSetsNoTxtAndClearsNone(monkeypatch):
    acme = FakeAcme()
    newOrder = acme._NewOrder

    def AuthorizedOrder(payload):
        reply = newOrder(payload)
        acme._authorized = True
        return reply

    monkeypatch.setattr(acme, "_NewOrder", AuthorizedOrder)
    txt = _Txt(acme)
    acme.dns[FQDN] = ["another-issuance"]
    assert _Issue(acme, txt).chainPem
    assert (txt.cleared, acme.dns[FQDN]) == (0, ["another-issuance"])
