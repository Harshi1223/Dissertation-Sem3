#!/bin/bash
# Run on the SplitServe VM after vm_setup.sh. Packages the Spark jars (Lambda layer) and the Java 8 handler,
# and uploads both to S3. Usage: BUCKET=<your-bucket> bash lambda_package.sh
set -euo pipefail
: "${BUCKET:?set BUCKET}"
export JAVA_HOME=/usr/lib/jvm/java-1.8.0-amazon-corretto
cd ~/splitserve
# 1. Layer: jars must unpack to /opt/jars/ (spark.lambda.classpath=/opt/jars/*)
rm -rf ~/layer && mkdir -p ~/layer/jars
cp assembly/target/scala-2.11/jars/*.jar ~/layer/jars/
(cd ~/layer && zip -qr ~/splitserve-jars-layer.zip jars)
du -sh ~/layer ~/splitserve-jars-layer.zip      # unzipped size must stay under 250 MB with the handler
# 2. Handler jar (Java 8, example.SplitServe::handleRequest)
cd bin/LambdaCode/SplitServeLambdaFunction
../../../build/mvn -q -DskipTests clean package
ls target/*.jar
aws s3 cp ~/splitserve-jars-layer.zip s3://$BUCKET/splitserve/layer.zip
aws s3 cp target/split-serve-1.0.jar s3://$BUCKET/splitserve/handler.jar || aws s3 cp $(ls target/*.jar | head -1) s3://$BUCKET/splitserve/handler.jar
