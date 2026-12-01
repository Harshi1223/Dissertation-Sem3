#!/bin/bash
# Needs: export BUCKET=<bucket name>
# t3.large queue. Run on the controller from ~/auto:  nohup bash queue_t3.sh > results/queue.log 2>&1 &
cd ~/auto
B=${BUCKET:?set BUCKET to the bucket name}; P=0.0832
step() { echo; echo "=== $(date -u +%H:%M:%S) $*"; }

step "gzip reference 1400 and 2100 items"
python3.11 src/fn_run.py reference --fn gzip --bucket $B --total 1400
python3.11 src/fn_run.py reference --fn gzip --bucket $B --total 2100

step "gzip 2x job size grid"
python3.11 src/fn_grid.py --fn gzip --bucket $B --ec2-price $P --total 1400 --shares 0,0.1,0.2,0.3,0.4,0.5,1 --versions 3 --repeats 2 --out results/fn_scale_gzip_1400.csv
step "gzip 3x job size grid"
python3.11 src/fn_grid.py --fn gzip --bucket $B --ec2-price $P --total 2100 --shares 0,0.1,0.2,0.3,0.4,0.5,1 --versions 3 --repeats 2 --out results/fn_scale_gzip_2100.csv

for f in pyaes thumb; do
  step "live tool $f"
  python3.11 src/fn_auto.py --fn $f --bucket $B --ec2-price $P --eps 0.5 --compare --json results/auto_$f.json
done

for i in 01 02 03 04 05 06 07 08 09 10; do
  step "s3xfer live tool repeat $i"
  python3.11 src/fn_auto.py --fn s3xfer --bucket $B --ec2-price $P --eps 0.5 --json results/auto_s3xfer_$i.json
done

for f in gzip matmul_l s3xfer; do
  step "5% calibration $f"
  python3.11 src/fn_auto.py --fn $f --bucket $B --ec2-price $P --eps 0.5 --frac 0.05 --json results/auto_frac05_$f.json
done

for f in matmul_l s3xfer; do
  step "finer share grid $f"
  python3.11 src/fn_grid.py --fn $f --bucket $B --ec2-price $P --shares 0,0.05,0.1,0.15,0.2,0.25,0.3,0.35,0.4,0.45,0.5,1 --versions 3 --repeats 2 --out results/fn_fine_$f.csv
done

for f in gzip matmul_l; do
  step "Lambda slices 4 and 16 $f"
  python3.11 src/fn_grid.py --fn $f --bucket $B --ec2-price $P --slices 4,16 --shares 0,0.1,0.2,0.3,0.4 --versions 3 --repeats 2 --out results/fn_slices_$f.csv
done

step "retrain demo, tolerance 3%"
python3.11 src/fn_auto.py --fn gzip --bucket $B --ec2-price $P --eps 0.5 --tol 0.03 --rerun --json results/auto_retrain_gzip.json

step "QUEUE DONE"
