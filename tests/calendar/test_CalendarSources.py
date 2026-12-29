"""The two sources' parsers and the matcher that pairs their items, on invented payloads."""

import pytest
from FakeCalendarSources import DAY, HOUR, NOW, AwDocument

from automaton_manager.eventcalendar.sources import AutomatonWorksApi, Ennead, EnneadBanners
from automaton_manager.eventcalendar.sources.SourceMatcher import MatchItems, NormalizedTitle
from automaton_manager.eventcalendar.timing.ChallengeCadence import ChallengeCadenceDays


def _Raw(itemId, name, start=NOW, end=NOW + DAY, **extra):
    return {"id": itemId, "name": name, "start_time": start, "end_time": end, **extra}


def test_EnneadItemsKeepUltrasKeysAndSkipUndatedOnes():
    payload = {"events": [_Raw(1, "Invented Event"), _Raw(2, "Not dated", 0, 0)],
               "challenges": [_Raw(3, "Abyssal Moon Spire")]}
    items = Ennead.ParseItems("hsr", payload)
    assert [(item["key"], item["category"], item["name"]) for item in items] == [
        ("hsr:events:1:Invented Event", "event", "Invented Event"),
        ("hsr:challenges:3:Abyssal Moon Spire", "challenge", "Spiral Abyss")]


def test_HsrEndgameChallengesNameTheirModeAndKeepEnneadsKey():
    payload = {"challenges": [_Raw(1, "Invented Fiction", type_name="ChallengeTypeStory"),
                              _Raw(2, "Invented Shadow", type_name="ChallengeTypeBoss"),
                              _Raw(3, "Invented Chaos", type_name="ChallengeTypeChasm"),
                              _Raw(4, "Hidden Stage", type_name="ChallengeTypePeak")]}
    assert [(item["key"], item["name"]) for item in Ennead.ParseItems("hsr", payload)] == [
        ("hsr:challenges:1:Invented Fiction", "Pure Fiction: Invented Fiction"),
        ("hsr:challenges:2:Invented Shadow", "Apocalyptic Shadow: Invented Shadow"),
        ("hsr:challenges:3:Invented Chaos", "Memory of Chaos: Invented Chaos"),
        ("hsr:challenges:4:Hidden Stage", "Hidden Stage")]


def test_GenshinDropsLuckyCoinFillerAndSplitsStygian():
    payload = {"events": [_Raw(1, "Coin Shop", special_reward={"name": "Lucky Coin"}),
                          _Raw(2, "Stygian Onslaught", end=NOW + (30 * DAY)),
                          _Raw(3, "Hard Thing", type_name="ActTypeHardChallenge")],
               "challenges": []}
    items = {item["key"]: item for item in Ennead.ParseItems("genshin", payload)}
    assert set(items) == {"genshin:challenges:2:Stygian Onslaught",
                          "genshin:challenges:2:Stygian Onslaught Disturbance Outbreak",
                          "genshin:challenges:3:Hard Thing"}
    assert items["genshin:challenges:2:Stygian Onslaught Disturbance Outbreak"]["end_time"] == NOW + (10 * DAY)


def test_RunningBannersCollapseIntoPhases():
    now = 1_000_000
    banners = [
        {"name": "Character Event Wish", "version": "5.0", "start_time": now - 100, "end_time": now + 500,
         "characters": [{"name": "A", "rarity": 5, "element": "Pyro"}, {"name": "B", "rarity": 4}]},
        {"name": "Character Event Wish-2", "start_time": now - 50, "end_time": now + 900,
         "characters": [{"name": "C", "rarity": 5, "element": "Cryo"}, {"name": "B", "rarity": 4}]},
        {"name": "Weapon Event Wish", "start_time": now - 100, "end_time": now + 500,
         "weapons": [{"name": "W", "rarity": 5}]},
        {"name": "Character Event Wish-3", "start_time": now + 100, "end_time": now + 900,
         "characters": [{"name": "Later", "rarity": 5}]},
    ]
    result = EnneadBanners.ParseBanners("genshin", {"banners": banners}, now)
    assert result["end_time"] == now + 500
    assert [character["name"] for character in result["characters"]["five"]] == ["C", "A"]
    assert (result["characters"]["four"], result["weapons"]["five"]) == (["B"], ["W"])
    assert result["calendar"] == [{"name": "Limited banner", "start_time": now - 100, "end_time": now + 500}]


def test_ZzzBannersUseTheirStateAndLetterTiers():
    banners = [{"state": "GACHA_STATE_IN_PROGRESS", "banner_type": "GACHA_TYPE_CHARACTER_UP", "version": "2.0",
                "start_time": 1, "end_time": 2, "agents": [{"name": "Agent S", "rarity": "S"},
                                                           {"name": "Agent A", "rarity": "A"}]},
               {"state": "GACHA_STATE_ENDED", "banner_type": "GACHA_TYPE_WEAPON_UP", "w_engines": []}]
    result = EnneadBanners.ParseBanners("zzz", {"banners": banners}, NOW)
    assert (result["characters"]["five"][0]["name"], result["characters"]["four"]) == ("Agent S", ["Agent A"])
    assert EnneadBanners.ParseBanners("zzz", {"banners": banners[1:]}, NOW) is None


def test_ServerTimesUseTheRegionOffsetAndUtcTimesDoNot():
    # the README's example: 03:59 on Europe is 02:59 UTC
    assert AutomatonWorksApi.ToUtc({"server": "2026-11-30T03:59"}, 1) == (1_796_007_540, True)
    assert AutomatonWorksApi.ToUtc({"server": "2026-11-30T03:59"}, -5) == (1_796_007_540 + (6 * HOUR), True)
    assert AutomatonWorksApi.ToUtc({"utc": 5}, 8) == (5, False)


def test_TheDocumentMapsToEventsAndNotices():
    document = AwDocument(
        upcoming={"version": "10.0", "name": "Next", "start": NOW + (40 * DAY), "maintenance_hours": 5,
                  "predownload": {"start": NOW + (38 * DAY), "end": NOW + (40 * DAY)}},
        new_stages=[{"type": "notorious_hunt", "name": "Invented Boss", "text": "..."}],
        burnout=[{"stage": 17, "agents": [1], "start": {"utc": NOW}, "end": {"server": "2026-12-01T12:00"}}],
        battlepass=[{"id": "fund", "title": "Invented Fund", "start": {"utc": NOW}, "end": {"utc": NOW + DAY}}],
        store=[{"id": "outfit", "title": "Invented Outfit", "start": {"utc": NOW}, "end": {"utc": NOW + DAY}}],
        events=[{"id": "gift", "title": "Filmgoer Thank-You Gift", "start": {"utc": NOW}, "end": {"utc": NOW + DAY}}])
    items = {item["key"]: item for item in AutomatonWorksApi.ParseDocument("zzz", document, 1, NOW)}
    assert {key: item["category"] for key, item in items.items()} == {
        "zzz:aw:events:gift": "reminder",
        "zzz:aw:bounties:DataBounty": "event", "zzz:aw:patch:9.9": "notice",
        "zzz:aw:predownload:9.9": "notice", "zzz:aw:maintenance:9.9": "notice",
        "zzz:aw:predownload:10.0": "notice", "zzz:aw:maintenance:10.0": "notice",
        "zzz:aw:new_stages:notorious_hunt:invented-boss": "notice"}
    bounty = items["zzz:aw:bounties:DataBounty"]
    assert (bounty["multiplier"], bounty["server_fields"]) == (2, ["start_time", "end_time"])
    maintenance = items["zzz:aw:maintenance:10.0"]
    assert maintenance["end_time"] - maintenance["start_time"] == 5 * HOUR


@pytest.mark.parametrize("ends", [(DAY, 5 * DAY), (5 * DAY, DAY)])
def test_AnIdListedTwiceLastsUntilItsLaterEnd(ends):
    events = [{"id": "funfair", "title": "Invented Funfair", "start": {"utc": NOW}, "end": {"utc": NOW + end}}
              for end in ends]
    items = AutomatonWorksApi.ParseDocument("zzz", AwDocument(events=events), 1, NOW)
    assert [item["end_time"] for item in items if item["key"] == "zzz:aw:events:funfair"] == [NOW + (5 * DAY)]


NEW_STAGES = [{"type": "notorious_hunt", "name": "Invented Boss", "text": "..."},
              {"type": "expert_challenge", "name": "Invented Stage", "text": "..."},
              {"type": "area_patrol", "name": "Invented Patrol", "text": "..."}]


def _NewStageNotices(document: dict) -> list[dict]:
    return [item for item in AutomatonWorksApi.ParseDocument("zzz", document, 1, NOW)
            if item["key"].startswith("zzz:aw:new_stages:")]


def test_ANewBossWarnsFromThePreDownloadUntilFourDaysIntoItsPatch():
    patch = {"start": NOW + DAY, "end": NOW + (43 * DAY), "days": 42, "maintenance_hours": 5,
             "predownload": {"start": NOW - DAY, "end": NOW + DAY}}
    notices = _NewStageNotices(AwDocument(patch=patch, new_stages=NEW_STAGES))
    assert [(item["key"], item["name"], item["start_time"], item["end_time"]) for item in notices] == [
        ("zzz:aw:new_stages:notorious_hunt:invented-boss", "New Notorious Hunt: Invented Boss", NOW - DAY,
         NOW + (5 * DAY))]


def test_ANewBossWithoutPreDownloadDatesWarnsTwoDaysAhead():
    patch = {"start": NOW + (5 * DAY), "end": NOW + (47 * DAY), "days": 42, "maintenance_hours": 5,
             "predownload": None}
    [notice] = _NewStageNotices(AwDocument(patch=patch, new_stages=NEW_STAGES))
    assert (notice["start_time"], notice["end_time"]) == (NOW + (3 * DAY), NOW + (9 * DAY))


@pytest.mark.parametrize(("daysIn", "shown"), [(3, True), (4, False)])
def test_ANewBossIsNoLongerNewsFourDaysIntoItsPatch(daysIn, shown):
    patch = {"start": NOW - (daysIn * DAY), "end": NOW + (40 * DAY), "days": 42, "maintenance_hours": 5,
             "predownload": None}
    assert bool(_NewStageNotices(AwDocument(patch=patch, new_stages=NEW_STAGES))) == shown



@pytest.mark.parametrize(("game", "document"), [
    ("zzz", AwDocument(schema=3)),
    ("zzz", AwDocument(game="hsr")),
    ("genshin", AwDocument(game="genshin")),
    ("zzz", AwDocument(events=[{"id": "x", "title": "X", "start": {"local": 1}, "end": {"utc": 2}}])),
    ("zzz", AwDocument(events=[{"id": "x"}])),
    ("zzz", []),
])
def test_AnUnknownOrMalformedDocumentIsRefused(game, document):
    with pytest.raises(AutomatonWorksApi.UnsupportedDocument):
        AutomatonWorksApi.ParseDocument(game, document, 1, NOW)


def test_ApiStygianIsAChallengeAndPairsWithEnneads():
    window = {"start": {"utc": NOW}, "end": {"utc": NOW + (10 * DAY)}}
    document = AwDocument(game="gi", events=[
        {"id": "stygian-onslaught", "title": "Stygian Onslaught", **window},
        {"id": "stygian-onslaught-disturbance-outbreak", "title": "Stygian Onslaught: Disturbance Outbreak",
         **window}])
    apiItems = [item for item in AutomatonWorksApi.ParseDocument("genshin", document, 1, NOW)
                if item["key"].startswith("genshin:aw:events:")]
    assert {item["category"] for item in apiItems} == {"challenge"}
    enneadItems = Ennead.ParseItems("genshin", {"events": [_Raw(2, "Stygian Onslaught", end=NOW + (30 * DAY))]})
    pairs = MatchItems(enneadItems, apiItems)
    assert {(ennead["name"], api["name"]) for ennead, api in pairs} == {
        ("Stygian Onslaught", "Stygian Onslaught"),
        ("Stygian Onslaught Disturbance Outbreak", "Stygian Onslaught: Disturbance Outbreak")}


def test_ApiHsrEndgameModesAreChallengesAndPairByTheirOwnName():
    window = {"start": {"utc": NOW}, "end": {"utc": NOW + (10 * DAY)}}
    document = AwDocument(game="hsr", events=[
        {"id": "pure-fiction-x", "title": "Pure Fiction: Invented Fiction", **window},
        {"id": "apocalyptic-shadow-y", "title": "Apocalyptic Shadow: Invented Shadow", **window},
        {"id": "memory-of-chaos-z", "title": "Memory of Chaos: Invented Chaos", **window},
        {"id": "plain-event", "title": "Interastral Invented Fiction", **window}])
    apiItems = [item for item in AutomatonWorksApi.ParseDocument("hsr", document, 1, NOW)
                if item["key"].startswith("hsr:aw:events:")]
    assert {item["name"]: item["category"] for item in apiItems} == {
        "Pure Fiction: Invented Fiction": "challenge", "Apocalyptic Shadow: Invented Shadow": "challenge",
        "Memory of Chaos: Invented Chaos": "challenge", "Interastral Invented Fiction": "event"}
    enneadItems = Ennead.ParseItems("hsr", {"challenges": [_Raw(1, "Invented Fiction"), _Raw(2, "Invented Shadow"),
                                                           _Raw(3, "Invented Chaos")]})
    pairs = MatchItems(enneadItems, apiItems)
    assert {(ennead["name"], api["name"]) for ennead, api in pairs} == {
        ("Invented Fiction", "Pure Fiction: Invented Fiction"),
        ("Invented Shadow", "Apocalyptic Shadow: Invented Shadow"),
        ("Invented Chaos", "Memory of Chaos: Invented Chaos")}


def test_CardGameIsATcgPrefixedEventInBothSourcesAndTheyPair():
    window = {"start": {"utc": NOW}, "end": {"utc": NOW + DAY}}
    document = AwDocument(game="gi", tcg=[
        {"id": "tcg-the-forge-realm-s-temper-endless-swarm", "title": "TCG: The Forge Realm's Temper: Endless Swarm",
         **window}])
    apiItems = [item for item in AutomatonWorksApi.ParseDocument("genshin", document, 1, NOW)
                if item["key"].startswith("genshin:aw:tcg:")]
    enneadItems = Ennead.ParseItems("genshin", {"events": [
        _Raw(4, "The Forge Realm's Temper: Endless Swarm", special_reward={"name": "Lucky Coin"})]})
    assert [(item["category"], item["name"]) for item in apiItems + enneadItems] == [
        ("event", "TCG: The Forge Realm's Temper: Endless Swarm"),
        ("event", "TCG: The Forge Realm's Temper: Endless Swarm")]
    assert len(MatchItems(enneadItems, apiItems)) == 1


def test_GenshinsFileIsCalledGi():
    assert AutomatonWorksApi.ParseDocument("genshin", AwDocument(game="gi"), 1, NOW)
    assert AutomatonWorksApi.UrlFor("genshin").endswith("/gi-calendar.json")


def _Item(key, name, start, end, category="event"):
    return {"key": key, "name": name, "category": category, "start_time": start, "end_time": end}


def test_TitlesMatchIgnoringCaseAndPunctuation():
    assert NormalizedTitle('Archon Quest "Hour of Ruin"') == NormalizedTitle("archon quest - hour of ruin")


def test_MatchingNeedsCategoryTitleAndOverlap():
    ennead = [_Item("e1", "Test Festival", 0, 100), _Item("e2", "Later Festival", 500, 600),
              _Item("e3", "Trial", 0, 100, "challenge")]
    api = [_Item("a1", "test festival!", 50, 150), _Item("a2", "Later Festival", 0, 100),
           _Item("a3", "Trial", 0, 100)]
    assert [(enneadItem["key"], apiItem["key"]) for enneadItem, apiItem in MatchItems(ennead, api)] == [("e1", "a1")]


def test_ChallengeCadenceComesFromEnneadsWindows():
    challenges = [{"type": "ChallengeTypeChasm", "start_time": 42 * DAY, "end_time": 84 * DAY},
                  {"type": "ChallengeTypeChasm", "start_time": 0, "end_time": 42 * DAY},
                  {"type": "ChallengeTypeStory", "start_time": 0, "end_time": 14 * DAY}]
    assert ChallengeCadenceDays(challenges) == {"ChallengeTypeChasm": 42, "ChallengeTypeStory": 14}
    assert ChallengeCadenceDays([]) == {}
