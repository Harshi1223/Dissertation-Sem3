# Reproducing the offline comparison from the repository layout (25 Nov 2026)

The scripts `src/fn_compare.py`, `src/fn_equal_budget.py` and `src/fn_control_2x2.py` expect a data directory laid out as `fn_results/<ec2 type>/fn_grid_<function>.csv` and `fn_sweep/fn_sweep_<function>.csv`. In the repository the same files live under `results/fn_raw/`. Build the expected layout with links (Linux or macOS; tests and scripts are Linux-only):

```
export WORK="$PWD/work"; export DATA="$WORK/fndata" OUT="$WORK/out"   # run from the project root
mkdir -p $DATA/fn_results $OUT
for t in results/fn_raw/grid_10types_8fn/*; do ln -sfn "$PWD/$t" $DATA/fn_results/$(basename $t); done
ln -sfn "$PWD/results/fn_raw/memory_sweep" $DATA/fn_sweep
python3 -I src/fn_equal_budget.py $DATA results/fn_raw/calibration $OUT       # about 4.5 minutes
python3 -I src/fn_control_2x2.py  $DATA results/fn_raw/calibration $OUT       # about 2 minutes
```

Check performed on 25 Nov 2026: the output `fn_equal_budget.csv` is identical to `results/fn_new/fn_equal_budget.csv` apart from line endings (all 15 rows, same values). The two corner cells of `fn_control_2x2.csv` reproduce the 10%-run rows of that file.
