#!/bin/bash
# Run in CloudShell (us-east-1). Creates the layer and the spark-lambda function inside the default VPC.
# Usage: BUCKET=<bucket> SUBNETS=subnet-a,subnet-b SG=<security-group-id> ROLE=<lambda-role-arn> bash lambda_create.sh
# ROLE needs AWSLambdaVPCAccessExecutionRole. SG must allow all traffic from/to the SplitServe VM's security group.
set -euo pipefail
: "${BUCKET:?}" "${SUBNETS:?}" "${SG:?}" "${ROLE:?}"
R=us-east-1
LAYER=$(aws lambda publish-layer-version --layer-name splitserve-jars --region $R \
  --content S3Bucket=$BUCKET,S3Key=splitserve/layer.zip --compatible-runtimes java8.al2 \
  --query LayerVersionArn --output text)
aws lambda create-function --function-name spark-lambda --region $R --runtime java8.al2 \
  --handler example.SplitServe::handleRequest --role "$ROLE" --memory-size 1769 --timeout 900 \
  --code S3Bucket=$BUCKET,S3Key=splitserve/handler.jar --layers "$LAYER" \
  --vpc-config SubnetIds=$SUBNETS,SecurityGroupIds=$SG
aws lambda wait function-active-v2 --function-name spark-lambda --region $R
aws lambda get-function-configuration --function-name spark-lambda --region $R --query '[FunctionName,Runtime,MemorySize,Timeout,State]' --output text
