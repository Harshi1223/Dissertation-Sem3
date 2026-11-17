#!/bin/bash
# Run on the controller, inside ~/smartpick-ext. Builds fn_lambda.zip with pinned libraries.
set -e
rm -rf build_fn fn_lambda.zip && mkdir build_fn
pip install --target build_fn --platform manylinux2014_x86_64 --python-version 3.11 \
  --only-binary=:all: --implementation cp "numpy==1.26.4" "Pillow==10.4.0" "pyaes==1.6.1"
cp src/fn_bench.py src/fn_handler.py build_fn/
(cd build_fn && zip -qr ../fn_lambda.zip .)
ls -lh fn_lambda.zip
