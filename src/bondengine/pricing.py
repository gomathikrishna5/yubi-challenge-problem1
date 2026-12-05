"""Exact (Decimal, 50-digit) street-convention pricing: cash flows, accrued interest,
clean/dirty price, yield solver and risk measures. This is the reference oracle."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from decimal import Context, Decimal, localcontext
from typing import Optional, Tuple

from .bond import TermSheet, build_periods
from .dates import Calendar, NO_HOLIDAYS
from .daycount import year_fraction

CTX = Context(prec=50)
HUNDRED = Decimal(100)
ONE_BP = Decimal("0.0001")


@dataclass(frozen=True)
class CashflowSet:
    isin: str
    frequency: int
    accrued: Decimal                 # per 100 nominal
    exponents: Tuple[Decimal, ...]   # discount exponent in coupon periods
    amounts: Tuple[Decimal, ...]     # per 100 nominal
    pay_dates: Tuple[date, ...]      # business-day adjusted payment dates


@dataclass(frozen=True)
class PricingResult:
    isin: str
    clean: Decimal
    dirty: Decimal
    accrued: Decimal
    ytm: Decimal
    macaulay_duration: Decimal   # years
    modified_duration: Decimal   # years
    convexity: Decimal           # years^2
    dv01: Decimal                # price change per 1bp, per 100 nominal


def build_cashflows(ts: TermSheet, settle: date,
                    calendar: Calendar = NO_HOLIDAYS) -> CashflowSet:
    if settle < ts.issue_date:
        raise ValueError("settlement before issue date")
    if settle >= ts.maturity_date:
        raise ValueError("settlement on/after maturity: no remaining cash flows")
    with localcontext(CTX):
        f = ts.frequency
        periods = build_periods(ts)
        k0 = next(i for i, p in enumerate(periods) if p.start <= settle < p.end)
        p0 = periods[k0]

        def yf(p, a, b):
            return year_fraction(ts.day_count, a, b, p.ref_start, p.ref_end, f)

        accrued = HUNDRED * ts.coupon_rate * yf(p0, p0.start, settle)
        a_frac = yf(p0, p0.start, settle) / yf(p0, p0.start, p0.end)
        exps, amts, pays = [], [], []
        last = len(periods) - 1
        for j in range(k0, len(periods)):
            p = periods[j]
            amt = HUNDRED * ts.coupon_rate * yf(p, p.start, p.end)
            if j == last:
                amt += ts.redemption
            exps.append((1 - a_frac) + (j - k0))
            amts.append(amt)
            pays.append(calendar.adjust(p.end, ts.bdc))
        return CashflowSet(ts.isin, f, accrued, tuple(exps), tuple(amts), tuple(pays))


def _pv(cf: CashflowSet, y: Decimal):
    """Return (P, S1, S2) with P=sum A v^-t, S1=sum A t v^-t, S2=sum A t(t+1) v^-t."""
    v = 1 + y / cf.frequency
    if v <= 0:
        raise ValueError("yield <= -frequency: discount factor undefined")
    p = s1 = s2 = Decimal(0)
    for t, a in zip(cf.exponents, cf.amounts):
        w = a * v ** (-t)
        p += w
        s1 += w * t
        s2 += w * t * (t + 1)
    return p, s1, s2, v


def price_from_yield(ts: TermSheet, settle: date, y, calendar: Calendar = NO_HOLIDAYS,
                     cf: Optional[CashflowSet] = None) -> PricingResult:
    y = Decimal(str(y)) if not isinstance(y, Decimal) else y
    cf = cf or build_cashflows(ts, settle, calendar)
    with localcontext(CTX):
        p, s1, s2, v = _pv(cf, y)
        f = cf.frequency
        mac = s1 / (p * f)
        mod = s1 / (p * f * v)
        conv = s2 / (p * f * f * v * v)
        return PricingResult(ts.isin, p - cf.accrued, p, cf.accrued, y,
                             mac, mod, conv, mod * p * ONE_BP)


def yield_from_price(ts: TermSheet, settle: date, clean, calendar: Calendar = NO_HOLIDAYS,
                     cf: Optional[CashflowSet] = None,
                     tol: Decimal = Decimal("1e-22"), max_iter: int = 200) -> PricingResult:
    """Safeguarded Newton: a bisection bracket is always maintained, so convergence is
    guaranteed for any strictly decreasing price(y)."""
    clean = Decimal(str(clean)) if not isinstance(clean, Decimal) else clean
    cf = cf or build_cashflows(ts, settle, calendar)
    with localcontext(CTX):
        target = clean + cf.accrued
        if target <= 0:
            raise ValueError("non-positive dirty price")
        lo, hi = Decimal("-0.5"), Decimal(10)
        if not (_pv(cf, hi)[0] <= target <= _pv(cf, lo)[0]):
            raise ValueError("price outside solvable yield range (-50%, 1000%)")
        y = Decimal("0.05")
        for _ in range(max_iter):
            p, s1, _, v = _pv(cf, y)
            err = p - target
            if err > 0:
                lo = y
            else:
                hi = y
            dp = -s1 / (cf.frequency * v)
            yn = y - err / dp if dp != 0 else (lo + hi) / 2
            if not (lo < yn < hi):
                yn = (lo + hi) / 2
            if abs(yn - y) < tol:
                y = yn
                break
            y = yn
        else:
            raise RuntimeError("yield solver did not converge")
    return price_from_yield(ts, settle, y, calendar, cf)
