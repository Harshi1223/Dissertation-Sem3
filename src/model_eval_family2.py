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
HW = cfg + ["mem_gib", "cpu_year", "amd", "burstable", "price_hr"]
METHODS = {
    "hardware-aware RF": HW,
    "RF without price": [c for c in HW if c != "price_hr"],
    "Smartpick-style RF (config only)": cfg,
}
EPS = [0.1, 0.5, 1.0]

def pick(w, c, eps):
    ok = np.where(w <= (1 + eps) * w.min())[0]
    return ok[np.argmin(c[ok])]

rows = []
for fam in sorted(g["family"].unique()):
    tr = g[g["family"] != fam]
    te = g[g["family"] == fam].reset_index(drop=True)
    for name, cols in METHODS.items():
        rw = RandomForestRegressor(n_estimators=300, random_state=0).fit(tr[cols], np.log(tr["wall"]))
        rc = RandomForestRegressor(n_estimators=300, random_state=0).fit(tr[cols], np.log(tr["cost"]))
        te["pw"] = np.exp(rw.predict(te[cols]))
        te["pc"] = np.exp(rc.predict(te[cols]))
        for t in te["ec2_type"].unique():
            s = te[te["ec2_type"] == t].reset_index(drop=True)
            w, c, pw, pc = s["wall"].values, s["cost"].values, s["pw"].values, s["pc"].values
            wm = (np.abs(pw - w) / w).mean() * 100
            cm = (np.abs(pc - c) / c).mean() * 100
            for eps in EPS:
                i, j = pick(pw, pc, eps), pick(w, c, eps)
                rows.append((name, fam, t, eps, (c[i] / c[j] - 1) * 100,
                             max(0.0, w[i] / ((1 + eps) * w.min()) - 1) * 100, wm, cm))

res = pd.DataFrame(rows, columns=["method", "family", "type", "eps", "regret", "overrun", "wall_mape", "cost_mape"])
print("Prediction error (mean over held-out types):")
print(res.groupby("method")[["wall_mape", "cost_mape"]].mean().round(1).to_string())
print("\nEpsilon policy (mean over held-out types):")
print(res.groupby(["method", "eps"])[["regret", "overrun"]].mean().round(1).to_string())
print("\nCost regret % at eps=0.1, by held-out family:")
print(res[res.eps == 0.1].pivot_table(index="family", columns="method", values="regret").round(1).to_string())
rng = np.random.default_rng(0)
print()
for name in METHODS:
    v = res[(res.method == name) & (res.eps == 0.1)]["regret"].values
    bs = [rng.choice(v, len(v)).mean() for _ in range(5000)]
    lo, hi = np.percentile(bs, [2.5, 97.5])
    print(f"{name}: regret at eps=0.1 mean {v.mean():.1f}%, 95% CI [{lo:.1f}, {hi:.1f}] (bootstrap over {len(v)} types)")