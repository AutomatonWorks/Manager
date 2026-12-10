"""How often each kind of challenge comes back (#5), derived from Ennead's challenges.

Ennead lists each challenge with its type (HSR: ChallengeTypeChasm, ChallengeTypeStory, ChallengeTypeBoss, ...)
and window. Two windows of one type give the cadence as the gap between their starts; a lone window gives its own
length, since a new one starts as the old one ends. For a type Ennead does not list, the calendar reports
DEFAULT_CHALLENGE_CADENCE_DAYS beside the derived ones.
"""

from __future__ import annotations

DAY = 86400
# HSR's endgame modes rotate every 6 weeks; only used when Ennead lists nothing to derive it from
DEFAULT_CHALLENGE_CADENCE_DAYS = 42


def ChallengeCadenceDays(challenges: list[dict]) -> dict[str, float]:
    """{challenge type: days between two windows}."""
    byType: dict[str, list[dict]] = {}
    for challenge in challenges:
        byType.setdefault(challenge["type"], []).append(challenge)
    cadence = {}
    for challengeType, windows in byType.items():
        windows.sort(key=lambda window: window["start_time"])
        if len(windows) >= 2:
            seconds = windows[1]["start_time"] - windows[0]["start_time"]
        else:
            seconds = windows[0]["end_time"] - windows[0]["start_time"]
        cadence[challengeType] = round(seconds / DAY, 2)
    return cadence
