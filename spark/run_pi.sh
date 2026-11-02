#!/bin/bash
# usage: run_pi.sh <vm> <lambda>
cd ~/splitserve
S=$(date +%s)
./bin/spark-submit --class org.apache.spark.examples.SparkPi --master spark://$IP:7077 \
  --conf spark.splitserve.fixed.vm=$1 --conf spark.splitserve.fixed.lambda=$2 \
  --conf spark.executor.cores=1 \
  --conf spark.dynamicAllocation.maxExecutors=32 \
  --conf spark.dynamicAllocation.executorIdleTimeout=600s \
  --conf spark.lambda.concurrent.requests.max=32 \
  --conf spark.lambda.executor.timeout=600s \
  examples/target/original-spark-examples_2.11-2.1.0.jar 200 > ~/run_$1_$2.log 2>&1
E=$(date +%s)
echo "vm=$1 lambda=$2 VM_registered=$(grep -c 'executorType: VM' ~/run_$1_$2.log) LAMBDA_registered=$(grep -c 'executorType: LAMBDA' ~/run_$1_$2.log) seconds=$((E-S))"
grep "Pi is" ~/run_$1_$2.log
