#!/bin/bash
# usage: run_skills.sh <vm> <lambda> [partitions=16]
# Runs the Spark skills job with a fixed number of VM and Lambda executors and appends one row to
# ~/results/spark_runs.csv. Needs: source ~/scripts/start_cluster.sh, and the AWS credentials exported
# (eval "$(aws configure export-credentials --format env)").
EXPECT=c07e38a23b7321fa236408fd9c8f9df824d52ce5d949dce70118e045136cf825
VM=$1; LAM=$2; P=${3:-16}
mkdir -p ~/results
CSV=~/results/spark_runs.csv
[ -f $CSV ] || echo "timestamp,vm,lambda,partitions,executors_registered,ctx_init_s,executor_wait_s,job_s,wall_s,hash_ok" > $CSV
OUT=~/out_${VM}_${LAM}.csv; LOG=~/runlog_${VM}_${LAM}.log
cd ~/splitserve
TS=$(date +%Y-%m-%dT%H:%M:%S); S=$(date +%s.%N)
./bin/spark-submit --class SkillCount --master spark://$IP:7077 \
  --conf spark.splitserve.fixed.vm=$VM --conf spark.splitserve.fixed.lambda=$LAM \
  --conf spark.executor.cores=1 \
  --conf spark.dynamicAllocation.maxExecutors=32 \
  --conf spark.dynamicAllocation.executorIdleTimeout=600s \
  --conf spark.lambda.concurrent.requests.max=32 \
  --conf spark.lambda.executor.timeout=600s \
  ~/skillcount/skillcount.jar hdfs://$IP:9000/data/postings.txt ~/data/skills.txt $P $OUT > $LOG 2>&1
E=$(date +%s.%N)
WALL=$(python3 -c "print(round($E-$S))")
REG=$(( $(grep -c 'executorType: VM' $LOG) + $(grep -c 'executorType: LAMBDA' $LOG) ))
CTX=$(grep -o 'ctx_init_s=[0-9.]*' $LOG | cut -d= -f2); JOB=$(grep -o 'job_s=[0-9.]*' $LOG | cut -d= -f2)
if [ -f $OUT ] && [ "$(sha256sum $OUT | cut -d' ' -f1)" = "$EXPECT" ]; then OK=True; else OK=False; fi
WAITS=$(python3 -c "print(round(max(0,$WALL-${CTX:-0}-${JOB:-0}),3))")
echo "$TS,$VM,$LAM,$P,$REG,${CTX:-},$WAITS,${JOB:-},$WALL,$OK" >> $CSV
echo "vm=$VM lambda=$LAM registered=$REG ctx=${CTX:-NA} job=${JOB:-NA} wall=$WALL hash_ok=$OK"
