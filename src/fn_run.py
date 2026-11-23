"""Generic EC2 + Lambda run for the function workloads (same idea as hybrid_run.py).

Items [0, ec2_n) are processed on this machine (one process per worker);
items [ec2_n, total) are split into --lambda-slices slices and sent to Lambda in parallel.
The rows are merged, the CSV hash is checked, and wall time and cost are reported.

Commands:
  prepare    create the S3 inputs for s3xfer and thumb (once)
  calibrate  time a few items on this machine, to choose the number of items
  reference  run all items serially and save the expected hash
  run        one configuration

Examples (on the instance):
  python3.11 src/fn_run.py prepare   --fn s3xfer --bucket smartpick-ext-4731ef21
  python3.11 src/fn_run.py calibrate --fn matmul_l --bucket smartpick-ext-4731ef21
  python3.11 src/fn_run.py reference --fn gzip --bucket smartpick-ext-4731ef21
  python3.11 src/fn_run.py run --fn gzip --bucket smartpick-ext-4731ef21 --ec2-price 0.0832 \
      --ec2-share 0.2 --lambda-slices 8 --lambda-version 3
"""
import argparse
import base64
import json
import multiprocessing as mp
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

import fn_bench

PRICE_PER_GB_S = 0.0000166667   # Lambda x86, us-east-1 (AWS pricing page, 21 Oct 2026)
PRICE_PER_REQUEST = 0.0000002
DEFAULT_LAMBDA = "smartpick-fn"
# forkjob and nodejson were added later: forkjob needs its own Python deployment, nodejson is Node.js.
LAMBDA_FOR = {"forkjob": "smartpick-fn2", "nodejson": "smartpick-fn-node", "sortint": "smartpick-fn-new", "wcount": "smartpick-fn-new"}


def lambda_for(fn, function=None):
    """Lambda function name for fn. An explicit name wins; the default name is mapped per function."""
    return LAMBDA_FOR.get(fn, DEFAULT_LAMBDA) if function in (None, "", DEFAULT_LAMBDA) else function
EXPECTED_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
_LAM = None


def expected_path(fn, total):
    return os.path.join(EXPECTED_DIR, f"expected_{fn}_{total}.txt")


def load_expected(fn, total):
    p = expected_path(fn, total)
    return open(p).read().strip() if os.path.exists(p) else None


def save_expected(fn, total, sha):
    os.makedirs(EXPECTED_DIR, exist_ok=True)
    with open(expected_path(fn, total), "w") as f:
        f.write(sha + "\n")


def _invoke(function, version, payload):
    """Call Lambda. Returns (body dict, billed_ms). Replaced by a fake in tests."""
    import boto3
    from botocore.config import Config
    global _LAM
    if _LAM is None:
        _LAM = boto3.client("lambda", region_name="us-east-1",
                            config=Config(read_timeout=900, retries={"max_attempts": 0}))
    resp = _LAM.invoke(FunctionName=function, Qualifier=str(version), LogType="Tail",
                       Payload=json.dumps(payload))
    body = json.loads(resp["Payload"].read())
    if resp.get("FunctionError") or "errorMessage" in body:
        raise RuntimeError(f"slice {payload['start']}-{payload['end']}: {body}")
    log = base64.b64decode(resp["LogResult"]).decode("utf-8", "replace")
    m = re.search(r"Billed Duration: (\d+) ms", log)
    return body, int(m.group(1)) if m else 0


def ec2_task(args):
    """Process items [start, end) in a worker process."""
    fn, start, end, bucket, tag = args
    t = time.perf_counter()
    rows = fn_bench.process(fn, start, end, fn_bench.make_ctx(bucket, tag))
    return {"items": len(rows), "rows": rows, "seconds": round(time.perf_counter() - t, 3)}


def split(lo, hi, parts):
    """Split [lo, hi) into `parts` nearly equal ranges."""
    n = hi - lo
    size = -(-n // parts) if parts else 0
    return [(lo + i * size, min(lo + (i + 1) * size, hi)) for i in range(parts) if lo + i * size < hi]


def run(fn, bucket, ec2_price, ec2_share, lambda_slices, lambda_version="3", ec2_type="",
        ec2_workers=None, total=None, function=None, expect=None, tag="run"):
    """Run one configuration and return a summary dict (same keys as hybrid_run.run, plus fn)."""
    total = total or fn_bench.DEFAULT_ITEMS[fn]
    function = lambda_for(fn, function)
    if expect is None:
        expect = load_expected(fn, total)
    ec2_workers = ec2_workers or os.cpu_count() or 1
    ec2_n = round(total * ec2_share)
    ec2_ranges = split(0, ec2_n, ec2_workers) if ec2_n else []
    lam_ranges = split(ec2_n, total, lambda_slices) if ec2_n < total else []

    def call(r):
        t = time.perf_counter()
        body, billed = _invoke(function, lambda_version,
                               {"fn": fn, "start": r[0], "end": r[1], "bucket": bucket, "tag": tag})
        body["billed_ms"] = billed
        body["client_seconds"] = round(time.perf_counter() - t, 3)
        return body

    t0 = time.perf_counter()
    pool = mp.Pool(len(ec2_ranges)) if ec2_ranges else None
    ec2_async = pool.map_async(ec2_task, [(fn, s, e, bucket, tag) for s, e in ec2_ranges]) if pool else None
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
    rows = [r for part in ec2_results + lam_results for r in part["rows"]]
    red, red_s = None, 0.0                           # final stage (map-reduce functions): runs here, after every slice is done
    if fn in fn_bench.REDUCERS:
        tr = time.perf_counter()
        red = fn_bench.REDUCERS[fn](fn_bench.make_ctx(bucket, tag), ec2_ranges + lam_ranges)
        red_s = time.perf_counter() - tr
    wall = time.perf_counter() - t0
    sha = fn_bench.result_sha(rows, red)
    mem = lam_results[0]["memory_mb"] if lam_results else 0
    billed = sum(r["billed_ms"] for r in lam_results)
    lambda_cost = billed / 1000 * mem / 1024 * PRICE_PER_GB_S + len(lam_results) * PRICE_PER_REQUEST
    ec2_cost = wall / 3600 * ec2_price
    complete = sorted(r[0] for r in rows) == list(range(total))
    return {
        "fn": fn, "ec2_type": ec2_type, "ec2_share": ec2_share, "ec2_workers": len(ec2_ranges),
        "lambda_slices": len(lam_ranges), "lambda_version": str(lambda_version), "lambda_memory_mb": mem,
        "items": len(rows), "items_expected": total, "all_items_present": complete,
        "wall_seconds": round(wall, 3),
        "ec2_part_seconds": round(ec2_wall, 3), "lambda_part_seconds": round(lam_wall, 3),
        "lambda_billed_ms_total": billed, "reduce_seconds": round(red_s, 3), "parts": len(ec2_ranges) + len(lam_ranges),
        "ec2_cost_usd": round(ec2_cost, 6), "lambda_cost_usd": round(lambda_cost, 6),
        "total_cost_usd": round(ec2_cost + lambda_cost, 6),
        "csv_sha256": sha, "hash_matches_expected": ((sha == expect) and complete) if expect else None,
    }


def reference(fn, bucket, total=None):
    """Serial run of every item on this machine; saves the expected hash."""
    total = total or fn_bench.DEFAULT_ITEMS[fn]
    t = time.perf_counter()
    ctx = fn_bench.make_ctx(bucket, "ref")
    rows = fn_bench.process(fn, 0, total, ctx)
    red = fn_bench.REDUCERS[fn](ctx, [(0, total)]) if fn in fn_bench.REDUCERS else None
    sha = fn_bench.result_sha(rows, red)
    save_expected(fn, total, sha)
    return {"fn": fn, "items": total, "seconds": round(time.perf_counter() - t, 2), "sha256": sha}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("prepare", "calibrate", "reference", "run"))
    ap.add_argument("--fn", required=True, choices=sorted(fn_bench.ITEMS))
    ap.add_argument("--bucket", default="")
    ap.add_argument("--total", type=int, default=0)
    ap.add_argument("--ec2-share", type=float, default=0.3)
    ap.add_argument("--ec2-workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--lambda-slices", type=int, default=8)
    ap.add_argument("--lambda-version", default="3")
    ap.add_argument("--lambda-function", default=DEFAULT_LAMBDA)
    ap.add_argument("--ec2-price", type=float, default=0.0832)
    ap.add_argument("--ec2-type", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    if a.fn in fn_bench.NEEDS_S3_INPUT and not a.bucket:
        raise SystemExit(f"{a.fn} needs --bucket")
    total = a.total or fn_bench.DEFAULT_ITEMS[a.fn]
    if a.cmd == "prepare":
        fn_bench.prepare_inputs(a.fn, a.bucket)
        print("inputs created for", a.fn)
    elif a.cmd == "calibrate":
        ctx = fn_bench.make_ctx(a.bucket, "cal")
        s = fn_bench.seconds_per_item(a.fn, ctx)
        print(f"{a.fn}: {s:.4f} s per item on one core; {total} items serial = {s * total:.1f} s, "
              f"on {os.cpu_count()} cores = {s * total / (os.cpu_count() or 1):.1f} s")
    elif a.cmd == "reference":
        print(json.dumps(reference(a.fn, a.bucket, total), indent=2))
    else:
        summary = run(a.fn, a.bucket, a.ec2_price, a.ec2_share, a.lambda_slices, a.lambda_version,
                      a.ec2_type, a.ec2_workers, total, a.lambda_function)
        print(json.dumps(summary, indent=2))
        if a.out:
            with open(a.out, "w", encoding="utf-8") as f:
                json.dump(summary, f, indent=2)


if __name__ == "__main__":
    main()
