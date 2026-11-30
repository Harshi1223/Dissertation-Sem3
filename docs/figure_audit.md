# Figure audit (risk item 18), 25 Nov 2026

19 PNG files in `results/figures`. `results/figures/figure_list.md` lists 13; six were not listed and are mapped here. The test for each figure is Diego's: does it answer an objective? Drawing scripts are not in the repository (stated in `figure_list.md`).

## Listed figures

| File | Question | Where it goes | Note |
|---|---|---|---|
| fig_architecture.png | RQ1 (design) | Section 3.2 | Split into two panels: live tool (Lambda probe) and offline (forest model); differ only at step 3 |
| fig_v_curve.png | RQ1 | Section 4.1 | Formula against measured medians; shows the shape, not an independent prediction (state it) |
| fig_slices.png | RQ1 | Section 4.1 | 2 repeats per point; say so |
| fig_job_size.png | RQ1 / limitation | Section 6 | Move to Limitations (job-size dependence) |
| fig_accuracy.png | RQ2 | Section 4.2 | 840 predictions, leave-one-family-out |
| fig_calibration.png | RQ2 | Section 4.2 | Error and calibration cost against run size |
| fig_unseen_function.png | RQ2 | Section 4.2 | 80 cases |
| fig_inbound_eps.png | RQ3 | Section 4.3 | Main RQ3 figure, 95% intervals; Cocoa equals Lambda-only so it is not drawn |
| fig_eps_dip.png | RQ3 | Section 4.3 | Shows the non-monotonic dip; keep, it is a mixed result |
| fig_eps0_time_cost.png | RQ3 / RQ4 | Section 4.4 | Includes best-in-grid, fixed 50/50, EC2-only, Lambda-only |
| fig_relay.png | RQ4 | Section 4.6 | 2 to 3 repeats; compare panels by direction only |
| fig_cost_bias.png | limitation | Section 6 | Cost-model overstatement, about 11% |
| fig_drift.png | limitation | Section 6 | 12 probes, 15.6 to 20.7 s |

## Not listed in figure_list.md

| File | What it shows | Decision |
|---|---|---|
| fig_live_repeats.png | 18 live runs on t3.large: pick against Lambda-only (gzip, matmul_l, s3xfer; eps 0.25, 0.5; mean and sd of 3) | Use in Section 4.5 (live runs); shows mixed outcomes (pick slower than Lambda-only for gzip and s3xfer at eps 0.5) |
| fig_inbound.png | In-bound share at eps 0.25, 0.5, 1.0: Smartpick-style 62, 58, 75; Ours 93, 92, 98 | Duplicates fig_inbound_eps.png; do not use, or use only as a summary bar |
| fig_curve_gzip.png | gzip on t3.large V shape, s* = 0.20, measured mean and sd | Same message as fig_v_curve.png; keep as backup |
| cost_time.png | Cost against time for EC2 + Lambda configurations over 14 instance types, Pareto front | From the earlier postings/skills grid; use only in Section 4.1 (RQ1 search space) if the grid is described; otherwise leave out |
| time_vs_share.png | Wall time against EC2 share of postings per instance type | Earlier postings grid; same decision |
| tradeoff_curves.png | Cost-time trade-off as epsilon moves, held-out families, Smartpick as published (Eq. 4), formula, hardware RF, oracle | Earlier postings workload, not the six-function benchmark; do not mix with the function results, or label clearly as supporting |

## Gaps

- The contention figure now exists (`fig_contention.png`, Figure 7 in the report). It was needed for: batch time against number of jobs for the three arms (EC2-only, Lambda-only, hybrid) and cost per job.
- No figure for c7i.2xlarge picks against t3.large picks (share moved from 0.15 to 0.70). A table (`docs/report_tables.md` 5b) is enough.
- Every figure used needs its source CSV named in its caption.
