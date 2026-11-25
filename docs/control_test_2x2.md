# Control test: separating the predictor from the selector (25 Nov 2026)

Code: `src/fn_control_2x2.py` (`python3 -I src/fn_control_2x2.py <data_dir> <cal_dir> [out_dir]`, same arguments as `fn_equal_budget.py`).
Output: `results/new_analysis/fn_control_2x2*.csv`. Offline replay of the measured grid, 6 functions x 10 EC2 types = 60 cases, leave one
instance family out, 10% calibration run, same candidate set for every cell, 5 search seeds.

## Why
In `fn_equal_budget.py`, Ours and "Smartpick-style + same measurement" already receive the same one calibration measurement and pick
from the same candidate set (both read every configuration of the held-out type; checked in the code). They still differ in two things:
- **Predictor.** Ours: EC2 time = share x the calibration time, Lambda part from an RF trained on other families, constant overhead.
  Smartpick-style: a whole-job RF rescaled by the same measurement.
- **Selector.** Ours: the cheapest candidate within (1+eps) of the best predicted time, searched exhaustively. Smartpick-style: Bayesian
  search (GP + PI, early stop), then Eq. 4 on the searched candidates.
A gap between the two cannot be credited to either. This test crosses the factors.

## Result (feasible % = measured time within (1+eps) of the best measured; regret % = extra cost above the cheapest in-bound configuration)
Mean [95% bootstrap interval over 60 cases].

| Predictor | Selector | eps 0.25 feasible / regret | eps 0.5 feasible / regret | eps 1.0 feasible / regret |
|---|---|---|---|---|
| Ours | Ours | 93.3 [86.7, 98.3] / 2.2 [-0.5, 5.1] | 91.7 [85.0, 98.3] / 2.9 [0.7, 5.4] | 98.3 [95.0, 100] / 7.5 [0.7, 17.5] |
| Ours | Smartpick-style | 90.7 [83.3, 96.7] / 6.5 [3.3, 9.9] | 91.7 [85.0, 98.3] / 21.5 [13.6, 30.5] | 98.0 [94.3, 100] / 26.6 [15.8, 39.4] |
| Smartpick-style | Ours | 80.0 [70.0, 90.0] / 5.3 [1.9, 9.2] | 63.3 [51.7, 75.0] / 13.4 [0.9, 34.1] | 90.0 [81.7, 96.7] / 18.3 [3.2, 41.5] |
| Smartpick-style | Smartpick-style | 63.3 [51.7, 75.0] / 15.9 [10.1, 22.6] | 60.0 [48.3, 71.7] / 40.4 [22.6, 66.8] | 75.0 [63.3, 85.0] / 46.0 [25.9, 72.6] |

The two corner cells reproduce the 10%-run rows of `results/fn_new/fn_equal_budget.csv` exactly (check passed).
Time error over all configurations: predictor "Ours" 4.5% [4.0, 5.0]; predictor "Smartpick-style" 20.5% [16.3, 25.4].

## Effect of changing one factor (paired difference over the 60 cases, 95% interval; Ours minus Smartpick-style)
| Change | eps | Feasible, points | Regret, points |
|---|---|---|---|
| Predictor, selector held at Ours | 0.25 / 0.5 / 1.0 | +13.3 [5.0, 23.3] / +28.3 [16.7, 40.0] / +8.3 [0.0, 16.7] | -3.1 [-6.0, -0.4] / -10.5 [-32.4, 1.9] / -10.7 [-32.1, 1.2] |
| Predictor, selector held at Smartpick-style | 0.25 / 0.5 / 1.0 | +27.3 [16.3, 38.3] / +31.7 [18.3, 45.0] / +23.0 [11.7, 34.7] | -9.4 / -18.9 / -19.5 (intervals exclude 0) |
| Selector, predictor held at Ours | 0.25 / 0.5 / 1.0 | +2.7 [0.0, 7.3] / 0.0 / +0.3 | -4.3 [-6.2, -2.5] / -18.6 [-27.2, -10.4] / -19.0 [-28.1, -10.8] |
| Selector, predictor held at Smartpick-style | 0.25 / 0.5 / 1.0 | +16.7 [5.0, 28.3] / +3.3 [-5.0, 11.7] / +15.0 [5.0, 25.0] | -10.6 / -27.0 / -27.8 (intervals exclude 0) |

## Reading (observations first, then bounded claims)
- **In-bound share.** Changing only the predictor moves it by 8 to 32 points, and the intervals exclude 0 in every row except eps 1.0 with the selector at Ours (lower end 0.0). Changing only the selector moves it by 0 to 3 points when the predictor is Ours, and by 3 to 17 points when the predictor is Smartpick-style. So in this data, the predictor accounts for most of the in-bound gap; the selector matters mainly when the predictions are less accurate.
- **Cost regret.** Both changes lower it. The selector change lowers it by 4 to 28 points with intervals that exclude 0 in every row; the predictor change lowers it by 3 to 20 points, with intervals that include 0 for two of the three eps values when the selector is Ours.
- **A caveat that applies to regret.** Regret is measured against the cheapest configuration that meets the bound, which is exactly what the Ours selector aims for. Eq. 4 aims at something else (the slowest candidate that costs no more than the fastest). So the selector's regret gap is partly built into the metric, and in-bound share is the more neutral comparison between selectors.
- The result does not show that Ours has a better mechanism in general. It shows that, on this measured grid, a predictor built from the calibration measurement tracks measured time more closely (4.5% against 20.5% error) and that this is where most of the in-bound difference comes from.

## Limits
- Offline replay of a measured grid, not live runs. The live tool probes Lambda; here the Lambda part of Ours' predictor is an RF trained on other families, as in `fn_equal_budget.py`.
- 6 functions, 10 EC2 types of one size class (2 vCPU), one region, one Lambda memory setting for the hybrid candidates.
- Intervals are over cases within one measured grid; they do not cover run-to-run noise in new live runs.
- The Smartpick-style selector is our re-implementation of the published description (no original code).
