"""SplitServe (Spark) runs: time, cost and the best mixes. Run from the project root:
    python src\\spark_analysis.py
Reads results/spark_runs_cost.csv (16 partitions only; 8-partition rows are shown separately).
Cost = t3.large price x wall time (EC2 is billed while the job runs) + Lambda GB-seconds and requests.
Writes results/spark_summary.csv.
"""
import numpy as np
import pandas as pd

EPSS = [0.0, 0.25, 0.5, 1.0]
N_BOOT = 3000


def ci(v, rng):
    v = np.asarray(v, float)
    if len(v) < 2:
        return float("nan"), float("nan")
    b = [rng.choice(v, len(v)).mean() for _ in range(N_BOOT)]
    return tuple(np.percentile(b, [2.5, 97.5]))


def main():
    rng = np.random.default_rng(0)
    d = pd.read_csv("results/spark_runs_cost.csv")
    price = pd.read_csv("data/instance_features.csv").set_index("ec2_type").loc["t3.large", "price_hr"] / 3600.0
    d = d[d.hash_ok == True].copy()
    d["ec2_cost"] = price * d["wall_s"]
    d["cost"] = d["ec2_cost"] + d["lambda_cost_usd"]
    print(f"{len(d)} valid runs; hash check passed on all of them.\n")
    p8 = d[d.partitions == 8]
    d = d[d.partitions == 16]
    rows = []
    for (vm, lam), g in d.groupby(["vm", "lambda"]):
        lo, hi = ci(g.wall_s, rng)
        clo, chi = ci(g.cost, rng)
        rows.append((vm, lam, len(g), g.wall_s.mean(), lo, hi, g.cost.mean() * 1000, clo * 1000, chi * 1000, g.lambda_cost_usd.mean() * 1000))
    s = pd.DataFrame(rows, columns=["vm", "lambda", "runs", "wall_s", "wall_lo", "wall_hi", "cost_x1000", "cost_lo", "cost_hi", "lambda_part_x1000"])
    base = s[(s.vm == 2) & (s["lambda"] == 0)].iloc[0]
    s["speedup_vs_2vm"] = base.wall_s / s.wall_s
    s["cost_vs_2vm"] = s.cost_x1000 / base.cost_x1000
    s = s.sort_values("wall_s").reset_index(drop=True)
    print("Mean per mix (16 partitions; VM executors : Lambda executors). Cost in US$ x 1000, 95% CI over repeats:")
    print(s.round(2).to_string(index=False))
    # Pareto front
    best = np.inf
    front = []
    for i, r in s.iterrows():
        if r.cost_x1000 < best - 1e-9:
            front.append((int(r.vm), int(r["lambda"])))
            best = r.cost_x1000
    print("\nCost-time best front (no other mix is both faster and cheaper):", front)
    print("\nBest mix for each time budget (min cost within (1+eps) of the fastest mix), mean over repeats:")
    tmin = s.wall_s.min()
    for eps in EPSS:
        ok = s[s.wall_s <= tmin * (1 + eps)]
        r = ok.loc[ok.cost_x1000.idxmin()]
        print(f"  eps={eps:<4}: {int(r.vm)} VM + {int(r['lambda'])} Lambda   time {r.wall_s:.1f}s   cost {r.cost_x1000:.2f}")
    print("\nMarginal return of adding Lambda executors to 2 VM executors:")
    q = s[s.vm == 2].sort_values("lambda").reset_index(drop=True)
    for i in range(len(q) - 1):
        a, b = q.iloc[i], q.iloc[i + 1]
        print(f"  {int(a['lambda'])} -> {int(b['lambda'])} Lambda: time {a.wall_s:.1f}s -> {b.wall_s:.1f}s, cost {a.cost_x1000:.2f} -> {b.cost_x1000:.2f}")
    if len(p8):
        print("\n8-partition runs (VM only, earlier session):")
        print(p8.groupby(["vm", "lambda"])[["wall_s", "cost"]].mean().round(4).to_string())
    s.to_csv("results/spark_summary.csv", index=False)
    print("\nsaved results/spark_summary.csv")


if __name__ == "__main__":
    main()