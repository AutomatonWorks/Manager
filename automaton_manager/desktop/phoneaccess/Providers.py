"""The three DNS services the wizard offers: their names, sites, sign-up steps and the shape of the name typed in."""

from __future__ import annotations

from dataclasses import dataclass

from automaton_manager.desktop.phoneaccess import Strings


@dataclass(frozen=True)
class Provider:
    key: str
    service: str
    site: str
    tileSub: str
    # the steps after "Open the site", each formatted with the links below ({key} -> a link)
    steps: tuple[str, ...]
    tokenLabel: str
    # the free domain every name ends in; "" when the user picks one of several (Dynu) and types the full name
    suffix: str
    # (key, url, text) of the links the steps name
    links: tuple[tuple[str, str, str], ...] = ()
    # shown greyed in the empty Address field
    example: str = ""
    # the first step; {site} is the link to the site
    openStep: str = Strings.CREDENTIALS_OPEN_SITE
    # False when the service learns the name from the key (myaddr): the page asks for the key alone
    asksName: bool = True

    @property
    def siteUrl(self) -> str:
        return f"https://{self.site}/"

    def FullName(self, typed: str) -> str:
        name = typed.strip().lower().rstrip(".")
        if (self.suffix == "") or name.endswith(self.suffix):
            return name
        return f"{name}{self.suffix}"


MYADDR = Provider("myaddr", "myaddr", "www.myaddr.io", Strings.SERVICE_NO_SIGNUP_SUB, (Strings.MYADDR_STEP_KEY,),
                  Strings.FIELD_KEY, ".myaddr.tools", openStep=Strings.MYADDR_STEP_OPEN, asksName=False)
DUCKDNS = Provider("duckdns", "DuckDNS", "www.duckdns.org", Strings.SERVICE_DUCKDNS_SUB,
                   (Strings.DUCKDNS_STEP_NAME, Strings.DUCKDNS_STEP_TOKEN), Strings.FIELD_TOKEN, ".duckdns.org")
DYNU = Provider("dynu", "Dynu", "www.dynu.com", Strings.SERVICE_EMAIL_SUB,
                (Strings.DYNU_STEP_ADD, Strings.DYNU_STEP_OPTION, Strings.DYNU_STEP_ADDRESS, Strings.DYNU_STEP_KEY),
                Strings.FIELD_API_KEY, "",
                (("controlPanel", "https://www.dynu.com/ControlPanel", Strings.DYNU_CONTROL_PANEL),
                 ("ddnsServices", "https://www.dynu.com/ControlPanel/DDNS", Strings.DYNU_DDNS_SERVICES),
                 ("apiCredentials", "https://www.dynu.com/ControlPanel/APICredentials", Strings.DYNU_API_CREDENTIALS)),
                Strings.DYNU_ADDRESS_EXAMPLE)
PROVIDERS = {provider.key: provider for provider in (MYADDR, DUCKDNS, DYNU)}


def ByKey(key: str) -> Provider:
    return PROVIDERS.get(key, MYADDR)


def RebindDomain(name: str, provider: Provider) -> str:
    """What the router's rebind exception needs: the service's domain, or for Dynu the free domain the name ends
    in."""
    if provider.suffix:
        return provider.suffix.lstrip(".")
    parts = name.split(".")
    return ".".join(parts[1:]) if (len(parts) > 2) else name
