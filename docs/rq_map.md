# Research question to evidence map (step 6.3)

Updated 7 November 2026. "Pending" means the evidence needs the 2048 MB delta grid, the relay run or the SplitServe rebuild.

| Question | Evidence (script, output) | Status |
|---|---|---|
| RQ1 coverage: how cost and time vary across EC2 families, splits and Lambda sizes | `src/analyze_grid.py`; `results/figures/cost_time.png`, `time_vs_share.png`; 14 skills and 8 tokens grids in `results/new/` | Done for 512/1024/1769/3008 MB; 2048 MB pending |
| RQ2 prediction: formula model, Smartpick RF, hardware RF, calibration RF on held-out types, families, workloads | `src/model_eval_family2.py`, `src/calibration_eval.py`, `src/workload_transfer.py`; `results/new_analysis/train10_predict4_*.csv` | Done (10-type and 14-type held-out; tokens held-out) |
| RQ3 selection and trade-off: cheapest-within-bound vs Eq. 4; trade-off curves; energy | `src/compare_all.py`, `src/smartpick_extras.py` (eps sweep), `src/tradeoff_and_space.py`, `src/energy_model.py`; `results/new_analysis/compare_all.txt`, `eps_sweep_summary.csv`, `bootstrap_ci.csv` | Done |
| RQ4 comparison: fixed splits, SplitServe, Cocoa rule, Smartpick as published, relay scenario | `src/compare_all.py`, `src/cocoa_rule.py`, `src/relay_model.py`; SplitServe rows from `results/spark_*.csv` | Fixed splits, Cocoa and Smartpick done; relay run and SplitServe rerun pending |
| RQ5 search space: expanded vs restricted (t3 only, 2048 MB) at equal budget | `src/tradeoff_and_space.py` | Run with 1769 MB restricted baseline; rerun with 2048 MB pending |
| RQ6 component fidelity: RF, augmentation, GP+PI, Eq. 4, relay, retraining, similarity matching, cost model | `docs/smartpick_fidelity.md`; `src/smartpick_style.py`, `smartpick_extras.py`, `smartpick_retrain.py` | Done except real relay run and full-setting retraining run |
