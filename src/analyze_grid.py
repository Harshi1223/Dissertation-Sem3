"""Summarise grid CSVs and plot cost vs time (run from the project root)."""
import glob
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

files = sorted(glob.glob("results/new/grid_t3*_2026*.csv") + glob.glob("results/new/grid_[cmr]*_2026*.csv") + glob.glob("results/new_v5/grid_v5_*.csv"))
print("files:", files)
df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
df = df[df["hash_ok"] == True]
keys = ["ec2_type", "ec2_share", "lambda_slices", "lambda_memory_mb"]
agg = df.groupby(keys, as_index=False, dropna=False).agg(
    wall=("wall_seconds", "mean"), cost=("total_cost_usd", "mean"), n=("wall_seconds", "size"))

def pareto(d):
    d = d.sort_values(["cost", "wall"])
    best, keep = float("inf"), []
    for i, r in d.iterrows():
        if r.wall < best:
            keep.append(i)
            best = r.wall
    return d.loc[keep]

Path("results/figures").mkdir(parents=True, exist_ok=True)

# Figure 1: every configuration, cost vs time, with the Pareto front
fig, ax = plt.subplots(figsize=(8, 5))
for t, g in agg.groupby("ec2_type"):
    ax.scatter(g.cost * 1000, g.wall, s=18, alpha=0.7, label=t)
front = pareto(agg)
ax.plot(front.cost * 1000, front.wall, "k--", lw=1, label="Pareto front")
ax.set_xlabel("Cost per run (US$ x 1000)")
ax.set_ylabel("Wall time (s)")
ax.set_title("EC2 + Lambda configurations: cost vs time")
ax.legend()
fig.tight_layout()
fig.savefig("results/figures/cost_time.png", dpi=150)

# Figure 2: time vs EC2 share (8 slices, 1769 MB)
fig, ax = plt.subplots(figsize=(8, 5))
sub = agg[(agg.lambda_slices == 8) & (agg.lambda_memory_mb == 1769)]
for t, g in sub.groupby("ec2_type"):
    g = g.sort_values("ec2_share")
    ax.plot(g.ec2_share, g.wall, marker="o", label=t)
ax.set_xlabel("EC2 share of postings")
ax.set_ylabel("Wall time (s)")
ax.set_title("Where the EC2/Lambda balance sits (8 slices, 1769 MB)")
ax.legend()
fig.tight_layout()
fig.savefig("results/figures/time_vs_share.png", dpi=150)

# Text summary per instance type
for t, g in agg.groupby("ec2_type"):
    all_ec2 = g[g.ec2_share == 1.0]
    fast = g.loc[g.wall.idxmin()]
    cheap = g.loc[g.cost.idxmin()]
    print(f"\n{t}: {len(g)} configs")
    print(f"  fastest : share={fast.ec2_share} slices={fast.lambda_slices} mem={fast.lambda_memory_mb} "
          f"-> {fast.wall:.1f}s, ${fast.cost:.5f}")
    print(f"  cheapest: share={cheap.ec2_share} slices={cheap.lambda_slices} mem={cheap.lambda_memory_mb} "
          f"-> {cheap.wall:.1f}s, ${cheap.cost:.5f}")
    if len(all_ec2):
        w, c = all_ec2.wall.mean(), all_ec2.cost.mean()
        print(f"  all-EC2 : {w:.1f}s, ${c:.5f}  | fastest hybrid is {w / fast.wall:.1f}x faster "
              f"for {fast.cost / c:.1f}x the cost")
