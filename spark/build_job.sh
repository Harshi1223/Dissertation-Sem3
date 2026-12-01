#!/bin/bash
# Builds the job jar from SkillCount.java against the SplitServe build, and loads the input into HDFS.
# Run on the SplitServe VM after vm_setup.sh and after "source ~/scripts/start_cluster.sh".
# Needs: ~/SkillCount.java (copy of spark/SkillCount.java), ~/data/postings.txt (made by src/prep_input.py).
set -euo pipefail
export JAVA_HOME=/usr/lib/jvm/java-1.8.0-amazon-corretto
JARS=$HOME/splitserve/assembly/target/scala-2.11/jars
[ -f ~/SkillCount.java ] || { echo "copy spark/SkillCount.java to ~ first"; exit 1; }
[ -f ~/data/postings.txt ] || { echo "make ~/data/postings.txt with src/prep_input.py first"; exit 1; }
rm -rf ~/skillcount && mkdir -p ~/skillcount/classes
$JAVA_HOME/bin/javac -cp "$JARS/*" -d ~/skillcount/classes ~/SkillCount.java
$JAVA_HOME/bin/jar cf ~/skillcount/skillcount.jar -C ~/skillcount/classes .
ls -l ~/skillcount/skillcount.jar
HDFS=$HOME/hadoop-2.7.7/bin/hdfs
$HDFS dfs -mkdir -p /data
$HDFS dfs -put -f ~/data/postings.txt /data/postings.txt
$HDFS dfs -ls /data
echo "postings in the local file: $(wc -l < ~/data/postings.txt)"
