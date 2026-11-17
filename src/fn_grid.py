"""Run a grid of hybrid configurations of one function workload on THIS EC2 instance.

Same idea, columns and resume logic as grid_run.py; the `workload` column holds the function name.
Resumable: a (type, share, slices, version, repeat) row already in the CSV is skipped.
Order within each repeat is shuffled with a fixed seed (42 + repeat).

The expected hash comes from data/expected_<fn>_<items>.txt (made by `fn_run.py reference`).
If that file does not exist, the first EC2-only run is used as the reference.

Example (t3.large at $0.0832/h, 3 repeats):
  python3.11 src/fn_grid.py --fn gzip --bucket smartpick-ext-4731ef21 --ec2-price 0.0832 --repeats 3
"""
import argparse
import csv
import itertools
import os
import random
import time
import urllib.request

import fn_bench
import fn_run

FIELDS = ["ec2_type", "ec2_price_usd_per_hour", "ec2_share", "ec2_workers", "lambda_slices",
          "lambda_version", "lambda_memory_mb", "repeat", "wall_seconds", "ec2_part_seconds",
          "lambda_part_seconds", "lambda_billed_ms_total", "ec2_cost_usd", "lambda_cost_usd",
          "total_cost_usd", "hash_ok", "timestamp", "workload"]


def detect_instance_type():
    """Ask the EC2 metadata service (IMDSv2) for this instance's type."""
    try:
        req = urllib.request.Request("http://169.254.169.254/latest/api/token", method="PUT",
                                     headers={"X-aws-ec2-metadata-token-ttl-seconds": "60"})
        token = urllib.request.urlopen(req, timeout=2).read().decode()
        req = urllib.request.Request("http://169.254.169.254/latest/meta-data/instance-type",
                                     headers={"X-aws-ec2-metadata-token": token})
        return urllib.request.urlopen(req, timeout=2).read().decode()
    except Exception:
        return ""


def key_of(itype, share, slices, version, rep):
    return (itype, f"{float(share):g}", str(int(slices)), str(version), str(rep))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fn", required=True, choices=sorted(fn_bench.ITEMS))
    ap.add_argument("--bucket", required=True)
    ap.add_argument("--ec2-price", type=float, required=True, help="USD per hour for THIS instance type")
    ap.add_argument("--ec2-type", default="", help="override auto-detection")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--shares", default="0,0.1,0.2,0.3,0.5,1")
    ap.add_argument("--slices", default="8")
    ap.add_argument("--versions", default="3,5", help="Lambda versions: 3 = 1769 MB, 5 = 2048 MB")
    ap.add_argument("--total", type=int, default=0, help="number of items (default per function)")
    ap.add_argument("--lambda-function", default=fn_run.DEFAULT_LAMBDA)
    ap.add_argument("--out", default="", help="results CSV (default results/fn_grid_<fn>.csv)")
    a = ap.parse_args()
    total = a.total or fn_bench.DEFAULT_ITEMS[a.fn]
    out = a.out or f"results/fn_grid_{a.fn}.csv"

    itype = a.ec2_type or detect_instance_type()
    if not itype:
        raise SystemExit("Could not detect the instance type; pass --ec2-type")
    shares = [float(x) for x in a.shares.split(",")]
    slices = [int(x) for x in a.slices.split(",")]
    versions = a.versions.split(",")

    configs = []
    for f in shares:
        if f >= 1:
            configs.append((1.0, 0, "-"))          # EC2 only: slices/version do not apply
        else:
            configs += [(f, s, v) for s, v in itertools.product(slices, versions)]

    done = set()
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    if os.path.exists(out):
        with open(out, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                done.add(key_of(r["ec2_type"], r["ec2_share"], r["lambda_slices"],
                                r["lambda_version"], r["repeat"]))
    new_file = not os.path.exists(out)

    todo = []
    for rep in range(1, a.repeats + 1):
        order = configs[:]
        random.Random(42 + rep).shuffle(order)
        todo += [(rep, c) for c in order if key_of(itype, c[0], c[1], c[2], rep) not in done]
    print(f"{itype} [{a.fn}, {total} items]: {len(configs)} configurations x {a.repeats} repeats; "
          f"{len(todo)} runs to do", flush=True)

    expect = fn_run.load_expected(a.fn, total)
    if expect is None:                                  # no reference file: make one with an EC2-only run
        r0 = fn_run.run(a.fn, a.bucket, a.ec2_price, 1.0, 0, "3", itype, total=total,
                        function=a.lambda_function, expect="", tag=f"{itype}_ref")
        expect = r0["csv_sha256"]
        fn_run.save_expected(a.fn, total, expect)
        print(f"  no reference file: EC2-only run saved hash {expect[:16]}... "
              f"(compare it with `fn_run.py reference` when you can)", flush=True)
    with open(out, "a", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        if new_file:
            wr.writeheader()
        for i, (rep, (f, s, v)) in enumerate(todo, 1):
            r = fn_run.run(a.fn, a.bucket, a.ec2_price, f, s, v if v != "-" else "3", itype,
                           total=total, function=a.lambda_function, expect=expect,
                           tag=f"{itype}_{rep}")
            wr.writerow({
                "ec2_type": itype, "ec2_price_usd_per_hour": a.ec2_price, "ec2_share": f,
                "ec2_workers": r["ec2_workers"], "lambda_slices": r["lambda_slices"],
                "lambda_version": v if r["lambda_slices"] else "-",
                "lambda_memory_mb": r["lambda_memory_mb"], "repeat": rep,
                "wall_seconds": r["wall_seconds"], "ec2_part_seconds": r["ec2_part_seconds"],
                "lambda_part_seconds": r["lambda_part_seconds"],
                "lambda_billed_ms_total": r["lambda_billed_ms_total"],
                "ec2_cost_usd": r["ec2_cost_usd"], "lambda_cost_usd": r["lambda_cost_usd"],
                "total_cost_usd": r["total_cost_usd"], "hash_ok": r["hash_matches_expected"],
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), "workload": a.fn})
            fh.flush()
            flag = "" if r["hash_matches_expected"] else "  <-- HASH MISMATCH"
            print(f"[{i}/{len(todo)}] rep{rep} f={f} s={s} v={v}: {r['wall_seconds']}s "
                  f"${r['total_cost_usd']}{flag}", flush=True)


if __name__ == "__main__":
    main()
