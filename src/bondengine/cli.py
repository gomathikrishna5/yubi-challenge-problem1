"""Command line: `python -m bondengine.cli all` runs pricing demo + curve + demand + benchmark."""
from __future__ import annotations
import argparse
import json
import os
from datetime import date
from decimal import Decimal

from . import benchmark as bm
from .bond import TermSheet
from .curve import ZeroCurve, price_from_curve, z_spread
from .dates import Calendar
from .demand import expected_quantity, fit_elasticity, optimal_price
from .pricing import build_cashflows, price_from_yield, yield_from_price


def fmt(x, dp=8):
    return format(x, f".{dp}f")


def price_sample(path: str) -> dict:
    with open(path) as fh:
        cfg = json.load(fh)
    settle = date.fromisoformat(cfg["settlement_date"])
    cal = Calendar(frozenset(date.fromisoformat(h) for h in cfg["holidays"]))
    c = cfg["curve"]
    curve = ZeroCurve(date.fromisoformat(c["valuation_date"]), c["tenors"], c["rates"])
    rows = []
    for b in cfg["bonds"]:
        ts = TermSheet.from_dict(b)
        cf = build_cashflows(ts, settle, cal)
        inp = b["input"]
        r = (price_from_yield(ts, settle, Decimal(inp["yield"]), cal, cf) if "yield" in inp
             else yield_from_price(ts, settle, Decimal(inp["clean_price"]), cal, cf))
        zs = z_spread(cf, curve, float(r.clean))
        rows.append({
            "isin": ts.isin, "clean": fmt(r.clean), "dirty": fmt(r.dirty),
            "accrued": fmt(r.accrued), "ytm": fmt(r.ytm, 10),
            "mod_duration": fmt(r.modified_duration, 6), "convexity": fmt(r.convexity, 6),
            "dv01": fmt(r.dv01, 8), "z_spread_bp": fmt(Decimal(zs) * 10000, 2),
            "curve_clean": fmt(Decimal(price_from_curve(cf, curve)), 6),
            "next_pay_date": cf.pay_dates[0].isoformat()})
    d = cfg["demand"]
    fit = fit_elasticity(d["prices"], d["quantities"])
    cost = d["dealer_cost_clean"]
    opt = optimal_price(cost, fit)
    demand = {"isin": d["isin"], "elasticity": round(fit.elasticity, 4),
              "ci95": [round(v, 4) for v in fit.ci95], "r2": round(fit.r2, 4),
              "dealer_cost": cost, "profit_max_price": None if opt is None else round(opt, 4),
              "expected_qty_at_opt": None if opt is None else round(expected_quantity(fit, opt), 1)}
    return {"settlement": cfg["settlement_date"], "bonds": rows, "demand": demand}


def print_table(res: dict):
    print(f"\nSettlement {res['settlement']}  (prices per 100 nominal)")
    h = f"{'ISIN':<22}{'Clean':>13}{'Accrued':>11}{'YTM':>9}{'ModDur':>9}{'DV01':>10}{'Z-sprd bp':>11}"
    print(h + "\n" + "-" * len(h))
    for r in res["bonds"]:
        print(f"{r['isin']:<22}{float(r['clean']):>13.6f}{float(r['accrued']):>11.6f}"
              f"{float(r['ytm'])*100:>8.4f}%{float(r['mod_duration']):>9.4f}"
              f"{float(r['dv01']):>10.6f}{float(r['z_spread_bp']):>11.2f}")
    d = res["demand"]
    print(f"\nDemand ({d['isin']}): elasticity {d['elasticity']} CI95 {d['ci95']} R2 {d['r2']}; "
          f"cost {d['dealer_cost']} -> profit-max price {d['profit_max_price']}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="bondengine")
    ap.add_argument("command", choices=["price", "bench", "all"], nargs="?", default="all")
    ap.add_argument("--data", default="data/sample_bonds.json")
    ap.add_argument("--out", default="out")
    ap.add_argument("-n", type=int, default=20000, help="benchmark universe size")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    if a.command in ("price", "all"):
        res = price_sample(a.data)
        print_table(res)
        with open(os.path.join(a.out, "results.json"), "w") as fh:
            json.dump(res, fh, indent=1, sort_keys=True)
    if a.command in ("bench", "all"):
        b = bm.run(a.n)
        print("\nBenchmark:\n" + json.dumps(b, indent=1))
        with open(os.path.join(a.out, "benchmark.json"), "w") as fh:
            json.dump(b, fh, indent=1)


if __name__ == "__main__":
    main()
