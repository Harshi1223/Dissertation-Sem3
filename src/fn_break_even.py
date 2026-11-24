"""Break-even analysis for the live tool's calibration (written 23 Nov 2026). Run from the project root:

    python3 src/fn_break_even.py

For every live run that also measured EC2-only and Lambda-only on the full job, compare the one-off calibration cost with the
per-job saving of the pick over each default:
  saving vs Lambda-only = Lambda-only cost - pick cost      (break-even jobs = calibration cost / saving, if the saving is positive)
  saving vs EC2-only    = EC2-only cost - pick cost         (negative = the pick costs more but is faster)
Reads results/fn_new/fn_auto_*_runs.csv and results/fn_raw/overnight_queue/auto_*.json.
Writes results/new_analysis/break_even_runs.csv (one row per run) and break_even_summary.csv (mean per instance and function).
The overnight_queue JSON files have an empty ec2_type field (the flag was not passed). The instance is identified from the
EC2 price those runs were billed at (EC2-only cost / EC2-only time) against docs/prices.md, and cross-checked with
results/fn_raw/overnight_queue/README.txt ("All on a t3.large controller"). If the implied price matches no listed type, the label is 'unknown'.
Calibration cost here is the EC2 10% run plus the Lambda probe, as reported by fn_auto.py.
"""
import csv, glob, json, os, statistics as st
from collections import defaultdict

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
NEW = os.path.join(ROOT, "results", "fn_new")
RAW = os.path.join(ROOT, "results", "fn_raw", "overnight_queue")
OUT = os.path.join(ROOT, "results", "new_analysis")


PRICES = {"t3.large": 0.0832, "t3.2xlarge": 0.3328, "m6i.xlarge": 0.192, "c7i.2xlarge": 0.357}


def instance_from_price(cost, secs):
    """Name the instance whose hourly price matches what the EC2-only run was billed (within 1%)."""
    implied = cost / secs * 3600
    for name, price in PRICES.items():
        if abs(implied - price) / price < 0.01:
            return name, implied
    return "unknown", implied


def load():
    rows = []

    def add(src, inst, fn, eps, share, t, c, cal, lt, lc, et, ec):
        rows.append(dict(source=src, instance=inst, fn=fn, eps=eps, pick_share=share, pick_time_s=t, pick_cost=c,
                         calibration_cost=cal, lambda_time_s=lt, lambda_cost=lc, ec2_time_s=et, ec2_cost=ec))
    p = os.path.join(NEW, "fn_auto_sortint_wcount_runs.csv")
    for r in csv.DictReader(open(p)):
        add(os.path.basename(p), "t3.large", r["fn"], float(r["eps"]), float(r["ec2_share_pick"]), float(r["measured_s"]),
            float(r["pick_cost_usd"]), float(r["calibration_cost_usd"]), float(r["lambda_only_s"]), float(r["lambda_only_usd"]),
            float(r["ec2_only_s"]), float(r["ec2_only_usd"]))
    p = os.path.join(NEW, "fn_auto_m6i_runs.csv")
    for r in csv.DictReader(open(p)):
        add(os.path.basename(p), "m6i.xlarge", r["fn"], float(r["eps"]), float(r["pick_share"]), float(r["time_s"]),
            float(r["cost_usd"]), float(r["calibration_cost_usd"]), float(r["lambda_only_time_s"]), float(r["lambda_only_cost_usd"]),
            float(r["ec2_only_time_s"]), float(r["ec2_only_cost_usd"]))
    p = os.path.join(NEW, "fn_auto_c7i2xlarge_runs.csv")
    for r in csv.DictReader(open(p)):
        add(os.path.basename(p), "c7i.2xlarge", r["fn"], float(r["eps"]), float(r["pick"]), float(r["meas"]), float(r["cost"]),
            float(r["cal_cost"]), float(r["lam_t"]), float(r["lam_c"]), float(r["ec2_t"]), float(r["ec2_c"]))
    for f in sorted(glob.glob(os.path.join(RAW, "auto_*.json"))):
        d = json.load(open(f))
        if "EC2 only" not in d or "Lambda only" not in d:
            continue
        r, e, l = d["run"], d["EC2 only"], d["Lambda only"]
        add(os.path.basename(f), r.get("ec2_type") or instance_from_price(e["total_cost_usd"], e["wall_seconds"])[0], d["fn"], d["eps"], d["pick_share"], r["wall_seconds"],
            r["total_cost_usd"], d["calibration_cost_usd"], l["wall_seconds"], l["total_cost_usd"], e["wall_seconds"], e["total_cost_usd"])
    return rows


def derive(r):
    r["saving_vs_lambda"] = r["lambda_cost"] - r["pick_cost"]
    r["saving_vs_ec2"] = r["ec2_cost"] - r["pick_cost"]
    r["time_vs_lambda_faster_pct"] = (r["lambda_time_s"] - r["pick_time_s"]) / r["lambda_time_s"] * 100
    r["time_vs_ec2_faster_pct"] = (r["ec2_time_s"] - r["pick_time_s"]) / r["ec2_time_s"] * 100
    r["cal_pct_of_pick_cost"] = r["calibration_cost"] / r["pick_cost"] * 100
    r["breakeven_jobs_vs_lambda"] = r["calibration_cost"] / r["saving_vs_lambda"] if r["saving_vs_lambda"] > 0 else ""
    return r


def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()})


def main():
    rows = [derive(r) for r in load()]
    os.makedirs(OUT, exist_ok=True)
    write(os.path.join(OUT, "break_even_runs.csv"), rows)
    G = defaultdict(list)
    for r in rows:
        G[(r["instance"], r["fn"])].append(r)
    summary = []
    for (inst, fn), R in sorted(G.items()):
        m = lambda k: st.mean(x[k] for x in R)
        sl, cal = m("saving_vs_lambda"), m("calibration_cost")
        summary.append(dict(instance=inst, fn=fn, runs=len(R), pick_time_s=m("pick_time_s"),
                            faster_than_lambda_pct=m("time_vs_lambda_faster_pct"),
                            cheaper_than_lambda_pct=sl / m("lambda_cost") * 100,
                            faster_than_ec2_pct=m("time_vs_ec2_faster_pct"),
                            dearer_than_ec2_pct=-m("saving_vs_ec2") / m("ec2_cost") * 100,
                            calibration_cost=cal, cal_pct_of_pick_cost=m("cal_pct_of_pick_cost"),
                            breakeven_jobs_vs_lambda=(cal / sl if sl > 0 else "never")))
    write(os.path.join(OUT, "break_even_summary.csv"), summary)
    print(f"{len(rows)} runs, {len(summary)} instance/function groups")
    for s in summary:
        be = s["breakeven_jobs_vs_lambda"]
        print(f"{s['instance']:20s} {s['fn']:9s} n={s['runs']}  vs Lambda: {s['faster_than_lambda_pct']:6.1f}% faster, {s['cheaper_than_lambda_pct']:5.1f}% cheaper | "
              f"vs EC2: {s['faster_than_ec2_pct']:5.1f}% faster, {s['dearer_than_ec2_pct']:5.1f}% dearer | calibration {s['cal_pct_of_pick_cost']:3.0f}% of pick cost | "
              f"break-even vs Lambda: {be if be == 'never' else round(be, 2)} jobs")


if __name__ == "__main__":
    main()
