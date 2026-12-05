"""Market data: zero curve (continuous compounding, linear in rate, flat extrapolation),
curve-based valuation and z-spread solver."""
from __future__ import annotations
import bisect
import math
from dataclasses import dataclass
from datetime import date
from typing import Sequence

from .pricing import CashflowSet


@dataclass(frozen=True)
class ZeroCurve:
    valuation_date: date
    tenors: Sequence[float]   # years, strictly increasing
    rates: Sequence[float]    # continuously compounded zero rates

    def __post_init__(self):
        if len(self.tenors) != len(self.rates) or not self.tenors:
            raise ValueError("tenors/rates mismatch or empty")
        if any(b <= a for a, b in zip(self.tenors, self.tenors[1:])):
            raise ValueError("tenors must be strictly increasing")

    def zero(self, t: float) -> float:
        ts, rs = self.tenors, self.rates
        if t <= ts[0]:
            return rs[0]
        if t >= ts[-1]:
            return rs[-1]
        i = bisect.bisect_right(ts, t)
        w = (t - ts[i - 1]) / (ts[i] - ts[i - 1])
        return rs[i - 1] + w * (rs[i] - rs[i - 1])

    def df(self, d: date, spread: float = 0.0) -> float:
        t = (d - self.valuation_date).days / 365.0
        return math.exp(-(self.zero(t) + spread) * t)


def _dirty_curve(cf: CashflowSet, curve: ZeroCurve, spread: float) -> float:
    return sum(float(a) * curve.df(d, spread) for a, d in zip(cf.amounts, cf.pay_dates)
               if d > curve.valuation_date)


def price_from_curve(cf: CashflowSet, curve: ZeroCurve, spread: float = 0.0) -> float:
    """Clean price per 100 nominal discounting adjusted payment dates on the curve."""
    return _dirty_curve(cf, curve, spread) - float(cf.accrued)


def z_spread(cf: CashflowSet, curve: ZeroCurve, clean: float, tol: float = 1e-13) -> float:
    """Constant spread over the zero curve that reprices the bond (bisection; price is
    strictly decreasing in spread for positive cash flows)."""
    target = clean + float(cf.accrued)
    lo, hi = -0.5, 2.0
    if not (_dirty_curve(cf, curve, hi) <= target <= _dirty_curve(cf, curve, lo)):
        raise ValueError("price outside solvable z-spread range")
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if _dirty_curve(cf, curve, mid) > target:
            lo = mid
        else:
            hi = mid
        if hi - lo < tol:
            break
    return 0.5 * (lo + hi)
