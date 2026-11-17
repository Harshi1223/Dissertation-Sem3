"""8.8/8.9 integrated workflow, replayed on the measured grid.
Steps: 1 catalogue lookup (known function? -> reuse its Lambda model; unknown -> use the nearest-neighbour model and mark 'unverified')
       2 calibrate (EC2-only run on the target type)   3 select (cheapest within (1+eps)*best predicted time)
       4 run the chosen config (replay = grid lookup)  5 compare predicted vs measured time; error > TOL -> 6 recalibrate:
       scale the Lambda part by measured/predicted from this run, select again, run again.
Held-out test of the unknown-function path: leave one FUNCTION out of the catalogue, all 10 EC2 types.
Usage: python3 -I fn_workflow.py <data_dir>"""
import os, sys, warnings
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc, smartpick_style as sp, cocoa_rule as cr
warnings.filterwarnings("ignore"); fc.DATA = sys.argv[1]; cr.NSL = [0, 8]
TOL, EPS = 0.15, 0.5
FNS = "matmul_s,matmul_l,gzip,pyaes,s3xfer,thumb,forkjob,nodejson".split(",")
g = fc.load()
HWF = sp.cfg + ["mem_gib", "cpu_year", "amd", "burstable", "price_hr"]
rows = []
for wl in FNS:
    tr = g[g.workload != wl]                                      # catalogue WITHOUT this function
    lam = RandomForestRegressor(n_estimators=100, n_jobs=-1, random_state=0).fit(tr[sp.cfg], tr.lam_t)
    over = (tr.wall - np.maximum(tr.ec2_t, tr.lam_t)).mean()
    gw = g[g.workload == wl]
    for t, s in gw.groupby("ec2_type"):
        s = s.reset_index(drop=True); w, c = s.wall.values, s.cost.values
        j = sp.oracle(w, c, EPS)
        cal = s[s.ec2_share == 1.0].wall.iloc[0]
        e = s.ec2_share.values * cal; l = lam.predict(s[sp.cfg])
        pred_t = np.maximum(e, l) + over; k0 = fc.min_cost(pred_t, sp.est_cost(s, e, l), EPS)
        err0 = abs(pred_t[k0] - w[k0]) / w[k0]
        k1, err1, rec = k0, err0, 0
        if err0 > TOL:                                            # step 5 -> 6
            rec = 1
            f = max(s.lam_t.values[k0], 1e-6) / max(l[k0], 1e-6) if s.ec2_share[k0] < 1 else 1.0
            l2 = l * f; pred2 = np.maximum(e, l2) + over
            k1 = fc.min_cost(pred2, sp.est_cost(s, e, l2), EPS); err1 = abs(pred2[k1] - w[k1]) / w[k1]
        # probe-first variant: a 10% Lambda probe (simulated from the measured Lambda-only 1769 MB row) fixes the Lambda scale up front
        q = np.where((s.ec2_share == 0) & (s.lambda_memory_mb == 1769))[0][0]
        fp = s.lam_t.values[q] / max(l[q], 1e-6); l3 = l * fp; p3 = np.maximum(e, l3) + over
        kp = fc.min_cost(p3, sp.est_cost(s, e, l3), EPS); errp = abs(p3[kp] - w[kp]) / w[kp]
        okp = w[kp] <= (1 + EPS) * w.min(); rp = (c[kp] / c[j] - 1) * 100
        ok = lambda k: w[k] <= (1 + EPS) * w.min()
        rows.append((wl, t, err0 * 100, err1 * 100, rec, ok(k0), ok(k1), (c[k0] / c[j] - 1) * 100, (c[k1] / c[j] - 1) * 100, errp * 100, okp, rp))
r = pd.DataFrame(rows, columns=["fn", "type", "err_before", "err_after", "recal", "inbound_before", "inbound_after", "regret_before", "regret_after", "err_probe", "inbound_probe", "regret_probe"])
r.to_csv("fn_workflow_by_case.csv", index=False)
print("cases:", len(r), "| recalibration triggered:", int(r.recal.sum()), f"({r.recal.mean()*100:.0f}%)")
print(r[["err_before", "err_after", "regret_before", "regret_after", "err_probe", "inbound_probe", "regret_probe"]].mean().round(2).to_string())
print("in time bound before/after/probe-first: %.1f%% / %.1f%% / %.1f%%" % (r.inbound_before.mean() * 100, r.inbound_after.mean() * 100, r.inbound_probe.mean()*100)); print(r[["err_probe","regret_probe"]].mean().round(2).to_string())
print(r.groupby("fn").agg(rec=("recal", "mean"), eb=("err_before", "mean"), ea=("err_after", "mean"), ib=("inbound_before", "mean"), ia=("inbound_after", "mean")).round(2))
