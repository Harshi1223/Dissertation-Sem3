import glob
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

files = sorted(glob.glob("results/new/grid_t3*_2026*.csv") + glob.glob("results/new/grid_[cmr]*_2026*.csv") + glob.glob("results/new_v5/grid_v5_*.csv"))
df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
feat = pd.read_csv("data/instance_features.csv")

cfg = ["ec2_share", "lambda_slices", "lambda_memory_mb"]
g = df.groupby(["ec2_type"] + cfg, as_index=False).agg(wall=("wall_seconds", "mean"), cost=("total_cost_usd", "mean"))
g = g.merge(feat, on="ec2_type", how="left")
assert g["mem_gib"].notna().all(), "instance type missing from instance_features.csv"

X_cols = cfg + ["mem_gib", "cpu_year", "amd", "burstable", "price_hr"]
rows = []
for t in sorted(g["ec2_type"].unique()):
    tr = g[g["ec2_type"] != t]
    te = g[g["ec2_type"] == t].copy()
    rf = RandomForestRegressor(n_estimators=300, random_state=0)
    rf.fit(tr[X_cols], np.log(tr["wall"]))
    te["pred"] = np.exp(rf.predict(te[X_cols]))
    base = tr.groupby(cfg)["wall"].mean().rename("base")   # no hardware features
    te = te.join(base, on=cfg)
    mape_rf = (abs(te["pred"] - te["wall"]) / te["wall"]).mean() * 100
    mape_base = (abs(te["base"] - te["wall"]) / te["wall"]).mean() * 100
    pick = te.loc[te["pred"].idxmin()]
    regret = (pick["wall"] / te["wall"].min() - 1) * 100
    rows.append((t, round(mape_rf, 1), round(mape_base, 1), round(regret, 1)))

out = pd.DataFrame(rows, columns=["held_out_type", "RF_MAPE_%", "no_hardware_MAPE_%", "pick_regret_%"])
print(out.to_string(index=False))
print("mean:", out[["RF_MAPE_%", "no_hardware_MAPE_%", "pick_regret_%"]].mean().round(1).to_dict())
