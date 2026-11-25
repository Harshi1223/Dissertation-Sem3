# What would change our mind: refutation conditions per research question (25 Nov 2026)

Diego's question: "what observation would make you change your mind about your own solution?" For each research question, a result that would
count against the claim, what we observed, and what that leaves standing. The thresholds are set now, after seeing the data, so they are
stated criteria and not pre-registered ones; they come from design values already in the project (the 15% recalibration trigger, the (1 + epsilon) bound,
95% bootstrap intervals over 60 cases).

## Main question
Can one short calibration run on the target instance, plus a simple formula, choose an EC2/Lambda split within the allowed slowdown, and how do its in-bound share and cost regret compare with Smartpick-style, Cocoa and fixed splits, including on unseen instance types?
- **Counts against it:** on held-out families, the in-bound share of Ours is not above that of Smartpick-style given the same measurement (intervals overlap), or its cost regret is not lower.
- **Observed (offline, 60 cases, 10% run):** in bound 93.3% [86.7, 98.3] against 63.3% [51.7, 75.0] at eps 0.25; regret 2.2% against 15.9% (`fn_equal_budget.csv`).
- **Still standing / limits:** offline replay of a measured grid. No live head-to-head run against the Smartpick-style pick exists. The Lambda part of Ours' predictor is an RF in the offline test; the live tool probes Lambda.

## RQ1, coverage and search space
- **Counts against it:** a restricted space (one t3 type, one Lambda size) reaches a best time and an in-bound cheapest cost within 5% of the full space.
- **Observed:** the restricted space's best time is 32.5% slower; more EC2 types give cheaper picks, with gains continuing up to 10 types (`rq_map.md`, `fn_extra_offline.py`).
- **Limit:** the grid has 15 shares in steps of 0.05, so "best in grid" is not the true optimum; all 10 types are 2-vCPU `.large` types.

## RQ2, prediction
- **Counts against it:** the time error of Ours is not below that of Smartpick-style given the same measurement, or it exceeds the 15% recalibration trigger on an unseen function or instance type.
- **Observed:** error over all configurations 4.5% [4.0, 5.0] for the calibration-based predictor against 20.5% [16.3, 25.4] for the rescaled RF (`docs/control_test_2x2.md`); 87.9% of predictions within 10% against 69.8%. Live, on 12 c7i.2xlarge runs, the tool's predicted time was 2.7 to 10.6% off (mean 7.5%), under the 15% trigger.
- **Limit:** a grid-trained RF was about 130% off on c7i.2xlarge (8 vCPU), so the comparison depends on the instance sizes in the training grid.

## RQ3, selection and trade-off
- **Counts against it:** widening epsilon does not lower the cost of the picks, or the in-bound share falls as epsilon grows for a reason we cannot explain.
- **Observed:** in bound 93.3 / 91.7 / 98.3% at eps 0.25 / 0.5 / 1.0. The dip at 0.5 is inside the intervals and is explained per case in `fn_epsilon_explain.py`; in `results/fn_new/paper_C_eps_curve.csv` (Ours, 10% run; t_rel and c_rel as defined in that file, 1.0 = the fastest configuration in the grid), moving epsilon from 0 to 1.0 raises t_rel from 1.02 to 1.495 and lowers c_rel from 1.035 to 0.758, with the in-bound share going from 63.3% to 98.3% and wobbling in between (91.7% at 0.3 and 0.5, 96.7% at 0.4 and 0.6 to 0.9). Widening epsilon therefore trades 47.5 points of extra time (relative to the fastest configuration) for 27.7 points of lower cost on these data.
- **Limit:** the dip is a non-monotonic result and is reported as one, not smoothed.

## RQ4, comparison
- **Counts against it:** Ours is not above Cocoa (published), fixed 50/50, EC2-only or Lambda-only in in-bound share at the same epsilon; or, on a live instance, the pick is neither faster nor cheaper than Lambda-only.
- **Observed:** offline, see the main question. Live: on c7i.2xlarge the pick takes 40 to 53% less time and costs 62 to 77% less than Lambda-only; on t3.large it saves 9 to 18% in cost but is not faster for `wcount` (about 20% slower), `pyaes` (0.1% slower) and `thumb` (4.4% slower). So the claim holds on cost for every live instance and on time only for the larger ones.
- **Limit:** the comparison with EC2-only on the same instance is still to be stated separately from the VM-size effect; Cocoa (warm) is a sensitivity variant, not the published rule; the baseline is our re-implementation.

## Mechanism claims (change one thing at a time)
- **Claim:** the calibration measurement is what raises the in-bound share.
- **Counts against it:** swapping only the predictor leaves the in-bound share within the bootstrap interval.
- **Observed (2x2 control test):** swapping only the predictor changes the in-bound share by +13.3 [5.0, 23.3], +28.3 [16.7, 40.0] and +8.3 [0.0, 16.7] points at eps 0.25 / 0.5 / 1.0 with the selector held at Ours. At eps 1.0 the lower end of the interval is 0.0.
- **Limit:** regret is measured against the cheapest in-bound configuration, the aim of our selector, so in-bound share is the fairer comparison between selectors.

## What our data cannot refute or support
Concurrent or bursty jobs, node faults, SQL/TPC-DS-style workloads, other regions, other Lambda sizes in the hybrid candidates, and generalisation of the retraining step (six runs, one configuration per function).
