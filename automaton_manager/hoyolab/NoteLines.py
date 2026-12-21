"""A raw HoYoLAB note turned into display lines, (text, level) each, per game (Ultra's api/hoyo/format.py, itself from
Beastwick18/genshin-real-time-notes). th is one game's effective thresholds from alerts.Thresholds."""

from __future__ import annotations

import time

from automaton_manager.alerts import Thresholds
from automaton_manager.eventcalendar.items.Levels import LEVEL_DONE, LEVEL_NORMAL, LEVEL_URGENT, LEVEL_WARN
from automaton_manager.hoyolab.GameServers import ServerUtcOffset
from automaton_manager.hoyolab.NoteClock import (
    Check,
    DailyLevel,
    Dh,
    DhEta,
    EtaClock,
    FillLevel,
    GameDaysLeftInWeek,
    HmEta,
    SecondsLeft,
    WeeklyLevel,
)
from automaton_manager.hoyolab.Transformer import DEADLINE_KEY, ApiQuantum, ApiSeconds

HSR_RESERVE_CAP = 2400
MINUTE = 60

type Line = tuple[str, str]

# every label FormatLines can produce per game, in display order; some only appear once unlocked or obtained, so the
# Lines tab lists these instead of whatever one note happened to carry
LINE_LABELS = {
    "genshin": ["Resin", "Dailies", "Weekly boss discounts", "Expeditions", "Realm coins", "Parametric Transformer",
                "Free Constellation Event"],
    "hsr": ["Power", "Reserve", "Dailies", "DU/CW", "Echo of War"],
    "zzz": ["Battery", "Dailies", "Periodic Conquest", "Ridu weekly", "Suibian Temple"],
}


def _Coarse(recovery: dict) -> str:
    """Only the units HoYoLAB filled in: "~5d", never "~5d 0h"."""
    days, hours = int(recovery.get("Day", 0)), int(recovery.get("Hour", 0))
    if days and hours:
        return f"~{days}d {hours}h"
    if days:
        return f"~{days}d"
    if hours:
        return f"~{hours}h"
    return "~<1d"


def _TransformerCountdown(data: dict, recovery: dict, th: dict, now: float) -> Line:
    """HoYoLAB reports this cooldown too coarsely to carry an honest wall clock; an anchored deadline
    (Transformer) can. "~" marks anything that is not a straight minute-precise API reading."""
    if ApiQuantum(recovery) <= MINUTE:
        seconds = SecondsLeft(data, ApiSeconds(recovery), now)
        return DhEta(seconds, now), FillLevel(seconds, th)
    deadline = data.get(DEADLINE_KEY)
    if deadline is not None:
        seconds = int(deadline - now)
        if seconds <= 0:
            # our clock says now, the game has not confirmed
            return "~due", LEVEL_URGENT
        return f"~{Dh(seconds)} - {EtaClock(seconds, now)}", FillLevel(seconds, th)
    # all zero: mid-bucket, not "now"
    seconds = ApiSeconds(recovery) or (ApiQuantum(recovery) // 2)
    return _Coarse(recovery), FillLevel(seconds, th)


def _Expeditions(dispatched: int, times: list[int], th: dict, now: float) -> tuple[str, str]:
    """times: the dispatched expeditions' seconds left (0 = finished). None dispatched, or all finished and sitting
    uncollected, is red (idle capacity); running is green (normal with green off), amber inside amber_h of the last
    one finishing."""
    if dispatched <= 0:
        return "none queued", LEVEL_URGENT
    ongoing = [left for left in times if left > 0]
    if not ongoing:
        return "ready to collect", LEVEL_URGENT
    remain = max(ongoing)
    if remain <= (th["amber_h"] * 3600):
        level = LEVEL_WARN
    else:
        level = LEVEL_DONE if th.get("green", True) else LEVEL_NORMAL
    return DhEta(remain, now), level


def ConstellationEventLevel(current: int, total: int, utcOffset: int | None, now: float) -> str:
    """Genshin's "do 5 within the natural week" comment event: green once done or still on pace, amber the day every
    remaining day is needed, red once it can no longer be finished before the Monday 04:00 server-time reset."""
    if current >= total:
        return LEVEL_DONE
    if utcOffset is None:
        return LEVEL_NORMAL
    daysLeft = GameDaysLeftInWeek(utcOffset, now)
    remaining = total - current
    if remaining > daysLeft:
        return LEVEL_URGENT
    if remaining == daysLeft:
        return LEVEL_WARN
    return LEVEL_DONE


def FormatLines(game: str, data: dict, uid: str | None = None, thresholds: dict | None = None,
                now: float | None = None) -> list[Line]:
    """(text, level) per line; level is normal|done|warn|urgent. The UID pins the server region, which drives the
    reset-deadline warnings. thresholds is the full effective table; the defaults when omitted."""
    now = time.time() if (now is None) else now
    offset = ServerUtcOffset(game, uid)
    th = (thresholds or Thresholds.DEFAULT_THRESHOLDS).get(game, Thresholds.DEFAULT_THRESHOLDS.get(game, {}))
    if game == "genshin":
        return _Genshin(data, offset, th, now)
    if game == "hsr":
        return _Hsr(data, offset, th, now)
    if game == "zzz":
        return _Zzz(data, offset, th, now)
    return [(str(data), LEVEL_NORMAL)]


def _GenshinWeekly(data: dict, offset: int | None, th: dict, now: float) -> Line:
    remain = data.get("remain_resin_discount_num", 0)
    limit = data.get("resin_discount_num_limit", 3)
    weeklyBoss = th["weekly_boss"]
    # bosses the user actually farms per week, never above the game's own limit
    target = min(weeklyBoss.get("target", 3), limit)
    # remaining against the user's own goal, not the API's maximum
    left = max(0, remain - (limit - target))
    return f"Weekly boss discounts: {left} left", WeeklyLevel(left <= 0, offset, now, weeklyBoss)


def _GenshinTransformer(data: dict, th: dict, now: float) -> list[Line]:
    transformer = data.get("transformer") or {}
    if not transformer.get("obtained"):
        return []
    recovery = transformer.get("recovery_time") or {}
    # a rolling 7-day cooldown, not a Monday reset: escalates as it lapses
    if recovery.get("reached"):
        return [("Parametric Transformer: ready", LEVEL_URGENT)]
    text, level = _TransformerCountdown(data, recovery, th["transformer"], now)
    return [(f"Parametric Transformer: {text}", level)]


def _Genshin(data: dict, offset: int | None, th: dict, now: float) -> list[Line]:
    resinLeft = SecondsLeft(data, data["resin_recovery_time"], now)
    lines = [(f"Resin: {data['current_resin']}/{data['max_resin']} ({HmEta(resinLeft, now)})",
              FillLevel(resinLeft, th["resin"]))]

    dailiesDone = ((data["finished_task_num"] >= data["total_task_num"])
                   and data.get("is_extra_task_reward_received"))
    lines.append((f"Dailies: {Check(dailiesDone)}", DailyLevel(dailiesDone, offset, now, th["dailies"])))
    lines.append(_GenshinWeekly(data, offset, th, now))

    times = [SecondsLeft(data, entry.get("remained_time", 0), now) if (entry.get("status") == "Ongoing") else 0
             for entry in data.get("expeditions", [])]
    expeditionText, expeditionLevel = _Expeditions(data.get("current_expedition_num", 0), times, th["expedition"], now)
    lines.append((f"Expeditions: {expeditionText}", expeditionLevel))

    coinsLeft = SecondsLeft(data, data["home_coin_recovery_time"], now)
    lines.append((f"Realm coins: {data['current_home_coin']}/{data['max_home_coin']} ({HmEta(coinsLeft, now)})",
                  FillLevel(coinsLeft, th["realm_coins"])))
    lines += _GenshinTransformer(data, th, now)

    weekly = data.get("week_active_progress") or {}
    if weekly.get("unlock"):
        current, total = weekly.get("progress_current", 0), weekly.get("progress_total", 0)
        lines.append((f"Free Constellation Event: {current}/{total}",
                      ConstellationEventLevel(current, total, offset, now)))
    return lines


def _Hsr(data: dict, offset: int | None, th: dict, now: float) -> list[Line]:
    powerLeft = SecondsLeft(data, data["stamina_recover_time"], now)
    lines = [(f"Power: {data['current_stamina']}/{data['max_stamina']} ({HmEta(powerLeft, now)})",
              FillLevel(powerLeft, th["power"]))]
    lines.append((f"Reserve: {data.get('current_reserve_stamina', 0)}/{HSR_RESERVE_CAP}", LEVEL_NORMAL))

    dailiesDone = data.get("current_train_score", 0) >= data.get("max_train_score", 1)
    lines.append((f"Dailies: {Check(dailiesDone)}", DailyLevel(dailiesDone, offset, now, th["dailies"])))

    # DU and CW share one weekly score, period_score; rogue_tourn_weekly_cur, grid_fight_weekly_cur and
    # current_rogue_score mirror it (rogue_tourn_weekly_max stays at 1000 regardless)
    weeklyScore, weeklyMax = data.get("period_score", 0), data.get("period_max_score", 18000)
    lines.append((f"DU/CW: {weeklyScore}/{weeklyMax}",
                  WeeklyLevel((weeklyScore >= weeklyMax > 0), offset, now, th["du_cw"])))

    echoes = data.get("weekly_cocoon_cnt", 0)
    lines.append((f"Echo of War: {echoes} left", WeeklyLevel(echoes <= 0, offset, now, th["echo_of_war"])))

    # Assignments disabled: the endpoint reports accepted_epedition_num=0 with an empty expeditions[] even for
    # accounts with assignments running, so the line could only ever say "none queued". (The API's own spelling
    # really is "epedition".) Re-enable if HoYo ever fills it in.
    # Still unidentified: rogue_tourn_exp_is_full, current_ts
    return lines


def ZzzDailiesDone(data: dict) -> bool:
    """Whether today's ZZZ dailies are done: vitality full, the card signed and the VHS sale running."""
    vitality = data.get("vitality", {})
    return ((vitality.get("current", 0) >= vitality.get("max", 1))
            and (data.get("card_sign") == "CardSignDone")
            and (data.get("vhs_sale", {}).get("sale_state") == "SaleStateDoing"))


def _Zzz(data: dict, offset: int | None, th: dict, now: float) -> list[Line]:
    energy = data.get("energy", {}).get("progress", {})
    restore = SecondsLeft(data, data.get("energy", {}).get("restore", 0), now)
    lines = [(f"Battery: {energy.get('current', 0)}/{energy.get('max', 0)} ({HmEta(restore, now)})",
              FillLevel(restore, th["battery"]))]

    dailiesDone = ZzzDailiesDone(data)
    lines.append((f"Dailies: {Check(dailiesDone)}", DailyLevel(dailiesDone, offset, now, th["dailies"])))

    bounty = data.get("bounty_commission") or {}
    if bounty.get("unlock"):
        conquestDone = bounty.get("num", 0) >= bounty.get("total", 1)
        lines.append((f"Periodic Conquest: {Check(conquestDone)}",
                      WeeklyLevel(conquestDone, offset, now, th["hollow_zero"])))

    weekly = data.get("weekly_task") or {}
    if weekly.get("unlock"):
        current, maximum = weekly.get("cur_point", 0), weekly.get("max_point", 0)
        lines.append((f"Ridu weekly: {current}/{maximum}",
                      WeeklyLevel((current >= maximum > 0), offset, now, th["ridu_weekly"])))

    # no auto work yet: the temple is still being set up by hand, nothing to track
    autoWork = (data.get("temple_running") or {}).get("auto_work")
    if autoWork is not None:
        lines.append(_ZzzTemple(data, autoWork, now))
    return lines


def _ZzzTemple(data: dict, autoWork: dict, now: float) -> Line:
    """Auto work running is done (green, with its end time); ended means the rewards wait to be claimed."""
    if autoWork.get("auto_work_ended"):
        return "Suibian Temple: ready to claim", LEVEL_URGENT
    if not autoWork.get("is_auto_work_running"):
        return "Suibian Temple: not running", LEVEL_URGENT
    left = SecondsLeft(data, autoWork.get("left_ts", 0), now)
    return f"Suibian Temple: {DhEta(left, now)}", LEVEL_DONE
