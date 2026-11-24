#!/bin/bash
# Overnight checks for the live tool (23-24 Nov 2026). Run on the controller (t3.large) from ~/auto:
#   nohup bash ~/auto/check_queue.sh > ~/auto/checks_nohup.out 2>&1 &
# Order matters: the timing-sensitive jobs run first, one at a time; the serial reference (one core) runs last.
# Results go to ~/auto/checks/ and are copied to S3; the VM shuts itself down at the end (and after 4 h at the latest).
cd ~/auto || exit 1
mkdir -p checks
sudo shutdown -h +240 >/dev/null 2>&1          # backstop: stops the VM after 4 hours whatever happens
B=smartpick-ext-4731ef21; P=0.0832; T=t3.large
C="--bucket $B --ec2-price $P --ec2-type $T"
L=checks/queue.log
echo "QUEUE START $(date -u +%FT%TZ)" > $L
for fn in sortint wcount; do
  echo "== noise $fn $(date -u +%T)" >> $L
  python3.11 src/fn_checks.py noise --fn $fn --reps 15 $C --out checks/noise_$fn.csv >> $L 2>&1
done
for fn in sortint wcount; do
  echo "== grid $fn $(date -u +%T)" >> $L
  python3.11 src/fn_checks.py grid --fn $fn --reps 3 $C --out checks/grid_$fn.csv >> $L 2>&1
done
echo "== serial gzip 14000 $(date -u +%T)" >> $L
python3.11 src/fn_checks.py serial --fn gzip --total 14000 $C --out checks/serial_gzip_14000.json >> $L 2>&1
echo "QUEUE DONE $(date -u +%FT%TZ)" >> $L
aws s3 cp --recursive checks s3://$B/results/checks/ --quiet >> $L 2>&1 || true
sudo shutdown -h now
