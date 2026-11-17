"""Safety margin on the time bound for 'Ours' (one calibration run).   Usage: python3 -I fn_margin.py <data_dir> [out_dir]
The rule aims delta below the limit: it picks the cheapest configuration whose PREDICTED time is within
(1+eps)/(1+delta) of the predicted best. delta=0 is the original rule.
"""
import os, sys
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc
import smartpick_style as sp

OUT = sys.argv[2] if len(sys.argv) > 2 else "."
DELTAS = [0.0, 0.05, 0.10, 0.20, 0.30]


def main():
    g = fc.load()
    rows = []
    for wl in fc.FNS:
        gw = g[g.workload == wl].reset_index(drop=True)
        for fam in sorted(gw.family.unique()):
            tr, te = gw[gw.family != fam], gw[gw.family == fam].reset_index(drop=True)
            lam_rf = RandomForestRegressor(n_estimators=100, n_jobs=-1, random_state=0).fit(tr[sp.cfg], tr["lam_t"])
            over = (tr["wall"] - np.maximum(tr["ec2_t"], tr["lam_t"])).mean()
            for t in te["ec2_type"].unique():
                s = te[te.ec2_type == t].reset_index(drop=True)
                w, c = s["wall"].values, s["cost"].values
                cal = s[s.ec2_share == 1.0]["wall"].iloc[0]
                e = s["ec2_share"].values * cal
                l = lam_rf.predict(s[sp.cfg])
                tp, cp = np.maximum(e, l) + over, sp.est_cost(s, e, l)
                err = np.abs(tp - w) / w
                for eps in sp.EPS:
                    for d in DELTAS:
                        eff = max((1 + eps) / (1 + d) - 1, 0.0)
                        p = fc.min_cost(tp, cp, eff)
                        j = sp.oracle(w, c, eps)
                        rows.append(dict(function=wl, ec2_type=t, eps=eps, delta=d,
                                         feasible=float(w[p] <= (1 + eps) * w.min()) * 100,
                                         regret=(c[p] / c[j] - 1) * 100, time_err=err.mean() * 100))
    r = pd.DataFrame(rows)
    os.makedirs(OUT, exist_ok=True)
    r.to_csv(f"{OUT}/fn_margin_by_case.csv", index=False)
    print("mean |predicted - measured| time error of the formula: %.1f%% (over all candidates, 30 cases)\n" % r.time_err.mean())
    t = r.groupby(["eps", "delta"]).agg(feasible=("feasible", "mean"), regret=("regret", "mean")).round(1).unstack("delta")
    print(t.to_string())
    # leave-one-function-out choice of delta: best (feasible >= 95%, then lowest regret) on the other five functions
    print("\nleave-one-function-out: delta chosen on the other 5 functions, scored on the held-out one")
    for eps in sp.EPS:
        res = []
        for fn in fc.FNS:
            o = r[(r.eps == eps) & (r.function != fn)].groupby("delta").agg(f=("feasible", "mean"), rg=("regret", "mean"))
            ok = o[o.f >= 95]
            dsel = ok.rg.idxmin() if len(ok) else o.f.idxmax()
            h = r[(r.eps == eps) & (r.function == fn) & (r.delta == dsel)]
            res.append((h.feasible.mean(), h.regret.mean(), dsel))
        print(f"  eps {eps}: feasible {np.mean([x[0] for x in res]):.1f}%  regret {np.mean([x[1] for x in res]):.1f}%  deltas chosen {[x[2] for x in res]}")


main()
