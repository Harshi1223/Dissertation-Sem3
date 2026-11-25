#!/bin/bash
# Contention test queue (Diego: failure-mode / representative scenario). Run on the controller (t3.large) from ~/auto:
#   nohup bash ~/auto/contention_queue.sh > ~/auto/contention_nohup.out 2>&1 &
# The VM shuts itself down at the end, and after 3 hours at the latest. Results go to ~/auto/contention/ and to S3.
cd ~/auto || exit 1
mkdir -p contention
sudo shutdown -h +180 >/dev/null 2>&1          # backstop
B=smartpick-ext-4731ef21; P=0.0832; T=t3.large
L=contention/queue.log
echo "QUEUE START $(date -u +%FT%TZ)" > $L
python3.11 src/fn_contention.py run --fn gzip --bucket $B --ec2-price $P --ec2-type $T --hybrid-share 0.30 \
    --levels 1,2,4 --reps 3 --out contention/gzip_runs.csv >> $L 2>&1
python3.11 src/fn_contention.py analyse --in contention/gzip_runs.csv --out contention/gzip_summary.csv >> $L 2>&1
echo "QUEUE DONE $(date -u +%FT%TZ)" >> $L
aws s3 cp --recursive contention s3://$B/results/contention/ --quiet >> $L 2>&1 || true
sudo shutdown -h now
