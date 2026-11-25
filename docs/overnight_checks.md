# Overnight checks on the live tool (23-24 Nov 2026)

Instance: t3.large controller, AWS us-east-1; Lambda 1769 MB, 8 slices; queue 23:13:36 to 00:36:15 UTC (`results/checks/queue.log`). Code: `src/fn_checks.py`; summary: `src/fn_checks_analyse.py` writes `results/checks/checks_summary.csv`. Every grid run and the serial check matched its reference hash.

## 1. Probe noise: does repeating the calibration change the pick?
15 repeats of the calibration (one EC2-only run of 10% of the job plus one Lambda probe).

| Function | Calibration items | EC2 time spread (CV) | Lambda probe spread (CV) | Pick, eps 0.25 | Pick, eps 0.5 |
|---|---|---|---|---|---|
| sortint | 100 | 0.8% | 1.0% | 0.15 in 15 of 15 | 0.15 in 15 of 15 |
| wcount | 300 | 1.4% | 2.5% | 0.20 in 15 of 15 | 0.25 in 13, 0.30 in 2 |

Reading: on the t3.large the calibration is repeatable and the pick did not change at eps 0.25. At eps 0.5 the `wcount` pick moved to the next grid step in 2 of 15 repeats. Earlier t3.large probes of `wcount` varied by 25% (0.99 to 1.24 s) over a few runs; this run shows 2.5% over 15, so the larger spread is not a stable property. Both are on the same instance type, so report both and say the spread depends on when the probe runs.

## 2. Best in the grid against the tool's pick
Every grid share on the full job, 3 repeats in shuffled order (45 runs per function). Means below; ranges over repeats are in `grid_*.csv` and are within about 3% for most shares.

| Function | Fastest share in grid | Tool pick, eps 0.25 | vs fastest | Cheapest share inside the bound | Tool pick, eps 0.5 | vs fastest | Cheapest share inside the bound |
|---|---|---|---|---|---|---|---|
| sortint | 0.10 (15.31 s) | 0.15 (15.55 s) | +1.6% | 0.15, same as the pick | 0.15 | +1.6% | 0.20 (20.51 s), 1.3% cheaper than the pick |
| wcount | 0.15 (9.11 s) | 0.20 (10.00 s) | +9.8% | 0.20, same as the pick | 0.25 (12.21 s) | +34.0% | 0.25, same as the pick |

Reading: at eps 0.25 the pick is the cheapest share inside the measured time bound for both functions, and inside the bound. `sortint` picked the second-fastest share. At eps 0.5 `wcount` picked the cheapest share inside the bound as well, which is 34% slower than the fastest; that is the trade the rule makes. The only miss against the grid is `sortint` at eps 0.5, where the pick costs 1.3% more than the cheapest share inside the bound; the difference is small compared with the spread across repeats, so do not call it an error.
The grid has 15 shares in steps of 0.05, so "best in grid" is the best of those shares, not the true optimum. In both functions time falls to a minimum at 0.10 to 0.15 and rises almost linearly after it, which is the balance-point argument in `rubric_fixes.md`.

## 3. Serial reference of the 14,000-item job
`gzip`, 14,000 items: one core on the t3.large took 1,829.68 s. Lambda-only with 40 slices took 73.98 s, 24.7 times faster. The output hash is identical (`20a346bf...`) and all items are present.

Reading: the hash used by the relay runs, which had no serial reference at that size, is now validated against a full serial reference. Lambda-only produces the same output as the serial run.
Limit: one function (`gzip`), one run.

## 4. CPU credits on the controller (CloudWatch, checked 24 Nov 2026)
Controller `i-04e42d7401e8ad40a` (t3.large), hourly values from 22 Nov 22:00 to 24 Nov 00:00 UTC.
- `CPUSurplusCreditsCharged`: 0 in every hour with data, so no surplus credits were charged on the live runs or the overnight queue.
- `CPUCreditBalance`, hourly minimum: 557 to 732 credits, never near zero, so the instance was not throttled and the timings were not credit-limited.
- The hours 15:00 to 20:00 UTC on 23 Nov have no data because the controller ran as a c7i.2xlarge then, which is not a burstable type. Hours before 10:00 on 23 Nov have no data because the instance was stopped.
- This covers the controller only. The relay runs are separate: the t3.2xlarge run did incur surplus credits and was costed ($0.05 per vCPU-hour), the m6i.2xlarge run has none.

## What changes in the report
- Limitation on probe noise: replace "not measured" with the 15-repeat result above, and state the instance and the spread.
- Limitation on best-in-grid: replace "not measured" with the 3-repeat grid for `sortint` and `wcount`; state it is the best of 15 shares.
- Limitation on the relay hash: the relay runs now have a serial-reference check (one function, 14,000 items).
- Limitation 14 (t3 credits): replace "not isolated" with the CloudWatch result in section 4, for the controller; the relay runs are covered separately.
- Five-repeat V-curve rerun: not needed. The 3-repeat ranges are narrow, and the minimum and the near-linear rise appear in the repeat means.
