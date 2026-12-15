"""The setup page's texts: each row's title, and the line under a row from the service's step state and code."""

from __future__ import annotations

from automaton_manager.desktop.phoneaccess import Strings
from automaton_manager.desktop.phoneaccess.CheckRows import DONE, FAILED, PENDING, RUNNING
from automaton_manager.desktop.phoneaccess.Providers import Provider

# the service's steps, in the order of the rows; the desktop's own network row comes after them
STEP_KEYS = ("account", "address", "certificate", "server")
STATES = {"pending": PENDING, "running": RUNNING, "done": DONE, "failed": FAILED}


def RowTexts(provider: Provider, name: str, ip: str, remote: bool) -> list[str]:
    pointAt = Strings.ROW_ADDRESS_REMOTE if remote else Strings.ROW_ADDRESS_LOCAL
    return [Strings.ROW_ACCOUNT.format(service=provider.service), pointAt.format(name=(name or Strings.ROW_NAME_PENDING), ip=ip),
            Strings.ROW_CERTIFICATE, Strings.ROW_SERVER, Strings.ROW_NETWORK]


# "API key" keeps its acronym; "Key" and "Token" read as words mid-sentence
def _TokenWord(provider: Provider) -> str:
    label = provider.tokenLabel
    return label if label.split()[0].isupper() else label.lower()


def _Failure(code: str, provider: Provider, name: str, remote: bool) -> str:
    unreachable = Strings.FAIL_PROVIDER_REMOTE if remote else Strings.FAIL_PROVIDER_LOCAL
    texts = {
        "badToken": Strings.FAIL_TOKEN.format(service=provider.service, token=_TokenWord(provider), site=provider.site),
        "nameNotInAccount": Strings.FAIL_NAME.format(name=name),
        "providerUnreachable": unreachable.format(service=provider.service),
        "providerError": Strings.FAIL_PROVIDER_ERROR.format(service=provider.service),
        "acmeFailed": Strings.FAIL_ACME,
        "acmeUnreachable": Strings.FAIL_ACME,
        "portsBusy": Strings.FAIL_PORTS,
    }
    return texts.get(code, "")


def StepLine(step: dict, provider: Provider, name: str, remote: bool) -> tuple[str, str]:
    """(row state, the line under the row) of one step of the Status JSON."""
    state = STATES.get(step.get("state", ""), PENDING)
    code = str(step.get("code", ""))
    if state == FAILED:
        return state, (_Failure(code, provider, name, remote) or str(step.get("detail", "")))
    if (state == DONE) and (code == "port443Taken"):
        return state, Strings.NOTE_PORT_8443
    if (state == RUNNING) and (step.get("key") == "certificate"):
        return state, Strings.ROW_CERTIFICATE_WAIT
    return state, ""
