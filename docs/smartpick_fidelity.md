# Smartpick fidelity table

Source: Mohapatra and Oh, "Smartpick: Workload Prediction for Serverless-enabled Scalable Data Analytics Systems", Middleware 2023.
Smartpick was evaluated on t3.small workers (2 vCPU, 2 GB) with Lambda at 2 GB. Its Section 8 lists VM instance families and
Lambda memory sizes as future work. This project measures 14 instance types and five Lambda sizes (512, 1024, 1769, 2048, 3008 MB).
Status updated 25 Nov 2026 (relay run 2, contention test and retraining evidence note added). Results are from `results/new_analysis/` and `results/new/` (14 skills types, 8 tokens types).

| Smartpick component (paper) | Our version | Status | Code | First result |
|---|---|---|---|---|
| RF time predictor (1000 trees, MAE, 800/200 split, accuracy within 10 s) | RF on configuration features | Reproduced | smartpick_style.py | config-only RF time error 14.4% on held-out families (14 types) |
| RF features (cluster state: instances, memory, cores, waiting apps) | Configuration and workload features | Different, documented | smartpick_style.py | hardware-aware RF 9.4% |
| Training data: ~100 queries expanded about 10x by +/-5% perturbation | Same expansion on measured rows | Reproduced as a variant | smartpick_extras.py (2.10) | 100 rows 18.3% (config) vs 18.6% expanded; hardware features 15.7% vs 15.3%; full grid 15.2% / 10.7%: expansion gives no real gain |
| Bayesian optimiser: GP surrogate, PI acquisition, stop after under 1% gain in 10 searches | GP (Matern + noise) with PI, 3 initial points, same stop rule | Reproduced | smartpick_style.py | about 18 searches per type |
| Eq. 4 knob, epsilon 0 to 0.8 | Eq. 4, sweep 0 to 0.8 | Reproduced | smartpick_extras.py (2.11) | cost regret 1.7-5.6% (cheapest-within-bound) vs -0.05 to +39% (Eq. 4, worst at eps 0.8) |
| Cost model: VM per second plus Lambda GB-s | Verified prices, est_cost | Partly (no EBS, no Redis) | smartpick_style.py | Spearman 0.89 with measured cost |
| Relay-instances, Smartpick-r | Relay model, and a real run on a new t3.large (x10 job, 11 Nov) | Modelled and measured | relay_model.py, relay_run.py | `relay_run.md`: run 1 (11 Nov, t3.large, short job): boot 18-53 s (paper 55 s); relay saves 9.5% cost vs Lambda-only but is 4x slower; keep mode equals Lambda-only; model within 7% on time. Run 2 (23 Nov, gzip, 8-vCPU VMs, 3 runs per mode on m6i.2xlarge, 2 on t3.2xlarge): relay 23.6% faster and 41.8% cheaper than Lambda-only on m6i.2xlarge, 3.3% slower and 9.2% cheaper on t3.2xlarge with surplus credits; our relay is a policy-level re-implementation |
| Retraining: error trigger, warm start, data burst | smartpick_retrain.py | Reproduced, run on new data | smartpick_retrain.py | paper settings, 3 seeds, jobs 4+ vs no retraining: trigger 0.1 gives time error 9.3% -> 4.2%, overrun 10.3% -> 3.5%, cost regret 19.3% -> 13.9% at about 2.1 retrains per 10 jobs; trigger 0.2 gives 5.6% / 5.0% / 18.0% at 0.5 retrains per 10 jobs; trigger 0.3 never fires (error stays near 9%). Seed spread of mean regret is about 3 to 6 points; simulated on grid data, not a real run. Evidence is thin: few runs, one configuration per function, and our own trigger rule, so the report treats retraining as supporting evidence only |
| Similarity checker: SQL metadata, cosine similarity | Descriptor vector (log input bytes, patterns per posting, distinct keys, stages), cosine | Adapted (not SQL); only 2 workloads | smartpick_extras.py (2.12) | tokens matches skills at 0.92; matched pick within the time bound (0-5% overrun) but 19-100% cost regret; all-EC2 default overruns the bound by 33-106% |
| Shared VM (several jobs at once) | Not in the paper; Cocoa lists it as an open challenge (Section VI) | Our extension | fn_contention.py | 1, 2 and 4 identical gzip jobs on one t3.large: hybrid pick (share 0.30) took 2.0 and 4.0 times its single-job time; Lambda-only rose 7% (`docs/contention_results.md`) |
| Setting: t3.small, Lambda 2 GB | 14 types, five Lambda sizes incl. 2048 MB | Our extension | grids | 2048 MB delta grid done (merged grid, 61 configs per type) |

Limitations to state in the report: the similarity test has only two workloads, so the "catalog" holds one known entry; the paper does not
publish its GP kernel or stopping details beyond the 1%/10-search rule; Redis and EBS costs are not modelled.

## Sensitivity to the paper's RF settings (10 Nov 2026)

The main results use a 100-tree RF. The paper uses 1000 trees with MAE. The full comparison was rerun with `SMARTPICK_TREES=1000`
and `SMARTPICK_CRIT=mae`, still averaging 10 search seeds (`results/new_analysis/mae1000/`, intervals in `mae1000/bootstrap_ci.csv`). This MAE run was on the earlier `skills` workload. The six-function comparison used in the report was rerun separately with 1,000 trees and 30 search seeds but without the MAE criterion (`src/fn_sensitivity.py`, `results/function_benchmark/fn_sensitivity_1000trees_30seeds.csv`): within 10% of measured time 69.5% against 69.8% with 100 trees; RMSE 7.49 s against 7.52 s; in bound at epsilon 0.5 55.0% against 58.3%. Cite the 30-seed run for the six-function results and this 10-seed run only for the `skills` workload.
Cost regret against the best in the grid, family-level means with 95% bootstrap intervals, in %:

| Workload | epsilon | Ours, 100 trees | Ours, 1000 trees + MAE | Smartpick-style, 100 trees | Smartpick-style, 1000 trees + MAE | Gap (Smartpick-style minus Ours), 1000 + MAE |
|---|---|---|---|---|---|---|
| skills | 0.25 | 2.6 [0.6, 4.9] | 2.6 [0.6, 4.9] | 17.3 [11.6, 22.8] | 19.2 [14.4, 23.9] | 16.6 [11.7, 20.8] |
| skills | 0.5 | 2.4 [0.8, 4.4] | 2.4 [0.8, 4.4] | 22.1 [13.9, 30.9] | 36.8 [28.2, 45.1] | 34.4 [26.6, 41.6] |
| skills | 1.0 | -0.3 [-1.3, 0.4] | -0.3 [-1.3, 0.4] | 34.9 [26.1, 44.1] | 38.3 [30.4, 48.2] | 38.6 [30.7, 48.1] |
| tokens | 0.25 | 3.2 [-6.7, 12.5] | 3.6 [-6.3, 12.9] | 23.3 [12.9, 34.5] | 23.4 [12.4, 35.1] | 19.9 [8.7, 33.5] |
| tokens | 0.5 | -4.2 [-8.8, -0.7] | -5.8 [-12.4, -0.8] | 79.4 [18.5, 184.4] | 69.3 [16.4, 159.4] | 75.1 [24.3, 162.9] |
| tokens | 1.0 | -0.4 [-1.3, 0.3] | 0.2 [-1.1, 1.5] | 100.3 [33.0, 192.3] | 95.4 [28.5, 181.7] | 95.2 [28.0, 181.8] |

- Giving the Smartpick-style selector the paper's RF settings does not close the gap. On skills its regret is 17 to 38%, against 2 to 3% for Ours. The paper settings give higher point estimates at every epsilon (17.3 to 19.2, 22.1 to 36.8, 34.9 to 38.3%), but the intervals overlap, so say that the paper settings do not improve it, not that they make it worse.
- Ours does not change on skills. On tokens it moves by less than 2 points, inside the intervals. Ours takes the EC2 part of its time estimate from the calibration run and the Lambda part from an RF fitted on the other families, so it depends a little on the RF settings.
- The tokens intervals are very wide at epsilon 0.5 and 1.0 (8 types), so quote the direction of the gap, not the point value.

Feasibility. A pick is feasible if its true time is within the bound, (1 + epsilon) times the best time in the grid. Table: cost regret in % / feasible picks in % (types, and search seeds for the Smartpick-style selector), family-level means, 100-tree run; intervals are in `results/new_analysis/bootstrap_ci.csv` (metrics `regret` and `feasible`).

| Workload | epsilon | Ours | Smartpick-style | Cocoa (warm, sensitivity) |
|---|---|---|---|---|
| skills | 0.25 | 2.6 / 100 | 17.3 / 60.0 | -1.0 / 63.6 |
| skills | 0.5 | 2.4 / 100 | 22.1 / 90.9 | 1.3 / 90.9 |
| skills | 1.0 | -0.3 / 90.9 | 34.9 / 70.0 | 5.7 / 63.6 |
| tokens | 0.25 | 3.2 / 87.5 | 23.3 / 58.8 | 16.8 / 75.0 |
| tokens | 0.5 | -4.2 / 62.5 | 79.4 / 41.2 | 82.9 / 100 |
| tokens | 1.0 | -0.4 / 75.0 | 100.3 / 76.2 | 90.6 / 100 |

Regret among the feasible picks only (skills, type-level means, `compare_all.csv` column `regret_feasible`): Ours 2.3 / 2.9 / 0.2%, Smartpick-style 13.4 / 19.9 / 30.2%, Cocoa (warm) 2.5 / 1.7 / 10.3% at epsilon 0.25 / 0.5 / 1.0.

- Ours is feasible on every skills type at epsilon 0.25 and 0.5 and on 91% at epsilon 1.0. On tokens it is feasible on 62 to 88% of types, so its negative regret there (for example -4.2% at epsilon 0.5) comes from picks that break the bound slightly (overrun up to 3%); among its feasible picks the regret is 0.0 to 7%.
- Cocoa (warm) is a sensitivity variant that starts from a warm calibration, not the published Cocoa. On skills at epsilon 0.25 its mean regret is lower than Ours, but only 64% of its picks are feasible; among the feasible ones it is level with Ours (2.5 vs 2.3%), and at epsilon 0.5 slightly better (1.7 vs 2.9%). Ours is better at epsilon 1.0 (0.2 vs 10.3%). Part of Ours' advantage over the published Cocoa and Smartpick therefore comes from the calibration step, and the report should say so.
- Ours is also 2.4 to 2.6 points above the best in the grid on skills at epsilon 0.25 and 0.5 (intervals exclude zero).

These results compare our re-implementation with our method on our grid. They are not a replication of the paper's own numbers.
