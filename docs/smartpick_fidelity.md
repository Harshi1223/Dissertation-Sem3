# Smartpick fidelity table

Source: Mohapatra and Oh, "Smartpick: Workload Prediction for Serverless-enabled Scalable Data Analytics Systems", Middleware 2023.
Smartpick was evaluated on t3.small workers (2 vCPU, 2 GB) with Lambda at 2 GB. Its Section 8 lists VM instance families and
Lambda memory sizes as future work. This project measures 14 instance types and five Lambda sizes (512, 1024, 1769, 2048, 3008 MB).
Status updated 6 Nov 2026. Results are from `results/new_analysis/` and `results/new/` (14 skills types, 8 tokens types).

| Smartpick component (paper) | Our version | Status | Code | First result |
|---|---|---|---|---|
| RF time predictor (1000 trees, MAE, 800/200 split, accuracy within 10 s) | RF on configuration features | Reproduced | smartpick_style.py | config-only RF time error 14.4% on held-out families (14 types) |
| RF features (cluster state: instances, memory, cores, waiting apps) | Configuration and workload features | Different, documented | smartpick_style.py | hardware-aware RF 9.4% |
| Training data: ~100 queries expanded about 10x by +/-5% perturbation | Same expansion on measured rows | Reproduced as a variant | smartpick_extras.py (2.10) | 100 rows 18.3% (config) vs 18.6% expanded; hardware features 15.7% vs 15.3%; full grid 15.2% / 10.7%: expansion gives no real gain |
| Bayesian optimiser: GP surrogate, PI acquisition, stop after under 1% gain in 10 searches | GP (Matern + noise) with PI, 3 initial points, same stop rule | Reproduced | smartpick_style.py | about 18 searches per type |
| Eq. 4 knob, epsilon 0 to 0.8 | Eq. 4, sweep 0 to 0.8 | Reproduced | smartpick_extras.py (2.11) | cost regret 1.7-5.6% (cheapest-within-bound) vs -0.05 to +39% (Eq. 4, worst at eps 0.8) |
| Cost model: VM per second plus Lambda GB-s | Verified prices, est_cost | Partly (no EBS, no Redis) | smartpick_style.py | Spearman 0.89 with measured cost |
| Relay-instances, Smartpick-r | Relay model; real run to do | Modelled | relay_model.py | pending step 3.2 |
| Retraining: error trigger, warm start, data burst | smartpick_retrain.py | Reproduced, run on new data | smartpick_retrain.py | paper settings, 3 seeds, jobs 4+ vs no retraining: trigger 0.1 gives time error 9.3% -> 4.2%, overrun 10.3% -> 3.5%, cost regret 19.3% -> 13.9% at about 2.1 retrains per 10 jobs; trigger 0.2 gives 5.6% / 5.0% / 18.0% at 0.5 retrains per 10 jobs; trigger 0.3 never fires (error stays near 9%). Seed spread of mean regret is about 3 to 6 points; simulated on grid data, not a real run |
| Similarity checker: SQL metadata, cosine similarity | Descriptor vector (log input bytes, patterns per posting, distinct keys, stages), cosine | Adapted (not SQL); only 2 workloads | smartpick_extras.py (2.12) | tokens matches skills at 0.92; matched pick within the time bound (0-5% overrun) but 19-100% cost regret; all-EC2 default overruns the bound by 33-106% |
| Setting: t3.small, Lambda 2 GB | 14 types, five Lambda sizes incl. 2048 MB | Our extension | grids | 2048 MB delta grid done (merged grid, 61 configs per type) |

Limitations to state in the report: the similarity test has only two workloads, so the "catalog" holds one known entry; the paper does not
publish its GP kernel or stopping details beyond the 1%/10-search rule; Redis and EBS costs are not modelled.
