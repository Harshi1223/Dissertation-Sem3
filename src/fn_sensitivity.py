"""Does the Smartpick-style result depend on our own choices (forest size, search seeds)?
Repeats the Smartpick-style evaluation (6 functions x 10 EC2 types, leave one family out) with a chosen number of trees and search seeds.
Usage: TREES=1000 SEEDS=30 python3 -I fn_sensitivity.py <data_dir> <out_dir>      (paper uses 1000 trees; our default is 100 trees, 10 seeds)"""
import os, sys
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc, smartpick_style as sp
TREES = int(os.environ.get("TREES", "100")); SEEDS = int(os.environ.get("SEEDS", "10")); OUT = sys.argv[2]
EPS = [0.0, 0.25, 0.5, 1.0]


def main():
    g = fc.load(); rows = []; acc = []
    for wl in fc.FNS:
        gw = g[g.workload == wl].reset_index(drop=True)
        for fam in sorted(gw.family.unique()):
            tr, te = gw[gw.family != fam], gw[gw.family == fam].reset_index(drop=True)
            fit = lambda y: RandomForestRegressor(n_estimators=TREES, n_jobs=-1, random_state=0).fit(tr[sp.cfg], tr[y])
            pt, pe, pl = (fit(y).predict(te[sp.cfg]) for y in ("wall", "ec2_t", "lam_t"))
            for t in te["ec2_type"].unique():
                idx = np.where(te["ec2_type"].values == t)[0]; s = te.iloc[idx].reset_index(drop=True)
                w, c = s["wall"].values, s["cost"].values; ptt = pt[idx]; c_sp = sp.est_cost(s, pe[idx], pl[idx])
                acc.append(pd.DataFrame({"err": ptt - w, "rel": np.abs(ptt - w) / w}))
                tried_all = [sp.bayes_search(s[sp.cfg].values.astype(float), ptt, np.random.default_rng(1000 + sd)) for sd in range(SEEDS)]
                for eps in EPS:
                    j = sp.oracle(w, c, eps); ks = [int(tr_[sp.eq4(ptt[tr_], c_sp[tr_], eps)]) for tr_ in tried_all]
                    rows.append((wl, t, eps, np.mean([w[k] <= (1 + eps) * w.min() for k in ks]) * 100,
                                 np.mean([(c[k] / c[j] - 1) * 100 for k in ks]), np.mean([w[k] for k in ks])))
    r = pd.DataFrame(rows, columns=["function", "ec2_type", "eps", "inside_pct", "regret_pct", "wall_s"])
    a = pd.concat(acc)
    summ = r.groupby("eps").agg(inside_pct=("inside_pct", "mean"), regret_pct=("regret_pct", "mean"), wall_s=("wall_s", "mean")).round(2)
    summ["trees"] = TREES; summ["seeds"] = SEEDS; summ["within_10pct"] = round((a.rel <= 0.10).mean() * 100, 1); summ["RMSE_s"] = round(float(np.sqrt((a.err ** 2).mean())), 2)
    os.makedirs(OUT, exist_ok=True); summ.to_csv(f"{OUT}/fn_sensitivity_{TREES}trees_{SEEDS}seeds.csv"); print(summ.to_string())
main()
