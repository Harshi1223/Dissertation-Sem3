import glob
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

files = sorted(glob.glob("results/new/grid_t3*_2026*.csv") + glob.glob("results/new/grid_[cmr]*_2026*.csv") + glob.glob("results/new_v5/grid_v5_*.csv"))
df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
feat = pd.read_csv("data/instance_features.csv")
cfg = ["ec2_share", "lambda_slices", "lambda_memory_mb"]
g = df.groupby(["ec2_type"] + cfg, as_index=False).agg(
    wall=("wall_seconds", "mean"), cost=("total_cost_usd", "mean"))
g = g.merge(feat, on="ec2_type", how="left")
assert g["mem_gib"].notna().all()
g["family"] = g["ec2_type"].str.split(".").str[0]
X_cols = cfg + ["mem_gib", "cpu_year", "amd", "burstable", "price_hr"]
EPS = [0.1, 0.5, 1.0]

def pick(w, c, eps):
    ok = np.where(w <= (1 + eps) * w.min())[0]
    return ok[np.argmin(c[ok])]

rows, mape = [], []
for fam in sorted(g["family"].unique()):
    tr = g[g["family"] != fam]
    te = g[g["family"] == fam].reset_index(drop=True)
    rw = RandomForestRegressor(n_estimators=300, random_state=0).fit(tr[X_cols], np.log(tr["wall"]))
    rc = RandomForestRegressor(n_estimators=300, random_state=0).fit(tr[X_cols], np.log(tr["cost"]))
    te["pw"] = np.exp(rw.predict(te[X_cols]))
    te["pc"] = np.exp(rc.predict(te[X_cols]))
    base = tr.groupby(cfg)[["wall", "cost"]].mean().rename(columns={"wall": "bw", "cost": "bc"})
    te = te.join(base, on=cfg)
    for t in te["ec2_type"].unique():
        s = te[te["ec2_type"] == t].reset_index(drop=True)
        w, c = s["wall"].values, s["cost"].values
        for name, pw, pc in [("hardware-aware RF", s["pw"].values, s["pc"].values),
                             ("no-hardware baseline", s["bw"].values, s["bc"].values)]:
            mape.append((name, abs(pw - w).__truediv__(w).mean() * 100, abs(pc - c).__truediv__(c).mean() * 100))
            for eps in EPS:
                i, j = pick(pw, pc, eps), pick(w, c, eps)
                rows.append((name, eps, (c[i] / c[j] - 1) * 100,
                             max(0.0, w[i] / ((1 + eps) * w.min()) - 1) * 100))

m = pd.DataFrame(mape, columns=["method", "wall_MAPE_%", "cost_MAPE_%"]).groupby("method").mean().round(1)
r = pd.DataFrame(rows, columns=["method", "eps", "cost_regret_%", "time_overrun_%"]).groupby(["method", "eps"]).mean().round(1)
print("Leave-one-FAMILY-out, mean over held-out types")
print(m.to_string())
print()
print(r.to_string())