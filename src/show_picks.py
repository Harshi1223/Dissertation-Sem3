"""Print the configuration each method picks for one EC2 type, as --config lines for validate_paired.py.
Same models and selection rules as compare_all.py (leave-one-family-out RF, formula model, Smartpick-style search),
restricted to the family of the chosen type so it runs in about a minute.

  python src\\show_picks.py --type t3.large --eps 0.5 --workload skills
"""
import argparse
import os
import warnings
from collections import Counter

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

import energy_model as em
import smartpick_style as sp
from compare_all import min_cost, find, MEM

warnings.filterwarnings("ignore")
VERSION = {512: 1, 1024: 2, 1769: 3, 3008: 4, 2048: 5}


def line(label, s, k):
    r = s.iloc[k]
    sl, mem = int(r.lambda_slices), int(r.lambda_memory_mb)
    spec = "1:0:-" if r.ec2_share >= 1 else f"{r.ec2_share:g}:{sl}:{VERSION[mem]}"
    return f"--config {label}={spec}   # {r.ec2_type} share={r.ec2_share:g} slices={sl} mem={mem} grid wall={r.wall:.1f}s cost=${r.cost:.5f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--type", default="t3.large")
    ap.add_argument("--eps", type=float, default=0.5)
    ap.add_argument("--workload", default="skills")
    ap.add_argument("--seeds", type=int, default=10)
    a = ap.parse_args()

    g = em.add_energy(em.load())
    feats = pd.read_csv("data/instance_features.csv")
    g = g.merge(feats[["ec2_type", "cpu_year", "amd", "burstable", "price_hr"]], on="ec2_type", how="left")
    g["family"] = g["ec2_type"].str.split(".").str[0]
    gw = g[g.workload == a.workload].reset_index(drop=True)
    fam = a.type.split(".")[0]
    tr, te = gw[gw.family != fam], gw[gw.family == fam].reset_index(drop=True)
    fit = lambda y: RandomForestRegressor(n_estimators=int(os.environ.get("SMARTPICK_TREES", "100")),
                                          n_jobs=-1, random_state=0).fit(tr[sp.cfg], tr[y])
    pt, pe, pl = (fit(y).predict(te[sp.cfg]) for y in ("wall", "ec2_t", "lam_t"))
    lam_rf = fit("lam_t")
    over = (tr["wall"] - np.maximum(tr["ec2_t"], tr["lam_t"])).mean()
    idx = np.where(te["ec2_type"].values == a.type)[0]
    s = te.iloc[idx].reset_index(drop=True)
    cal = s[s.ec2_share == 1.0]["wall"].iloc[0]
    e = s["ec2_share"].values * cal
    l = lam_rf.predict(s[sp.cfg])
    t_formula = np.maximum(e, l) + over
    c_formula = sp.est_cost(s, e, l)
    c_sp = sp.est_cost(s, pe[idx], pl[idx])
    picks = {"ours": min_cost(t_formula, c_formula, a.eps)}
    tried = [sp.bayes_search(s[sp.cfg].values.astype(float), pt[idx], np.random.default_rng(1000 + sd))
             for sd in range(a.seeds)]
    sp_picks = [int(tr_[sp.eq4(pt[idx][tr_], c_sp[tr_], a.eps)]) for tr_ in tried]
    picks["sp_style"] = Counter(sp_picks).most_common(1)[0][0]
    picks["fixed50"] = find(s, 0.5, 8, MEM)
    picks["ec2_only"] = find(s, 1.0, 0, 0)
    picks["lambda_only"] = find(s, 0.0, 8, MEM)
    w, c = s["wall"].values, s["cost"].values
    ok = np.where(w <= (1 + a.eps) * w.min())[0]
    picks["best_grid"] = int(ok[np.argmin(c[ok])])
    print(f"{a.type}, {a.workload}, epsilon {a.eps}: picks (grid timings are measured on earlier sessions)\n")
    for lb, k in picks.items():
        print(line(lb, s, k))
    print("\nSmartpick-style picks across seeds:", dict(Counter(
        f"{s.iloc[k].ec2_share:g}:{int(s.iloc[k].lambda_slices)}:{int(s.iloc[k].lambda_memory_mb)}" for k in sp_picks)))


if __name__ == "__main__":
    main()
