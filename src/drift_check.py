"""Session-to-session drift on the EC2-only configuration (no Lambda involved), first-pass grids against the 2048 MB session.
The EC2-only rows are the same work on the same instance type in both sessions, so a ratio far from 1 means the environment moved.
Lambda drift cannot be read from this: the 2048 MB session only ran version 5.
Run from the project root:  python src/drift_check.py   (writes results/new_analysis/drift_check.csv)"""
import glob
import pandas as pd

def ec2_only(files):
    d = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    d = d[d["ec2_share"] == 1.0]
    return d.groupby(["workload", "ec2_type"])["wall_seconds"].agg(["mean", "count"]).reset_index()

first = ec2_only(sorted(glob.glob("results/new/grid_*_2026*.csv")))
second = ec2_only(sorted(glob.glob("results/new_v5/grid_v5*.csv")))
m = first.merge(second, on=["workload", "ec2_type"], suffixes=("_first", "_v5"))
m["ratio_v5_over_first"] = m["mean_v5"] / m["mean_first"]
m.to_csv("results/new_analysis/drift_check.csv", index=False)
print(m.round(3).to_string(index=False))
print("\nmedian ratio %.3f, min %.3f, max %.3f" % (m.ratio_v5_over_first.median(), m.ratio_v5_over_first.min(), m.ratio_v5_over_first.max()))
