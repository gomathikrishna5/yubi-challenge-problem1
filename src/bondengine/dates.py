"""Calendar arithmetic: month addition with end-of-month rule and business-day adjustment."""
from __future__ import annotations
import calendar as _cal
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum


class BusinessDayConvention(str, Enum):
    NONE = "NONE"
    FOLLOWING = "FOLLOWING"
    MODIFIED_FOLLOWING = "MODIFIED_FOLLOWING"
    PRECEDING = "PRECEDING"


def month_end(y: int, m: int) -> int:
    return _cal.monthrange(y, m)[1]


def add_months(d: date, n: int, eom: bool = False) -> date:
    """d + n months. Always computed from the anchor date (never iteratively) so that
    clipping in short months (31 Jan -> 28 Feb) can never drift the schedule."""
    y, m0 = divmod(d.year * 12 + (d.month - 1) + n, 12)
    m = m0 + 1
    last = month_end(y, m)
    return date(y, m, last if eom else min(d.day, last))


@dataclass(frozen=True)
class Calendar:
    """Weekend (Sat/Sun) plus an explicit holiday set."""
    holidays: frozenset = field(default_factory=frozenset)

    def is_business_day(self, d: date) -> bool:
        return d.weekday() < 5 and d not in self.holidays

    def _roll(self, d: date, step: int) -> date:
        while not self.is_business_day(d):
            d += timedelta(days=step)
        return d

    def adjust(self, d: date, bdc: BusinessDayConvention) -> date:
        if bdc == BusinessDayConvention.NONE:
            return d
        if bdc == BusinessDayConvention.FOLLOWING:
            return self._roll(d, 1)
        if bdc == BusinessDayConvention.PRECEDING:
            return self._roll(d, -1)
        fwd = self._roll(d, 1)  # MODIFIED_FOLLOWING: never cross a month boundary
        return fwd if fwd.month == d.month else self._roll(d, -1)


NO_HOLIDAYS = Calendar()
