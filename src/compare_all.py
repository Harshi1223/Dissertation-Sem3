"""Step 4.7: one comparison table on both workloads (grid setting). Run from the project root:  python src\\compare_all.py
Needs: results\\cocoa_rule.csv (python src\\cocoa_rule.py first), the skills and tokens grids, data\\instance_features.csv.

Rows (all pick ONE configuration per EC2 type, then we read its MEASURED time and cost from the grid):
  EC2 only | Lambda only (8 x 1769 MB) | fixed 50/50 (share .5, 8 x 1769 MB)     fixed splits, no model
  Smartpick-style      RF on config + GP/PI search + Eq. 4 (paper form)
  Cocoa (published)    Cocoa rule, 1.3x serverless slowdown, 60 s boot       (src\\cocoa_rule.py)
  Cocoa (warm)         same with boot = 0 (our EC2 workers are already running); sensitivity row only
  Ours                 formula model from 2 calibration runs + min-cost-within-time-bound rule
  Best in grid         oracle (knows every measured time)
Energy is the ESTIMATE from src\\energy_model.py. Held-out evaluation: leave one EC2 family out, within each workload.
SplitServe runs on Spark, not on this grid, so it is NOT in this table (see its own summary, printed at the end).
"""
import os
import warnings
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
import smartpick_style as sp
import energy_model as em

warnings.filterwarnings("ignore")
MEM = 1769


def min_cost(t, c, eps):
    ok = np.where(t <= t.min() * (1 + eps))[0]
    return int(ok[np.argmin(c[ok])])


def find(s, share, nsl, mem):
    q = (np.isclose(s.ec2_share, share)) & (s.lambda_slices == nsl) & (s.lambda_memory_mb == mem)
    return int(np.where(q.values)[0][0]) if q.any() else None


import os
N_SEEDS = int(os.environ.get("SMARTPICK_SEEDS", "10"))   # independent GP/PI searches per type


def main():
    g = em.add_energy(em.load())
    feats = pd.read_csv("data/instance_features.csv")
    g = g.merge(feats[["ec2_type", "cpu_year", "amd", "burstable", "price_hr"]], on="ec2_type", how="left")
    g["family"] = g["ec2_type"].str.split(".").str[0]
    cocoa = pd.read_csv("results/cocoa_rule.csv")
    rows = []
    for wl in ("skills", "tokens"):
        gw = g[g.workload == wl].reset_index(drop=True)
        picks = {}                                  # (method, eps, type) -> row index inside that type's frame
        types = {t: s.reset_index(drop=True) for t, s in gw.groupby("ec2_type")}
        for fam in sorted(gw.family.unique()):
            tr, te = gw[gw.family != fam], gw[gw.family == fam].reset_index(drop=True)
            fit = lambda y: RandomForestRegressor(n_estimators=int(os.environ.get("SMARTPICK_TREES", "100")), **({"criterion": "absolute_error"} if os.environ.get("SMARTPICK_CRIT") == "mae" else {}), n_jobs=-1, random_state=0).fit(tr[sp.cfg], tr[y])
            pt, pe, pl = (fit(y).predict(te[sp.cfg]) for y in ("wall", "ec2_t", "lam_t"))
            lam_rf = fit("lam_t")
            over = (tr["wall"] - np.maximum(tr["ec2_t"], tr["lam_t"])).mean()
            for t in te["ec2_type"].unique():
                idx = np.where(te["ec2_type"].values == t)[0]
                s = te.iloc[idx].reset_index(drop=True)
                cal = s[(s.ec2_share == 1.0)]["wall"].iloc[0]
                e = s["ec2_share"].values * cal
                l = lam_rf.predict(s[sp.cfg])
                t_formula = np.maximum(e, l) + over
                c_formula = sp.est_cost(s, e, l)
                c_sp = sp.est_cost(s, pe[idx], pl[idx])
                # The search starts from random points, so one draw is a noisy estimate of Smartpick's performance:
                # run N_SEEDS independent searches and report the mean over them (one entry per seed in the list).
                tried_all = [sp.bayes_search(s[sp.cfg].values.astype(float), pt[idx], np.random.default_rng(1000 + sd))
                             for sd in range(N_SEEDS)]
                for eps in sp.EPS:
                    picks[("Ours", eps, t)] = min_cost(t_formula, c_formula, eps)
                    picks[("Smartpick-style", eps, t)] = [int(tr_[sp.eq4(pt[idx][tr_], c_sp[tr_], eps)]) for tr_ in tried_all]
        for t, s in types.items():
            w, c = s["wall"].values, s["cost"].values
            fixed = {"EC2 only": find(s, 1.0, 0, 0), "Lambda only (8x1769)": find(s, 0.0, 8, MEM),
                     "Fixed 50/50 (8x1769)": find(s, 0.5, 8, MEM)}
            for eps in sp.EPS:
                for name, k in fixed.items():
                    picks[(name, eps, t)] = k
                ok = np.where(w <= (1 + eps) * w.min())[0]
                picks[("Best in grid", eps, t)] = int(ok[np.argmin(c[ok])])
                for var, label in (("published", "Cocoa (published)"), ("warm", "Cocoa (warm, sensitivity)")):
                    r = cocoa[(cocoa.workload == wl) & (cocoa.ec2_type == t) & (cocoa.variant == var) & (cocoa.eps == eps)]
                    if r.empty:
                        continue
                    r = r.iloc[0]
                    nsl = int(r.n_sl)
                    picks[(label, eps, t)] = find(s, 1.0, 0, 0) if nsl == 0 else find(s, float(r.share), nsl, MEM)
        for (name, eps, t), k in picks.items():
            if k is None:
                continue
            s = types[t]
            w, c = s["wall"].values, s["cost"].values
            ok = np.where(w <= (1 + eps) * w.min())[0]
            j = ok[np.argmin(c[ok])]
            ks = k if isinstance(k, list) else [k]          # Smartpick-style: one pick per search seed, averaged
            rows.append((wl, name, eps, t,
                         float(np.mean([w[x] for x in ks])), float(np.mean([c[x] * 1000 for x in ks])),
                         float(np.mean([s["energy_wh"].values[x] for x in ks])),
                         float(np.mean([max(0.0, w[x] / ((1 + eps) * w.min()) - 1) * 100 for x in ks])),
                         float(np.mean([(c[x] / c[j] - 1) * 100 for x in ks])),
                         # feasibility: a pick is feasible if its true time is within the bound (1 + eps) x best time.
                         # feasible_% = share of picks (over search seeds) that are feasible; regret_feasible = mean
                         # regret over the feasible picks only (empty when none is feasible)
                         float(np.mean([w[x] <= (1 + eps) * w.min() for x in ks]) * 100),
                         (float(np.mean([(c[x] / c[j] - 1) * 100 for x in ks if w[x] <= (1 + eps) * w.min()]))
                          if any(w[x] <= (1 + eps) * w.min() for x in ks) else float("nan"))))
    r = pd.DataFrame(rows, columns=["workload", "method", "eps", "ec2_type", "wall_s", "cost_x1000",
                                    "energy_wh_est", "overrun_%", "cost_regret_%", "feasible_%",
                                    "cost_regret_feasible_%"])
    OUT = os.environ.get("SMARTPICK_OUTDIR", "results")   # a separate folder keeps sensitivity runs from overwriting the main results
    os.makedirs(OUT, exist_ok=True)
    r.to_csv(f"{OUT}/comparison_by_type.csv", index=False)
    order = ["EC2 only", "Lambda only (8x1769)", "Fixed 50/50 (8x1769)", "Smartpick-style", "Cocoa (published)",
             "Cocoa (warm, sensitivity)", "Ours", "Best in grid"]
    m = r.groupby(["workload", "eps", "method"]).agg(
        types=("ec2_type", "count"), wall_s=("wall_s", "mean"), cost_x1000=("cost_x1000", "mean"),
        energy_wh_est=("energy_wh_est", "mean"), overrun=("overrun_%", "mean"), regret=("cost_regret_%", "mean"),
        regret_sd=("cost_regret_%", "std"), feasible=("feasible_%", "mean"),
        regret_feasible=("cost_regret_feasible_%", "mean")).round(3).reset_index()
    m["method"] = pd.Categorical(m["method"], order, ordered=True)
    m = m.sort_values(["workload", "eps", "method"])
    m.to_csv(f"{OUT}/comparison.csv", index=False)
    for (wl, eps), d in m.groupby(["workload", "eps"]):
        print(f"\n=== {wl}, eps = {eps} (mean over EC2 types; energy is an ESTIMATE) ===")
        print(d.drop(columns=["workload", "eps"]).to_string(index=False))
    for f in ("results/spark_summary.csv",):
        if os.path.exists(f):
            print("\nSplitServe on Spark (separate setting, not comparable row-by-row):  " + f)
            print(pd.read_csv(f).round(4).to_string(index=False))


if __name__ == "__main__":
    main()