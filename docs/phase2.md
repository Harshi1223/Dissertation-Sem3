# Phase 2: measured grids and analysis (new AWS account, us-east-1)

Status: 7 November 2026. This replaces the earlier note, which described a Learner Lab set-up that is no longer used
(kept as `phase2_learner_lab_archive.md` for reference only).

## Set-up
- AWS account on the upgraded plan, region us-east-1, $200 credit, budget alert active.
- Controller instance (t3.large) launches one grid instance per EC2 type from a shared AMI; each instance runs `src/grid_run.py`,
  uploads its CSV and log to a private encrypted S3 bucket, then shuts itself down. Dedicated IAM roles for controller, grid instances and Lambda.
- Workloads: `skills` (skill counting over 10,000 sampled postings) and `tokens` (word counts over the same postings).
  Every run checks its output against a reference SHA-256; a run that fails is flagged `hash_ok=False`. All 22 grids pass.
- Lambda functions `smartpick-skillcount` and `smartpick-tokens`, published versions 1 to 4 (512, 1024, 1769, 3008 MB). Version 5 (2048 MB, Smartpick's own size) is the delta grid.
- Lambda concurrent-executions quota: 10 at the start, 1,000 after the 5 November request. Grids ran one instance at a time until then.
- Prices: on-demand Linux us-east-1, checked with the AWS Price List API on 6 November 2026 (see `prices.md`).

## Grid design
49 configurations per instance type: EC2 share 0, 0.1, 0.2, 0.3, 0.5, 0.7, 1 x Lambda slices 4, 8 x Lambda versions 1 to 4 (share 1 is EC2-only), 2 repeats, 2 EC2 workers (2 vCPU on every type).
- Skills: 14 types (t3.small/medium/large, t3a.medium/large, m5, m6i, m7i, c5, c6i, c7i, c7a, c8i, r6i), about 27 to 42 minutes each.
- Tokens: 8 types (t3.large, m6i, m7i, c5, c7i, c7a, c8i, r6i), about 5 minutes each.
- Result files: `results/new/grid_<type>_<date>.csv` and `grid_tokens_<type>_<date>.csv`, 98 runs each.

## Headline findings (full tables in `results/new_analysis/compare_all.txt`; mean over EC2 types, regret against the best in the grid)
- A small share of the work on EC2 (10 to 30%) with 8 Lambda slices at 2048 or 3008 MB is fastest on every type (about 6 to 7 s), 3.3 to 8.9 times faster than EC2-only for 1.4 to 8.3 times the cost; EC2-only is always cheapest. 2048 MB is the fastest size on 5 of 14 types (merged grid, 61 configs per type).
- Held-out hardware (leave-one-family-out, 14 types): hardware-aware RF time error 9.4%, config-only Smartpick RF 14.4%.
- Train on the first 10 types, predict c7i, c7a, c8i, r6i: hardware-aware RF with cheapest-within-bound has 0% overrun and 4.4 to 12.6% cost regret; Smartpick's Eq. 4 search with the config-only RF has 5 to 51% regret. c7a (2022 AMD) is hard for both models (40 to 55% time error).
- Skills, cost regret against the best in the grid (family-level means with 95% intervals from `results/new_analysis/bootstrap_ci.csv`; Smartpick-style averaged over search seeds): epsilon 0.25: Ours 2.6% [0.6, 4.9], Smartpick-style 18.8% [12.9, 24.2], Cocoa (published) 17.9% [12.9, 23.4]; epsilon 0.5: Ours 2.4% [0.8, 4.4], Smartpick-style 20.8% [10.1, 32.5], Cocoa 20.7% [16.6, 25.1]; epsilon 1.0: Ours -0.3% [-1.3, 0.4], Smartpick-style 35.1% [26.9, 42.7], Cocoa 40.0% [30.8, 50.4]. Fixed 50/50 overruns the time bound by 102% at epsilon 0.5. Type-level means in `compare_all.txt` are a little different (for example Ours 2.3% and Smartpick-style 16.5% at epsilon 0.25) because they weight the 14 types equally instead of the 11 families; quote one convention consistently. Smartpick-style gap depends on RF size and seed, so quote it as a range.
- Tokens (held-out workload) at epsilon 1.0: Ours -0.4% regret with 2.5% overrun; Smartpick-style 95%.
- Reproducibility: the Smartpick-style row (RF + Gaussian-process search) changes slightly with the scikit-learn/numpy/scipy versions even with fixed seeds (single-draw epsilon 0.5 skills ranged from 1.9% to 19%). The Ours, Cocoa and fixed-split rows did not change. Package versions are recorded in `results/new_analysis/environment.txt`; all final numbers come from that environment. Main results average 10 search seeds with 100 trees (as in the paper text); a 1000-tree run is a sensitivity check.
- Eq. 4 knob sweep 0 to 0.8: the cheapest-within-bound rule stays between 1.7 and 5.6% regret; Eq. 4 ranges from -0.05% to +39% (worst at 0.8).
- Smartpick's +/-5% training-data expansion gives no real gain on our data (see `smartpick_fidelity.md`).
- Energy figures are estimates from published coefficients and are labelled as such.

## Caveats
- SplitServe (Spark 2.1.0, patched for fixed VM/Lambda executor counts) was rerun on the new account on 9 Nov 2026: 14 mixes (0 to 2 VM executors, 0 to 16 Lambda executors, 16 partitions), 3 repeats, 42 runs, all hash-verified (`results/spark_runs.csv`, `results/spark_runs_cost.csv`, `results/spark_summary.csv`). The earlier Learner Lab files are kept as `*_learner_lab.csv`. Fastest mix 0 VM + 16 Lambda: 22.0 s at 9.49 (cost x1000, USD); cheapest 2 VM + 0 Lambda: 79.7 s at 1.84; eps 0.5 picks 2 VM + 4 Lambda: 33.0 s at 3.89. Returns diminish: 8 to 16 Lambda executors saves 2 s for 65% more cost. The Spark setting is not comparable row by row with our own runner (Spark start-up and shuffle overhead); EC2 price assumed t3.large (check the VM type).
- Lambda speed drifts between sessions; the 2048 MB delta grid includes EC2-only reruns and a Lambda drift check.
- Confidence intervals over 14 types are wide (about +/-13% on regret); say so when quoting.
- Retraining result is from a quick run (100 trees, 1 seed); the paper setting (1000 trees, MAE, 3 seeds) is still to be run.
