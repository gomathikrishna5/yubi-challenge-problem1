"""Price elasticity of demand: log-log OLS  ln Q = a + e ln P  and Lerner-optimal pricing."""
from __future__ import annotations
import math
from dataclasses import dataclass
from typing import Optional, Sequence

# two-sided 95% Student-t critical values, df 1..30 (falls back to 1.96 beyond)
_T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
        2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
        2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]


@dataclass(frozen=True)
class ElasticityFit:
    elasticity: float       # e = dlnQ/dlnP (negative for normal demand)
    intercept: float
    std_err: float
    ci95: tuple
    r2: float
    n: int


def fit_elasticity(prices: Sequence[float], quantities: Sequence[float]) -> ElasticityFit:
    if len(prices) != len(quantities) or len(prices) < 3:
        raise ValueError("need >= 3 matched (price, quantity) observations")
    if min(prices) <= 0 or min(quantities) <= 0:
        raise ValueError("prices and quantities must be positive")
    x = [math.log(p) for p in prices]
    y = [math.log(q) for q in quantities]
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    if sxx == 0:
        raise ValueError("prices have no variation: elasticity not identified")
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    e = sxy / sxx
    a0 = my - e * mx
    sse = sum((b - (a0 + e * a)) ** 2 for a, b in zip(x, y))
    sst = sum((b - my) ** 2 for b in y)
    se = math.sqrt(sse / (n - 2) / sxx)
    t = _T95[n - 3] if n - 2 <= 30 else 1.96
    return ElasticityFit(e, a0, se, (e - t * se, e + t * se), 1 - sse / sst if sst else 1.0, n)


def expected_quantity(fit: ElasticityFit, price: float) -> float:
    return math.exp(fit.intercept) * price ** fit.elasticity


def optimal_price(cost: float, fit: ElasticityFit) -> Optional[float]:
    """Profit-maximising price max (P-c) Q(P): P* = c e / (1 + e) for e < -1 (Lerner rule).
    Returns None when demand is not elastic (no finite optimum)."""
    e = fit.elasticity
    return cost * e / (1.0 + e) if e < -1.0 else None
