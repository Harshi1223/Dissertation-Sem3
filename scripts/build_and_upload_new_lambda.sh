#!/bin/bash
# Run on the controller, inside ~/smartpick-ext (or ~/auto if src/ is there). Builds the Lambda package with the new function
# and uploads it to S3. Deploy it afterwards with deploy_new_lambda.sh (CloudShell).
set -e
cd ~/smartpick-ext
cp ~/auto/src/fn_bench.py ~/auto/src/fn_run.py src/        # new versions copied to ~/auto/src first
bash build_lambda.sh
aws s3 cp fn_lambda.zip s3://smartpick-ext-4731ef21/lambda/fn_lambda_new.zip
