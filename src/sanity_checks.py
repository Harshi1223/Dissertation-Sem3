"""Two sanity checks on the assumptions behind the formula model. Run from the project root:
    python src\\sanity_checks.py
1. Is the Lambda part really independent of the EC2 type (and of when the grid was run)?
2. Is the formula model's accuracy good where the EC2 part matters, or only where Lambda dominates?
"""
import warnings
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
import smartpick_style as sp

warnings.filterwarnings("ignore")


def main():
    g = sp.load()
    # 1. Lambda independence: all-Lambda configurations should look the same on every EC2 type
    lam = g[(g.ec2_share == 0.0) & (g.lambda_slices == 8) & (g.lambda_memory_mb == 1769)]
    print("1) all-Lambda run (8 slices, 1769 MB) on each EC2 type -- should be about equal:")
    print(lam[["ec2_type", "wall", "cost", "lam_t"]].assign(cost_x1000=lambda d: d.cost * 1000)
          .drop(columns="cost").round(3).to_string(index=False))
    sp_pct = (lam.wall.max() / lam.wall.min() - 1) * 100
    print(f"   spread between slowest and fastest type: {sp_pct:.1f}%")

    # 2. formula error by EC2 share
    a = g[g.ec2_share == 1.0].set_index("ec2_type")["wall"].rename("calib_ec2")
    g = g.join(a, on="ec2_type")
    hyb = (g.ec2_share == 0.1) & (g.lambda_slices == 8) & (g.lambda_memory_mb == 1769)
    g["is_cal"] = ((g.ec2_share == 1.0) | hyb).values
    rows = []
    for fam in sorted(g["family"].unique()):
        tr = g[g["family"] != fam]
        te = g[g["family"] == fam].reset_index(drop=True)
        lam_rf = RandomForestRegressor(n_estimators=100, random_state=0).fit(tr[sp.cfg], tr["lam_t"])
        over = (tr["wall"] - np.maximum(tr["ec2_t"], tr["lam_t"])).mean()
        e = te["ec2_share"].values * te["calib_ec2"].values
        pred = np.maximum(e, lam_rf.predict(te[sp.cfg])) + over
        d = te.assign(err=np.abs(pred - te["wall"]) / te["wall"] * 100)
        rows.append(d[~d.is_cal])
    d = pd.concat(rows)
    # which part decides the wall time?
    d["bound_by"] = np.where(d.ec2_t > d.lam_t, "EC2 part", "Lambda part")
    print("\n2) formula time error (%) by EC2 share, and which part sets the wall time:")
    print(d.groupby("ec2_share")["err"].agg(["mean", "count"]).round(2).to_string())
    print("\n   by which part is the bottleneck:")
    print(d.groupby("bound_by")["err"].agg(["mean", "count"]).round(2).to_string())


if __name__ == "__main__":
    main()