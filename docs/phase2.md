# Phase 2: measured grids and analysis (new AWS account, us-east-1)

Status: 11 November 2026.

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
- Skills, cost regret against the best in the grid (family-level means with 95% intervals from `results/new_analysis/bootstrap_ci.csv`; Smartpick-style averaged over search seeds): epsilon 0.25: Ours 2.6% [0.6, 4.9], Smartpick-style 17.3% [11.6, 22.8], Cocoa (published) 17.9% [12.9, 23.4]; epsilon 0.5: Ours 2.4% [0.8, 4.4], Smartpick-style 22.1% [13.9, 30.9], Cocoa 20.7% [16.6, 25.1]; epsilon 1.0: Ours -0.3% [-1.3, 0.4], Smartpick-style 34.9% [26.1, 44.1], Cocoa 40.0% [30.8, 50.4]. Fixed 50/50 overruns the time bound by 102% at epsilon 0.5. Type-level means in `compare_all.txt` are a little different (for example Ours 2.3% and Smartpick-style 14.9% at epsilon 0.25) because they weight the 14 types equally instead of the 11 families; quote one convention consistently. Smartpick-style gap depends on RF size and seed, so quote it as a range.
- Tokens (held-out workload) at epsilon 1.0: Ours -0.4% regret with 2.5% overrun; Smartpick-style 100%.
- Paired validation on a real t3.large (`src/validate_paired.py`, `results/validate_t3large.csv`): 10 rounds of 5 configurations in shuffled order, so drift hits every method equally; all 50 hashes match. Configurations come from the leave-one-family-out picks at epsilon 0.25 (Ours and the Smartpick-style pick) plus three fixed configurations:

| Configuration | EC2 share / slices / Lambda MB | Time, s (mean, sd) | Cost, USD (mean) | Hash OK |
|---|---|---|---|---|
| EC2 only | 1.0 / 0 / 0 | 49.25 (0.06) | 0.00114 | 10/10 |
| Fixed 50/50 | 0.5 / 8 / 1769 | 24.71 (0.03) | 0.00146 | 10/10 |
| Lambda only | 0.0 / 8 / 1769 | 7.88 (0.16) | 0.00186 | 10/10 |
| Ours | 0.2 / 8 / 1769 | 9.78 (0.02) | 0.00161 | 10/10 |
| Smartpick-style pick | 0.2 / 8 / 2048 | 9.77 (0.01) | 0.00177 | 10/10 |

  Ours and the Smartpick-style pick take the same time (9.78 vs 9.77 s). Ours costs 8.7% less, because it uses Lambda 1769 MB where the Smartpick-style pick uses 2048 MB at the same EC2 share. Lambda-only is 24% faster but 16% dearer than Ours. EC2-only and fixed 50/50 are cheaper but 5.0 and 2.5 times slower. The result matches the grid. One instance type and one workload: it supports the grid result, it does not extend it. The Smartpick-style gap here (9%) is smaller than the average regret (19 to 38%), which averages over 11 families and 10 search seeds.
- Real relay run on a new t3.large (x10 job, 5 modes x 3 rounds, all hashes match; `relay_run.md`): Lambda-only 72.7 s / $0.01626, keep 70.7 s / $0.01632, relay (paper) 287.6 s / $0.01472, VM cold start 519.8 s / $0.01202. Boot 18 to 53 s. At this job size Lambda-only wins on time; relay and VM-only save cost at a large time penalty; the model is within 7% on time for Lambda-only, keep and VM-only.
- Regret must be read with feasibility (a pick is feasible if its true time is within the bound). Ours is feasible on 100% of skills types at epsilon 0.25 and 0.5 (91% at 1.0) and on 62 to 88% of tokens types; Smartpick-style on 60 to 91% (skills) and 41 to 76% (tokens). EC2-only and fixed 50/50 show negative regret only because they break the bound. Cocoa (warm) has lower mean regret than Ours on skills at epsilon 0.25 but is feasible on only 64% of picks (see `smartpick_fidelity.md`).
- Note: this 10-seed MAE run is on the earlier `skills` workload. The six-function results in the report use the separate 1,000-tree, 30-seed run (`results/function_benchmark/fn_sensitivity_1000trees_30seeds.csv`; no MAE criterion).
- Paper RF setting (1000 trees, MAE), 10 search seeds: Smartpick-style skills regret 19.2 / 36.8 / 38.3% at epsilon 0.25 / 0.5 / 1.0 against 17.3 / 22.1 / 34.9% with 100 trees (intervals overlap); Ours unchanged on skills (2.6 / 2.4 / -0.3%). The paper settings do not close the gap.
- Reproducibility: the Smartpick-style row (RF + Gaussian-process search) changes slightly with the scikit-learn/numpy/scipy versions even with fixed seeds (single-draw epsilon 0.5 skills ranged from 1.9% to 19%). The Ours, Cocoa and fixed-split rows did not change. Package versions are recorded in `results/new_analysis/environment.txt`; all final numbers come from that environment. Main results average 10 search seeds with a 100-tree RF; the paper's own setting (1000 trees, MAE) was run as a sensitivity check on 10 November (`results/new_analysis/mae1000/`) and does not close the gap.
- Eq. 4 knob sweep 0 to 0.8: the cheapest-within-bound rule stays between 1.7 and 5.6% regret; Eq. 4 ranges from -0.05% to +39% (worst at 0.8).
- Smartpick's +/-5% training-data expansion gives no real gain on our data (see `smartpick_fidelity.md`).
- Energy figures are estimates from published coefficients and are labelled as such.

## Caveats
- SplitServe (Spark 2.1.0, patched for fixed VM/Lambda executor counts) was rebuilt and run from scratch in the reference account on 1 and 2 Dec 2026 (SplitServe commit 28c810a plus `spark/fixed_mix.patch`): 14 mixes (0 to 2 VM executors, 0 to 16 Lambda executors, 16 partitions), 3 repeats, 42 passing runs, all hash-verified; one failed start (0 VM + 2 Lambda, died before Spark started, cause not recorded) is kept in the file and ignored by the analysis (`results/spark_runs.csv`, `results/spark_runs_cost.csv`, `results/spark_summary.csv`). Fastest mix 0 VM + 16 Lambda: 22.7 s at 8.42 (cost x1000, USD); cheapest 1 or 2 VM + 0 Lambda: 78.0 s at 1.80; eps 0.5 picks 1 VM + 4 Lambda: 33.0 s at 3.89. Returns diminish: with 2 VM executors, 8 to 16 Lambda executors saves 2.7 s for 42% more cost. The Spark setting is not comparable row by row with our own runner (Spark start-up and shuffle overhead); EC2 price assumed t3.large (check the VM type).
- Lambda speed drifts between sessions; the 2048 MB delta grid includes EC2-only reruns and a Lambda drift check.
- Confidence intervals over 14 types are wide (about +/-13% on regret); say so when quoting.
- Retraining was run at the paper setting (3 seeds) and is simulated on grid data, not a real run (see `smartpick_fidelity.md`).
