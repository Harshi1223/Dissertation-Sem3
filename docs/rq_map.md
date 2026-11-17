# Research question to evidence map (step 6.3)

Updated 11 November 2026. "Pending" means evidence still to be produced; nothing is pending for RQ1 to RQ6 at the moment.

| Question | Evidence (script, output) | Status |
|---|---|---|
| RQ1 coverage: how cost and time vary across EC2 families, splits and Lambda sizes | `src/analyze_grid.py`; `results/figures/cost_time.png`, `time_vs_share.png`; 14 skills and 8 tokens grids in `results/new/` | Done, including 2048 MB (merged grid, 61 configs per type) |
| RQ2 prediction: formula model, Smartpick RF, hardware RF, calibration RF on held-out types, families, workloads | `src/model_eval_family2.py`, `src/calibration_eval.py`, `src/workload_transfer.py`; `results/new_analysis/train10_predict4_*.csv` | Done (10-type and 14-type held-out; tokens held-out) |
| RQ3 selection and trade-off: cheapest-within-bound vs Eq. 4; trade-off curves; energy | `src/compare_all.py`, `src/smartpick_extras.py` (eps sweep), `src/tradeoff_and_space.py`, `src/energy_model.py`; `results/new_analysis/compare_all.txt`, `eps_sweep_summary.csv`, `bootstrap_ci.csv`, `mae1000/`; paired validation `src/validate_paired.py`, `results/validate_t3large.csv` | Done, including the paper RF setting and the paired validation on t3.large |
| RQ4 comparison: fixed splits, SplitServe, Cocoa rule, Smartpick as published, relay scenario | `src/compare_all.py`, `src/cocoa_rule.py`, `src/relay_model.py`; SplitServe rows from `results/spark_*.csv` | Fixed splits, Cocoa, Smartpick and SplitServe rerun (9 Nov) done; real relay run done (11 Nov): `src/relay_run.py`, `results/relay_runs.csv`, `docs/relay_run.md` |
| RQ5 search space: expanded vs restricted (t3 only, 2048 MB) at equal budget | `src/tradeoff_and_space.py` | Rerun on the merged grid including 2048 MB (done) |
| RQ6 component fidelity: RF, augmentation, GP+PI, Eq. 4, relay, retraining, similarity matching, cost model | `docs/smartpick_fidelity.md`; `src/smartpick_style.py`, `smartpick_extras.py`, `smartpick_retrain.py` | Done, including the real relay run, retraining and the paper RF setting |
