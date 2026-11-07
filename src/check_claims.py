"""Numbers for the data-ethics report claims. Prints only aggregates and column NAMES (no posting text).
Run from the project root:  python src\\check_claims.py
"""
import glob
import os
import pandas as pd

files = sorted(glob.glob("results/new/grid_t3*_2026*.csv") + glob.glob("results/new/grid_[cmr]*_2026*.csv") + glob.glob("results/new_v5/grid_v5_*.csv"))
g = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
print(f"grid files: {len(files)}, rows: {len(g)}, EC2 types: {g.ec2_type.nunique()}")

# Claim 17: Lambda memory versus cost and time (all-Lambda, share 0), mean over EC2 types
for sl in (4, 8):
    a = g[(g.ec2_share == 0.0) & (g.lambda_slices == sl)]
    t = a.groupby("lambda_memory_mb").agg(wall_s=("wall_seconds", "mean"), cost_x1000=("total_cost_usd", lambda v: v.mean() * 1000)).round(3)
    if 1769 in t.index:
        t["cost_vs_1769_%"] = ((t.cost_x1000 / t.loc[1769, "cost_x1000"] - 1) * 100).round(1)
        t["time_vs_1769_%"] = ((t.wall_s / t.loc[1769, "wall_s"] - 1) * 100).round(1)
    print(f"\nAll-Lambda, {sl} slices, by Lambda memory (mean over EC2 types):")
    print(t.to_string())

# Claim 3 and 12: what the uploaded sample contains (column names and size only)
p = "data/sample_postings.csv"
if os.path.exists(p):
    d = pd.read_csv(p, nrows=5)
    print("\nsample_postings.csv columns:", list(d.columns))
    print("rows:", sum(1 for _ in open(p, encoding="utf-8", errors="ignore")) - 1, "(approx, header excluded)")
if os.path.exists("data/skills.txt"):
    print("skills in skills.txt:", sum(1 for l in open("data/skills.txt", encoding="utf-8") if l.strip()))