# Rows 4 and 10: cluster-state random forest and retraining on live runs (24 Nov 2026)

Both ran locally on data already in the repo. No new AWS runs. Code: `src/spark_rf_clusterstate.py`, `src/fn_rf_retrain_live.py`.
Results: `results/new_analysis/spark_rf_clusterstate*.csv`, `fn_rf_retrain_live*.csv`.

## Row 4: random forest on cluster-state features (Spark runs)
Data: 42 hash-verified Spark runs, 14 VM/Lambda mixes x 3 repeats (skill-count job, not SQL). Features: VM executors, Lambda executors,
executors registered (equal to VM + Lambda here, so two independent numbers). Target: job time. Leave one mix out; bootstrap over mixes.

| Model | 14 mixes: MAPE (95% interval) | 8 interior mixes: MAPE (95% interval) |
|---|---|---|
| mean predictor | 56.0% (37.1 to 76.3) | 36.0% (17.4 to 55.8) |
| linear on 1/executors | 15.8% (10.4 to 22.5) | 10.0% (7.2 to 13.0) |
| RF 200 trees | 13.9% (6.3 to 26.5) | 18.9% (6.2 to 39.4) |
| RF paper settings (1000 trees, MAE) | 13.5% (6.6 to 24.1) | 18.3% (7.3 to 35.8) |

Reading: the cluster-state RF works (13.5% against 56% for the mean) but is not better than a one-line Amdahl-style fit; on interior mixes
the linear fit is better. The intervals are wide (14 mixes, 42 runs) and overlap. It is evidence that the paper's feature type can be fitted
on our Spark data, not evidence that it beats our hardware-feature RF: the two are on different data (Spark mixes vs the function grid), so
their error numbers are not comparable. Edge mixes need extrapolation, which a forest cannot do.

## Row 10: retraining on live runs (not a replay)
A per-function RF trained on the 10-type grid (all 2-vCPU .large types) predicts the live pick on c7i.2xlarge (8 vCPU, never seen).
After each job: if relative error > 10% (our trigger; the paper gives none), warm-start retrain with that run added (weight 20, +25% trees).
Mean over 10 seeds, wall-time error (%):

| Function, job | RF, no retrain | RF, retrained | tool's calibrated prediction |
|---|---|---|---|
| gzip job 1 / 2 / 3 | 132 / 134 / 138 | 132 / 107 / 93 | 8.8 / 10.6 / 8.6 |
| pyaes job 1 / 2 / 3 | 121 / 122 / 125 | 121 / 98 / 84 | 9.2 / 9.1 / 8.2 |

Sensitivity (weight 200, +100% trees): gzip 132 / 67 / 47, pyaes 121 / 61 / 43. A single live observation per retrain moves the forest slowly.

Reading: the grid-trained RF is more than 100% wrong on a machine size it never saw (it predicts about 20 s for a measured 8.7 s), because the
grid only has 2-vCPU types. Retraining does reduce the error job by job, but slowly. The tool's own 10% calibration run is already within
about 9%, so for a new machine type calibration beats waiting for retraining to catch up. This supports the design choice to calibrate.

## Limits to state in the report
- Only gzip and pyaes exist in both the grid and the live runs (sortint and wcount have no grid): 6 live runs.
- Each function repeats one configuration three times, so the lower error after a retrain shows the model learned that configuration; it does
  not show generalisation to other configurations.
- `vcpus` is a feature we added; it is constant in the grid, so the base model cannot use it until live rows arrive.
- The retrain trigger, weight and tree increment are our choices (the paper gives no values). The sensitivity run shows the result depends on them.
- The c7i.2xlarge hardware values (16 GiB, 2023, 8 vCPU, 0.357 USD/h) are entered by hand in the script; check them against the AWS pages.
