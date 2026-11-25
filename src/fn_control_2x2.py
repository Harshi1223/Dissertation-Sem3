"""Control test for the method comparison (Diego: change ONE thing at a time).  Usage:
    python3 -I src/fn_control_2x2.py <data_dir> <cal_dir> [out_dir]     (same arguments as fn_equal_budget.py)

Why: 'Ours' and 'Smartpick-style + same measurement' (fn_equal_budget.py) differ in more than one way:
  PREDICTION  Ours: EC2 time = share x the 10% calibration time, Lambda part from an RF, overhead constant.
              Smartpick-style: whole-job RF, rescaled by the one calibration measurement.
  SELECTION   Ours: cheapest candidate within (1+eps) of the best predicted time, searched exhaustively.
              Smartpick-style: Bayesian search (GP + PI, stops early) and then Eq. 4 on the searched candidates.
So a gap between them cannot be credited to either. This script crosses the two factors (2 x 2), 10% calibration, same
candidate set, same measured grid, same leave-one-family-out, same cases (6 functions x 10 EC2 types = 60):
    predictor x selector:  (ours, ours) = Ours | (smartpick, smartpick) = Smartpick-style + same measurement
                           (ours, smartpick) and (smartpick, ours) = the two crossed cells.
Reports feasible % (measured time within (1+eps) of the best measured) and cost regret % (extra cost above the cheapest
configuration that meets the bound), with 95% bootstrap intervals over the 60 cases, plus the time error (MAPE) of each predictor.
Limits: offline replay of a measured grid, not live runs; the Lambda part of 'Ours' is an RF here (the live tool probes Lambda instead).
"""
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
    d = pd.read_csv(f"{CAL}/{t}/fn_cal_10pct_{fn}.csv").query("ec2_share==1.0")
    return d.wall_seconds.mean() / 0.10


def main():
    g = fc.load(); rows, err = [], []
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
                X = s[sp.cfg].values.astype(float)
                q = fc.find(s, 1.0, 0, 0); cal = p10(t, wl)
                f = cal / max(pt[q], 1e-6)
                # predictor A = Smartpick-style (RF rescaled by the one measurement)
                tA = np.maximum(pt * f, 0); cA = sp.est_cost(s, pe * f, pl)
                # predictor B = Ours (calibration time x share, Lambda part from RF, constant overhead)
                e = s.ec2_share.values * cal; l = lam_rf.predict(s[sp.cfg])
                tB = np.maximum(e, l) + over; cB = sp.est_cost(s, e, l)
                err.append(dict(function=wl, ec2_type=t, mape_smartpick=np.mean(np.abs(tA - w) / w) * 100,
                                mape_ours=np.mean(np.abs(tB - w) / w) * 100))
                tried = {name: [sp.bayes_search(X, tt, np.random.default_rng(1000 + sd)) for sd in range(SEEDS)]
                         for name, tt in (("A", tA), ("B", tB))}
                for eps in sp.EPS:
                    j = sp.oracle(w, c, eps)
                    sel = {}
                    for pname, tt, cc in (("smartpick", tA, cA), ("ours", tB, cB)):
                        key = "A" if pname == "smartpick" else "B"
                        sel[(pname, "ours")] = [fc.min_cost(tt, cc, eps)]
                        sel[(pname, "smartpick")] = [int(tr_[sp.eq4(tt[tr_], cc[tr_], eps)]) for tr_ in tried[key]]
                    for (pn, sn), ks in sel.items():
                        rows.append((pn, sn, eps, wl, t, np.mean([w[k] <= (1 + eps) * w.min() for k in ks]) * 100,
                                     np.mean([(c[k] / c[j] - 1) * 100 for k in ks])))
    r = pd.DataFrame(rows, columns=["predictor", "selector", "eps", "function", "ec2_type", "feasible", "regret"])
    os.makedirs(OUT, exist_ok=True)
    r.to_csv(f"{OUT}/fn_control_2x2_by_case.csv", index=False)
    rng = np.random.default_rng(0)
    def ci(v):
        v = np.asarray(v, float); b = [rng.choice(v, len(v)).mean() for _ in range(2000)]
        return f"{v.mean():.1f} [{np.percentile(b, 2.5):.1f}, {np.percentile(b, 97.5):.1f}]"
    out = []
    for (pn, sn, eps), d in r.groupby(["predictor", "selector", "eps"]):
        out.append(dict(predictor=pn, selector=sn, eps=eps, cases=len(d), feasible_pct_ci=ci(d.feasible), regret_pct_ci=ci(d.regret)))
    o = pd.DataFrame(out); o.to_csv(f"{OUT}/fn_control_2x2.csv", index=False)
    e = pd.DataFrame(err); e.to_csv(f"{OUT}/fn_control_2x2_time_error.csv", index=False)
    print(o.to_string(index=False))
    print("\nTime error of each predictor over all configurations (MAPE %, mean [95% CI] over 60 cases):")
    print("  smartpick (RF rescaled):", ci(e.mape_smartpick)); print("  ours (calibration x share):", ci(e.mape_ours))


if __name__ == "__main__":
    main()
