"""Why does the share inside the time bound not rise steadily with epsilon (62 -> 58 -> 75 for Smartpick-style, 93 -> 92 -> 98 for ours)?
For every case (function x EC2 type [x search seed]) and epsilon this records where the chosen configuration sits relative to the bound the
method itself believes in, and whether the bound reaches past every configuration the method looked at.
  edge       = predicted time of the pick / ((1+eps) x best predicted time)   -> 1.0 means the pick sits right on the edge of its own bound
  saturated  = the bound is at least as large as the slowest configuration considered (the pick is then just the cheapest/slowest of all)
  signed_err = (predicted time of the pick - measured time) / measured time    -> negative: the pick is slower than the method thought
Usage: python3 -I fn_epsilon_explain.py <data_dir> <cal_dir> [out_dir]   (same 6 functions x 10 EC2 types, leave-one-family-out, 10% calibration)"""
import os, sys
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc
import smartpick_style as sp

CAL = sys.argv[2]; OUT = sys.argv[3] if len(sys.argv) > 3 else "."
EPSS = [0.0, 0.1, 0.25, 0.4, 0.5, 0.75, 1.0, 1.5, 2.0]


def p10(t, fn):
    d = pd.read_csv(f"{CAL}/{t}/fn_cal_10pct_{fn}.csv").query("ec2_share==1.0")
    return d.wall_seconds.mean() / 0.10


def main():
    g = fc.load(); rows = []
    for wl in fc.FNS:
        gw = g[g.workload == wl].reset_index(drop=True)
        for fam in sorted(gw.family.unique()):
            tr, te = gw[gw.family != fam], gw[gw.family == fam].reset_index(drop=True)
            fit = lambda y: RandomForestRegressor(n_estimators=100, n_jobs=-1, random_state=0).fit(tr[sp.cfg], tr[y])
            pt, pe, pl = (fit(y).predict(te[sp.cfg]) for y in ("wall", "ec2_t", "lam_t"))
            lam_rf = fit("lam_t"); over = (tr["wall"] - np.maximum(tr["ec2_t"], tr["lam_t"])).mean()
            for t in te["ec2_type"].unique():
                idx = np.where(te["ec2_type"].values == t)[0]; s = te.iloc[idx].reset_index(drop=True)
                w, c = s["wall"].values, s["cost"].values
                cal = p10(t, wl); e = s["ec2_share"].values * cal; l = lam_rf.predict(s[sp.cfg])
                tf, cf = np.maximum(e, l) + over, sp.est_cost(s, e, l)
                c_sp = sp.est_cost(s, pe[idx], pl[idx])
                tried_all = [sp.bayes_search(s[sp.cfg].values.astype(float), pt[idx], np.random.default_rng(1000 + sd)) for sd in range(fc.N_SEEDS)]
                for eps in EPSS:
                    bound = (1 + eps) * w.min()
                    k = fc.min_cost(tf, cf, eps)
                    rows.append(dict(method="Ours (10% run)", function=wl, ec2_type=t, eps=eps, seed=0, feasible=float(w[k] <= bound),
                        edge=tf[k] / ((1 + eps) * tf.min()), saturated=float((1 + eps) * tf.min() >= tf.max()),
                        signed_err=(tf[k] - w[k]) / w[k], true_ratio=w[k] / w.min(), n_considered=len(w)))
                    for sd, tried in enumerate(tried_all):
                        tt = pt[idx][tried]; k = int(tried[sp.eq4(tt, c_sp[tried], eps)])
                        rows.append(dict(method="Smartpick-style", function=wl, ec2_type=t, eps=eps, seed=sd, feasible=float(w[k] <= bound),
                            edge=pt[idx][k] / ((1 + eps) * tt.min()), saturated=float((1 + eps) * tt.min() >= tt.max()),
                            signed_err=(pt[idx][k] - w[k]) / w[k], true_ratio=w[k] / w.min(), n_considered=len(tried)))
    r = pd.DataFrame(rows); os.makedirs(OUT, exist_ok=True); r.to_csv(f"{OUT}/fn_epsilon_explain_by_case.csv", index=False)
    r["feasible"] *= 100; r["saturated"] *= 100
    t = r.groupby(["method", "eps"]).agg(cases=("feasible", "size"), inside_bound_pct=("feasible", "mean"), edge=("edge", "mean"),
        bound_beyond_all_pct=("saturated", "mean"), signed_err=("signed_err", "mean"), true_over_best=("true_ratio", "mean"),
        configs_considered=("n_considered", "mean")).round(2)
    t.to_csv(f"{OUT}/fn_epsilon_explain.csv"); print(t.to_string())
    # failure rate by whether the bound reaches past every configuration considered
    u = r[r.eps.isin([0.25, 0.5, 1.0])].groupby(["method", "eps", "saturated"]).agg(cases=("feasible", "size"), inside=("feasible", "mean")).round(1)
    print(u.to_string())
main()
