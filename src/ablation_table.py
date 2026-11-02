"""2x2 ablation on held-out instance families, with bootstrap 95% CIs over held-out types.

Features : config only (Smartpick as published)  vs  config + hardware (our contribution)
Rule     : Eq. 4 of the Smartpick paper          vs  min predicted cost within the time bound
Plus one extra row: hardware + min-cost rule with exhaustive prediction (no search budget).
Run from the project root:  python src\\ablation_table.py
"""
import warnings
import zlib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
import smartpick_style as sp

warnings.filterwarnings("ignore")
N_BOOT = 3000


def min_cost(t, c, eps):
    ok = np.where(t <= t.min() * (1 + eps))[0]
    return int(ok[np.argmin(c[ok])])


FEATS = {"config": sp.cfg, "hardware": sp.HW}
METHODS = [  # name, features, rule, candidates
    ("1 Smartpick as published (config, Eq.4)", "config", "eq4", "searched"),
    ("2 hardware features, Eq.4", "hardware", "eq4", "searched"),
    ("3 config, min-cost rule", "config", "mincost", "searched"),
    ("4 hardware, min-cost rule", "hardware", "mincost", "searched"),
    ("5 hardware, min-cost, all candidates", "hardware", "mincost", "all"),
]


def main():
    g = sp.load()
    rng = np.random.default_rng(0)
    rows = []
    for fam in sorted(g["family"].unique()):
        tr = g[g["family"] != fam]
        te = g[g["family"] == fam].reset_index(drop=True)
        pred = {}
        for fname, cols in FEATS.items():
            fit = lambda y: RandomForestRegressor(n_estimators=100, random_state=0).fit(tr[cols], tr[y])
            pred[fname] = (fit("wall").predict(te[cols]), fit("ec2_t").predict(te[cols]), fit("lam_t").predict(te[cols]))
        for t in te["ec2_type"].unique():
            idx = np.where(te["ec2_type"].values == t)[0]
            s = te.iloc[idx].reset_index(drop=True)
            w, c = s["wall"].values, s["cost"].values
            per = {}
            for fname, cols in FEATS.items():
                pt, pe, pl = (a[idx] for a in pred[fname])
                ec = sp.est_cost(s, pe, pl)
                tried = sp.bayes_search(s[cols].values.astype(float), pt, np.random.default_rng(zlib.crc32(t.encode())))
                per[fname] = (pt, ec, tried)
            for name, fname, rule, cand in METHODS:
                pt, ec, tried = per[fname]
                pool = tried if cand == "searched" else np.arange(len(s))
                for eps in sp.EPS:
                    j = sp.eq4(pt[pool], ec[pool], eps) if rule == "eq4" else min_cost(pt[pool], ec[pool], eps)
                    k = pool[j]
                    o = sp.oracle(w, c, eps)
                    rows.append((name, eps, t, w[k], c[k] * 1000,
                                 max(0.0, w[k] / ((1 + eps) * w.min()) - 1) * 100,
                                 (c[k] / c[o] - 1) * 100))
    r = pd.DataFrame(rows, columns=["method", "eps", "type", "wall_s", "cost_x1000", "overrun_pct", "regret_pct"])

    def ci(v):
        b = [rng.choice(v, len(v)).mean() for _ in range(N_BOOT)]
        lo, hi = np.percentile(b, [2.5, 97.5])
        return f"{v.mean():6.2f} [{lo:6.2f},{hi:6.2f}]"

    for eps in sp.EPS:
        print(f"\n=== eps = {eps}  (mean [95% CI] over {r['type'].nunique()} held-out types) ===")
        out = []
        for name, *_ in METHODS:
            d = r[(r.method == name) & (r.eps == eps)]
            out.append((name, ci(d.wall_s.values), ci(d.cost_x1000.values), ci(d.overrun_pct.values), ci(d.regret_pct.values)))
        print(pd.DataFrame(out, columns=["method", "wall_s", "cost_x1000", "overrun_%", "cost_regret_%"]).to_string(index=False))
        a = r[(r.method == METHODS[0][0]) & (r.eps == eps)].sort_values("type")["cost_x1000"].values
        for name, *_ in METHODS[1:]:
            b_ = r[(r.method == name) & (r.eps == eps)].sort_values("type")["cost_x1000"].values
            print(f"  paired cost difference, method 1 minus [{name[:2]}]: {ci(a - b_)}  (positive = new method cheaper)")


if __name__ == "__main__":
    main()