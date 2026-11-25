# Smartpick components: status update (24 Nov 2026)

Replaces the status column of `docs/smartpick_fidelity.md` (written 11 Nov), which is out of date for the similarity checker, retraining and the cost model. Smartpick's own column is taken from that table and from the paper as summarised there; check each row against the paper's architecture figure before citing.

| Smartpick component | Status | Evidence in the repo | What is still missing |
|---|---|---|---|
| Problem and epsilon knob | Done | `results/fn_new/paper_C_eps_curve.csv`, `smartpick_extras.py` (Eq. 4 sweep 0 to 0.8) | none |
| Workload: Spark SQL analytics queries (TPC-style) | Not done | none; the Spark phase ran a skill-count job (`spark/SkillCount.java`), not SQL | any SQL or TPC workload |
| Execution: Spark with SplitServe, VM and Lambda executors | Partly | `spark/`, `results/spark_runs.csv` (14 mixes x 3 repeats, 42 hash-verified runs, plus 1 failed start), `results/spark_default_runs.csv` | Spark SQL queries; Redis; not used for the main evidence |
| RF time predictor, 1000 trees, MAE | Done | `smartpick_style.py`; `docs/smartpick_fidelity.md` (paper settings as a sensitivity run) | none |
| RF features: cluster state (instances, memory, cores, waiting apps) | Partly, documented as different | hardware-aware RF (9.4% time error on held-out families), `smartpick_style.py` | "waiting apps" and a multi-instance cluster state do not exist in a single-job setting |
| Bayesian optimiser (GP, PI, 1% in 10 searches stop rule) | Done | `smartpick_style.py` | the paper does not publish the kernel details |
| Training data expanded about 10x by +/-5% | Done as a variant | `smartpick_extras.py` (2.10): no real gain on our data | none |
| Similarity checker | Partly | metadata-only cosine similarity over 8 functions: Lambda-time error 51.9% against 28.2% for nearest per-item time and 0% for a probe (`results/fn_new/fn_unknown.csv`, 80 cases); tokens matches skills at 0.92 (`smartpick_extras.py` 2.12) | SQL metadata; a larger catalogue |
| Relay instances | Done as our own implementation | `src/relay_model.py`, `src/fn_relay.py`; real runs on t3.large, t3.2xlarge, m6i.2xlarge (`docs/relay_run.md`) | one workload (`gzip`) |
| Retraining (error trigger, warm start, data burst) | Partly | simulation on grid data (`smartpick_retrain.py`, `results/new_analysis/retrain_paper.csv`); a live recalibration fired on 23 Nov (`results/fn_raw/overnight_queue/auto_retrain_gzip.json`: error 5.6% above tolerance, scale factors 0.96 EC2 and 1.08 Lambda, pick moved 0.25 to 0.30, re-run) | a real random-forest retraining run on live data |
| Cost model (VM per second plus Lambda GB-s) | Done, with Redis excluded | `est_cost`; S3 request and EBS cost added as a sensitivity check (`src/fn_request_cost.py`, `results/function_benchmark/extra_F_request_costs.csv`); slice-billing overstatement about 11% (`src/fn_cost_bias.py`, `extra_G_cost_bias.csv`) | Redis |
| Setting: t3.small, Lambda 2 GB, GCP, Redis | Our extension on AWS | 14 instance types, five Lambda sizes including 2048 MB | GCP, Redis, t3.small-only setting |

Open items that cannot be closed in the time left, to state as limits: Spark SQL / TPC workloads, Redis, GCP, a real random-forest retraining run, and the cluster-state features.
