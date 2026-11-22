#!/bin/bash
# Run in AWS CloudShell (us-east-1). Creates a NEW Lambda function smartpick-fn-new and leaves the existing functions untouched.
# Versions mirror the existing scheme: version 1 = 512 MB, 2 = 1024 MB, 3 = 1769 MB (the default used by the tools).
set -e
R=us-east-1; N=smartpick-fn-new; B=smartpick-ext-4731ef21
ROLE=$(aws lambda get-function-configuration --region $R --function-name smartpick-fn --query Role --output text)
HANDLER=$(aws lambda get-function-configuration --region $R --function-name smartpick-fn --query Handler --output text)
RUNTIME=$(aws lambda get-function-configuration --region $R --function-name smartpick-fn --query Runtime --output text)
TIMEOUT=$(aws lambda get-function-configuration --region $R --function-name smartpick-fn --query Timeout --output text)
echo "role=$ROLE handler=$HANDLER runtime=$RUNTIME timeout=$TIMEOUT"
aws lambda create-function --region $R --function-name $N --runtime $RUNTIME --handler $HANDLER --role $ROLE --timeout $TIMEOUT --memory-size 512 --code S3Bucket=$B,S3Key=lambda/fn_lambda_new.zip > /dev/null
aws lambda wait function-active-v2 --region $R --function-name $N
aws lambda publish-version --region $R --function-name $N --query Version --output text
for M in 1024 1769; do
  aws lambda update-function-configuration --region $R --function-name $N --memory-size $M > /dev/null
  aws lambda wait function-updated-v2 --region $R --function-name $N
  aws lambda publish-version --region $R --function-name $N --query Version --output text
done
