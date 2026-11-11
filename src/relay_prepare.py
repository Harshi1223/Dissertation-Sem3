"""Prepare the x10 job for the real relay run (run ON THE CONTROLLER, from the project root):
    python3.11 src/relay_prepare.py --bucket smartpick-ext-4731ef21
Takes the 10,000-posting sample, cuts it into 8 base chunks of 1,250 postings, and uploads 80 chunk objects
(relay/chunks/chunk_000.csv .. chunk_079.csv; chunk i repeats base chunk i % 8), i.e. the job scaled x10 by
repeating the sample. Computes the expected CSV hash for the whole x10 job from the base chunks and stores it
in relay/expected_sha.txt. Counts scale exactly with repetition, so the hash is known in advance.
"""
import argparse
import csv
import hashlib
import multiprocessing as mp
import os
import sys

import boto3

import hybrid_run as hr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bucket", required=True)
    ap.add_argument("--prefix", default="relay")
    ap.add_argument("--src", default="data/sample_postings.csv")
    ap.add_argument("--chunks", type=int, default=80)
    ap.add_argument("--chunk-size", type=int, default=1250)
    a = ap.parse_args()
    base_n = 8
    assert a.chunks % base_n == 0
    csv.field_size_limit(sys.maxsize)
    with open(a.src, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        fields = rd.fieldnames
        rows = [r for _, r in zip(range(base_n * a.chunk_size), rd)]
    assert len(rows) == base_n * a.chunk_size, f"need {base_n * a.chunk_size} postings, found {len(rows)}"
    os.makedirs("/tmp/relay_base", exist_ok=True)
    paths = []
    for b in range(base_n):
        p = f"/tmp/relay_base/base_{b}.csv"
        with open(p, "w", newline="", encoding="utf-8") as f:
            wr = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
            wr.writeheader()
            wr.writerows(rows[b * a.chunk_size:(b + 1) * a.chunk_size])
        paths.append(p)
    s3 = boto3.client("s3")
    for i in range(a.chunks):
        s3.upload_file(paths[i % base_n], a.bucket, f"{a.prefix}/chunks/chunk_{i:03d}.csv")
    print(f"uploaded {a.chunks} chunk objects of {a.chunk_size} postings to s3://{a.bucket}/{a.prefix}/chunks/")
    with mp.Pool(min(base_n, os.cpu_count() or 1)) as pool:
        res = pool.map(hr.ec2_task, [(p, 0, a.chunk_size, "skills") for p in paths])
    merged = {}
    for r in res:
        for s, c in r["counts"].items():
            merged[s] = merged.get(s, 0) + c
    sha1 = hashlib.sha256(hr.result_csv(merged, "skills").encode("utf-8")).hexdigest()
    print("hash of the 10,000-posting sample:", sha1, "OK" if sha1 == hr.EXPECTED_SHA else "<-- DIFFERS from the known reference")
    scale = a.chunks // base_n
    full = hashlib.sha256(hr.result_csv({s: c * scale for s, c in merged.items()}, "skills").encode("utf-8")).hexdigest()
    s3.put_object(Bucket=a.bucket, Key=f"{a.prefix}/expected_sha.txt", Body=full.encode())
    print(f"expected hash for the x{scale} job: {full}  (stored in relay/expected_sha.txt)")


if __name__ == "__main__":
    main()
