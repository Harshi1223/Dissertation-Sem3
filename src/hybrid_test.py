"""EC2 -> Lambda fan-out test: split postings into slices, invoke Lambda in parallel,
merge the counts, check the merged CSV hash and report wall time and cost.

Usage:
  python3.11 src/hybrid_test.py --bucket BUCKET --total 10000 --slices 4 \
      --expect c07e38a23b7321fa236408fd9c8f9df824d52ce5d949dce70118e045136cf825
"""
import argparse
import base64
import csv
import hashlib
import io
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor

import boto3
from botocore.config import Config

PRICE_PER_GB_S = 0.0000166667   # Lambda x86, us-east-1 (AWS pricing page, 21 Oct 2026)
PRICE_PER_REQUEST = 0.0000002


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--function", default="smartpick-skillcount")
    ap.add_argument("--bucket", required=True)
    ap.add_argument("--key", default="sample_postings.csv")
    ap.add_argument("--total", type=int, default=10000)
    ap.add_argument("--slices", type=int, default=4)
    ap.add_argument("--expect", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    lam = boto3.client("lambda", region_name="us-east-1",
                       config=Config(read_timeout=900, retries={"max_attempts": 0}))
    size = -(-a.total // a.slices)
    ranges = [(i * size, min((i + 1) * size, a.total)) for i in range(a.slices)]

    def call(r):
        t = time.perf_counter()
        resp = lam.invoke(FunctionName=a.function, LogType="Tail",
                          Payload=json.dumps({"bucket": a.bucket, "key": a.key,
                                              "start": r[0], "end": r[1]}))
        body = json.loads(resp["Payload"].read())
        if resp.get("FunctionError") or "errorMessage" in body:
            raise RuntimeError(f"slice {r}: {body}")
        log = base64.b64decode(resp["LogResult"]).decode("utf-8", "replace")
        m = re.search(r"Billed Duration: (\d+) ms", log)
        body["billed_ms"] = int(m.group(1)) if m else None
        body["client_seconds"] = round(time.perf_counter() - t, 3)
        return body

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=a.slices) as ex:
        results = list(ex.map(call, ranges))
    wall = time.perf_counter() - t0

    t1 = time.perf_counter()
    merged = {}
    for r in results:
        for s, c in r["counts"].items():
            merged[s] = merged.get(s, 0) + c
    rows = sorted(merged.items(), key=lambda kv: (-kv[1], kv[0]))
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["skill", "count"])
    w.writerows(rows)
    sha = hashlib.sha256(buf.getvalue().encode("utf-8")).hexdigest()
    merge_s = time.perf_counter() - t1

    mem = results[0]["memory_mb"]
    billed = sum(r["billed_ms"] or 0 for r in results)
    cost = billed / 1000 * mem / 1024 * PRICE_PER_GB_S + len(results) * PRICE_PER_REQUEST
    summary = {
        "slices": a.slices, "total_postings": sum(r["postings"] for r in results),
        "memory_mb": mem, "wall_seconds": round(wall, 3), "merge_seconds": round(merge_s, 4),
        "slice_client_seconds": [r["client_seconds"] for r in results],
        "slice_billed_ms": [r["billed_ms"] for r in results],
        "lambda_cost_usd": round(cost, 6), "csv_sha256": sha,
        "hash_matches_expected": (sha == a.expect) if a.expect else None,
    }
    print(json.dumps(summary, indent=2))
    out = a.out or f"logs/hybrid_{a.slices}slices_{mem}mb.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)


if __name__ == "__main__":
    main()