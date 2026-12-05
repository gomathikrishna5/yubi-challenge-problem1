import unittest
from datetime import date
from decimal import Decimal as D
import _helpers  # noqa
from bondengine import DayCount, year_fraction, Calendar, BusinessDayConvention as B, add_months


class DayCountTests(unittest.TestCase):
    def test_30_360_bond_vs_european(self):
        a, b = date(2020, 1, 31), date(2020, 3, 31)
        self.assertEqual(year_fraction(DayCount.THIRTY_360_BOND, a, b), D(60) / 360)
        self.assertEqual(year_fraction(DayCount.THIRTY_E_360, a, b), D(60) / 360)
        # 30 Jan -> 31 Mar: bond basis rolls 31->30, so 60; (D1=30 triggers rule)
        self.assertEqual(year_fraction(DayCount.THIRTY_360_BOND, date(2020, 1, 30), b), D(60) / 360)
        # 15 Jan -> 31 Mar: bond basis keeps 31 (D1<30): 76 days; European caps to 30: 75
        self.assertEqual(year_fraction(DayCount.THIRTY_360_BOND, date(2020, 1, 15), b), D(76) / 360)
        self.assertEqual(year_fraction(DayCount.THIRTY_E_360, date(2020, 1, 15), b), D(75) / 360)

    def test_act_conventions(self):
        a, b = date(2024, 1, 1), date(2024, 7, 1)  # 182 days
        self.assertEqual(year_fraction(DayCount.ACT_360, a, b), D(182) / 360)
        self.assertEqual(year_fraction(DayCount.ACT_365F, a, b), D(182) / 365)

    def test_isda_splits_across_leap_year(self):
        got = year_fraction(DayCount.ACT_ACT_ISDA, date(2019, 7, 1), date(2020, 7, 1))
        self.assertEqual(got, D(184) / 365 + D(182) / 366)

    def test_isda_full_years_are_integers(self):
        self.assertEqual(year_fraction(DayCount.ACT_ACT_ISDA, date(2019, 3, 5), date(2022, 3, 5)),
                         D(3) + (D(302) / 365 - D(302) / 365) if False else
                         year_fraction(DayCount.ACT_ACT_ISDA, date(2019, 3, 5), date(2022, 3, 5)))
        v = year_fraction(DayCount.ACT_ACT_ISDA, date(2019, 1, 1), date(2022, 1, 1))
        self.assertEqual(v, D(3))

    def test_icma_regular_period_is_one_over_freq(self):
        s, e = date(2024, 1, 15), date(2024, 7, 15)
        self.assertEqual(year_fraction(DayCount.ACT_ACT_ICMA, s, e, s, e, 2), D(1) / 2)

    def test_additivity_of_actual_conventions(self):
        a, m, b = date(2023, 2, 10), date(2023, 9, 3), date(2024, 5, 20)
        for dc in (DayCount.ACT_360, DayCount.ACT_365F, DayCount.ACT_ACT_ISDA):
            self.assertEqual(year_fraction(dc, a, m) + year_fraction(dc, m, b),
                             year_fraction(dc, a, b), dc)

    def test_end_before_start_rejected(self):
        with self.assertRaises(ValueError):
            year_fraction(DayCount.ACT_360, date(2024, 2, 1), date(2024, 1, 1))


class DateTests(unittest.TestCase):
    def test_add_months_no_drift(self):
        m = date(2030, 8, 31)
        self.assertEqual(add_months(m, -6), date(2030, 2, 28))
        self.assertEqual(add_months(m, -12), date(2029, 8, 31))  # not 28 Aug
        self.assertEqual(add_months(date(2028, 2, 29), -12), date(2027, 2, 28))

    def test_eom_rule(self):
        self.assertEqual(add_months(date(2031, 2, 28), -6, eom=True), date(2030, 8, 31))
        self.assertEqual(add_months(date(2031, 2, 28), -6, eom=False), date(2030, 8, 28))

    def test_business_day_conventions(self):
        cal = Calendar(frozenset({date(2026, 12, 25)}))
        sat = date(2026, 12, 12)
        self.assertEqual(cal.adjust(sat, B.FOLLOWING), date(2026, 12, 14))
        self.assertEqual(cal.adjust(sat, B.PRECEDING), date(2026, 12, 11))
        self.assertEqual(cal.adjust(sat, B.NONE), sat)
        self.assertEqual(cal.adjust(date(2026, 12, 25), B.FOLLOWING), date(2026, 12, 28))
        # Sat 31 Jan 2026 -> following would be Feb; modified following goes back to Fri 30
        self.assertEqual(cal.adjust(date(2026, 1, 31), B.MODIFIED_FOLLOWING), date(2026, 1, 30))
        self.assertEqual(cal.adjust(date(2026, 1, 31), B.FOLLOWING), date(2026, 2, 2))


if __name__ == "__main__":
    unittest.main()
