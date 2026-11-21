"""Startup-corrected calibration: the short run pays a fixed start-up cost (about 0.3 s) that scaling by 1/fraction inflates (the 10% run over-predicts by about 6%).
This variant subtracts a start-up constant a0 before scaling: cal = (c - a0)/frac + a0, with a0 = the median line intercept (5% and 25% runs) of the OTHER five functions (leave-one-function-out, so it is not tuned on the function being tested).

8.7  Does a SHORT calibration run (5/10/25% of the job, EC2 only, scaled up) work as well as a full EC2-only run?
Usage: python3 -I fn_cal_subset.py <data_dir> <cal_dir> [out_dir]    (cal_dir holds <type>/fn_cal_<pct>pct_<fn>.csv)
Same 'Ours' formula as fn_calibration.py k=1; only the calibration number changes:
  full = measured EC2-only wall of the whole job | p5/p10/p25 = partial run / fraction | two-point = line through p5 and p25.
Calibration cost = cost of the partial run(s) actually paid. Leave-one-family-out as before."""
import os, sys
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc
import smartpick_style as sp

CAL = sys.argv[2]
OUT = sys.argv[3] if len(sys.argv) > 3 else "."


def partial(t, fn, p):
    d = pd.read_csv(f"{CAL}/{t}/fn_cal_{p}pct_{fn}.csv").query("ec2_share==1.0")
    return d.wall_seconds.mean(), d.total_cost_usd.mean()


def a0_for(fn_out):
    v = []
    for f in fc.FNS:
        if f == fn_out: continue
        for t in sorted(os.listdir(CAL)):
            try:
                c5, c25 = partial(t, f, 5)[0], partial(t, f, 25)[0]
            except Exception:
                continue
            b = (c25 - c5) / 0.20; v.append(c5 - 0.05 * b)
    return float(np.median(v))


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
                full = s.iloc[fc.find(s, 1.0, 0, 0)]
                p5, p10, p25 = partial(t, wl, 5), partial(t, wl, 10), partial(t, wl, 25)
                two = p5[0] + (p25[0] - p5[0]) / 0.20 * 0.95
                a0 = a0_for(wl)
                variants = {"full run (100%)": (full["wall"], full["cost"]),
                            "25% run": (p25[0] / .25, p25[1]), "10% run": (p10[0] / .10, p10[1]),
                            "5% run": (p5[0] / .05, p5[1]), "5%+25% line": (two, p5[1] + p25[1]),
                            "25% run, start-up corrected": ((p25[0] - a0) / .25 + a0, p25[1]),
                            "10% run, start-up corrected": ((p10[0] - a0) / .10 + a0, p10[1]),
                            "5% run, start-up corrected": ((p5[0] - a0) / .05 + a0, p5[1])}
                for name, (cal, ccost) in variants.items():
                    e = s["ec2_share"].values * cal
                    tp, cp = np.maximum(e, lam0) + over, sp.est_cost(s, e, lam0)
                    for eps in sp.EPS:
                        p = fc.min_cost(tp, cp, eps); j = sp.oracle(w, c, eps)
                        rows.append(dict(function=wl, ec2_type=t, calibration=name, eps=eps, cal_err=(cal / full["wall"] - 1) * 100,
                                         feasible=float(w[p] <= (1 + eps) * w.min()) * 100, regret=(c[p] / c[j] - 1) * 100,
                                         cal_cost_pct=ccost / c[j] * 100, eff_N10=((c[p] + ccost / 10) / c[j] - 1) * 100))
    r = pd.DataFrame(rows); os.makedirs(OUT, exist_ok=True)
    r.to_csv(f"{OUT}/fn_cal_startup_by_case.csv", index=False)
    for eps in sp.EPS:
        d = r[r.eps == eps]
        print(f"\n=== eps {eps} (30 cases) ===")
        print(d.groupby("calibration", sort=False).agg(time_err_abs=("cal_err", lambda x: x.abs().mean()), feasible=("feasible", "mean"),
              regret=("regret", "mean"), cal_cost_pct_of_best=("cal_cost_pct", "mean"), eff_N10=("eff_N10", "mean")).round(1).to_string())
    r[r.eps.isin([0.25, 0.5, 1.0])].groupby(["calibration", "eps"], sort=False).agg(
        time_err_abs=("cal_err", lambda x: x.abs().mean()), feasible=("feasible", "mean"), regret=("regret", "mean"),
        cal_cost_pct_of_best=("cal_cost_pct", "mean"), eff_N10=("eff_N10", "mean")).round(2).to_csv(f"{OUT}/fn_cal_startup.csv")
main()
