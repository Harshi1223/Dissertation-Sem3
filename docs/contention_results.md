# Contention test: results (25 Nov 2026)

Design and hypotheses were written before the run: `docs/contention_test.md`. Data: `results/contention/gzip_runs.csv` (63 jobs), summary `results/contention/gzip_summary.csv`, log `results/contention/queue.log`. Run on the t3.large controller, 15:07 to 15:53 UTC, gzip 700 items, Lambda 1769 MB, 8 slices, hybrid share 0.30 (the pick after recalibration on 23 Nov), 3 repeats, N = 1, 2, 4 identical jobs started together.

Analysis note: the queue's own analyse step failed because pandas is not installed on the controller (traceback in `queue.log`); the run itself completed. The summary was produced afterwards with `python3 src/fn_contention.py analyse --in results/contention/gzip_runs.csv --out results/contention/gzip_summary.csv`.

## Observation
| Arm | N | Mean time per job (s) | Inflation vs N=1 [95% interval] | Cost per job (USD) |
|---|---|---|---|---|
| EC2 only | 1 | 72.76 | 1.00 | 0.00168 |
| EC2 only | 2 | 146.74 | 2.02 [2.02, 2.02] | 0.00170 |
| EC2 only | 4 | 295.63 | 4.06 [4.06, 4.07] | 0.00171 |
| Lambda only | 1 | 19.52 | 1.00 | 0.00448 |
| Lambda only | 2 | 17.60 | 0.90 [0.82, 0.98] | 0.00380 |
| Lambda only | 4 | 18.85 | 0.97 [0.90, 1.03] | 0.00347 |
| Hybrid (share 0.30) | 1 | 22.98 | 1.00 [0.99, 1.01] | 0.00336 |
| Hybrid (share 0.30) | 2 | 46.05 | 2.00 [2.00, 2.01] | 0.00298 |
| Hybrid (share 0.30) | 4 | 92.96 | 4.05 [4.04, 4.05] | 0.00285 |

All 63 jobs finished with exit code 0 and a matching output hash; no failed or throttled jobs. Hybrid against the fastest arm at the same N (Lambda only): 1.18x at N=1, 2.62x at N=2, 4.93x at N=4. Hybrid cost per job against Lambda only: 25%, 22% and 18% lower at N=1, 2 and 4. Cost per job counts the VM once per batch (price x batch time / N), including in the Lambda-only arm.

## Hypotheses against observed
1. EC2 time per job grows in proportion to N: observed 2.02x and 4.06x. Supported.
2. Lambda-only stays within 10% of N=1: observed 0.90 and 0.97 of N=1, so no slowdown. Supported. Per-job times in this arm fall in two groups (about 15-16 s and 19-21 s); the cause was not isolated.
3. Hybrid moves with its EC2 part and leaves its bound for N >= 2: observed 2.00x and 4.05x, with the EC2 part (about 46 s and 93 s) dominating the Lambda part (about 15 s). Supported. The "change our mind" condition (hybrid within 25% of N=1 at N=4) was not met.

## Explanation (a plausible mechanism, not a proven cause)
The calibrated pick assumes a dedicated VM. With N jobs on two vCPUs the VM share of each job slows about N times while the Lambda share does not, so the pick's time follows the EC2 part and the Lambda slices sit idle after about 15 s.

## Trade-off
Under contention the share-0.30 pick stays cheaper than Lambda-only (18-25% lower per job) but is 2.6x and 4.9x slower than Lambda-only at N=2 and N=4. At N=1 it is 1.18x slower and 25% cheaper.

## Bounded claim
Under this test (gzip, one t3.large, N up to 4 identical jobs started together, share fixed at 0.30, three repeats per cell), a split chosen for a dedicated VM did not hold its time bound when the VM was shared. The test does not show whether recalibrating under load would recover the bound, which loads other than a simultaneous burst do, or whether other functions and instance types behave the same.

## Limits
- One function, one instance type (burstable, 2 vCPU), N up to 4, identical jobs started together (a burst, not a ramp), one region.
- The arms ran one after another (EC2, Lambda, hybrid), so slow drift would not be spread evenly across arms.
- The share was not recalibrated for each N.
- Three batches per cell; jobs inside a batch are not independent, so the narrow EC2 and hybrid intervals reflect very stable timings and should not be read as precision on a large sample.
- EC2 cost uses the listed price. CloudWatch (5-minute points, 14:50 to 15:50 UTC on 25 Nov) shows no surplus credits charged or accrued (`CPUSurplusCreditsCharged` and `CPUSurplusCreditBalance` both 0), and the CPU credit balance fell from about 700 to about 662 without nearing zero, so the instance was not throttled and no surplus-credit cost applies to this run.
- No node-fault or recovery scenario was run.
