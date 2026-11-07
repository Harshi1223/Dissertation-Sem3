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
g["family"] = g["ec2_type"].str.split(".").str[0]
HW = cfg + ["mem_gib", "cpu_year", "amd", "burstable", "price_hr"]
EPS = [0.25, 0.5, 1.0]

def pick(w, c, eps):
    ok = np.where(w <= (1 + eps) * w.min())[0]
    return ok[np.argmin(c[ok])]

def find(s, share, slices, mem):
    m = (s.ec2_share == share) & (s.lambda_slices == slices) & (s.lambda_memory_mb == mem)
    return int(np.where(m.values)[0][0])

rows = []
for fam in sorted(g["family"].unique()):
    tr = g[g["family"] != fam]
    te = g[g["family"] == fam].reset_index(drop=True)
    models = {}
    for name, cols in [("hardware-aware RF", HW), ("Smartpick-style RF (config only)", cfg)]:
        rw = RandomForestRegressor(n_estimators=300, random_state=0).fit(tr[cols], np.log(tr["wall"]))
        rc = RandomForestRegressor(n_estimators=300, random_state=0).fit(tr[cols], np.log(tr["cost"]))
        models[name] = (np.exp(rw.predict(te[cols])), np.exp(rc.predict(te[cols])))
    for t in te["ec2_type"].unique():
        idx = np.where(te["ec2_type"].values == t)[0]
        s = te.iloc[idx].reset_index(drop=True)
        w, c = s["wall"].values, s["cost"].values
        for name, k in [("all-EC2", find(s, 1.0, 0, 0)),
                        ("all-Lambda (8 slices, 1769 MB)", find(s, 0.0, 8, 1769)),
                        ("50/50 (8 slices, 1769 MB)", find(s, 0.5, 8, 1769))]:
            rows.append((name, None, w[k], c[k], np.nan))
        rows.append(("fastest possible", None, w.min(), c[np.argmin(w)], 0.0))
        for eps in EPS:
            j = pick(w, c, eps)
            rows.append(("oracle (exhaustive grid)", eps, w[j], c[j], 0.0))
            for name, (pw, pc) in models.items():
                i = pick(pw[idx], pc[idx], eps)
                over = max(0.0, w[i] / ((1 + eps) * w.min()) - 1) * 100
                rows.append((name, eps, w[i], c[i], over))

r = pd.DataFrame(rows, columns=["policy", "eps", "wall_s", "cost", "overrun_%"])
r["cost_x1000"] = r["cost"] * 1000
out = r.groupby(["policy", "eps"], dropna=False)[["wall_s", "cost_x1000", "overrun_%"]].mean().round(3)
print(out.to_string())