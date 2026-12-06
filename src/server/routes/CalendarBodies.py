"""The request bodies of the calendar routes. Values are taken as sent: an out-of-range one is a 422 with the reason,
never clamped."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import BaseModel, Field, field_validator, model_validator

from automaton_manager.eventcalendar.CalendarRefresh import MAX_POLL_HOURS, MIN_POLL_HOURS
from automaton_manager.icons.IconValue import CleanIcon

GameKey = Literal["genshin", "zzz", "hsr"]
Category = Literal["notice", "challenge", "event", "reminder"]
Region = Literal["america", "europe", "asia", "tw_hk_mo"]


class ItemFields(BaseModel):
    category: Category = "reminder"
    name: str = Field(min_length=1)
    startTime: int
    endTime: int
    redH: float | None = Field(default=None, ge=0)
    amberH: float | None = Field(default=None, ge=0)
    leadH: float | None = Field(default=None, ge=0)
    repeatDays: float = Field(default=0, ge=0)
    # 1-31: recurs on that day of each month; 0 is off
    repeatMonthlyDay: int = Field(default=0, ge=0, le=31)
    # 0 one-shot, 7 every day, 1-6 a weekly cap
    daysPerWeek: int = Field(default=0, ge=0, le=7)
    # an Iconify name "prefix:icon" or "emoji:<code points>"; "" for none
    icon: str = ""
    multiplier: int = Field(default=0, ge=0)

    @field_validator("icon")
    @classmethod
    def _KnownIcon(cls, icon: str) -> str:
        if (icon != "") and (CleanIcon(icon) != icon):
            raise ValueError(f"{icon!r} is not an icon name")
        return icon

    @model_validator(mode="after")
    def _EndAfterStart(self) -> Self:
        if self.endTime <= self.startTime:
            raise ValueError("endTime must be after startTime")
        return self

    def Stored(self) -> dict:
        """The fields in the store's own names."""
        return {"category": self.category, "name": self.name, "start_time": self.startTime,
                "end_time": self.endTime, "red_h": self.redH, "amber_h": self.amberH, "lead_h": self.leadH,
                "repeat_days": self.repeatDays, "repeat_monthly_day": self.repeatMonthlyDay,
                "days_per_week": self.daysPerWeek, "icon": self.icon, "multiplier": self.multiplier}


class CreateItemBody(ItemFields):
    game: GameKey
    # chosen by the client so a retried create does not add a second item
    key: str | None = Field(default=None, min_length=1)
    # ties the item to one tracked account; null is every account the game tracks
    forAccount: str | None = None


class EditItemBody(ItemFields):
    key: str
    # user items only: ties the item to one tracked account, null to every account; left out, it stays as it is
    forAccount: str | None = None


class KeyBody(BaseModel):
    key: str


class AccountBody(KeyBody):
    # whose state changes: a tracked account's id (eventcalendar.CalendarAccounts)
    account: str


class DoneBody(AccountBody):
    done: bool
    # the occurrence's start, for a recurring item
    occurrence: int | None = None
    # repeatable items: days used within doneWeek (the Monday reset it belongs to)
    doneCount: int | None = Field(default=None, ge=0)
    doneWeek: int | None = None


class SnoozeBody(AccountBody):
    # unix time; null unsnoozes
    until: int | None = None


class ReminderBody(AccountBody):
    # days from now; null clears the reminder and its due state
    days: float | None = Field(default=None, gt=0)


class RegionBody(BaseModel):
    region: Region


class GameLayoutEntry(BaseModel):
    key: GameKey
    enabled: bool


class GameLayoutBody(BaseModel):
    # every game once, in the new dashboard order
    games: list[GameLayoutEntry]


class IntervalBody(BaseModel):
    hours: float = Field(ge=MIN_POLL_HOURS, le=MAX_POLL_HOURS)
