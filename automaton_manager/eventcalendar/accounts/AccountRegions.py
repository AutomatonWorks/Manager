"""Each game's server region, read from the HoYoLAB accounts the calendar tracks for it: the server of the first
tracked account (in the user's order) whose UID tells one. A game with no such account keeps the region it had,
Europe on a fresh install."""

from __future__ import annotations

from automaton_manager.eventcalendar.accounts.CalendarAccounts import AccountTracking
from automaton_manager.hoyolab.GameServers import ServerFor

# China plays on UTC+8 like Asia; the calendar only needs the reset time
SERVER_REGIONS = {
    "os_usa": "america", "prod_official_usa": "america", "prod_gf_us": "america",
    "os_euro": "europe", "prod_official_eur": "europe", "prod_gf_eu": "europe",
    "os_asia": "asia", "prod_official_asia": "asia", "prod_gf_jp": "asia",
    "cn_gf01": "asia", "cn_qd01": "asia", "prod_gf_cn": "asia", "prod_qd_cn": "asia",
    "os_cht": "tw_hk_mo", "prod_official_cht": "tw_hk_mo", "prod_gf_sg": "tw_hk_mo",
}


def RegionFor(game: str, tracking: AccountTracking) -> str | None:
    for account in tracking.Tracked(game):
        region = SERVER_REGIONS.get(ServerFor(game, account.uid) or "")
        if region is not None:
            return region
    return None
