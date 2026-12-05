# Yubi Challenge – Problem 1: High-Precision Bond Pricing Engine

Deterministic bond pricing with exact (Decimal) reference math, a vectorised float64 batch
kernel, a zero-curve / z-spread module and a price-elasticity-of-demand module.

## Run (one command, ~1 min)
```
make run                       # tests + sample pricing + benchmark
# or, fully containerised:
docker build -t yubi-bond . && docker run --rm yubi-bond
tests run separately with python -m unittest discover -s tests
```
Outputs: console tables, `out/results.json` (deterministic), `out/benchmark.json`.
Requires Python 3.12 and `numpy==2.5.4` (pinned in `requirements.txt`; Dockerfile pins the base image).

## Execution flow
```
data/sample_bonds.json ─► TermSheet ─► build_periods (backward from maturity, EOM, stub)
        ─► build_cashflows (day-count, business-day adjusted pay dates, accrued, exponents)
        ├─► pricing.py  exact Decimal: price<->yield, duration, convexity, DV01   (oracle)
        ├─► fast.py     numpy batch: price / risk / Newton-bisection yield solve  (throughput)
        ├─► curve.py    zero curve, curve PV, z-spread
        └─► demand.py   log-log elasticity fit, CI, Lerner-optimal price
```
## Layout
`src/bondengine/` library · `tests/` 43 unit/edge/invariant tests (`make test`) · `data/` sample inputs.

## Conventions (decisions worth knowing)
* Prices per 100 nominal; yield compounds at coupon frequency (street convention).
* Accrual/discount periods use **unadjusted** dates; **payment** dates are business-day adjusted and
  used for curve discounting. Short first stub supported; long first stub is not.
* Accrued = 100·c·DCF(period start, settlement); fraction of period elapsed = DCF ratio, so every
  day count (30/360 BOND, 30E/360, ACT/360, ACT/365F, ACT/ACT ISDA, ACT/ACT ICMA) is handled uniformly.
* Curve work is float64 (documented tolerance ~1e-12); bond price/yield math has an exact path.
