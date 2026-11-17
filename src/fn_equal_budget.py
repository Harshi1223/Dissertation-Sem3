"""Equal information: Smartpick-style given the SAME one calibration measurement as Ours.
RF (trained on other instance families) predicts time; we then rescale all its predictions by cal / RF-predicted-EC2-only-time
of the target type (ratio correction), then Bayesian search + Eq. 4 as before.
Usage: python3 -I fn_equal_budget.py <data_dir> <cal_dir> [out_dir]   (6 functions with short-calibration data, 10 types)"""
import os, sys, warnings
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc, smartpick_style as sp, cocoa_rule as cr
warnings.filterwarnings("ignore")
fc.DATA = sys.argv[1]; CAL = sys.argv[2]; OUT = sys.argv[3] if len(sys.argv) > 3 else "."
cr.NSL = [0, 8]; SEEDS = 5
FNS = "matmul_s,matmul_l,gzip,pyaes,s3xfer,thumb".split(",")
def p10(t, fn):
    d = pd.read_csv(f"{CAL}/{t}/fn_cal_10pct_{fn}.csv").query("ec2_share==1.0"); return d.wall_seconds.mean() / 0.10
g = fc.load(); rows = []
for wl in FNS:
    gw = g[g.workload == wl].reset_index(drop=True)
    for fam in sorted(gw.family.unique()):
        tr, te = gw[gw.family != fam], gw[gw.family == fam].reset_index(drop=True)
        fit = lambda y: RandomForestRegressor(n_estimators=100, n_jobs=-1, random_state=0).fit(tr[sp.cfg], tr[y])
        pt_all, pe_all, pl_all = (fit(y).predict(te[sp.cfg]) for y in ("wall", "ec2_t", "lam_t"))
        lam_rf = fit("lam_t"); over = (tr.wall - np.maximum(tr.ec2_t, tr.lam_t)).mean()
        for t in te.ec2_type.unique():
            idx = np.where(te.ec2_type.values == t)[0]; s = te.iloc[idx].reset_index(drop=True)
            w, c = s.wall.values, s.cost.values; pt, pe, pl = pt_all[idx], pe_all[idx], pl_all[idx]
            q = fc.find(s, 1.0, 0, 0)
            for cal_name, cal in (("full run", s.wall[q]), ("10% run", p10(t, wl))):
                f = cal / max(pt[q], 1e-6)                                  # ratio correction from the one measurement
                ptc, pec, plc = pt * f, pe * f, pl                           # Lambda part left as predicted
                ptc = np.maximum(pec * 0 + ptc, 0)
                c_sp = sp.est_cost(s, pec, plc)
                tried = [sp.bayes_search(s[sp.cfg].values.astype(float), ptc, np.random.default_rng(1000 + sd)) for sd in range(SEEDS)]
                e = s.ec2_share.values * cal; l = lam_rf.predict(s[sp.cfg]); tf = np.maximum(e, l) + over; cf = sp.est_cost(s, e, l)
                for eps in sp.EPS:
                    j = sp.oracle(w, c, eps)
                    picks = {"Ours": [fc.min_cost(tf, cf, eps)],
                             "Smartpick-style + same measurement": [int(tr_[sp.eq4(ptc[tr_], c_sp[tr_], eps)]) for tr_ in tried]}
                    if cal_name == "full run":
                        c0 = sp.est_cost(s, pe, pl)
                        t0 = [sp.bayes_search(s[sp.cfg].values.astype(float), pt, np.random.default_rng(1000 + sd)) for sd in range(SEEDS)]
                        picks["Smartpick-style (no measurement)"] = [int(tr_[sp.eq4(pt[tr_], c0[tr_], eps)]) for tr_ in t0]
                    for m, ks in picks.items():
                        rows.append((cal_name, m, eps, wl, t, np.mean([w[k] <= (1 + eps) * w.min() for k in ks]) * 100, np.mean([(c[k] / c[j] - 1) * 100 for k in ks])))
r = pd.DataFrame(rows, columns=["calibration", "method", "eps", "function", "ec2_type", "feasible", "regret"])
r.to_csv(f"{OUT}/fn_equal_budget_by_case.csv", index=False)
out = r.groupby(["calibration", "method", "eps"]).agg(cases=("feasible", "size"), feasible=("feasible", "mean"), regret=("regret", "mean")).round(1)
out.to_csv(f"{OUT}/fn_equal_budget.csv"); print(out.to_string())
