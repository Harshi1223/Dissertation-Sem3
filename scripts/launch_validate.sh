#!/bin/bash
# Phase 9: fresh paired validation + drift check on m6i.large and c7i.large (8 functions, 3 repeats).
# Run in AWS CloudShell. Needs fn_code4.tgz (src/ and data/ of the project, see manual Section 6.2) already in the bucket. Instances shut themselves down.
B=${BUCKET:?set BUCKET}
: "${AMI:?set AMI (Amazon Linux 2023 image id)}" "${SUBNET:?set SUBNET}" "${SG:?set SG}" "${KEY:?set KEY (key pair name)}" "${PROFILE:?set PROFILE (instance profile name)}"
make_ud () {   # $1=type  $2=price  then lines "fn share version-list"
  T=$1; P=$2; shift 2
  U=/tmp/ud_$T.sh
  {
    echo '#!/bin/bash'
    echo 'exec > /var/log/validate_boot.log 2>&1'
    echo '(sleep 5400; shutdown -h now) &'
    echo 'export AWS_DEFAULT_REGION=us-east-1'
    echo 'dnf install -y python3.11 python3.11-pip tar nodejs'
    echo 'mkdir -p /root/w && cd /root/w'
    echo "aws s3 cp s3://$B/fn_code4.tgz . && tar xzf fn_code4.tgz"
    echo 'python3.11 -m pip install numpy==1.26.4 Pillow==10.4.0 pyaes==1.6.1 boto3'
    echo 'mkdir -p results'
    while read FN SH VS; do
      echo "python3.11 src/fn_grid.py --fn $FN --bucket $B --ec2-price $P --repeats 3 --shares 0,$SH,1 --versions $VS --out results/fn_grid_$FN.csv"
    done
    echo "aws s3 cp results s3://$B/results/fn_validate/$T/ --recursive"
    echo 'shutdown -h now'
  } > $U
}
make_ud m6i.large 0.096 <<EOF
matmul_s 0.5 3
matmul_l 0.3 3,5
gzip 0.3 3
pyaes 0.3 3
s3xfer 0.1 3,1
thumb 0.3 3
forkjob 0.3 3
nodejson 0.2 3
EOF
make_ud c7i.large 0.08925 <<EOF
matmul_s 0.5 3
matmul_l 0.5 3
gzip 0.3 3
pyaes 0.3 3
s3xfer 0.1 3,1
thumb 0.3 3
forkjob 0.3 3
nodejson 0.3 3
EOF
for T in m6i.large c7i.large; do
  aws ec2 run-instances --region us-east-1 --image-id $AMI --instance-type $T \
    --subnet-id $SUBNET --security-group-ids $SG --key-name $KEY \
    --iam-instance-profile Name=$PROFILE --instance-initiated-shutdown-behavior terminate \
    --user-data file:///tmp/ud_$T.sh --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=fn-validate-$T}]" \
    --query 'Instances[0].InstanceId' --output text
done
