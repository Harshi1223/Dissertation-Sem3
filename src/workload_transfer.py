"""Second workload (word frequencies) versus the first (skill counting). Run from the project root:
    python src\\workload_transfer.py
Needs results\\v3\\grid_tokens_*.csv (4 instance types) and the skills grids used by smartpick_style.load().

Part 1  Does hybrid EC2 + Lambda still pay off on the short, memory-heavy job?
Part 2  Time prediction on the new workload for unseen instance families:
          skills model as is | skills model + 1 scale factor (2 calibration runs) |
          config-only RF on the new workload | hardware RF on the new workload | formula model (2 calibration runs)
Part 3  Which configuration each predictor picks (same min-cost-within-time-bound rule), against the best in the grid.
With only 4 instance types, intervals are wide: read the numbers as a check on the pattern, not as proof.
"""
import glob
import warnings
import zlib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
import smartpick_style as sp

warnings.filterwarnings("ignore")
N_BOOT = 3000


def load_tokens():
    files = sorted(glob.glob("results/new/grid_tokens_*_2026*.csv") + glob.glob("results/new_v5/grid_v5tokens_*.csv"))
    assert files, "no results/new/grid_tokens_*_2026*.csv found"
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    assert df["hash_ok"].astype(str).eq("True").all(), "a run failed its hash check"
    g = df.groupby(["ec2_type"] + sp.cfg, as_index=False).agg(
        wall=("wall_seconds", "mean"), cost=("total_cost_usd", "mean"),
        ec2_t=("ec2_part_seconds", "mean"), lam_t=("lambda_part_seconds", "mean"))
    g = g.merge(pd.read_csv("data/instance_features.csv"), on="ec2_type", how="left")
    g["family"] = g["ec2_type"].str.split(".").str[0]
    return g


def min_cost(t, c, eps):
    ok = np.where(t <= t.min() * (1 + eps))[0]
    return int(ok[np.argmin(c[ok])])


def ci(v, rng):
    v = np.asarray(v, float)
    b = [rng.choice(v, len(v)).mean() for _ in range(N_BOOT)]
    lo, hi = np.percentile(b, [2.5, 97.5])
    return f"{v.mean():7.2f} [{lo:7.2f},{hi:7.2f}]"


def main():
    rng = np.random.default_rng(0)
    sk, tk = sp.load(), load_tokens()
    types = sorted(tk["ec2_type"].unique())
    print(f"Word-frequency grid: {len(tk)} configurations over {len(types)} types: {types}\n")

    # ---- Part 1 ----
    print("PART 1  Does hybrid pay off? (mean over the 4 types)")
    rows = []
    for t in types:
        d, s = tk[tk.ec2_type == t], sk[sk.ec2_type == t]
        for name, g in (("word frequencies", d), ("skill counting", s)):
            e = g[g.ec2_share == 1.0].iloc[0]
            lam = g[(g.ec2_share == 0.0) & (g.lambda_slices == 8) & (g.lambda_memory_mb == 1769)].iloc[0]
            b = g.loc[g.wall.idxmin()]
            rows.append((name, t, e.wall, lam.wall, b.wall, e.wall / b.wall, b.cost / e.cost))
    p1 = pd.DataFrame(rows, columns=["workload", "type", "all_EC2_s", "all_Lambda_s", "fastest_s", "speedup_vs_EC2", "cost_x_vs_EC2"])
    print(p1.groupby("workload")[["all_EC2_s", "all_Lambda_s", "fastest_s", "speedup_vs_EC2", "cost_x_vs_EC2"]].mean().round(2).to_string())

    # ---- Part 2 + 3 ----
    for g in (tk, sk):
        a = g[g.ec2_share == 1.0].set_index("ec2_type")["wall"]
        g["calib_ec2"] = g["ec2_type"].map(a)
    hyb = (tk.ec2_share == 0.1) & (tk.lambda_slices == 8) & (tk.lambda_memory_mb == 1769)
    tk["is_cal"] = ((tk.ec2_share == 1.0) | hyb).values
    names = ["skills model as is", "skills model x scale (2 calibration runs)", "config-only RF (new workload)",
             "hardware RF (new workload)", "formula (2 calibration runs)"]
    err, pick = [], []
    for fam in sorted(tk["family"].unique()):
        tr_t = tk[tk["family"] != fam]
        te = tk[tk["family"] == fam].reset_index(drop=True)
        tr_s = sk[sk["family"] != fam]          # skills model never sees the held-out family
        P = {}
        fs = lambda y: RandomForestRegressor(n_estimators=100, random_state=0).fit(tr_s[sp.HW], tr_s[y])
        base = tuple(fs(y).predict(te[sp.HW]) for y in ("wall", "ec2_t", "lam_t"))
        P[names[0]] = base
        # scale factor: measured all-EC2 time of the NEW job over the skills model's all-EC2 prediction on that type
        sc = np.ones(len(te))
        for t in te["ec2_type"].unique():
            m = (te.ec2_type == t).values
            allec2 = m & (te.ec2_share == 1.0).values
            sc[m] = te.loc[allec2, "wall"].iloc[0] / base[0][allec2][0]
        P[names[1]] = tuple(b * sc for b in base)
        for nm, cols in ((names[2], sp.cfg), (names[3], sp.HW)):
            f = lambda y: RandomForestRegressor(n_estimators=100, random_state=0).fit(tr_t[cols], tr_t[y])
            P[nm] = tuple(f(y).predict(te[cols]) for y in ("wall", "ec2_t", "lam_t"))
        lam_rf = RandomForestRegressor(n_estimators=100, random_state=0).fit(tr_t[sp.cfg], tr_t["lam_t"])
        over = (tr_t["wall"] - np.maximum(tr_t["ec2_t"], tr_t["lam_t"])).mean()
        e = te["ec2_share"].values * te["calib_ec2"].values
        l = lam_rf.predict(te[sp.cfg])
        P[names[4]] = (np.maximum(e, l) + over, e, l)
        for t in te["ec2_type"].unique():
            idx = np.where(te["ec2_type"].values == t)[0]
            s = te.iloc[idx].reset_index(drop=True)
            w, c = s["wall"].values, s["cost"].values
            keep = ~s["is_cal"].values
            for nm in names:
                pw, pe, pl = (a[idx] for a in P[nm])
                err.append((nm, t, (np.abs(pw - w)[keep] / w[keep]).mean() * 100))
                ec = sp.est_cost(s, pe, pl)
                for eps in sp.EPS:
                    k, o = min_cost(pw, ec, eps), sp.oracle(w, c, eps)
                    pick.append((nm, eps, t, w[k], c[k] * 1000, max(0.0, w[k] / ((1 + eps) * w.min()) - 1) * 100, (c[k] / c[o] - 1) * 100))
            # Smartpick as published, trained on the new workload's other families
            pw, pe, pl = (a[idx] for a in P[names[2]])
            ec = sp.est_cost(s, pe, pl)
            tried = sp.bayes_search(s[sp.cfg].values.astype(float), pw, np.random.default_rng(zlib.crc32(t.encode())))
            for eps in sp.EPS:
                k, o = tried[sp.eq4(pw[tried], ec[tried], eps)], sp.oracle(w, c, eps)
                pick.append(("Smartpick as published (Eq. 4, searched)", eps, t, w[k], c[k] * 1000, max(0.0, w[k] / ((1 + eps) * w.min()) - 1) * 100, (c[k] / c[o] - 1) * 100))
    E = pd.DataFrame(err, columns=["method", "type", "err"])
    print("\nPART 2  Time prediction error on the NEW workload, unseen family (mean % [95% CI over 4 types], 47 non-calibration configs)")
    for nm in names:
        print(f"  {nm:44s} {ci(E[E.method == nm]['err'].values, rng)}")
    R = pd.DataFrame(pick, columns=["method", "eps", "type", "wall_s", "cost_x1000", "overrun_pct", "regret_pct"])
    order = names + ["Smartpick as published (Eq. 4, searched)"]
    print("\nPART 3  Configuration picked (mean over 4 types): time, cost, how far over the time bound, cost above the best in the grid")
    for eps in sp.EPS:
        print(f"\n  eps = {eps}")
        t = R[R.eps == eps].groupby("method")[["wall_s", "cost_x1000", "overrun_pct", "regret_pct"]].mean().reindex(order).round(2)
        print(t.to_string())
    fixed = []
    for t in types:
        d = tk[tk.ec2_type == t]
        for nm, m in (("all-EC2", d.ec2_share == 1.0), ("all-Lambda (8, 1769 MB)", (d.ec2_share == 0) & (d.lambda_slices == 8) & (d.lambda_memory_mb == 1769)),
                      ("50/50 (8, 1769 MB)", (d.ec2_share == 0.5) & (d.lambda_slices == 8) & (d.lambda_memory_mb == 1769))):
            fixed.append((nm, d[m].wall.iloc[0], d[m].cost.iloc[0] * 1000))
    print("\n  Fixed splits, for reference (mean over the 4 types):")
    print(pd.DataFrame(fixed, columns=["split", "wall_s", "cost_x1000"]).groupby("split").mean().round(2).to_string())
    R.to_csv("results/workload_transfer.csv", index=False)
    print("\nsaved results/workload_transfer.csv")


if __name__ == "__main__":
    main()