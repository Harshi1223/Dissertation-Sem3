"""8.5: time-prediction error (RMSE, MAPE) and share-within-threshold, leave-one-family-out. Usage: python3 -I fn_error.py <data_dir>"""
import os, sys, warnings
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc, smartpick_style as sp, cocoa_rule as cr
warnings.filterwarnings("ignore")
fc.DATA = sys.argv[1]
FNS = "matmul_s,matmul_l,gzip,pyaes,s3xfer,thumb,forkjob,nodejson".split(",")
g = fc.load(); cr.NSL = [0, 8]
hyb = g[(g.lambda_slices == 8) & (g.lambda_memory_mb == 1769)]
rows = []
for wl in FNS:
    gw = g[g.workload == wl].reset_index(drop=True)
    for fam in sorted(gw.family.unique()):
        tr, te = gw[gw.family != fam], gw[gw.family == fam].reset_index(drop=True)
        fit = lambda y: RandomForestRegressor(n_estimators=100, n_jobs=-1, random_state=0).fit(tr[sp.cfg], tr[y])
        pt = fit("wall").predict(te[sp.cfg]); lam_rf = fit("lam_t")
        over = (tr["wall"] - np.maximum(tr["ec2_t"], tr["lam_t"])).mean()
        for t in te.ec2_type.unique():
            idx = np.where(te.ec2_type.values == t)[0]; s = te.iloc[idx].reset_index(drop=True)
            cal = s[s.ec2_share == 1.0].wall.iloc[0]
            e = s.ec2_share.values * cal; l = lam_rf.predict(s[sp.cfg])
            tf = np.maximum(e, l) + over; w = s.wall.values; c = s.cost.values
            hs = np.where((s.lambda_slices == 8) & (s.lambda_memory_mb == 1769))[0]
            for name, pred in (("Ours", tf), ("RF only", pt[idx])):
                rows.append((wl, t, name, "all", np.sqrt(np.mean((pred - w) ** 2)), np.mean(np.abs(pred - w) / w) * 100))
                # share of the config with the lowest predicted time vs the real fastest, hybrid configs only
                p, r = hs[np.argmin(pred[hs])], hs[np.argmin(w[hs])]
                rows.append((wl, t, name, "share", abs(s.ec2_share[p] - s.ec2_share[r]), float(abs(s.ec2_share[p] - s.ec2_share[r]) <= 0.1 + 1e-9) * 100))
r = pd.DataFrame(rows, columns=["function", "ec2_type", "method", "kind", "a", "b"])
a = r[r.kind == "all"].groupby("method").agg(RMSE_s=("a", "mean"), MAPE_pct=("b", "mean"))
print("time prediction error over all configurations"); print(a.round(2))
sh = r[r.kind == "share"].groupby("method").agg(mean_share_gap=("a", "mean"), within_0_1_pct=("b", "mean"))
print("\nbest-share choice among hybrid configs (grid 0.1/0.2/0.3/0.5)"); print(sh.round(3))
print("\nper function MAPE"); print(r[r.kind == "all"].pivot_table(index="function", columns="method", values="b").round(1))
