"""How many calibration runs does 'Ours' need, and what do they cost?   Usage: python3 -I fn_calibration.py <data_dir> [out_dir]
Calibration runs are measured on the target EC2 type (all taken from the measured grid):
  k=1 EC2 only | k=2 + hybrid share 0.1 | k=3 + hybrid share 0.3 | k=4 + Lambda only      (hybrid = 8 slices x 1769 MB)
k=1 is the formula in compare_all.py. For k>=2 the EC2 time is a straight line in the share through the measured
points, and the Lambda-time prediction is rescaled by the measured/predicted ratio on the calibration runs.
Effective cost per production run = cost of the picked configuration + calibration cost / N production runs.
"""
import os, sys
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc
import smartpick_style as sp

OUT = sys.argv[2] if len(sys.argv) > 2 else "."
CAL = [(1.0, 0, 0), (0.1, 8, 1769), (0.3, 8, 1769), (0.0, 8, 1769)]
NS = [1, 10, 100]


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
                lam0 = lam_rf.predict(s[sp.cfg])
                for k in range(1, 5):
                    idx = [fc.find(s, *x) for x in CAL[:k]]
                    cal = s.iloc[idx]
                    cal_cost, cal_time = cal["cost"].sum(), cal["wall"].sum()
                    if k == 1:
                        e = s["ec2_share"].values * cal["wall"].iloc[0]
                        l = lam0
                    else:
                        pts = cal[cal.ec2_share > 0]
                        b, a = np.polyfit(pts["ec2_share"], pts["ec2_t"], 1)
                        e = np.where(s["ec2_share"].values > 0, np.maximum(a + b * s["ec2_share"].values, 0), 0.0)
                        hy = cal[cal.lambda_slices > 0]
                        pl = lam_rf.predict(hy[sp.cfg])
                        l = lam0 * float(np.mean(hy["lam_t"].values / np.maximum(pl, 1e-6)))
                    tp, cp = np.maximum(e, l) + over, sp.est_cost(s, e, l)
                    for eps in sp.EPS:
                        p = fc.min_cost(tp, cp, eps)
                        j = sp.oracle(w, c, eps)
                        rec = dict(function=wl, ec2_type=t, k=k, eps=eps, feasible=float(w[p] <= (1 + eps) * w.min()) * 100,
                                   regret=(c[p] / c[j] - 1) * 100, cal_cost_vs_best=cal_cost / c[j] * 100,
                                   cal_time=cal_time, cal_time_vs_best=cal_time / w[j] * 100)
                        for n in NS:
                            rec[f"eff_regret_N{n}"] = ((c[p] + cal_cost / n) / c[j] - 1) * 100
                        rows.append(rec)
    r = pd.DataFrame(rows)
    os.makedirs(OUT, exist_ok=True)
    r.to_csv(f"{OUT}/fn_calibration_by_case.csv", index=False)
    sm = pd.read_csv(f"{OUT}/fn_comparison_by_case.csv")
    for eps in sp.EPS:
        d = r[r.eps == eps]
        t = d.groupby("k").agg(cases=("regret", "size"), feasible=("feasible", "mean"), regret=("regret", "mean"),
                               cal_cost_pct_of_best_run=("cal_cost_vs_best", "mean"), cal_time_s=("cal_time", "mean"),
                               eff_N1=("eff_regret_N1", "mean"), eff_N10=("eff_regret_N10", "mean"),
                               eff_N100=("eff_regret_N100", "mean")).round(1)
        print(f"\n=== calibration runs k, eps = {eps} (30 cases) ===")
        print(t.to_string())
        s2 = sm[(sm.method == "Smartpick-style") & (sm.eps == eps)]
        print(f"  Smartpick-style (no calibration run): feasible {s2['feasible_%'].mean():.1f}%, regret {s2['cost_regret_%'].mean():.1f}%")
    print("\nper-function feasibility (k=1, eps 0.25/0.5/1.0) and regret:")
    print(r[r.k == 1].groupby(["function", "eps"]).agg(feasible=("feasible", "mean"), regret=("regret", "mean")).round(1).unstack().to_string())


main()
