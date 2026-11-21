# smartpick-ext: calibration-guided EC2/Lambda allocation (Smartpick baseline)

MSc Cloud Computing research project, National College of Ireland. The baseline is Smartpick (Mohapatra and Oh, Middleware 2023).
The authors did not share their code, so **Smartpick-style** in this repository is our re-implementation from the paper, not the original system.
AWS only (us-east-1).

## Question
Can one short calibration run on the target instance, plus a simple formula, choose the EC2/Lambda split better than Smartpick-style, the Cocoa rule and fixed splits, including on instance types the model has not seen?

- Time for an EC2 share `s`: `max(s * T_ec2, (1 - s) * T_lam) + overhead`.
- Rule: pick the cheapest split whose predicted time is within `(1 + eps)` of the best predicted time (`eps` = slowdown accepted over the best time; `eps = 0` is best performance).

## Folders
| Folder | What is in it |
|---|---|
| `src/` | All scripts. Function benchmark: `fn_*.py`. Live tool: `fn_auto.py`. Baseline re-implementation: `smartpick_style.py`, `cocoa_rule.py`. Earlier Spark / token-count phase: `workload.py`, `hybrid_run.py`, `grid_run.py`, `compare_all.py` and others. |
| `results/fn_new/` | Function-benchmark results (CSV). |
| `results/fn_auto/` | Live-tool logs. |
| `results/figures/` | Report figures. |
| `spark/` | Spark / SplitServe phase scripts. |
| `docs/` | Notes: `smartpick_fidelity.md` (what follows the paper and what departs), `rq_map.md`, `relay_run.md`, datasheet, model card. |
| `tests/`, `src/test_*.py` | Tests (run with the fake Lambda invoke, no AWS needed). |
| `data/`, `build/`, `logs/` | Inputs, Lambda build output (ignored by git), early run logs. |

## Research questions and where the evidence is
| RQ | Evidence |
|---|---|
| RQ1 coverage | `src/fn_grid.py`, `src/fn_compare.py`; `results/fn_new/fn_comparison_*`, `fn_grid_gap.csv`, `fn_fine_gzip_runs.csv`; `results/figures/` |
| RQ2 prediction | `src/fn_paper_metrics.py` (`paper_A_accuracy_rmse.csv`), `src/fn_cal_subset.py`, `src/fn_cal_startup.py`, `src/fn_unknown.py` |
| RQ3 selection and trade-off | `src/fn_paper_metrics.py` (`paper_B_*`, `paper_C_eps_curve.csv`), `src/fn_epsilon_explain.py` |
| RQ4 comparison | `src/fn_compare.py`, `src/fn_equal_budget.py`, `src/fn_hard_baseline.py`, `src/fn_relay.py` |
| RQ5 search space | `src/fn_search_space.py` (`fn_search_space.csv`) |
| Live tool | `src/fn_auto.py`; `results/fn_new/fn_auto_repeats_summary.csv` (t3.large), `fn_auto_m6i_runs.csv` (m6i.xlarge) |

Energy (`src/fn_energy.py`, `fn_energy_sens.py`) is a modelled, labelled extension. It is not measured and not compared with the baseline.

## Run the live tool
Run it on the EC2 instance you want to use (the calibration is measured on that machine). The function must be one of the known functions (`src/fn_bench.py`).

```
python3.11 src/fn_auto.py --fn gzip --bucket <bucket> --ec2-price <USD per hour> --eps 0.5 --compare
```

Steps printed: catalogue, calibrate (10% of the job, EC2 only, plus a Lambda probe), select, run, check (predicted vs measured), recalibrate if the error is above `--tol` (default 15%).

## Reproduce the analyses (no AWS needed)
The analysis scripts read the measured grid and calibration CSVs:
```
python3 -I src/fn_paper_metrics.py <data_dir> <cal_dir> <out_dir>
python3 -I src/fn_compare.py <data_dir> <out_dir>
```
Run a script without arguments to see its usage line in the docstring.

## Limits
Smartpick-style is a re-implementation; AWS only (no GCP); independent-item functions, not Spark queries; short jobs; the live tool covers three functions on two instance types; each new instance type needs one calibration run.
