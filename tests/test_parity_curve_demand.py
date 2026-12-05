import math
import random
import unittest
from datetime import date
from decimal import Decimal as D
import numpy as np
import _helpers
from _helpers import ts
from bondengine import (DayCount, ZeroCurve, build_cashflows, price_from_yield, price_from_curve,
                        z_spread, fit_elasticity, optimal_price, expected_quantity)
from bondengine.fast import Batch
from bondengine.benchmark import random_universe, SETTLE


class ParityTests(unittest.TestCase):
    """Exact numerical parity between the float64 kernel and the Decimal oracle."""

    @classmethod
    def setUpClass(cls):
        cls.uni = random_universe(400, seed=5)
        cls.cfs = [build_cashflows(t, SETTLE) for t, _ in cls.uni]
        cls.batch = Batch(cls.cfs)
        cls.ys = np.array([round(y, 6) for _, y in cls.uni])

    def test_price_parity(self):
        clean = self.batch.price(self.ys)
        for i, (t, _) in enumerate(self.uni):
            ex = price_from_yield(t, SETTLE, D(repr(float(self.ys[i]))), cf=self.cfs[i]).clean
            self.assertLess(abs(float(ex) - clean[i]), 1e-9, t.isin)

    def test_risk_parity(self):
        _, mod, conv = self.batch.risk(self.ys)
        for i in range(0, 400, 20):
            r = price_from_yield(self.uni[i][0], SETTLE, D(repr(float(self.ys[i]))), cf=self.cfs[i])
            self.assertLess(abs(float(r.modified_duration) - mod[i]), 1e-9)
            self.assertLess(abs(float(r.convexity) - conv[i]) / float(r.convexity), 1e-9)

    def test_vectorised_yield_solver_roundtrip(self):
        clean = self.batch.price(self.ys)
        sol, ok = self.batch.solve_yield(clean)
        self.assertTrue(ok.all())
        self.assertLess(np.abs(sol - self.ys).max(), 1e-11)

    def test_batch_order_independence(self):
        perm = np.random.default_rng(1).permutation(len(self.cfs))
        b2 = Batch([self.cfs[i] for i in perm])
        np.testing.assert_array_equal(b2.price(self.ys[perm]), self.batch.price(self.ys)[perm])


class CurveTests(unittest.TestCase):
    def setUp(self):
        self.flat = ZeroCurve(date(2026, 12, 7), [1, 30], [0.05, 0.05])

    def test_flat_curve_closed_form(self):
        t = ts("0.06", 2, DayCount.THIRTY_360_BOND, date(2026, 1, 15), date(2031, 1, 15))
        cf = build_cashflows(t, date(2026, 12, 7))
        want = sum(float(a) * math.exp(-0.05 * (d - self.flat.valuation_date).days / 365)
                   for a, d in zip(cf.amounts, cf.pay_dates)) - float(cf.accrued)
        self.assertAlmostEqual(price_from_curve(cf, self.flat), want, places=12)

    def test_z_spread_roundtrip_and_zero(self):
        t = ts("0.06", 2, DayCount.THIRTY_360_BOND, date(2026, 1, 15), date(2031, 1, 15))
        cf = build_cashflows(t, date(2026, 12, 7))
        for s in (-0.01, 0.0, 0.0123, 0.2):
            px = price_from_curve(cf, self.flat, s)
            self.assertAlmostEqual(z_spread(cf, self.flat, px), s, places=10)

    def test_price_decreasing_in_spread_and_curve_validation(self):
        t = ts()
        cf = build_cashflows(t, date(2026, 12, 7))
        ps = [price_from_curve(cf, self.flat, s / 100) for s in range(-2, 10)]
        self.assertTrue(all(a > b for a, b in zip(ps, ps[1:])))
        with self.assertRaises(ValueError):
            ZeroCurve(date(2026, 1, 1), [2, 1], [0.1, 0.1])

    def test_interpolation_and_flat_extrapolation(self):
        c = ZeroCurve(date(2026, 1, 1), [1, 3], [0.04, 0.06])
        self.assertAlmostEqual(c.zero(2), 0.05)
        self.assertEqual(c.zero(0.1), 0.04)
        self.assertEqual(c.zero(50), 0.06)


class DemandTests(unittest.TestCase):
    def test_recovers_exact_elasticity(self):
        p = [98, 99, 100, 101, 102]
        q = [1000 * (x / 100) ** -25 for x in p]
        fit = fit_elasticity(p, q)
        self.assertAlmostEqual(fit.elasticity, -25, places=9)
        self.assertAlmostEqual(fit.r2, 1.0, places=9)

    def test_noisy_fit_ci_contains_truth(self):
        rng = random.Random(3)
        p = [98 + 0.5 * i for i in range(12)]
        q = [1000 * (x / 100) ** -30 * math.exp(rng.gauss(0, .05)) for x in p]
        fit = fit_elasticity(p, q)
        self.assertTrue(fit.ci95[0] < -30 < fit.ci95[1])

    def test_lerner_price(self):
        fit = fit_elasticity([98, 99, 100, 101], [1000 * (x / 100) ** -20 for x in [98, 99, 100, 101]])
        self.assertAlmostEqual(optimal_price(99.0, fit), 99.0 * -20 / -19, places=6)
        # it really maximises profit on the fitted curve
        f = lambda x: (x - 99.0) * expected_quantity(fit, x)
        pstar = optimal_price(99.0, fit)
        self.assertGreater(f(pstar), f(pstar * 0.99))
        self.assertGreater(f(pstar), f(pstar * 1.01))

    def test_inelastic_and_degenerate(self):
        fit = fit_elasticity([99, 100, 101], [1000 * (x / 100) ** -0.5 for x in [99, 100, 101]])
        self.assertIsNone(optimal_price(100, fit))
        with self.assertRaises(ValueError):
            fit_elasticity([100, 100, 100], [1, 2, 3])
        with self.assertRaises(ValueError):
            fit_elasticity([100, 101], [1, 2])
        with self.assertRaises(ValueError):
            fit_elasticity([100, 101, 102], [1, 0, 2])


if __name__ == "__main__":
    unittest.main()
