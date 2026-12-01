#!/bin/bash
# Collects the measured grid (8 functions) and the short calibration runs (5, 10 and 25% of the job, 6 functions)
# on one new EC2 instance per type. Run in AWS CloudShell (or any shell with the AWS CLI). Each instance installs the
# software, runs everything, uploads its CSV files to s3://$BUCKET/results/fn_grid/<type>/ and terminates itself.
#
#   export BUCKET=<bucket> AMI=<Amazon Linux 2023 image id> SUBNET=<subnet id> SG=<security group id> \
#          KEY=<key pair name> PROFILE=<instance profile name>
#   bash scripts/collect_grid.sh                 # all ten types
#   bash scripts/collect_grid.sh t3.large        # one type
#
# Needs fn_code4.tgz (src/ and data/ of the project) in the bucket (manual Section 6.2) and a Lambda concurrency
# quota above 100 when several types run at the same time (8 Lambda slices per run). Each type takes about 1.5 to 2 hours.
set -e
B=${BUCKET:?set BUCKET}
: "${AMI:?set AMI}" "${SUBNET:?set SUBNET}" "${SG:?set SG}" "${KEY:?set KEY}" "${PROFILE:?set PROFILE}"
R=us-east-1
TYPES="t3.large:0.0832 t3a.large:0.0752 m5.large:0.096 m6i.large:0.096 m7i.large:0.1008 c5.large:0.085 c6i.large:0.085 c7i.large:0.08925 c7a.large:0.10264 r6i.large:0.126"
GRID_FNS="matmul_s matmul_l gzip pyaes s3xfer thumb forkjob nodejson"
CAL_FNS="matmul_s matmul_l gzip pyaes s3xfer thumb"
[ -n "$1" ] && TYPES=$(for t in $TYPES; do case $t in $1:*) echo $t;; esac; done)
for TP in $TYPES; do
  T=${TP%%:*}; P=${TP##*:}
  U=/tmp/ud_grid_$T.sh
  {
    echo '#!/bin/bash'
    echo 'exec > /var/log/grid_boot.log 2>&1'
    echo '(sleep 12600; shutdown -h now) &'                       # safety stop after 3.5 hours
    echo 'export AWS_DEFAULT_REGION=us-east-1'
    echo 'dnf install -y python3.11 python3.11-pip tar nodejs'
    echo 'mkdir -p /root/w && cd /root/w'
    echo "aws s3 cp s3://$B/fn_code4.tgz . && tar xzf fn_code4.tgz"
    echo 'python3.11 -m pip install numpy==1.26.4 Pillow==10.4.0 pyaes==1.6.1 boto3'
    echo 'mkdir -p results/grid results/cal'
    for FN in $GRID_FNS; do
      echo "python3.11 src/fn_grid.py --fn $FN --bucket $B --ec2-price $P --repeats 3 --out results/grid/fn_grid_$FN.csv"
    done
    for FN in $CAL_FNS; do
      for PCT in 5 10 25; do
        echo "N=\$(PYTHONPATH=src python3.11 -c \"import fn_bench; print(round(fn_bench.DEFAULT_ITEMS['$FN'] * $PCT / 100))\")"
        echo "python3.11 src/fn_grid.py --fn $FN --bucket $B --ec2-price $P --repeats 3 --shares 1 --total \$N --out results/cal/fn_cal_${PCT}pct_$FN.csv"
      done
    done
    echo "aws s3 cp results s3://$B/results/fn_grid/$T/ --recursive"
    echo 'shutdown -h now'
  } > $U
  aws ec2 run-instances --region $R --image-id $AMI --instance-type $T \
    --subnet-id $SUBNET --security-group-ids $SG --key-name $KEY \
    --iam-instance-profile Name=$PROFILE --instance-initiated-shutdown-behavior terminate \
    --user-data file://$U --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=fn-grid-$T}]" \
    --query 'Instances[0].InstanceId' --output text
done
