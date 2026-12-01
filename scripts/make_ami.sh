#!/bin/bash
# Builds a machine image that already has python3.11, nodejs and the libraries. Run in CloudShell (about 10-15 min).
# Stops at the first problem and never deletes the builder unless the image was made.
B=${BUCKET:?set BUCKET}
: "${AMI:?set AMI}" "${SUBNET:?set SUBNET}" "${SG:?set SG}" "${KEY:?set KEY}" "${PROFILE:?set PROFILE}"
R=us-east-1
aws s3 rm s3://$B/builder_ok.txt >/dev/null 2>&1
cat > /tmp/ud_builder.sh <<EOF
#!/bin/bash
exec > /var/log/builder.log 2>&1
export AWS_DEFAULT_REGION=us-east-1
dnf install -y python3.11 python3.11-pip tar nodejs
python3.11 -m pip install numpy==1.26.4 Pillow==10.4.0 pyaes==1.6.1 boto3
if python3.11 -c "import numpy, PIL, pyaes, boto3" && node -v; then echo ok > /tmp/ok.txt; aws s3 cp /tmp/ok.txt s3://$B/builder_ok.txt; fi
shutdown -h now
EOF
ID=$(aws ec2 run-instances --region $R --image-id $AMI --instance-type t3.large \
  --subnet-id $SUBNET --security-group-ids $SG --key-name $KEY \
  --iam-instance-profile Name=$PROFILE --instance-initiated-shutdown-behavior stop \
  --user-data file:///tmp/ud_builder.sh --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=fn-ami-builder}]" \
  --query 'Instances[0].InstanceId' --output text) || { echo "FAILED to start builder"; exit 1; }
echo "builder $ID"
S=""
for i in $(seq 1 80); do
  S=$(aws ec2 describe-instances --region $R --instance-ids $ID --query 'Reservations[0].Instances[0].State.Name' --output text)
  [ "$S" = "stopped" ] && break
  [ "$S" = "terminated" ] && { echo "FAILED: builder terminated"; exit 1; }
  sleep 15
done
[ "$S" = "stopped" ] || { echo "FAILED: builder is '$S' after 20 min; it was NOT deleted ($ID)"; exit 1; }
aws s3 ls s3://$B/builder_ok.txt >/dev/null 2>&1 || { echo "FAILED: software install did not finish OK; builder $ID kept stopped"; exit 1; }
echo "software installed OK"
AMI=$(aws ec2 create-image --region $R --instance-id $ID --name fn-relay-prebaked-$(date +%s) --query ImageId --output text) || { echo "FAILED to create image; builder $ID kept"; exit 1; }
echo "image $AMI"
for i in $(seq 1 80); do
  S=$(aws ec2 describe-images --region $R --image-ids $AMI --query 'Images[0].State' --output text)
  [ "$S" = "available" ] && break
  [ "$S" = "failed" ] && { echo "FAILED: image failed; builder $ID kept"; exit 1; }
  sleep 15
done
[ "$S" = "available" ] || { echo "FAILED: image still '$S'; builder $ID kept"; exit 1; }
aws ec2 terminate-instances --region $R --instance-ids $ID >/dev/null
echo "READY: $AMI"
