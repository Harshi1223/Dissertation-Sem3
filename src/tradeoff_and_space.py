"""A2 trade-off curves + A5 restricted vs expanded search space + noise floor.
Run from the project root:  python src\\tradeoff_and_space.py
Writes results/figures/tradeoff_curves.png and results/tradeoff_curves.csv
"""
import glob
import os
import warnings
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestRegressor
import zlib
import smartpick_style as sp

warnings.filterwarnings("ignore")
EPSS = [0.0, 0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0]


def min_cost(t, c, eps):
    ok = np.where(t <= t.min() * (1 + eps))[0]
    return int(ok[np.argmin(c[ok])])


def tradeoff(g):
    rows = []
    for fam in sorted(g["family"].unique()):
        tr = g[g["family"] != fam]
        te = g[g["family"] == fam].reset_index(drop=True)
        fit = lambda cols, y: RandomForestRegressor(n_estimators=100, random_state=0).fit(tr[cols], tr[y])
        p = {n: tuple(fit(cols, y).predict(te[cols]) for y in ("wall", "ec2_t", "lam_t"))
             for n, cols in (("config", sp.cfg), ("hw", sp.HW))}
        lam_rf = fit(sp.cfg, "lam_t")
        over = (tr["wall"] - np.maximum(tr["ec2_t"], tr["lam_t"])).mean()
        e = te["ec2_share"].values * te["calib_ec2"].values
        l = lam_rf.predict(te[sp.cfg])
        p["formula"] = (np.maximum(e, l) + over, e, l)
        for t in te["ec2_type"].unique():
            idx = np.where(te["ec2_type"].values == t)[0]
            s = te.iloc[idx].reset_index(drop=True)
            w, c = s["wall"].values, s["cost"].values
            cfgp = tuple(a[idx] for a in p["config"])
            ec_c = sp.est_cost(s, cfgp[1], cfgp[2])
            tried = sp.bayes_search(s[sp.cfg].values.astype(float), cfgp[0], np.random.default_rng(zlib.crc32(t.encode())))
            for eps in EPSS:
                k = tried[sp.eq4(cfgp[0][tried], ec_c[tried], eps)]
                rows.append(("Smartpick as published (Eq. 4)", eps, t, w[k], c[k]))
                for name, key in (("hardware RF + min-cost rule", "hw"), ("formula (calibration) + min-cost rule", "formula")):
                    pt, pe, pl = (a[idx] for a in p[key])
                    k = min_cost(pt, sp.est_cost(s, pe, pl), eps)
                    rows.append((name, eps, t, w[k], c[k]))
                o = sp.oracle(w, c, eps)
                rows.append(("oracle (best in grid)", eps, t, w[o], c[o]))
    r = pd.DataFrame(rows, columns=["method", "eps", "type", "wall_s", "cost"])
    m = r.groupby(["method", "eps"])[["wall_s", "cost"]].mean().reset_index()
    m["cost_x1000"] = m["cost"] * 1000
    os.makedirs("results/figures", exist_ok=True)
    m.to_csv("results/tradeoff_curves.csv", index=False)
    fig, ax = plt.subplots(figsize=(7.5, 5))
    for name, d in m.groupby("method"):
        ax.plot(d.wall_s, d.cost_x1000, marker="o", ms=4, label=name, ls="--" if name.startswith("oracle") else "-")
    fixed = g.groupby("ec2_type")
    for (lab, sel), mk, col in zip((("all-EC2", (g.ec2_share == 1.0)),
                     ("all-Lambda (8 slices, 1769 MB)", (g.ec2_share == 0.0) & (g.lambda_slices == 8) & (g.lambda_memory_mb == 1769)),
                     ("50/50 (8 slices, 1769 MB)", (g.ec2_share == 0.5) & (g.lambda_slices == 8) & (g.lambda_memory_mb == 1769))),
                     ("s", "D", "^"), ("black", "dimgray", "darkgray")):
        ax.scatter(g[sel].wall.mean(), g[sel].cost.mean() * 1000, marker=mk, s=55, color=col, edgecolor="black", label=lab, zorder=3)
    ax.set_xscale("log")
    ax.set_xlabel("Mean completion time (s, log scale)")
    ax.set_ylabel("Mean cost per run (US$ x 1000)")
    ax.set_title("Cost-performance trade-off as the epsilon knob moves (held-out families)")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig("results/figures/tradeoff_curves.png", dpi=150)
    print("Trade-off curve (mean over held-out types), eps from 0 to 2:")
    print(m.pivot(index="eps", columns="method", values="cost_x1000").round(3).to_string())
    print("saved results/figures/tradeoff_curves.png")


def space(g):
    rng = np.random.default_rng(0)
    restricted = g[g["ec2_type"].str.startswith("t3.") & g["lambda_memory_mb"].isin([0, 2048])]
    targets = [8, 10, 15, 30]
    print("\nRQ5: best cost (US$ x 1000, mean over all measured types) among configurations finishing within T seconds")
    print("      restricted = t3 family only, Lambda 2048 MB (Smartpick setting)      expanded = all measured types, 5 Lambda sizes")
    out = []
    for T in targets:
        a = restricted.loc[restricted.wall <= T, "cost"].min() * 1000
        b = g.loc[g.wall <= T, "cost"].min() * 1000
        out.append((f"T <= {T}s", round(a, 3) if a == a else "none", round(b, 3) if b == b else "none"))
    print(pd.DataFrame(out, columns=["time target", "restricted best", "expanded best (any type)"]).to_string(index=False))
    print("\nSame evaluation budget (random search, mean best cost over 300 draws; 'miss' = no config met T):")
    rows = []
    for B in (25, 50, 100):
        for T in (10, 15):
            res = {}
            for name, pool in (("restricted", restricted), ("expanded", g)):
                best = []
                for _ in range(300):
                    s = pool.sample(min(B, len(pool)), random_state=int(rng.integers(1e9)))
                    ok = s[s.wall <= T]
                    best.append(ok["cost"].min() * 1000 if len(ok) else np.nan)
                best = np.array(best)
                res[name] = (np.nanmean(best) if (~np.isnan(best)).any() else np.nan, np.isnan(best).mean() * 100)
            rows.append((B, T, round(res["restricted"][0], 3), f"{res['restricted'][1]:.0f}%", round(res["expanded"][0], 3), f"{res['expanded'][1]:.0f}%"))
    print(pd.DataFrame(rows, columns=["budget", "T (s)", "restricted cost", "restricted miss", "expanded cost", "expanded miss"]).to_string(index=False))


def noise():
    files = sorted(glob.glob("results/new/grid_t3*_2026*.csv") + glob.glob("results/new/grid_[cmr]*_2026*.csv") + glob.glob("results/new_v5/grid_v5_*.csv"))
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    keys = ["ec2_type"] + sp.cfg
    grp = df.groupby(keys)["wall_seconds"].agg(["mean", "std", "count"]).reset_index()
    grp = grp[grp["count"] >= 2]
    grp["cv"] = grp["std"] / grp["mean"] * 100
    print("\nRun-to-run spread between the 2 repeats of the same configuration (coefficient of variation, %):")
    print(f"  median {grp.cv.median():.1f}%   mean {grp.cv.mean():.1f}%   90th percentile {grp.cv.quantile(0.9):.1f}%")
    by = grp.groupby(grp["lambda_slices"].gt(0).map({True: "has Lambda part", False: "all-EC2"}))["cv"].median().round(1)
    print("  median by kind:", by.to_dict())


def main():
    g = sp.load()
    a = g[g.ec2_share == 1.0].set_index("ec2_type")["wall"].rename("calib_ec2")
    g = g.join(a, on="ec2_type")
    tradeoff(g)
    space(g)
    noise()


if __name__ == "__main__":
    main()