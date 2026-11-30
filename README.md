# smartpick-ext: calibration-guided EC2/Lambda allocation (Smartpick baseline)

MSc Cloud Computing research project, National College of Ireland. The baseline is Smartpick (Mohapatra and Oh, Middleware 2023).
The authors did not share their code, so **Smartpick-style** in this repository is our re-implementation from the paper, not the original system.
AWS only (us-east-1).

## Question
Can one short calibration run on the target instance, plus a simple formula, choose an EC2/Lambda split within the allowed slowdown, and how do its in-bound share and cost regret compare with Smartpick-style, the Cocoa rule and fixed splits, including on instance types the model has not seen?

- Time for an EC2 share `s`: `max(s * T_ec2, (1 - s) * T_lam) + overhead`.
- Rule: pick the cheapest split whose predicted time is within `(1 + eps)` of the best predicted time (`eps` = slowdown accepted over the best time; `eps = 0` is best performance).
- Two-resource calibration: the EC2 part comes from a 10% run on the target instance (EC2 only), the Lambda part from a short Lambda probe, and the overhead is learned. The offline analysis uses a model fitted on the other functions for the Lambda part instead of a probe.
- Functions with a serial second stage (`wcount`, map-reduce): the model adds a per-partial-result cost for each partial the map step writes.

## Folders
| Folder | What is in it |
|---|---|
| `src/` | All scripts. Function benchmark: `fn_*.py`. Live tool: `fn_auto.py`. Baseline re-implementation: `smartpick_style.py`, `cocoa_rule.py`. Earlier Spark / token-count phase: `workload.py`, `hybrid_run.py`, `grid_run.py`, `compare_all.py` and others. |
| `results/fn_new/` | Function-benchmark results (CSV). |
| `results/fn_auto/` | Live-tool logs. |
| `results/figures/` | Report figures. |
| `spark/` | Spark / SplitServe phase scripts. |
| `docs/` | Notes: `smartpick_fidelity.md` (what follows the paper and what departs), `rq_map.md`, `relay_run.md` (two real relay runs), datasheet, model card. |
| `tests/`, `src/test_*.py` | Tests (run with the fake Lambda invoke, no AWS needed). |
| `data/`, `build/`, `logs/` | Inputs, expected result hashes (`data/expected_*.txt`), Lambda build output (ignored by git), early run logs. |

## Research questions and where the evidence is
| RQ | Evidence |
|---|---|
| RQ1 coverage and search space | `src/fn_grid.py`, `src/fn_compare.py`, `src/fn_search_space.py` (`fn_search_space.csv`); `results/fn_new/fn_comparison_*`, `fn_grid_gap.csv`, `fn_fine_gzip_runs.csv`; `results/figures/` |
| RQ2 prediction | `src/fn_paper_metrics.py` (`paper_A_accuracy_rmse.csv`), `src/fn_cal_subset.py`, `src/fn_cal_startup.py`, `src/fn_unknown.py` |
| RQ3 selection and trade-off | `src/fn_paper_metrics.py` (`paper_B_*`, `paper_C_eps_curve.csv`), `src/fn_epsilon_explain.py` |
| RQ4 comparison | `src/fn_compare.py`, `src/fn_equal_budget.py`, `src/fn_hard_baseline.py`, `src/fn_relay.py` (real relay runs, see `docs/relay_run.md`) |
| Live tool | `src/fn_auto.py`; `results/fn_new/fn_auto_repeats_summary.csv` (t3.large), `fn_auto_m6i_runs.csv` (m6i.xlarge), `fn_auto_sortint_wcount_runs.csv` (`sortint` and `wcount`, t3.large), `fn_auto_c7i2xlarge_runs.csv` (`gzip`, `pyaes`, `sortint`, `wcount` on a c7i.2xlarge, 8 vCPUs) |

The full question-to-evidence map, with status, is in `docs/rq_map.md`.

Energy (`src/fn_energy.py`, `fn_energy_sens.py`) is a modelled, labelled extension. It is not measured and not compared with the baseline.

## Run the live tool
Run it on the EC2 instance you want to use (the calibration is measured on that machine). The function must be one of the known functions (`src/fn_bench.py`).

```
python3.11 src/fn_auto.py --fn gzip --bucket <bucket> --ec2-price <USD per hour> --eps 0.5 --compare
```

Steps printed: catalogue, calibrate (10% of the job, EC2 only, plus a Lambda probe), select, run, check (predicted vs measured), recalibrate if the error is above `--tol` (default 15%).

Before the first run of a function, create its expected result hash with a serial run (`python3.11 src/fn_run.py reference --fn <name> --bucket <bucket>`); later runs must match it. The hashes are kept in `data/expected_<fn>_<items>.txt`.

### `sortint` and `wcount` (separate Lambda function)
These two run on a separate Lambda function, `smartpick-fn-new` (Python 3.11, versions 1, 2 and 3 = 512, 1024 and 1769 MB; version 3 is the default). Build and deploy scripts: `scripts/build_and_upload_new_lambda.sh` and `scripts/deploy_new_lambda.sh` (the second runs in AWS CloudShell).
`wcount` is the two-stage case: each map task combines words locally and writes one partial result per range to S3 under `fnbench/mr/`; the reduce step then runs on the orchestrating EC2 instance. The Lambda role therefore needs `s3:PutObject` on `<bucket>/fnbench/mr/*`; without it the first map task fails with `AccessDenied`.
`pyaes` is pure Python and is installed into the Lambda package without the platform flags used for numpy and Pillow.

## Reproduce the analyses (no AWS needed)
Requires Python 3.12 or newer on the local computer (`pip install -r requirements.txt`; the tests also need `pip install boto3 pyaes Pillow`). The live commands above run on the controller instance, which uses Python 3.11. Full steps are in the configuration manual.
The analysis scripts read the measured grid and calibration CSVs:
```
python3 -I src/fn_paper_metrics.py <data_dir> <cal_dir> <out_dir>
python3 -I src/fn_compare.py <data_dir> <out_dir>
```
Run a script without arguments to see its usage line in the docstring.

## Limits
Smartpick-style is a re-implementation; AWS only (no GCP); independent-item functions plus one two-stage function, not Spark queries; short jobs; the live tool has been run on `gzip`, `matmul_l` and `s3xfer` on two instance types, and on `pyaes`, `thumb`, `sortint` and `wcount` on one (t3.large); each new instance type needs one calibration run; calibration has its own cost, so the tool pays off when the calibration is reused across repeated jobs; the serial reduce step of a two-stage job is not parallelised and limits the speed-up; t3/t3a instances run in unlimited mode, so their real cost includes surplus CPU credits (see `docs/relay_run.md`).
