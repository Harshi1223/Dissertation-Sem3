"""Runs ON THE NEW VM (started by the user-data script of relay_run.py). Writes ready.json to S3, waits for
assign.json (the chunk ids it must process), processes them on all vCPUs, writes result.json.
"""
import argparse
import json
import multiprocessing as mp
import os
import time

import boto3

import hybrid_run as hr


def work(args):
    bucket, key, n = args
    local = "/tmp/" + key.replace("/", "_")
    t = time.perf_counter()
    boto3.client("s3").download_file(bucket, key, local)
    dl = time.perf_counter() - t
    r = hr.ec2_task((local, 0, n, "skills"))
    r["download_s"] = round(dl, 3)
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bucket", required=True)
    ap.add_argument("--run-prefix", required=True)
    ap.add_argument("--chunks-prefix", required=True)
    ap.add_argument("--chunk-size", type=int, required=True)
    ap.add_argument("--wait-s", type=int, default=2400)
    a = ap.parse_args()
    s3 = boto3.client("s3")
    s3.put_object(Bucket=a.bucket, Key=f"{a.run_prefix}/ready.json", Body=json.dumps({"t": time.time()}).encode())
    deadline = time.time() + a.wait_s
    ids = None
    while time.time() < deadline:
        try:
            ids = json.loads(s3.get_object(Bucket=a.bucket, Key=f"{a.run_prefix}/assign.json")["Body"].read())["chunks"]
            break
        except s3.exceptions.NoSuchKey:
            time.sleep(0.5)
    if ids is None:
        return
    t0 = time.perf_counter()
    merged, posts = {}, 0
    if ids:
        with mp.Pool(os.cpu_count() or 1) as pool:
            res = list(pool.imap_unordered(work, [(a.bucket, f"{a.chunks_prefix}/chunk_{i:03d}.csv", a.chunk_size)
                                                  for i in ids], chunksize=1))
        for r in res:
            posts += r["postings"]
            for s, c in r["counts"].items():
                merged[s] = merged.get(s, 0) + c
    out = {"counts": merged, "postings": posts, "chunks": len(ids), "seconds": round(time.perf_counter() - t0, 3)}
    s3.put_object(Bucket=a.bucket, Key=f"{a.run_prefix}/result.json", Body=json.dumps(out).encode())


if __name__ == "__main__":
    main()
