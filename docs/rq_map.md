# Research question to evidence map

Updated 22 November 2026. Four research questions. Energy, SplitServe and component fidelity are outside the questions (see the end).
Main evidence: the function benchmark (6 headline functions, 10 EC2 types, 60 leave-one-family-out cases). Earlier skills/tokens grids and the Spark phase are supporting evidence.

**Main question.** Can one short calibration run on the target instance, plus a simple formula, choose an EC2/Lambda split within the allowed slowdown, and how do its in-bound share and cost regret compare with Smartpick-style, the Cocoa rule and fixed splits, including on instance types the model has not seen?

| Question | Evidence (script, output) | Status |
|---|---|---|
| RQ1 coverage and search space: how time and cost vary across EC2 families, splits and Lambda sizes; does a wider search space change the in-bound share or cost regret of the picks, compared with the baseline's restricted one? | `src/analyze_grid.py`, `src/fn_search_space.py`; `results/figures/`, `results/function_benchmark/` (search-space CSVs); `src/fn_extra_offline.py` (diminishing returns with 1/2/5/10 types, function profiles) | Done. Restricted space (one t3 type, 2048 MB): best time 32.5% slower. More EC2 types give cheaper picks, with gains continuing up to 10 types |
| RQ2 prediction: how accurately does each method predict run time on unseen types, families and functions? | `src/fn_compare.py`, `src/fn_paper_metrics.py` (accuracy within 10 s and within 10%, RMSE), `src/fn_unknown.py` (unseen functions), `src/fn_cal_startup.py` (start-up correction); earlier `src/model_eval_family2.py`, `src/calibration_eval.py` | Done. Smartpick-style: 69.8% within 10% of actual time (91.7% within 10 s), RMSE 7.5 s; Ours: 87.9% within 10% (99.8% within 10 s), RMSE 1.8 s; all on our data (paper: 98.5%, 6.2 s on its own data) |
| RQ3 selection and trade-off: what trade-off between time and cost does cheapest within (1 + epsilon) of the best time give as epsilon changes? | `src/fn_epsilon_explain.py` (per-case picks, non-monotonic dip), `src/fn_paper_metrics.py` (epsilon curve); `src/fn_extra_offline.py` (epsilon 0 tolerance, bootstrap intervals) | Done. Ours in bound 91.7% at eps 0.5 and 98.3% at eps 1.0; epsilon 0 within 5% of best 86.7% |
| RQ4 comparison: Smartpick-style, Cocoa rule, fixed splits, EC2-only, Lambda-only | `src/fn_compare.py`, `src/smartpick_style.py`, `src/cocoa_rule.py`, `src/fn_sensitivity.py` (1000 trees, 30 seeds); live tool `src/fn_auto.py` with real runs (t3.large, m6i.xlarge, c7i.2xlarge; also `pyaes`, `thumb`, `sortint` and `wcount` on t3.large; `gzip`, `pyaes`, `sortint` and `wcount` on c7i.2xlarge, see `docs/report_tables.md` section 5b) | Done. Smartpick-style 58.3% in bound at eps 0.5 [47, 70]; result unchanged with 1000 trees and 30 seeds |

## Outside the four questions

- **Energy**: modelled, not measured, not compared with the baseline. One labelled extension item; code and CSVs kept (`src/energy_model.py`, `results/fn_new/fn_energy*.csv`).
- **SplitServe**: related work. Real evidence only in the Spark phase (`results/spark_*.csv`); in the function benchmark only a fixed-share default row (`results/function_benchmark/extra_A_*`).
- **Component fidelity** (RF, GP+PI, Eq. 4, relay, retraining, similarity matching, cost model): a table in the method section, from `docs/smartpick_fidelity.md`. Real relay runs: `docs/relay_run.md`, `results/relay_runs.csv` (11 Nov, t3.large) and `results/fn_raw/relay_8vcpu/` (23 Nov, t3.2xlarge and m6i.2xlarge).
- **Cost-model gaps**: `src/fn_cost_bias.py` (about 11% overstatement from slice billing), `src/fn_request_cost.py` (S3 requests, picks unchanged).
