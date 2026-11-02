"""Run a grid of hybrid configurations on THIS EC2 instance and append to a results CSV.

Resumable: a (type, share, slices, version, repeat) row already in the CSV is skipped, so you
can stop and restart. Order within each repeat is shuffled with a fixed seed (42).

Example (t3.large at $0.0832/h, 2 repeats, skill counting):
  python3.11 src/grid_run.py --bucket BUCKET --ec2-price 0.0832 --repeats 2
Second workload (word frequencies; its own results file):
  python3.11 src/grid_run.py --bucket BUCKET --ec2-price 0.0832 --repeats 2 \
      --workload tokens --expect <sha256 of the reference CSV> --out results/grid_tokens.csv
"""
import argparse
import csv
import itertools
import os
import random
import time
import urllib.request

import hybrid_run

OUT = "results/grid.csv"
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
    ap.add_argument("--bucket", required=True)
    ap.add_argument("--ec2-price", type=float, required=True, help="USD per hour for THIS instance type")
    ap.add_argument("--ec2-type", default="", help="override auto-detection")
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument("--shares", default="0,0.1,0.2,0.3,0.5,0.7,1")
    ap.add_argument("--slices", default="4,8")
    ap.add_argument("--versions", default="1,2,3,4")
    ap.add_argument("--workload", choices=("skills", "tokens"), default="skills")
    ap.add_argument("--function", default="", help="Lambda function name (default depends on workload)")
    ap.add_argument("--expect", default=None, help="expected SHA-256 of the result CSV")
    ap.add_argument("--out", default=OUT, help="results CSV to append to")
    a = ap.parse_args()
    out = a.out

    itype = a.ec2_type or detect_instance_type()
    if not itype:
        raise SystemExit("Could not detect the instance type; pass --ec2-type")
    if a.workload == "tokens" and not a.expect:
        raise SystemExit("--workload tokens needs --expect <sha256 of the reference CSV>")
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
        todo += [(rep, c) for c in order
                 if key_of(itype, c[0], c[1], c[2], rep) not in done]
    print(f"{itype} [{a.workload}]: {len(configs)} configurations x {a.repeats} repeats; {len(todo)} runs to do", flush=True)

    with open(out, "a", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        if new_file:
            wr.writeheader()
        for i, (rep, (f, s, v)) in enumerate(todo, 1):
            r = hybrid_run.run(a.bucket, a.ec2_price, f, s, v if v != "-" else "3", itype,
                               function=a.function or None, expect=a.expect, workload=a.workload)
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
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), "workload": a.workload})
            fh.flush()
            flag = "" if r["hash_matches_expected"] else "  <-- HASH MISMATCH"
            print(f"[{i}/{len(todo)}] rep{rep} f={f} s={s} v={v}: {r['wall_seconds']}s "
                  f"${r['total_cost_usd']}{flag}", flush=True)


if __name__ == "__main__":
    main()