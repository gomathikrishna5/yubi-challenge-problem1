"""Term sheet and coupon schedule generation (backward from maturity, short first stub)."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import List

from .dates import BusinessDayConvention, add_months
from .daycount import DayCount

VALID_FREQ = (1, 2, 4, 12)


@dataclass(frozen=True)
class TermSheet:
    isin: str
    coupon_rate: Decimal          # annual, e.g. Decimal("0.0725")
    frequency: int                # coupons per year (also the yield compounding frequency)
    day_count: DayCount
    issue_date: date
    maturity_date: date
    bdc: BusinessDayConvention = BusinessDayConvention.MODIFIED_FOLLOWING
    eom: bool = False             # end-of-month rule for schedule generation
    redemption: Decimal = Decimal(100)   # per 100 nominal

    def __post_init__(self):
        if self.frequency not in VALID_FREQ:
            raise ValueError(f"frequency must be one of {VALID_FREQ}")
        if self.coupon_rate < 0:
            raise ValueError("coupon_rate must be >= 0")
        if self.redemption <= 0:
            raise ValueError("redemption must be > 0")
        if self.issue_date >= self.maturity_date:
            raise ValueError("issue_date must precede maturity_date")

    @classmethod
    def from_dict(cls, d: dict) -> "TermSheet":
        return cls(
            isin=d["isin"], coupon_rate=Decimal(str(d["coupon_rate"])),
            frequency=int(d["frequency"]), day_count=DayCount(d["day_count"]),
            issue_date=date.fromisoformat(d["issue_date"]),
            maturity_date=date.fromisoformat(d["maturity_date"]),
            bdc=BusinessDayConvention(d.get("bdc", "MODIFIED_FOLLOWING")),
            eom=bool(d.get("eom", False)),
            redemption=Decimal(str(d.get("redemption", 100))))


@dataclass(frozen=True)
class Period:
    start: date
    end: date
    ref_start: date   # regular (notional) period; differs from start only for a stub
    ref_end: date


def build_periods(ts: TermSheet) -> List[Period]:
    """Unadjusted accrual periods, generated backward from maturity so the final
    coupon always lands on maturity. A short first stub starts at issue date."""
    step = 12 // ts.frequency
    dates = [ts.maturity_date]
    i = 1
    while True:
        d = add_months(ts.maturity_date, -i * step, ts.eom)
        if d <= ts.issue_date:
            break
        dates.append(d)
        i += 1
    notional_first = d
    dates.append(ts.issue_date)
    dates.reverse()
    periods = []
    for k in range(len(dates) - 1):
        s, e = dates[k], dates[k + 1]
        periods.append(Period(s, e, notional_first if k == 0 else s, e))
    return periods
