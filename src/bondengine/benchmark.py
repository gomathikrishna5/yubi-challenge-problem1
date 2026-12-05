"""Reproducible benchmark on a seeded synthetic out-of-sample universe."""
from __future__ import annotations
import random
import statistics
import time
from datetime import date, timedelta
from decimal import Decimal

import numpy as np

from .bond import TermSheet
from .daycount import DayCount
from .dates import BusinessDayConvention
from .fast import Batch
from .pricing import build_cashflows, price_from_yield, yield_from_price

SETTLE = date(2026, 12, 7)


def random_universe(n: int, seed: int = 42):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        mat = SETTLE + timedelta(days=rng.randint(400, 365 * 30))
        iss = SETTLE - timedelta(days=rng.randint(1, 365 * 6))
        out.append((TermSheet(
            f"SYN{i:07d}", Decimal(rng.randint(0, 1200)) / 10000, rng.choice((1, 2, 4, 12)),
            rng.choice(list(DayCount)), iss, mat, rng.choice(list(BusinessDayConvention)),
            rng.random() < 0.2), rng.uniform(-0.005, 0.15)))
    return out


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def run(n: int = 20000, seed: int = 42, exact_n: int = 1000) -> dict:
    uni = random_universe(n, seed)
    res = {"n_bonds": n, "seed": seed, "settlement": SETTLE.isoformat()}

    # 1) exact path latency (per bond: build cash flows + price from yield)
    lat = []
    for ts, y in uni[:exact_n]:
        t0 = time.perf_counter()
        price_from_yield(ts, SETTLE, Decimal(repr(round(y, 6))))
        lat.append((time.perf_counter() - t0) * 1e6)
    res["exact_price_us"] = {"p50": pct(lat, .5), "p95": pct(lat, .95), "p99": pct(lat, .99)}
    lat = []
    for ts, y in uni[:min(exact_n, 200)]:
        p = price_from_yield(ts, SETTLE, Decimal(repr(round(y, 6)))).clean
        t0 = time.perf_counter()
        yield_from_price(ts, SETTLE, p)
        lat.append((time.perf_counter() - t0) * 1e6)
    res["exact_yield_solve_us"] = {"p50": pct(lat, .5), "p95": pct(lat, .95), "p99": pct(lat, .99)}

    # 2) batch path
    t0 = time.perf_counter()
    cfs = [build_cashflows(ts, SETTLE) for ts, _ in uni]
    t_build = time.perf_counter() - t0
    t0 = time.perf_counter()
    batch = Batch(cfs)
    t_pack = time.perf_counter() - t0
    ys = np.array([round(y, 6) for _, y in uni])
    best = float("inf")
    for _ in range(5):
        t0 = time.perf_counter()
        clean = batch.price(ys)
        best = min(best, time.perf_counter() - t0)
    t0 = time.perf_counter()
    solved, ok = batch.solve_yield(clean)
    t_solve = time.perf_counter() - t0
    res["batch"] = {
        "cashflow_build_bonds_per_s": n / t_build, "pack_s": t_pack,
        "kernel_price_bonds_per_s": n / best, "yield_solve_bonds_per_s": n / t_solve,
        "yield_solve_converged": int(ok.sum()),
        "max_yield_roundtrip_err": float(np.max(np.abs(solved - ys))),
    }

    # 3) parity of float kernel vs exact oracle on a sample
    k = min(300, n)
    worst = 0.0
    for i in range(k):
        ex = price_from_yield(uni[i][0], SETTLE, Decimal(repr(round(uni[i][1], 6)))).clean
        worst = max(worst, abs(float(ex) - float(clean[i])))
    res["parity_max_abs_price_diff"] = worst
    return res
