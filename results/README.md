# What is in results/ (25 Nov 2026)

Result files that a script writes name their producer in the script header; `docs/rq_map.md` maps research questions to evidence files.

| Folder or file | Content |
|---|---|
| `fn_raw/` | Raw measurements of the function experiments (hash-checked); see `fn_raw/README.txt` for each subfolder. |
| `fn_new/` | Outputs of the function benchmark analyses: method comparison, equal-budget comparison (`fn_equal_budget.csv`), unseen functions, epsilon curve, live tool runs (`fn_auto_*_runs.csv`). |
| `function_benchmark/` | Extra offline analyses `extra_A` to `extra_G` (SplitServe-style default row, epsilon 0, intervals, diminishing returns, request costs, cost bias) and the sensitivity runs. |
| `new_analysis/` | Analysis outputs: bootstrap intervals, break-even (`break_even_*.csv`), drift, the 2x2 control test (`fn_control_2x2*.csv`), live retraining (`fn_rf_retrain_live*.csv`), cluster-state RF (`spark_rf_clusterstate*.csv`). |
| `checks/` | Overnight checks of 23-24 Nov (`docs/overnight_checks.md`). |
| `fn_auto/` | Logs and summaries of repeated live tool runs. |
| `figures/` | Report figures; `figures/figure_list.md` lists each file with its research question. Its header says the drawing scripts are not part of the repository, so the figures cannot be regenerated from it. |
| `new/`, `new_v5/`, `v2/`, `v3/`, `grid_t3*_2026*.csv` | Earlier skills and tokens grid runs (phases 1 and 2); read by the older analysis scripts in `src/` (`smartpick_style.py`, `compare_methods.py`, `analyze_grid.py` and others). Supporting evidence. |
| `outputs/` | Text outputs of earlier analysis scripts, named after the script that prints them. |
| `spark_*.csv`, `skill_counts.csv`, `token_*` | Spark phase and the skills/tokens workloads. |
| `relay_*.csv` | Relay model and real relay runs (`docs/relay_run.md`). |

**`spark_default_runs.csv` has no header row, on purpose.** `src/default_cost.py` reads it with `csv.reader` and would fail on a header. Columns, in order: `run, start, end, job_s, hash_ok, vm_exec, lambda_exec` (from the `default_cost.py` docstring; `spark_default_cost.csv` carries the same fields with a header). Do not add a header.
