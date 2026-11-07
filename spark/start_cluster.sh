#!/bin/bash
# Run with:  source ~/scripts/start_cluster.sh   (uses the instance role, no keys)
export JAVA_HOME=/usr/lib/jvm/java-1.8.0-amazon-corretto
export AWS_REGION=us-east-1
export HADOOP_HOME=$HOME/hadoop-2.7.7
export SPLITSERVE_HOME=$HOME/splitserve
export IP=$(hostname -I | awk "{print \$1}")


# HDFS
$HADOOP_HOME/sbin/hadoop-daemon.sh start namenode
$HADOOP_HOME/sbin/hadoop-daemon.sh start datanode
$HADOOP_HOME/bin/hdfs dfsadmin -safemode wait
$HADOOP_HOME/bin/hdfs dfs -chmod -R 777 /

# Spark master and worker
$SPLITSERVE_HOME/sbin/start-master.sh --host $IP
$SPLITSERVE_HOME/sbin/start-slave.sh spark://$IP:7077

jps
echo "Master UI: http://$IP:8080"
