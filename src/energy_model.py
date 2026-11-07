"""Modelled energy for every grid configuration (an ESTIMATE, not a measurement).

Method: Cloud Carbon Footprint (CCF) methodology, Methodology.md, github.com/cloud-carbon-footprint
  * Average W per vCPU = min + utilisation*(max-min), AWS min 0.71 W, max 3.46 W, utilisation 50% (CCF default
    when real utilisation is unknown)  -> 2.085 W per vCPU.
  * Memory: 0.392 W per GB (CCF memory coefficient), applied to the EC2 instance only.
  * Lambda: CCF treats it as (memory MB / 1792) vCPUs for its running time; no separate memory term.
  * PUE 1.135 (AWS value used by CCF) applied to everything.
Our accounting follows the cost model: EC2 is on for ec2_part_seconds, each Lambda slice for lambda_part_seconds.
Limits: fixed 50% utilisation means energy is ~proportional to billed time x vCPUs; it cannot see that a busy
CPU draws more than an idle one, and it ignores network, storage and idle boot time. Use it to rank
configurations, not to quote absolute Wh.
"""
import glob
import numpy as np
import pandas as pd

MIN_W, MAX_W, UTIL, PUE = 0.71, 3.46, 0.50, 1.135
W_VCPU = MIN_W + UTIL * (MAX_W - MIN_W)
W_GB = 0.392
LAMBDA_VCPU_MB = 1792.0
EPS = [0.25, 0.5, 1.0]
PATTERNS = (("skills", ["results/new/grid_t3*_2026*.csv", "results/new/grid_[cmr]*_2026*.csv", "results/new_v5/grid_v5_*.csv"]),
            ("tokens", ["results/new/grid_tokens_*_2026*.csv", "results/new_v5/grid_v5tokens_*.csv"]))


def load():
    parts = []
    for wl, pats in PATTERNS:
        for f in sorted(sum((glob.glob(p) for p in pats), [])):
            d = pd.read_csv(f)
            d["workload"] = wl
            parts.append(d)
    df = pd.concat(parts, ignore_index=True)
    g = df.groupby(["workload", "ec2_type", "ec2_share", "lambda_slices", "lambda_memory_mb"], as_index=False).agg(
        wall=("wall_seconds", "mean"), cost=("total_cost_usd", "mean"),
        ec2_t=("ec2_part_seconds", "mean"), lam_t=("lambda_part_seconds", "mean"),
        workers=("ec2_workers", "first"))
    return g.merge(pd.read_csv("data/instance_features.csv")[["ec2_type", "mem_gib"]], on="ec2_type", how="left")


def add_energy(g):
    ec2_wh = (g["workers"] * W_VCPU + g["mem_gib"] * W_GB) * g["ec2_t"] / 3600.0
    lam_wh = g["lambda_slices"] * (g["lambda_memory_mb"] / LAMBDA_VCPU_MB) * W_VCPU * g["lam_t"] / 3600.0
    g["energy_wh"] = (ec2_wh + lam_wh) * PUE
    return g


def main():
    g = add_energy(load())
    assert g["mem_gib"].notna().all(), "instance type missing from instance_features.csv"
    g.to_csv("results/energy_model.csv", index=False)
    rows = []
    for (wl, t), s in g.groupby(["workload", "ec2_type"]):
        s = s.reset_index(drop=True)
        w, c, e = s["wall"].values, s["cost"].values, s["energy_wh"].values
        for eps in EPS:
            ok = np.where(w <= (1 + eps) * w.min())[0]
            jc, je = ok[np.argmin(c[ok])], ok[np.argmin(e[ok])]
            rows.append((wl, t, eps, c[jc] * 1000, e[jc], c[je] * 1000, e[je],
                         (e[je] / e[jc] - 1) * 100, (c[je] / c[jc] - 1) * 100, int(jc == je),
                         np.corrcoef(c, e)[0, 1]))
    r = pd.DataFrame(rows, columns=["workload", "ec2_type", "eps", "cheapest_cost_x1000", "cheapest_wh",
                                    "greenest_cost_x1000", "greenest_wh", "energy_change_%", "cost_change_%",
                                    "same_config", "corr_cost_energy"])
    r.to_csv("results/energy_tradeoff.csv", index=False)
    print("ESTIMATED energy (CCF coefficients). Cheapest-in-budget vs greenest-in-budget, mean over types")
    print(r.groupby(["workload", "eps"]).agg(
        types=("ec2_type", "count"), cheapest_wh=("cheapest_wh", "mean"), greenest_wh=("greenest_wh", "mean"),
        energy_change=("energy_change_%", "mean"), cost_change=("cost_change_%", "mean"),
        same_config=("same_config", "mean"), corr=("corr_cost_energy", "mean")).round(3).to_string())


if __name__ == "__main__":
    main()