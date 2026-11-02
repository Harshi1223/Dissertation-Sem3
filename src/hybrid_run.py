"""True hybrid run: EC2 processes its own share of the postings while Lambda
processes the rest in parallel. Merges the counts, checks the CSV hash, and
reports wall time and cost.

Postings [0, ec2_n) are processed on this machine (one process per worker);
postings [ec2_n, total) are split into --lambda-slices slices and sent to Lambda.

Two workloads (--workload): skills (default, as before) and tokens (word frequencies).

Example (30% on EC2, 70% on 6 Lambda slices at 1769 MB = version 3):
  python3.11 src/hybrid_run.py --bucket BUCKET --ec2-price 0.0208 \
      --ec2-share 0.3 --lambda-slices 6 --lambda-version 3 \
      --expect c07e38a23b7321fa236408fd9c8f9df824d52ce5d949dce70118e045136cf825
"""
import argparse
import base64
import csv
import hashlib
import io
import itertools
import json
import multiprocessing as mp
import os
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import boto3
from botocore.config import Config

import workload as w

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.join(HERE, "..", "data", "skills.txt")
PRICE_PER_GB_S = 0.0000166667   # Lambda x86, us-east-1 (AWS pricing page, 21 Oct 2026)
PRICE_PER_REQUEST = 0.0000002
EXPECTED_SHA = "c07e38a23b7321fa236408fd9c8f9df824d52ce5d949dce70118e045136cf825"
DEFAULT_FUNCTION = {"skills": "smartpick-skillcount", "tokens": "smartpick-tokens"}
_LAM = None


def lambda_client():
    global _LAM
    if _LAM is None:
        _LAM = boto3.client("lambda", region_name="us-east-1",
                            config=Config(read_timeout=900, retries={"max_attempts": 0}))
    return _LAM


def ec2_task(args):
    """Process postings [start, end) of a local CSV (runs in a worker process)."""
    path, start, end = args[:3]
    workload = args[3] if len(args) > 3 else "skills"
    t = time.perf_counter()
    n = 0
    if workload == "tokens":
        counts = Counter()
        for raw in itertools.islice(w.read_postings(path), start, end):
            counts.update(w.tokens_of(w.clean(raw)))
            n += 1
        return {"postings": n, "counts": dict(counts), "seconds": round(time.perf_counter() - t, 3)}
    patterns = w.compile_patterns(w.load_skills(SKILLS))
    counts = {s: 0 for s in patterns}
    for raw in itertools.islice(w.read_postings(path), start, end):
        text = w.clean(raw)
        n += 1
        for s, p in patterns.items():
            if p.search(text):
                counts[s] += 1
    return {"postings": n, "counts": counts, "seconds": round(time.perf_counter() - t, 3)}


def split(lo, hi, parts):
    """Split [lo, hi) into `parts` nearly equal ranges."""
    n = hi - lo
    size = -(-n // parts) if parts else 0
    return [(lo + i * size, min(lo + (i + 1) * size, hi)) for i in range(parts) if lo + i * size < hi]


def result_csv(merged, workload):
    """The CSV text whose hash we check."""
    buf = io.StringIO(newline="")
    wr = csv.writer(buf, lineterminator="\n")
    if workload == "tokens":
        wr.writerow(["token", "count"])
        wr.writerows(w.token_rows(merged))
    else:
        wr.writerow(["skill", "count"])
        wr.writerows(sorted(merged.items(), key=lambda kv: (-kv[1], kv[0])))
    return buf.getvalue()


def run(bucket, ec2_price, ec2_share, lambda_slices, lambda_version="3", ec2_type="",
        ec2_workers=None, total=10000, key="sample_postings.csv",
        input_path="data/sample_postings.csv", function=None, expect=None, workload="skills"):
    """Run one configuration and return a summary dict."""
    function = function or DEFAULT_FUNCTION[workload]
    if expect is None:
        expect = EXPECTED_SHA if workload == "skills" else ""
    ec2_workers = ec2_workers or os.cpu_count() or 1
    ec2_n = round(total * ec2_share)
    ec2_ranges = split(0, ec2_n, ec2_workers) if ec2_n else []
    lam_ranges = split(ec2_n, total, lambda_slices) if ec2_n < total else []
    lam = lambda_client()

    def call(r):
        t = time.perf_counter()
        resp = lam.invoke(FunctionName=function, Qualifier=str(lambda_version), LogType="Tail",
                          Payload=json.dumps({"bucket": bucket, "key": key,
                                              "start": r[0], "end": r[1], "workload": workload}))
        body = json.loads(resp["Payload"].read())
        if resp.get("FunctionError") or "errorMessage" in body:
            raise RuntimeError(f"slice {r}: {body}")
        log = base64.b64decode(resp["LogResult"]).decode("utf-8", "replace")
        m = re.search(r"Billed Duration: (\d+) ms", log)
        body["billed_ms"] = int(m.group(1)) if m else 0
        body["client_seconds"] = round(time.perf_counter() - t, 3)
        return body

    t0 = time.perf_counter()
    pool = mp.Pool(len(ec2_ranges)) if ec2_ranges else None
    ec2_async = pool.map_async(ec2_task, [(input_path, s, e, workload) for s, e in ec2_ranges]) if pool else None
    lam_results, lam_wall = [], 0.0
    if lam_ranges:
        with ThreadPoolExecutor(max_workers=len(lam_ranges)) as ex:
            lam_results = list(ex.map(call, lam_ranges))
        lam_wall = time.perf_counter() - t0
    ec2_results = ec2_async.get() if ec2_async else []
    ec2_wall = time.perf_counter() - t0 if ec2_results else 0.0
    if pool:
        pool.close()
        pool.join()
    wall = time.perf_counter() - t0

    merged = {}
    for r in ec2_results + lam_results:
        for s, c in r["counts"].items():
            merged[s] = merged.get(s, 0) + c
    sha = hashlib.sha256(result_csv(merged, workload).encode("utf-8")).hexdigest()

    mem = lam_results[0]["memory_mb"] if lam_results else 0
    billed = sum(r["billed_ms"] for r in lam_results)
    lambda_cost = billed / 1000 * mem / 1024 * PRICE_PER_GB_S + len(lam_results) * PRICE_PER_REQUEST
    ec2_cost = wall / 3600 * ec2_price
    return {
        "ec2_type": ec2_type, "ec2_share": ec2_share, "ec2_workers": len(ec2_ranges),
        "lambda_slices": len(lam_ranges), "lambda_version": str(lambda_version), "lambda_memory_mb": mem,
        "postings": sum(r["postings"] for r in ec2_results + lam_results),
        "wall_seconds": round(wall, 3),
        "ec2_part_seconds": round(ec2_wall, 3), "lambda_part_seconds": round(lam_wall, 3),
        "lambda_billed_ms_total": billed,
        "ec2_cost_usd": round(ec2_cost, 6), "lambda_cost_usd": round(lambda_cost, 6),
        "total_cost_usd": round(ec2_cost + lambda_cost, 6),
        "csv_sha256": sha, "hash_matches_expected": (sha == expect) if expect else None,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workload", choices=("skills", "tokens"), default="skills")
    ap.add_argument("--function", default="")
    ap.add_argument("--bucket", required=True)
    ap.add_argument("--key", default="sample_postings.csv")
    ap.add_argument("--input", default="data/sample_postings.csv", help="local CSV for the EC2 share")
    ap.add_argument("--total", type=int, default=10000)
    ap.add_argument("--ec2-share", type=float, default=0.3, help="fraction of postings done on EC2 (0..1)")
    ap.add_argument("--ec2-workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--lambda-slices", type=int, default=4)
    ap.add_argument("--lambda-version", default="3", help="published Lambda version (memory size)")
    ap.add_argument("--ec2-price", type=float, required=True, help="EC2 USD per hour")
    ap.add_argument("--ec2-type", default="")
    ap.add_argument("--expect", default=None)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    summary = run(a.bucket, a.ec2_price, a.ec2_share, a.lambda_slices, a.lambda_version, a.ec2_type,
                  a.ec2_workers, a.total, a.key, a.input, a.function or None, a.expect, a.workload)
    print(json.dumps(summary, indent=2))
    out = a.out or (f"logs/run_{a.ec2_type or 'ec2'}_f{a.ec2_share}_s{summary['lambda_slices']}"
                    f"_v{a.lambda_version}.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)


if __name__ == "__main__":
    main()