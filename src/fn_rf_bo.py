"""8.4  Which part of Smartpick matters: RF alone, Bayesian search (BO) alone, or both (paper Eq. 3 ablation).
Usage: FN_LIST=... python3 -I fn_rf_bo.py <data_dir> [out_dir]
  RF only   : RF predicts time and cost for EVERY configuration; Eq. 4 on all of them (no search, no measured runs)
  BO only   : GP + PI search where every step is a MEASURED run of that configuration (10 search steps worth of real runs);
              Eq. 4 on the measured results
  RF + BO   : the paper's combination: GP + PI search driven by RF predictions (what 'Smartpick-style' is in fn_compare)
Same Eq. 4 and epsilon values everywhere. Leave-one-family-out for the RF. Also reports how many configurations each
method has to RUN (BO only) and RF accuracy (time MAPE)."""
import os, sys
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc
import smartpick_style as sp
OUT = sys.argv[2] if len(sys.argv) > 2 else "."
SEEDS = 5


def main():
    g = fc.load(); rows = []
    for wl in fc.FNS:
        gw = g[g.workload == wl].reset_index(drop=True)
        for fam in sorted(gw.family.unique()):
            tr, te = gw[gw.family != fam], gw[gw.family == fam].reset_index(drop=True)
            fit = lambda y: RandomForestRegressor(n_estimators=100, n_jobs=-1, random_state=0).fit(tr[sp.cfg], tr[y])
            pt, pe, pl = (fit(y).predict(te[sp.cfg]) for y in ("wall", "ec2_t", "lam_t"))
            for t in te.ec2_type.unique():
                idx = np.where(te.ec2_type.values == t)[0]
                s = te.iloc[idx].reset_index(drop=True); w, c = s.wall.values, s.cost.values
                X = s[sp.cfg].values.astype(float); ptt = pt[idx]; ec = sp.est_cost(s, pe[idx], pl[idx])
                mape = float(np.mean(np.abs(ptt - w) / w) * 100)
                bo_tried = [sp.bayes_search(X, w, np.random.default_rng(1000 + sd)) for sd in range(SEEDS)]       # real runs
                rfbo_tried = [sp.bayes_search(X, ptt, np.random.default_rng(1000 + sd)) for sd in range(SEEDS)]   # RF-guided
                for eps in sp.EPS:
                    j = sp.oracle(w, c, eps)
                    picks = {"RF only": ([sp.eq4(ptt, ec, eps)], [0]),
                             "BO only (real runs)": ([int(tr_[sp.eq4(w[tr_], c[tr_], eps)]) for tr_ in bo_tried], [len(x) for x in bo_tried]),
                             "RF + BO": ([int(tr_[sp.eq4(ptt[tr_], ec[tr_], eps)]) for tr_ in rfbo_tried], [0])}
                    for name, (ks, nruns) in picks.items():
                        feas = [w[k] <= (1 + eps) * w.min() for k in ks]
                        rows.append(dict(function=wl, ec2_type=t, method=name, eps=eps, feasible=np.mean(feas) * 100,
                                         regret=np.mean([(c[k] / c[j] - 1) * 100 for k in ks]), runs_needed=np.mean(nruns), time_mape=mape))
    r = pd.DataFrame(rows); os.makedirs(OUT, exist_ok=True); r.to_csv(f"{OUT}/fn_rf_bo_by_case.csv", index=False)
    t = r.groupby(["method", "eps"]).agg(feasible=("feasible", "mean"), regret=("regret", "mean"), runs_needed=("runs_needed", "mean")).round(1).unstack()
    print(t.to_string()); t.to_csv(f"{OUT}/fn_rf_bo.csv")
    print("RF time MAPE %, mean:", round(r.time_mape.mean(), 1), "| by function:", r.groupby("function").time_mape.mean().round(1).to_dict())


main()
