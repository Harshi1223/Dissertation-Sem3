"""Live tool: pick the EC2/Lambda split for a function job, run it, check the prediction, recalibrate if needed.
Run it ON the EC2 instance you want to use (the calibration is measured on this machine).

Steps (printed as they happen):
  1 catalogue   is the function known (fn_bench.ITEMS)?  -> unknown functions are refused
  2 calibrate   one EC2-only run of `--frac` of the job on THIS instance, and one Lambda probe (8 slices) of the same size
  3 select      predicted time of every candidate share = max(EC2 part, Lambda part) + overhead;
                pick the cheapest whose predicted time is within (1 + eps) of the best predicted time
  4 run         run the chosen configuration for the full job
  5 check       predicted vs measured wall time; error above --tol triggers step 6
  6 recalibrate scale the two parts by measured / predicted, select again, and (with --rerun) run the new pick

Example (gzip, t3.large at 0.0832 USD/h, time bound 50% over the best):
  python3.11 src/fn_auto.py --fn gzip --bucket smartpick-ext-4731ef21 --ec2-price 0.0832 --eps 0.5 --compare
"""
import argparse
import json
import os
import sys

import fn_bench
import fn_run

SHARES = [0.0] + [round(0.05 * i, 2) for i in range(1, 11)] + [0.6, 0.7, 0.8, 1.0]   # 0.05 steps up to 0.5 (best shares are 0.15-0.4)
MEM_BY_VERSION = {"1": 512, "2": 1024, "3": 1769, "4": 3008, "5": 2048}


def say(msg):
    print(msg, flush=True)


def predict(cal, total, shares=SHARES, startup=0.3, overhead=0.3, workers=None, slices=8):
    """cal = {'ec2': (items, seconds), 'lam': (items, seconds), 'red_pp': seconds per partial (optional)}
    -> predicted (ec2_part, lambda_part, wall) per share. Functions with a reduce stage add red_pp x number of partials."""
    out = {}
    workers = workers or os.cpu_count() or 1
    red_pp = cal.get("red_pp", 0.0)
    for s in shares:
        e = l = 0.0
        if s > 0:
            n, t = cal["ec2"]
            e = startup + max(t - startup, 0) * (s * total / n)
        if s < 1:
            n, t = cal["lam"]
            l = startup + max(t - startup, 0) * ((1 - s) * total / n)
        parts = (workers if s > 0 else 0) + (slices if s < 1 else 0)
        out[s] = (e, l, max(e, l) + (overhead if 0 < s < 1 else 0.0) + red_pp * parts)
    return out


def est_cost(pred, price_hr, mem_mb, slices):
    """Same form as the analysis: EC2 billed for the whole wall time, Lambda per slice-second."""
    cost = {}
    for s, (e, l, wall) in pred.items():
        lam = slices * (mem_mb / 1024.0) * l * fn_run.PRICE_PER_GB_S + (slices * fn_run.PRICE_PER_REQUEST if s < 1 else 0)
        cost[s] = (price_hr / 3600.0 * wall if s > 0 else 0.0) + lam
    return cost


def choose(pred, cost, eps):
    best = min(w for _, _, w in pred.values())
    ok = [s for s, (_, _, w) in pred.items() if w <= best * (1 + eps)]
    return min(ok, key=lambda s: cost[s]), best


def choose_deadline(pred, cost, deadline):
    """Cheapest share whose predicted time is within the deadline (seconds). If none fits, the fastest share, flagged."""
    ok = [s for s, (_, _, w) in pred.items() if w <= deadline]
    if ok:
        return min(ok, key=lambda s: cost[s]), True
    return min(pred, key=lambda s: pred[s][2]), False


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--fn", required=True)
    ap.add_argument("--bucket", required=True)
    ap.add_argument("--ec2-price", type=float, required=True, help="USD per hour for THIS instance type")
    ap.add_argument("--ec2-type", default="")
    ap.add_argument("--eps", type=float, default=0.5, help="allowed slowdown over the best predicted time")
    ap.add_argument("--frac", type=float, default=0.10, help="fraction of the job used for calibration")
    ap.add_argument("--total", type=int, default=0)
    ap.add_argument("--lambda-version", default="3")
    ap.add_argument("--lambda-slices", type=int, default=8)
    ap.add_argument("--deadline", type=float, default=0.0, help="time limit in seconds; picks the cheapest share predicted to meet it (instead of eps)")
    ap.add_argument("--tol", type=float, default=0.15)
    ap.add_argument("--rerun", action="store_true", help="after recalibrating, run the new pick as well")
    ap.add_argument("--compare", action="store_true", help="also run EC2 only and Lambda only for comparison")
    ap.add_argument("--json", default="", help="write the report to this file")
    a = ap.parse_args(argv)

    say(f"[1 catalogue] function {a.fn}")
    if a.fn not in fn_bench.ITEMS:
        sys.exit(f"unknown function '{a.fn}': known functions are {sorted(fn_bench.ITEMS)}")
    total = a.total or fn_bench.DEFAULT_ITEMS[a.fn]
    mem = MEM_BY_VERSION.get(a.lambda_version, 1769)
    n = max(a.lambda_slices, round(total * a.frac))
    expect = fn_run.load_expected(a.fn, total)
    common = dict(ec2_price=a.ec2_price, ec2_type=a.ec2_type, lambda_version=a.lambda_version)

    say(f"[2 calibrate] {n} of {total} items ({a.frac:.0%}), EC2 only and Lambda probe")
    fn_run.run(a.fn, a.bucket, ec2_share=0.0, lambda_slices=a.lambda_slices, total=min(a.lambda_slices, n), tag="warm", **common)  # warm-up
    ce = fn_run.run(a.fn, a.bucket, ec2_share=1.0, lambda_slices=0, total=n, tag="cal", **common)
    cl = fn_run.run(a.fn, a.bucket, ec2_share=0.0, lambda_slices=a.lambda_slices, total=n, tag="cal", **common)
    # a reduce stage (wcount) is not part of the item work: take it out of the two times and model it per partial
    red_pp = 0.0
    if ce.get("reduce_seconds") or cl.get("reduce_seconds"):
        red_pp = (ce["reduce_seconds"] / max(ce["parts"], 1) + cl["reduce_seconds"] / max(cl["parts"], 1)) / 2
    cal = {"ec2": (n, ce["wall_seconds"] - ce.get("reduce_seconds", 0.0)), "lam": (n, cl["wall_seconds"] - cl.get("reduce_seconds", 0.0)), "red_pp": red_pp}
    say(f"  EC2 {cal['ec2'][1]:.2f} s, Lambda {cal['lam'][1]:.2f} s for {n} items")
    cal_cost = ce["total_cost_usd"] + cl["total_cost_usd"]

    pred = predict(cal, total, slices=a.lambda_slices)
    cost = est_cost(pred, a.ec2_price, mem, a.lambda_slices)
    share, best = choose(pred, cost, a.eps)
    if a.deadline:
        share, met = choose_deadline(pred, cost, a.deadline)
        if not met:
            say(f"  WARNING: no share is predicted to meet {a.deadline:.0f} s; using the fastest (share {share}, {pred[share][2]:.1f} s)")
    say("[3 select] predicted wall time / cost per EC2 share")
    for s in SHARES:
        mark = "  <- pick" if s == share else ""
        say(f"  share {s:.2f}: {pred[s][2]:7.1f} s  ${cost[s]:.5f}{mark}")
    say(f"  bound: within {(1 + a.eps) * best:.1f} s ({a.eps:.0%} over the best predicted {best:.1f} s)")

    say(f"[4 run] share {share} on the full job")
    r = fn_run.run(a.fn, a.bucket, ec2_share=share, lambda_slices=a.lambda_slices if share < 1 else 0, total=total, expect=expect, tag="auto", **common)
    err = abs(pred[share][2] - r["wall_seconds"]) / r["wall_seconds"]
    say(f"  measured {r['wall_seconds']:.1f} s, ${r['total_cost_usd']:.5f}, hash ok: {r['hash_matches_expected']}")
    say(f"[5 check] predicted {pred[share][2]:.1f} s vs measured {r['wall_seconds']:.1f} s: error {err:.1%} (tolerance {a.tol:.0%})")

    report = {"fn": a.fn, "total": total, "eps": a.eps, "calibration": cal, "calibration_cost_usd": round(cal_cost, 6),
              "pick_share": share, "predicted_wall": pred[share][2], "run": r, "error": err, "recalibrated": False}
    if err > a.tol:
        say("[6 recalibrate] error above tolerance: scaling the model by measured / predicted")
        fe = r["ec2_part_seconds"] / pred[share][0] if pred[share][0] and r["ec2_part_seconds"] else 1.0
        fl = r["lambda_part_seconds"] / pred[share][1] if pred[share][1] and r["lambda_part_seconds"] else 1.0
        cal2 = {"ec2": (n, cal["ec2"][1] * fe), "lam": (n, cal["lam"][1] * fl), "red_pp": cal["red_pp"]}
        pred2 = predict(cal2, total, slices=a.lambda_slices); cost2 = est_cost(pred2, a.ec2_price, mem, a.lambda_slices)
        share2, best2 = choose(pred2, cost2, a.eps)
        say(f"  factors: EC2 x{fe:.2f}, Lambda x{fl:.2f}; new pick share {share2} (was {share})")
        report.update(recalibrated=True, new_pick_share=share2, factors={"ec2": fe, "lambda": fl})
        if a.rerun and share2 != share:
            r2 = fn_run.run(a.fn, a.bucket, ec2_share=share2, lambda_slices=a.lambda_slices if share2 < 1 else 0, total=total, expect=expect, tag="auto2", **common)
            say(f"  re-run: {r2['wall_seconds']:.1f} s, ${r2['total_cost_usd']:.5f}, hash ok: {r2['hash_matches_expected']}")
            report["rerun"] = r2
    else:
        say("[6 recalibrate] not needed")
    if a.compare:
        say("[compare] EC2 only and Lambda only on the full job")
        for name, sh in (("EC2 only", 1.0), ("Lambda only", 0.0)):
            c = fn_run.run(a.fn, a.bucket, ec2_share=sh, lambda_slices=a.lambda_slices if sh < 1 else 0, total=total, expect=expect, tag="cmp", **common)
            say(f"  {name}: {c['wall_seconds']:.1f} s, ${c['total_cost_usd']:.5f}")
            report[name] = c
    say(f"summary: pick share {share}: {r['wall_seconds']:.1f} s, ${r['total_cost_usd']:.5f} (calibration cost ${cal_cost:.5f})")
    if a.json:
        with open(a.json, "w") as f:
            json.dump(report, f, indent=2, default=str)
    return report


if __name__ == "__main__":
    main()
