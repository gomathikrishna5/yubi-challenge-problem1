import unittest
from datetime import date
from decimal import Decimal as D
import _helpers
from _helpers import ts
from bondengine import build_periods, DayCount, TermSheet, build_cashflows


class ScheduleTests(unittest.TestCase):
    def test_regular_schedule_lands_on_maturity(self):
        p = build_periods(ts())
        self.assertEqual(p[0].start, date(2022, 1, 15))
        self.assertEqual(p[-1].end, date(2028, 1, 15))
        self.assertEqual(len(p), 12)

    def test_periods_contiguous_and_ordered(self):
        for mat in (date(2031, 2, 28), date(2030, 8, 31), date(2029, 2, 28)):
            for f in (1, 2, 4, 12):
                p = build_periods(ts(f=f, issue=date(2024, 3, 17), mat=mat, eom=True))
                for a, b in zip(p, p[1:]):
                    self.assertEqual(a.end, b.start)
                self.assertTrue(all(x.start < x.end for x in p))

    def test_short_first_stub(self):
        p = build_periods(ts(issue=date(2026, 9, 20), mat=date(2036, 3, 15)))
        self.assertEqual(p[0].start, date(2026, 9, 20))
        self.assertEqual(p[0].end, date(2027, 3, 15))
        self.assertEqual(p[0].ref_start, date(2026, 9, 15))  # notional regular period

    def test_stub_coupon_smaller_than_regular(self):
        t = ts(dc=DayCount.ACT_ACT_ICMA, issue=date(2026, 9, 20), mat=date(2036, 3, 15))
        cf = build_cashflows(t, date(2026, 9, 21))
        self.assertLess(cf.amounts[0], cf.amounts[1])

    def test_eom_schedule(self):
        p = build_periods(ts(issue=date(2023, 2, 28), mat=date(2031, 2, 28), eom=True))
        self.assertIn(date(2030, 8, 31), [x.start for x in p])

    def test_invalid_term_sheets(self):
        with self.assertRaises(ValueError):
            ts(f=3)
        with self.assertRaises(ValueError):
            ts(issue=date(2028, 1, 15), mat=date(2022, 1, 15))
        with self.assertRaises(ValueError):
            ts(coupon="-0.01")

    def test_pay_dates_adjusted_but_accrual_unadjusted(self):
        # 15 Jul 2028 is a Saturday -> following Monday 17 Jul (not 17 Jul accrual)
        t = ts(issue=date(2027, 1, 15), mat=date(2029, 1, 15), bdc=_helpers.BusinessDayConvention.FOLLOWING)
        cf = build_cashflows(t, date(2027, 2, 1))
        self.assertIn(date(2028, 7, 17), cf.pay_dates)


if __name__ == "__main__":
    unittest.main()
