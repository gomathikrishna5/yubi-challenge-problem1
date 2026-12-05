# Problem 1 – High-Precision Bond Pricing Engine
**Candidate Name:** P Gomathi Krishna
**Institution & Roll Identifier:** VIT-AP University | <23BCE7981>
**GitHub Repository Link:** <https://github.com/gomathikrishna5/yubi-challenge-problem1>
**Target Commit Hash:** <provided in submission email>

## 1. Problem Definition
Price fixed-rate bonds deterministically and at high throughput from term sheets (coupon, frequency, day-count, business-day rule, EOM, stubs) and market data, producing clean/dirty price, accrued, yield, risk, curve-based value, and a demand-aware quote.

## 2. Solution Approach with Use-case
1. Trader supplies term sheet + settlement date + either a yield or a clean price.
2. Engine builds the schedule and cash flows, returns clean/dirty/accrued, YTM, modified duration, convexity, DV01.
3. Against a zero curve it returns curve value and z-spread (rich/cheap in bp).
4. From an RFQ ladder it fits price elasticity and proposes a profit-maximising quote.

Trade-offs: an **exact Decimal oracle** plus a **float64 batch kernel**, tied by parity tests, instead of one compromise path. Accrual on unadjusted dates and payment on adjusted dates matches market practice.

## 3. User Interface
CLI table + deterministic JSON (`make run`); no GUI needed.

## 4. System Architecture & Technical Approach
Dirty price P(y)=Σ Aₖ·v^(−tₖ), v=1+y/f, tₖ=(1−a)+(k−1), where a is the elapsed fraction of the current period (day-count ratio). Clean = P − accrued. Analytically: modified duration = S₁/(P f v), convexity = S₂/(P f² v²), S₁=ΣAt v^−t, S₂=ΣAt(t+1)v^−t.
* Schedule: backward from maturity, anchor-based month arithmetic (no drift), EOM, short first stub.
* Yield solve: Newton with a maintained bisection bracket, so convergence is guaranteed (P strictly decreasing in y).
* Batch: padded (N×M) numpy matrices; whole-batch price, risk and solve are vectorised.
* Curve: continuous zero rates, linear interpolation; z-spread by bisection.
* Demand: ln Q = a + e·ln P by OLS with t-based 95% CI; optimal price P* = c·e/(1+e) for e<−1 (Lerner).

## 5. Invariants, Concurrency & Edge Conditions
Tested (43 tests): match to closed-form annuity oracle (<1e-18); par bond = 100 on coupon dates; zero-coupon closed form; price strictly decreasing in yield; accrued ∈ [0, coupon) and monotone; price→yield→price round-trip (150 random bonds across all day counts/frequencies, <1e-18); duration/convexity/DV01 vs finite differences; float↔Decimal parity <1e-9; results independent of input order and deterministic; additivity of ACT fractions. Edge cases: settlement on coupon/maturity/before issue, negative and 500% yields, 100-year bond, leap-day and EOM schedules, stub coupons, holiday/weekend rolls, v≤0 and unsolvable prices rejected. Pure functions, no shared state: safe to shard across processes.

## 6. Trade-Off Analysis & Scalability Limits
Exactness vs speed (two paths). Padding wastes memory for short bonds in long-bond batches. At 10× scale the bottleneck is **Decimal cash-flow construction** (3.6k/s), not the kernel; the yield solve runs all 100 iterations on the full matrix. Remediation: cache schedule/exponent templates per term sheet, bucket by cash-flow count to remove padding, mask converged rows, shard across processes, and port construction to integer-day fixed point (Rust/C).
