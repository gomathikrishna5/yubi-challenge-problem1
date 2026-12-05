import random
import unittest
from datetime import date, timedelta
from decimal import Decimal as D
import _helpers
from _helpers import ts
from bondengine import (DayCount, BusinessDayConvention, TermSheet, build_cashflows,
                        price_from_yield, yield_from_price)

TOL = D("1e-18")


def annuity_price(c, y, f, n):
    """Independent closed-form oracle for a bond priced on a coupon date."""
    i = y / f
    cpn = 100 * c / f
    return cpn * (1 - (1 + i) ** -n) / i + 100 * (1 + i) ** -n


class PricingTests(unittest.TestCase):
    def test_matches_closed_form_on_coupon_date(self):
        for dc in (DayCount.THIRTY_360_BOND, DayCount.THIRTY_E_360, DayCount.ACT_ACT_ICMA):
            for f in (1, 2, 4, 12):
                t = ts("0.06", f, dc, date(2020, 1, 15), date(2030, 1, 15))
                r = price_from_yield(t, date(2026, 1, 15), D("0.05"))
                n = 4 * f
                self.assertLess(abs(r.dirty - annuity_price(D("0.06"), D("0.05"), f, n)), TOL, (dc, f))
                self.assertEqual(r.accrued, 0)

    def test_par_bond_prices_at_par(self):
        for f in (1, 2, 4, 12):
            t = ts("0.07", f, DayCount.ACT_ACT_ICMA, date(2020, 3, 1), date(2032, 3, 1))
            # par-at-yield=coupon holds exactly on a coupon date (1 Mar is one for every frequency)
            self.assertLess(abs(price_from_yield(t, date(2026, 3, 1), D("0.07")).clean - 100), TOL)

    def test_zero_coupon_closed_form(self):
        t = ts("0", 2, DayCount.ACT_ACT_ICMA, date(2024, 6, 15), date(2029, 6, 15))
        r = price_from_yield(t, date(2026, 6, 15), D("0.06"))
        self.assertLess(abs(r.clean - 100 / D("1.03") ** 6), TOL)

    def test_clean_plus_accrued_is_dirty_and_accrued_bounded(self):
        t = ts("0.08", 2, DayCount.ACT_ACT_ICMA)
        coupon = D(4)
        d = date(2026, 1, 16)
        while d < date(2027, 1, 15):
            r = price_from_yield(t, d, D("0.07"))
            self.assertLess(abs(r.clean + r.accrued - r.dirty), D("1e-25"))
            self.assertTrue(0 <= r.accrued < coupon + D("1e-9"), (d, r.accrued))
            d += timedelta(days=7)

    def test_accrued_zero_on_coupon_date_and_monotone_within_period(self):
        t = ts("0.08", 2, DayCount.ACT_ACT_ICMA)
        prev = D(-1)
        for k in range(0, 180, 5):
            a = price_from_yield(t, date(2026, 1, 15) + timedelta(days=k), D("0.07")).accrued
            self.assertGreaterEqual(a, prev)
            prev = a
        self.assertEqual(price_from_yield(t, date(2026, 1, 15), D("0.07")).accrued, 0)

    def test_price_strictly_decreasing_in_yield(self):
        t = ts("0.05", 2)
        ys = [D(x) / 1000 for x in range(-40, 400, 10)]
        ps = [price_from_yield(t, date(2026, 5, 3), y).dirty for y in ys]
        self.assertTrue(all(a > b for a, b in zip(ps, ps[1:])))

    def test_price_yield_roundtrip_randomised(self):
        rng = random.Random(11)
        for _ in range(150):
            f = rng.choice((1, 2, 4, 12))
            mat = date(2027, 1, 1) + timedelta(days=rng.randint(30, 365 * 25))
            t = TermSheet("R", D(rng.randint(0, 1200)) / 10000, f, rng.choice(list(DayCount)),
                          date(2020, 1, 1), mat, rng.choice(list(BusinessDayConvention)),
                          rng.random() < .3)
            settle = date(2026, 12, 7)
            y = D(rng.randint(-50, 2500)) / 10000
            p = price_from_yield(t, settle, y)
            back = yield_from_price(t, settle, p.clean)
            self.assertLess(abs(back.ytm - y), D("1e-18"), (t, y))

    def test_risk_measures_match_finite_differences(self):
        t = ts("0.07", 2, DayCount.ACT_ACT_ICMA, date(2021, 3, 1), date(2034, 3, 1))
        s, y, h = date(2026, 12, 7), D("0.06"), D("1e-6")
        p0 = price_from_yield(t, s, y)
        up, dn = price_from_yield(t, s, y + h).dirty, price_from_yield(t, s, y - h).dirty
        d1 = (up - dn) / (2 * h)
        d2 = (up - 2 * p0.dirty + dn) / (h * h)
        self.assertLess(abs(-d1 / p0.dirty - p0.modified_duration), D("1e-9"))
        self.assertLess(abs(d2 / p0.dirty - p0.convexity), D("1e-6"))
        self.assertLess(abs(p0.dv01 - (-d1) * D("0.0001")), D("1e-10"))
        self.assertLess(abs(p0.macaulay_duration - p0.modified_duration * (1 + y / 2)), D("1e-18"))

    def test_determinism_and_order_independence(self):
        t = ts("0.0725", 4, DayCount.ACT_365F)
        a = [price_from_yield(t, date(2026, 12, 7), D(x) / 1000) for x in range(10, 90, 7)]
        b = [price_from_yield(t, date(2026, 12, 7), D(x) / 1000) for x in reversed(range(10, 90, 7))]
        self.assertEqual(a, list(reversed(b)))

    def test_edge_cases(self):
        t = ts()
        with self.assertRaises(ValueError):
            build_cashflows(t, date(2028, 1, 15))        # on maturity
        with self.assertRaises(ValueError):
            build_cashflows(t, date(2021, 12, 31))       # before issue
        with self.assertRaises(ValueError):
            price_from_yield(t, date(2026, 1, 15), D("-2.5"))  # v <= 0
        with self.assertRaises(ValueError):
            yield_from_price(t, date(2026, 1, 15), D("1e9"))   # unsolvable
        # last day before maturity, negative yield, 100-year bond, leap-day maturity
        self.assertGreater(price_from_yield(t, date(2028, 1, 14), D("-0.01")).dirty, 100)
        long_b = ts("0.04", 2, DayCount.THIRTY_360_BOND, date(2026, 1, 1), date(2126, 1, 1))
        self.assertGreater(price_from_yield(long_b, date(2026, 12, 7), D("0.05")).modified_duration, 15)
        leap = ts("0.05", 2, DayCount.ACT_ACT_ISDA, date(2024, 2, 29), date(2032, 2, 29))
        r = price_from_yield(leap, date(2026, 12, 7), D("0.05"))
        self.assertTrue(r.clean > 0)

    def test_extreme_yield(self):
        t = ts()
        r = price_from_yield(t, date(2026, 1, 15), D("5"))
        back = yield_from_price(t, date(2026, 1, 15), r.clean)
        self.assertLess(abs(back.ytm - 5), D("1e-15"))


if __name__ == "__main__":
    unittest.main()
