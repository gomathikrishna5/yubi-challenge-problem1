"""Day-count fractions. All results are exact Decimals (no binary-float error)."""
from __future__ import annotations
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Optional


class DayCount(str, Enum):
    ACT_360 = "ACT/360"
    ACT_365F = "ACT/365F"
    ACT_ACT_ISDA = "ACT/ACT ISDA"
    ACT_ACT_ICMA = "ACT/ACT ICMA"
    THIRTY_360_BOND = "30/360 BOND"
    THIRTY_E_360 = "30E/360"


def is_leap(y: int) -> bool:
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def days_30_360(d1: date, d2: date, european: bool) -> int:
    a, b = d1.day, d2.day
    if european:
        a, b = min(a, 30), min(b, 30)
    else:  # ISMA / bond basis
        if a == 31:
            a = 30
        if b == 31 and a == 30:
            b = 30
    return 360 * (d2.year - d1.year) + 30 * (d2.month - d1.month) + (b - a)


def year_fraction(dc: DayCount, start: date, end: date,
                  ref_start: Optional[date] = None, ref_end: Optional[date] = None,
                  freq: Optional[int] = None) -> Decimal:
    """Year fraction between start and end. ACT/ACT ICMA needs the reference
    (regular) coupon period [ref_start, ref_end] and the coupon frequency."""
    if end < start:
        raise ValueError("end before start")
    if dc == DayCount.ACT_360:
        return Decimal((end - start).days) / 360
    if dc == DayCount.ACT_365F:
        return Decimal((end - start).days) / 365
    if dc == DayCount.THIRTY_360_BOND:
        return Decimal(days_30_360(start, end, False)) / 360
    if dc == DayCount.THIRTY_E_360:
        return Decimal(days_30_360(start, end, True)) / 360
    if dc == DayCount.ACT_ACT_ICMA:
        if ref_start is None or ref_end is None or not freq:
            raise ValueError("ACT/ACT ICMA requires reference period and frequency")
        return Decimal((end - start).days) / (Decimal(freq) * (ref_end - ref_start).days)
    if dc == DayCount.ACT_ACT_ISDA:
        if start == end:
            return Decimal(0)
        if start.year == end.year:
            return Decimal((end - start).days) / (366 if is_leap(start.year) else 365)
        first = (date(start.year + 1, 1, 1) - start).days
        last = (end - date(end.year, 1, 1)).days
        return (Decimal(first) / (366 if is_leap(start.year) else 365)
                + (end.year - start.year - 1)
                + Decimal(last) / (366 if is_leap(end.year) else 365))
    raise ValueError(f"unsupported day count {dc}")
