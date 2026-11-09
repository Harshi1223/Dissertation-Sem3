"""Paired validation on a real instance: run several named configurations interleaved, N rounds,
so that drift in Lambda/EC2 speed hits every method equally. Appends to a CSV and prints a summary.

Run ON the EC2 instance of the type being validated (type auto-detected), from the project root:
  python3.11 src/validate_paired.py --bucket BUCKET --ec2-price 0.085 --rounds 10 --out results/validate_c5.csv \
      --config ours=0.1:8:5 --config sp_style=0.3:8:3 --config fixed50=0.5:8:3 \
      --config ec2_only=1:0:- --config lambda_only=0:8:5

Config format: label=ec2_share:lambda_slices:lambda_version   (EC2 only: 1:0:-)
Within each round the order of the configurations is shuffled (seeded), so no method always runs first.
"""
import argparse
import csv
import os
import random
import statistics as st
import time

import hybrid_run
from grid_run import detect_instance_type

FIELDS = ["ec2_type", "label", "round", "ec2_share", "lambda_slices", "lambda_version", "lambda_memory_mb",
          "wall_seconds", "total_cost_usd", "hash_ok", "timestamp"]


def parse(spec):
    label, rest = spec.split("=", 1)
    f, s, v = rest.split(":")
    return label, float(f), int(s), v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bucket", required=True)
    ap.add_argument("--ec2-price", type=float, required=True)
    ap.add_argument("--ec2-type", default="")
    ap.add_argument("--rounds", type=int, default=10)
    ap.add_argument("--config", action="append", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()

    itype = a.ec2_type or detect_instance_type()
    if not itype:
        raise SystemExit("Could not detect the instance type; pass --ec2-type")
    cfgs = [parse(c) for c in a.config]

    done = set()
    new_file = not os.path.exists(a.out)
    if not new_file:
        with open(a.out, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                done.add((r["ec2_type"], r["label"], int(r["round"])))
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)

    with open(a.out, "a", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        if new_file:
            wr.writeheader()
        for rnd in range(1, a.rounds + 1):
            order = cfgs[:]
            random.Random(a.seed + rnd).shuffle(order)
            for label, f, s, v in order:
                if (itype, label, rnd) in done:
                    continue
                r = hybrid_run.run(a.bucket, a.ec2_price, f, s, v if v != "-" else "3", itype)
                wr.writerow({"ec2_type": itype, "label": label, "round": rnd, "ec2_share": f,
                             "lambda_slices": r["lambda_slices"], "lambda_version": v,
                             "lambda_memory_mb": r["lambda_memory_mb"], "wall_seconds": r["wall_seconds"],
                             "total_cost_usd": r["total_cost_usd"], "hash_ok": r["hash_matches_expected"],
                             "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S")})
                fh.flush()
                flag = "" if r["hash_matches_expected"] else "  <-- HASH MISMATCH"
                print(f"round {rnd} {label}: {r['wall_seconds']}s ${r['total_cost_usd']}{flag}", flush=True)
    summarise(a.out)


def summarise(path):
    rows = list(csv.DictReader(open(path, newline="", encoding="utf-8")))
    labels = sorted({r["label"] for r in rows})
    print("\nlabel          n   mean_s  sd_s   mean_$     hash_ok")
    for lb in labels:
        x = [r for r in rows if r["label"] == lb]
        t = [float(r["wall_seconds"]) for r in x]
        c = [float(r["total_cost_usd"]) for r in x]
        ok = sum(r["hash_ok"] == "True" for r in x)
        print(f"{lb:<13}{len(x):>3}  {st.mean(t):6.2f} {st.pstdev(t):5.2f}  {st.mean(c):.5f}   {ok}/{len(x)}")


if __name__ == "__main__":
    main()
