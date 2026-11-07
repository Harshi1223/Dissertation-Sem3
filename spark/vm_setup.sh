#!/bin/bash
# SplitServe VM set-up for the NEW AWS account. Run on a fresh Amazon Linux 2023 t3.large (30 GB gp3).
# Takes about 45 minutes, mostly the Maven build. Copy fixed_mix.patch to ~ first.
# Nothing here contains keys: the VM uses an instance role.
set -euo pipefail
sudo dnf install -y java-1.8.0-amazon-corretto-devel git tar wget
export JAVA_HOME=/usr/lib/jvm/java-1.8.0-amazon-corretto
cd ~
IP=$(hostname -I | awk '{print $1}')

# --- HDFS 2.7.7 (README recommends it); namenode and datanode on this VM, replication 1
[ -d hadoop-2.7.7 ] || { wget -q https://archive.apache.org/dist/hadoop/common/hadoop-2.7.7/hadoop-2.7.7.tar.gz; tar xzf hadoop-2.7.7.tar.gz; }
H=~/hadoop-2.7.7/etc/hadoop
sed -i "s#^export JAVA_HOME=.*#export JAVA_HOME=$JAVA_HOME#" $H/hadoop-env.sh
cat > $H/core-site.xml <<XML
<configuration><property><name>fs.defaultFS</name><value>hdfs://$IP:9000</value></property></configuration>
XML
cat > $H/hdfs-site.xml <<XML
<configuration>
<property><name>dfs.replication</name><value>1</value></property>
<property><name>dfs.namenode.name.dir</name><value>file:///home/ec2-user/hdfs/nn</value></property>
<property><name>dfs.datanode.data.dir</name><value>file:///home/ec2-user/hdfs/dn</value></property>
</configuration>
XML
[ -d ~/hdfs/nn ] || ~/hadoop-2.7.7/bin/hdfs namenode -format -force

# --- SplitServe source (PSU-Cloud/splitserve, commit 28c810a) plus our fixed-mix patch
[ -d splitserve ] || git clone https://github.com/PSU-Cloud/splitserve.git
cd splitserve
git checkout 28c810a
git apply --check ~/fixed_mix.patch && git apply ~/fixed_mix.patch
export MAVEN_OPTS="-Xmx3g -XX:ReservedCodeCacheSize=512m"
./build/mvn -DskipTests clean package 2>&1 | tee ~/build.log
ls assembly/target/scala-2.11/jars | wc -l
ls examples/target/original-spark-examples_2.11-2.1.0.jar
echo "VM build done. Private IP: $IP"
