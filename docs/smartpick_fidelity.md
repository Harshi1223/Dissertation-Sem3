# Smartpick fidelity table

Source: Mohapatra and Oh, "Smartpick: Workload Prediction for Serverless-enabled Scalable Data Analytics Systems", Middleware 2023.

The report's baseline is the **Smartpick-style model**: our own implementation written from the paper's description and the authors' reply, because the code was not available. It is not Smartpick itself. This table lists where it follows the paper and where it differs. The paper evaluated Spark SQL on TPC-DS with t3.small workers and Lambda at 2 GB; this project runs independent-item functions on ten EC2 types, so absolute numbers are not comparable and the paper's 50% cost reduction is not claimed.

Numbers below are those of the report (six functions, ten EC2 types, 60 cases, 840 predictions). The earlier `skills` and `tokens` workloads are not part of the report's evidence.

| Smartpick component (paper) | Our version (Smartpick-style model) | Status | Code | Result used in the report |
|---|---|---|---|---|
| Random Forest time predictor (1,000 trees, MAE, 800/200 split, accuracy within 10 s) | Random Forest, 100 trees, on configuration features | Reproduced with fewer trees | `smartpick_style.py` | Within 10% of measured time: 69.8%; a rerun with 1,000 trees and 30 search seeds gives 69.5% (`src/fn_sensitivity.py`) |
| RF features: cluster state (instances, memory, cores, waiting apps) | Configuration features: VM and Lambda counts, memory, job size | Different (documented) | `smartpick_style.py` | Not compared with the paper |
| Bayesian optimiser: GP surrogate, PI acquisition, stop after under 1% gain in 10 searches | GP (Matern kernel plus noise), PI acquisition, 3 initial points, same stop rule | Reproduced (the paper does not publish its kernel) | `smartpick_style.py` | Used in the comparison (Experiments 2 to 4) |
| Equation 4 knob, epsilon 0 to 0.8 | Equation 4 | Reproduced | `smartpick_extras.py` | Used as the baseline's bound rule |
| Cost model: VM per second plus Lambda GB-seconds | Modelled from AWS prices: EC2 hourly price, Lambda GB-seconds and requests | Partly: no EBS, no S3 requests, no Redis | `smartpick_style.py` | Modelled cost, not an AWS bill (report Sections 3.1 and 7) |
| Relay instances (Smartpick-r): start Lambda while a VM boots, VM takes over when ready | Not part of the report's comparison. In our main runs the EC2 instance is already running, so there is no start-up to hide. Separately, the handover policy was re-implemented and run on new VMs (exploratory) | Re-implemented policy, exploratory; not a reproduction of Smartpick's relay | `relay_model.py`, `relay_run.py`, `fn_relay.py` | None in the report's results. Records: `docs/relay_run.md`, `results/relay_runs.csv`, `results/fn_raw/relay_8vcpu/` |
| Spark cluster (SplitServe-style job with fixed VM and Lambda executors) | Spark 2.1.0 built with `fixed_mix.patch` (fixed numbers of VM and Lambda executors), HDFS, a skill-count job; 14 mixes x 3 repeats = 42 runs, all hash-checked | Exploratory; not a reproduction of SplitServe or of Smartpick's Spark setup | `spark/` | None in the report's results. Records: `results/spark_runs.csv`, `results/spark_runs_cost.csv`, `results/spark_summary.csv`, `results/spark_rerun/`, `docs/spark_rerun_evidence.md` |
| Retraining: error trigger, warm start | A trigger rule of our own, simulated on grid data | Thin evidence, not a live run; not used in the main comparison | `smartpick_retrain.py` | Report Chapter 7 treats retraining as supporting evidence only |
| Similarity checker: SQL metadata, cosine similarity | Descriptor vector with cosine similarity, tried on hand-written resource profiles for unseen functions | Adapted (not SQL); not part of the main comparison | `smartpick_extras.py` | Unseen-function test (Experiment 2) |
| Shared VM (several jobs at once) | Not in the paper; Cocoa lists it as an open challenge (Section VI). Our extension | Our extension | `fn_contention.py` | One, two and four identical gzip jobs on one t3.large: the hybrid pick (share 0.30) took 2.0 and 4.0 times its single-job time; Lambda-only rose 7% (`docs/contention_results.md`) |
| Setting: t3.small workers, Lambda 2 GB | Ten EC2 types (offline), Lambda 1769 MB (one vCPU) with a memory sweep over other sizes | Our extension | grids | Six functions on ten EC2 types (60 cases) |

Limitations to state: the paper does not publish its GP kernel or stopping details beyond the 1% / 10-search rule; Redis and EBS costs are not modelled; the similarity test uses hand-written profiles, so it is not a test of the paper's SQL checker.

These results compare our re-implementation with our method on our grid. They are not a replication of the paper's own numbers.
