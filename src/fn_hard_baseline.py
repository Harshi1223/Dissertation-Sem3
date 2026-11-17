"""4.5  HARDER baselines (strongest fair versions of the two published methods), against Ours.
Usage: FN_LIST=... python3 -I fn_hard_baseline.py <data_dir> [out_dir]
  Smartpick + hardware features : same RF + GP/PI + Eq. 4 as Smartpick-style, but the RF also sees instance
                                  features (memory, AMD, burstable, price per hour) so it can predict unseen types.
  Cocoa (informed, warm)        : Cocoa's rule fed the MEASURED Lambda-only task time instead of 1.3 x VM time, no cold start.
  Cheapest-within-bound, hw RF  : our selection rule driven by the hardware-aware RF instead of the calibration formula.
Leave-one-family-out. cpu_year is left out (it was in the original feature list) because I do not have your instance table."""
import os, sys
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc
import smartpick_style as sp
import cocoa_rule as cr

OUT = sys.argv[2] if len(sys.argv) > 2 else "."
MEM_GIB = {"t3.large": 8, "t3a.large": 8, "c7i.large": 4, "c7a.large": 4, "m6i.large": 8,
           "c5.large": 4, "c6i.large": 4, "m5.large": 8, "m7i.large": 8, "r6i.large": 16}
HW2 = sp.cfg + ["mem_gib", "amd", "burstable", "price_hr"]
SEEDS = 5


def main():
    g = fc.load(); cr.NSL = [0, 8]
    g["mem_gib"] = g.ec2_type.map(MEM_GIB)
    g["amd"] = g.ec2_type.str.contains("a\\.").astype(int)
    g["burstable"] = g.ec2_type.str.startswith("t").astype(int)
    g["price_hr"] = g["price_hr"]
    shares = np.array(sorted(g.ec2_share.unique()))
    rows = []
    for wl in fc.FNS:
        gw = g[g.workload == wl].reset_index(drop=True)
        for fam in sorted(gw.family.unique()):
            tr, te = gw[gw.family != fam], gw[gw.family == fam].reset_index(drop=True)
            fit = lambda y: RandomForestRegressor(n_estimators=100, n_jobs=-1, random_state=0).fit(tr[HW2], tr[y])
            pt, pe, pl = (fit(y).predict(te[HW2]) for y in ("wall", "ec2_t", "lam_t"))
            for t in te.ec2_type.unique():
                idx = np.where(te.ec2_type.values == t)[0]
                s = te.iloc[idx].reset_index(drop=True); w, c = s.wall.values, s.cost.values
                ec = sp.est_cost(s, pe[idx], pl[idx])
                tried = [sp.bayes_search(s[sp.cfg].values.astype(float), pt[idx], np.random.default_rng(1000 + sd)) for sd in range(SEEDS)]
                vm = s[s.ec2_share == 1.0].iloc[0]
                lam = s[s.ec2_share == 0.0]; lam = lam[(lam.lambda_memory_mb == fc.MEM)].iloc[0]
                tvm = vm.wall * 2 / cr.NTASK; tsl = lam.wall * 8 / cr.NTASK
                for eps in sp.EPS:
                    j = sp.oracle(w, c, eps)
                    picks = {"Smartpick + hardware features": [int(tr_[sp.eq4(pt[idx][tr_], ec[tr_], eps)]) for tr_ in tried],
                             "Cheapest-within-bound, hardware RF": [fc.min_cost(pt[idx], ec, eps)]}
                    _, _, nsl, nvm, share = cr.choose(tvm, tsl, 0.0, vm.price_hr / 3600 / 2, cr.THRESH[eps])
                    sh = shares[np.argmin(abs(shares - share))]
                    picks["Cocoa (informed, warm)"] = [fc.find(s, 1.0, 0, 0) if (nsl == 0 or sh == 1.0) else fc.find(s, float(sh), 8, fc.MEM)]
                    for name, ks in picks.items():
                        feas = [w[k] <= (1 + eps) * w.min() for k in ks]
                        rows.append(dict(function=wl, ec2_type=t, method=name, eps=eps, feasible=np.mean(feas) * 100,
                                         regret=np.mean([(c[k] / c[j] - 1) * 100 for k in ks])))
    r = pd.DataFrame(rows); os.makedirs(OUT, exist_ok=True); r.to_csv(f"{OUT}/fn_hard_baseline_by_case.csv", index=False)
    base = pd.read_csv(f"{OUT}/fn_comparison_by_case.csv") if os.path.exists(f"{OUT}/fn_comparison_by_case.csv") else None
    t = r.groupby(["method", "eps"])[["feasible", "regret"]].mean().round(1).unstack()
    print(t.to_string()); t.to_csv(f"{OUT}/fn_hard_baseline.csv")
main()
