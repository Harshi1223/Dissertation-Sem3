#!/bin/bash
# usage: run_mix_grid.sh [repeats=3]   Runs every (vm, lambda) mix in shuffled order, skipping done ones.
# Resumable: rows already in ~/results/spark_runs.csv for a repeat are not rerun.
REPEATS=${1:-3}
MIXES="1,0 2,0 0,4 0,8 0,16 1,4 1,8 1,16 2,4 2,8 2,16 1,2 2,2 0,2"
for r in $(seq 1 $REPEATS); do
  for m in $(echo $MIXES | tr ' ' '\n' | shuf --random-source=<(yes $r)); do
    vm=${m%,*}; lam=${m#*,}
    have=$(grep -c ",$vm,$lam,16,.*,True$" ~/results/spark_runs.csv 2>/dev/null); have=${have:-0}
    if [ "${have:-0}" -ge "$r" ]; then continue; fi
    bash ~/scripts/run_skills.sh $vm $lam 16
  done
done
