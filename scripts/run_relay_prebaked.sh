#!/bin/bash
# Run on the Controller (SSH). Usage: bash run_relay_prebaked.sh <ami-id>
# gzip at 20x, relay mode only, 2 repeats, pre-baked image; uploads the CSV to S3 and stops the controller when done.
AMI=$1; B=${BUCKET:?set BUCKET}
: "${SUBNET:?set SUBNET}" "${SG:?set SG}" "${KEY:?set KEY}" "${PROFILE:?set PROFILE}"
cd ~/smartpick-ext && aws s3 cp s3://$B/fn_code5.tgz . && tar xzf fn_code5.tgz
mkdir -p results
nohup python3.11 src/fn_relay.py run --fn gzip --bucket $B --total 14000 --chunks 40 --modes relay --repeats 2 \
  --type t3.large --ec2-price 0.0832 --ami $AMI --prebaked --code-tgz fn_code5.tgz \
  --subnet $SUBNET --sg $SG --key $KEY --profile $PROFILE \
  --timeout 3000 --out results/fn_relay20_prebaked_gzip.csv > relay20_prebaked_gzip.log 2>&1 &
setsid nohup bash -c 'while pgrep -f "[f]n_relay.py run" >/dev/null; do sleep 20; done; aws s3 cp results/fn_relay20_prebaked_gzip.csv s3://'$B'/results/fn_relay/; aws s3 cp relay20_prebaked_gzip.log s3://'$B'/results/fn_relay/; sudo shutdown -h now' >/dev/null 2>&1 &
echo started
