"""11.2 Spread over REPEATS: rebuild the grid from each repeat alone (1, 2, 3) and recompute the headline metrics.
'Ours' (calibration = that repeat's own EC2-only time) and the forest-only baseline. Leave-one-family-out as before.
Usage: python3 -I fn_repeat_ci.py <data_dir>"""
import os, sys, glob, warnings
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc, smartpick_style as sp
warnings.filterwarnings("ignore")
D = sys.argv[1]; FNS = fc.FNS if False else "matmul_s,matmul_l,gzip,pyaes,s3xfer,thumb,forkjob,nodejson".split(",")
grid = pd.concat([pd.read_csv(f) for f in glob.glob(f"{D}/fn_results/*/fn_grid_*.csv")], ignore_index=True)
sw = pd.concat([pd.read_csv(f) for f in glob.glob(f"{D}/fn_sweep/fn_sweep_*.csv")], ignore_index=True)
def build(rep):
    g0 = grid[grid.repeat == rep]
    g = g0.groupby(["workload", "ec2_type", "ec2_share", "lambda_slices", "lambda_memory_mb"], as_index=False).agg(
        wall=("wall_seconds", "mean"), cost=("total_cost_usd", "mean"), ec2_t=("ec2_part_seconds", "mean"),
        lam_t=("lambda_part_seconds", "mean"), price_hr=("ec2_price_usd_per_hour", "first"))
    s = sw[sw.repeat == rep].groupby(["workload", "lambda_memory_mb"], as_index=False).agg(
        wall=("wall_seconds", "mean"), lam_t=("lambda_part_seconds", "mean"), lcost=("lambda_cost_usd", "mean"))
    price = g.groupby("ec2_type")["price_hr"].first(); ex = []
    for _, r in s.iterrows():
        for t, p in price.items():
            ex.append(dict(workload=r.workload, ec2_type=t, ec2_share=0.0, lambda_slices=8, lambda_memory_mb=int(r.lambda_memory_mb),
                           wall=r.wall, ec2_t=0.0, lam_t=r.lam_t, price_hr=p, cost=r.wall / 3600 * p + r.lcost))
    g = pd.concat([g, pd.DataFrame(ex)], ignore_index=True); g["family"] = g.ec2_type.str.split(".").str[0]; return g
rows = []
for rep in (1, 2, 3):
    g = build(rep)
    for wl in FNS:
        gw = g[g.workload == wl].reset_index(drop=True)
        for fam in sorted(gw.family.unique()):
            tr, te = gw[gw.family != fam], gw[gw.family == fam].reset_index(drop=True)
            fit = lambda y: RandomForestRegressor(n_estimators=100, n_jobs=-1, random_state=0).fit(tr[sp.cfg], tr[y])
            pt = fit("wall").predict(te[sp.cfg]); pe = fit("ec2_t").predict(te[sp.cfg]); pl = fit("lam_t").predict(te[sp.cfg]); lam = fit("lam_t"); over = (tr.wall - np.maximum(tr.ec2_t, tr.lam_t)).mean()
            for t in te.ec2_type.unique():
                idx = np.where(te.ec2_type.values == t)[0]; s = te.iloc[idx].reset_index(drop=True); w, c = s.wall.values, s.cost.values
                q = fc.find(s, 1.0, 0, 0)
                if q is None: continue
                e = s.ec2_share.values * s.wall[q]; l = lam.predict(s[sp.cfg])
                tf, cf = np.maximum(e, l) + over, sp.est_cost(s, e, l)
                for eps in sp.EPS:
                    j = sp.oracle(w, c, eps)
                    for m, k in (("Ours", fc.min_cost(tf, cf, eps)), ("Forest only", fc.min_cost(pt[idx], sp.est_cost(s, pe[idx], pl[idx]), eps))):
                        rows.append((rep, m, eps, float(w[k] <= (1 + eps) * w.min()) * 100, (c[k] / c[j] - 1) * 100))
r = pd.DataFrame(rows, columns=["repeat", "method", "eps", "feasible", "regret"])
per = r.groupby(["method", "eps", "repeat"]).mean().reset_index()
out = per.groupby(["method", "eps"]).agg(feas_mean=("feasible", "mean"), feas_sd=("feasible", "std"), feas_min=("feasible", "min"), feas_max=("feasible", "max"),
                                          reg_mean=("regret", "mean"), reg_sd=("regret", "std")).round(2)
out.to_csv("fn_repeat_ci.csv"); per.to_csv("fn_repeat_ci_by_repeat.csv", index=False); print(out.to_string())
