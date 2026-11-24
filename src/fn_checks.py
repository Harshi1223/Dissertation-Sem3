"""Checks for the live tool (written 23 Nov 2026). Run ON the instance, from the project root.

  noise   repeat the calibration (one EC2-only run of 10% of the job and one Lambda probe) N times and record
          what the tool would pick each time. Shows how much probe noise moves the pick.
  grid    run every EC2 share of the live tool's grid on the FULL job, several repeats in shuffled order.
          Gives the best share in the grid to compare with the tool's pick.
  serial  serial reference of a large job on one core, then a Lambda-only run of the same job (many small slices)
          checked against it. Validates the hash that the relay runs used (they had no serial reference).

Examples:
  python3.11 src/fn_checks.py noise  --fn sortint --bucket B --ec2-price 0.0832 --ec2-type t3.large --reps 15 --out checks/noise_sortint.csv
  python3.11 src/fn_checks.py grid   --fn wcount  --bucket B --ec2-price 0.0832 --ec2-type t3.large --reps 3  --out checks/grid_wcount.csv
  python3.11 src/fn_checks.py serial --fn gzip    --bucket B --ec2-price 0.0832 --ec2-type t3.large --total 14000 --out checks/serial_gzip_14000.json

Every command appends one row per measurement and skips rows that are already in the file, so an interrupted run can be restarted.
"""
import argparse
import csv
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_auto
import fn_bench
import fn_run

NOISE_FIELDS = ["fn", "rep", "cal_items", "ec2_cal_s", "lambda_cal_s", "red_pp", "pick_eps025", "pick_eps050",
                "pred_wall_eps025", "pred_wall_eps050", "best_pred_wall", "timestamp"]
GRID_FIELDS = ["fn", "rep", "share", "order", "wall_s", "cost_usd", "ec2_part_s", "lambda_part_s", "reduce_s", "hash_ok", "timestamp"]


def _append(path, fields, row):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        if new:
            wr.writeheader()
        wr.writerow(row)
        fh.flush()


def _done(path, keys):
    if not os.path.exists(path):
        return set()
    with open(path, newline="", encoding="utf-8") as fh:
        return {tuple(r[k] for k in keys) for r in csv.DictReader(fh)}


def noise(a):
    fn = a.fn
    total = a.total or fn_bench.DEFAULT_ITEMS[fn]
    n = max(a.lambda_slices, round(total * a.frac))
    mem = fn_auto.MEM_BY_VERSION.get(a.lambda_version, 1769)
    common = dict(ec2_price=a.ec2_price, ec2_type=a.ec2_type, lambda_version=a.lambda_version)
    done = _done(a.out, ["fn", "rep"])
    fn_run.run(fn, a.bucket, ec2_share=0.0, lambda_slices=a.lambda_slices, total=min(a.lambda_slices, n), tag="warm", **common)
    for rep in range(1, a.reps + 1):
        if (fn, str(rep)) in done:
            continue
        ce = fn_run.run(fn, a.bucket, ec2_share=1.0, lambda_slices=0, total=n, tag="cal", **common)
        cl = fn_run.run(fn, a.bucket, ec2_share=0.0, lambda_slices=a.lambda_slices, total=n, tag="cal", **common)
        red_pp = 0.0
        if ce.get("reduce_seconds") or cl.get("reduce_seconds"):
            red_pp = (ce["reduce_seconds"] / max(ce["parts"], 1) + cl["reduce_seconds"] / max(cl["parts"], 1)) / 2
        cal = {"ec2": (n, ce["wall_seconds"] - ce.get("reduce_seconds", 0.0)),
               "lam": (n, cl["wall_seconds"] - cl.get("reduce_seconds", 0.0)), "red_pp": red_pp}
        pred = fn_auto.predict(cal, total, slices=a.lambda_slices)
        cost = fn_auto.est_cost(pred, a.ec2_price, mem, a.lambda_slices)
        s25, best = fn_auto.choose(pred, cost, 0.25)
        s50, _ = fn_auto.choose(pred, cost, 0.5)
        row = {"fn": fn, "rep": rep, "cal_items": n, "ec2_cal_s": round(cal["ec2"][1], 3), "lambda_cal_s": round(cal["lam"][1], 3),
               "red_pp": round(red_pp, 4), "pick_eps025": s25, "pick_eps050": s50,
               "pred_wall_eps025": round(pred[s25][2], 3), "pred_wall_eps050": round(pred[s50][2], 3),
               "best_pred_wall": round(best, 3), "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S")}
        _append(a.out, NOISE_FIELDS, row)
        print(f"{fn} rep {rep}: EC2 {row['ec2_cal_s']} s, Lambda {row['lambda_cal_s']} s -> pick {s25} (eps 0.25), {s50} (eps 0.5)", flush=True)


def grid(a):
    fn = a.fn
    total = a.total or fn_bench.DEFAULT_ITEMS[fn]
    expect = fn_run.load_expected(fn, total)
    if expect is None:
        sys.exit(f"no stored reference for {fn} with {total} items: run fn_run.py reference first")
    common = dict(ec2_price=a.ec2_price, ec2_type=a.ec2_type, lambda_version=a.lambda_version)
    done = _done(a.out, ["fn", "rep", "share"])
    fn_run.run(fn, a.bucket, ec2_share=0.0, lambda_slices=a.lambda_slices, total=min(a.lambda_slices, 8), tag="warm", **common)
    for rep in range(1, a.reps + 1):
        shares = list(fn_auto.SHARES)
        random.Random(1000 * rep + 7).shuffle(shares)
        for order, s in enumerate(shares, 1):
            if (fn, str(rep), str(s)) in done:
                continue
            r = fn_run.run(fn, a.bucket, ec2_share=s, lambda_slices=a.lambda_slices if s < 1 else 0, total=total,
                           expect=expect, tag="grid", **common)
            row = {"fn": fn, "rep": rep, "share": s, "order": order, "wall_s": r["wall_seconds"], "cost_usd": r["total_cost_usd"],
                   "ec2_part_s": r["ec2_part_seconds"], "lambda_part_s": r["lambda_part_seconds"], "reduce_s": r["reduce_seconds"],
                   "hash_ok": r["hash_matches_expected"], "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S")}
            _append(a.out, GRID_FIELDS, row)
            print(f"{fn} rep {rep} share {s}: {r['wall_seconds']} s ${r['total_cost_usd']} hash_ok {r['hash_matches_expected']}", flush=True)


def serial(a):
    fn = a.fn
    total = a.total or fn_bench.DEFAULT_ITEMS[fn]
    ref = fn_run.reference(fn, a.bucket, total)             # one core, saves data/expected_<fn>_<total>.txt
    print(f"serial reference: {total} items in {ref['seconds']} s, sha256 {ref['sha256']}", flush=True)
    r = fn_run.run(fn, a.bucket, ec2_price=a.ec2_price, ec2_share=0.0, lambda_slices=a.serial_slices, total=total,
                   lambda_version=a.lambda_version, ec2_type=a.ec2_type, expect=ref["sha256"], tag="serialchk")
    out = {"fn": fn, "items": total, "serial_seconds": ref["seconds"], "serial_sha256": ref["sha256"],
           "lambda_only_slices": r["lambda_slices"], "lambda_only_wall_s": r["wall_seconds"],
           "lambda_only_sha256": r["csv_sha256"], "hash_matches_serial": r["hash_matches_expected"],
           "all_items_present": r["all_items_present"], "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S")}
    print(json.dumps(out, indent=2), flush=True)
    if a.out:
        os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=2)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("noise", "grid", "serial"))
    ap.add_argument("--fn", required=True)
    ap.add_argument("--bucket", required=True)
    ap.add_argument("--ec2-price", type=float, required=True)
    ap.add_argument("--ec2-type", default="")
    ap.add_argument("--total", type=int, default=0)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--frac", type=float, default=0.10)
    ap.add_argument("--lambda-version", default="3")
    ap.add_argument("--lambda-slices", type=int, default=8)
    ap.add_argument("--serial-slices", type=int, default=40, help="slices for the Lambda-only check in `serial` (small slices stay under the Lambda timeout)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.fn not in fn_bench.ITEMS:
        sys.exit(f"unknown function '{a.fn}'")
    {"noise": noise, "grid": grid, "serial": serial}[a.cmd](a)


if __name__ == "__main__":
    main()
