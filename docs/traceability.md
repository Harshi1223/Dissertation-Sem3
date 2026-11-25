# Traceability: report result to script, input and output (risk item 20)

Section numbers are those of the report. Paths are in the repository. "Offline" means read from measured CSVs; "live" means run on AWS.

| Report item | Script | Input | Output |
|---|---|---|---|
| 3.1 workloads, hashes | `src/fn_bench.py`, `src/fn_run.py` | `data/expected_*.txt` | reference hashes |
| 3.1 cost model, 11% overstatement | `src/fn_cost_bias.py` | `results/fn_raw/grid_10types_8fn/` | `fig_cost_bias.png` |
| 3.1 S3 request cost | `src/fn_request_cost.py` | grid CSVs | request-cost table (`docs/gap_and_baseline_check.md`) |
| 3.3 Smartpick-style | `src/smartpick_style.py`, `src/fn_sensitivity.py` | grid CSVs | fidelity table `docs/smartpick_fidelity.md` |
| 3.3 Cocoa rule | `src/cocoa_rule.py`, `src/fn_compare.py` | grid CSVs | `results/fn_new/fn_comparison_6fn_10types.csv` |
| 4.1 V curve, balance share | `src/fn_figures.py`, `src/fn_grid_gap.py` | grid CSVs | `fig_v_curve.png`, `fn_grid_gap.csv` |
| 4.1 restricted search space | `src/fn_search_space.py` | grid CSVs | `fn_search_space.csv` |
| 4.2 accuracy, RMSE | `src/fn_paper_metrics.py` | grid and calibration CSVs | `paper_A_accuracy_rmse.csv`, `fig_accuracy.png` |
| 4.2 unseen function | `src/fn_unknown.py` | grid CSVs | `fn_unknown.csv`, `fig_unseen_function.png` |
| 4.3 epsilon trade-off, dip | `src/fn_epsilon_explain.py`, `src/fn_paper_metrics.py` | grid CSVs | `fn_epsilon_explain.csv`, `paper_C_eps_curve.csv`, `fig_eps_dip.png`, `fig_inbound_eps.png` |
| 4.3 and 4.4 equal-information table and intervals | `src/fn_equal_budget.py`, `src/fn_control_2x2.py` | grid and calibration CSVs | `fn_equal_budget.csv`, `fn_equal_budget_by_case.csv` (intervals: bootstrap over the ten families) |
| 4.4 fixed splits, EC2-only, Lambda-only, best in grid | `src/fn_compare.py` | grid CSVs | `fn_comparison_6fn_10types.csv`, `paper_B_eps0_vs_vm_lambda.csv`, `fig_eps0_time_cost.png` |
| 4.5 live t3.large | `src/fn_auto.py` | AWS | `fn_auto_repeats_summary.csv`, `fn_auto_sortint_wcount_runs.csv`, `fig_live_repeats.png` |
| 4.5 live c7i.2xlarge | `src/fn_auto.py` | AWS | `fn_auto_c7i2xlarge_runs.csv`, `results/fn_raw/live_c7i2xlarge/` |
| 4.5 calibration cost, break-even | `src/fn_break_even.py` | live CSVs | `docs/break_even.md` |
| 4.6 relay | `src/fn_relay.py`, `src/relay_run.py` | AWS | `docs/relay_run.md`, `results/fn_raw/relay_8vcpu/`, `results/relay_runs.csv`, `fig_relay.png` |
| 4.7 contention | `src/fn_contention.py`, `scripts/contention_queue.sh`, `src/fig_contention.py` | AWS | `results/contention/gzip_runs.csv`, `gzip_summary.csv`, `queue.log`, `docs/contention_results.md`, `fig_contention.png` |
| 6 drift, job size | `src/drift_check.py`, `src/fn_validate.py` | AWS | `fn_validate_drift.csv`, `fig_drift.png`, `fig_job_size.png` |

Configuration for every live row: `config/aws_settings.example.md` (region us-east-1, Lambda 1769 MB, 8 slices, calibration 10%). Commands to rerun: `docs/configuration_manual.md`.
Not yet traced: the earlier skills and tokens workloads (`results/new_analysis/`, `results/new/`), which are cited only through the fidelity table; the overnight JSON files (`results/fn_raw/overnight_queue/`, empty instance field, instance derived from billed price).
