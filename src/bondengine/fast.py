"""Vectorised float64 batch kernel (numpy). Same math as pricing.py; parity vs the exact
Decimal oracle is enforced in tests/test_parity.py."""
from __future__ import annotations
from typing import Sequence
import numpy as np

from .pricing import CashflowSet


class Batch:
    """Cash flows of N bonds padded to a (N, M) matrix. Padding has amount 0, exponent 0."""

    def __init__(self, cfs: Sequence[CashflowSet]):
        n = len(cfs)
        m = max(len(c.amounts) for c in cfs)
        self.T = np.zeros((n, m))
        self.C = np.zeros((n, m))
        self.f = np.array([c.frequency for c in cfs], dtype=float)
        self.accrued = np.array([float(c.accrued) for c in cfs])
        for i, c in enumerate(cfs):
            k = len(c.amounts)
            self.T[i, :k] = [float(t) for t in c.exponents]
            self.C[i, :k] = [float(a) for a in c.amounts]

    def dirty(self, y: np.ndarray) -> np.ndarray:
        v = 1.0 + y / self.f
        return (self.C * v[:, None] ** (-self.T)).sum(axis=1)

    def price(self, y: np.ndarray) -> np.ndarray:
        """Clean prices for yields y."""
        return self.dirty(y) - self.accrued

    def risk(self, y: np.ndarray):
        """Return (dirty, modified duration, convexity)."""
        v = 1.0 + y / self.f
        w = self.C * v[:, None] ** (-self.T)
        p = w.sum(axis=1)
        s1 = (w * self.T).sum(axis=1)
        s2 = (w * self.T * (self.T + 1)).sum(axis=1)
        return p, s1 / (p * self.f * v), s2 / (p * self.f ** 2 * v ** 2)

    def solve_yield(self, clean: np.ndarray, tol: float = 1e-14, max_iter: int = 100):
        """Vectorised safeguarded Newton/bisection. Returns (yields, converged mask)."""
        target = np.asarray(clean, dtype=float) + self.accrued
        n = len(target)
        lo, hi = np.full(n, -0.5), np.full(n, 10.0)
        y = np.full(n, 0.05)
        ok = np.zeros(n, dtype=bool)
        for _ in range(max_iter):
            v = 1.0 + y / self.f
            w = self.C * v[:, None] ** (-self.T)
            err = w.sum(axis=1) - target
            dp = -(w * self.T).sum(axis=1) / (self.f * v)
            lo = np.where(err > 0, y, lo)
            hi = np.where(err <= 0, y, hi)
            with np.errstate(all="ignore"):
                yn = y - err / dp
            bad = ~np.isfinite(yn) | (yn <= lo) | (yn >= hi)
            yn = np.where(bad, 0.5 * (lo + hi), yn)
            ok = np.abs(yn - y) < tol
            y = yn
            if ok.all():
                break
        return y, ok
