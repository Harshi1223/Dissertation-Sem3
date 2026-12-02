"""Method comparison on the six function workloads (same methods as compare_all.py, minus the energy estimate).

Usage: python3 -I fn_compare.py <data_dir> [out_dir]     (data_dir holds fn_results/ and fn_sweep/)
Candidates per EC2 type: EC2 only; shares 0.1/0.2/0.3/0.5 x {1769, 2048 MB} x 8 slices; Lambda only (share 0)
x {512, 1024, 1769, 2048, 3008 MB}. Lambda-only rows at 512/1024/3008 MB come from the sweep run (cost re-priced
for each EC2 type). Held-out evaluation: leave one EC2 family out, within each function.
"""
import glob, os, sys, warnings
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smartpick_style as sp
import cocoa_rule as cr

warnings.filterwarnings("ignore")
DATA = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else "."
N_SEEDS = int(os.environ.get("SMARTPICK_SEEDS", "10"))
MEM = 1769
FNS = os.environ.get("FN_LIST", "matmul_s,matmul_l,gzip,pyaes,s3xfer,thumb").split(",")


def load():
    grid = pd.concat([pd.read_csv(f) for f in glob.glob(f"{DATA}/fn_results/*/fn_grid_*.csv")], ignore_index=True)
    assert grid.hash_ok.astype(str).eq("True").all(), "a grid row failed the hash check"
    g = grid.groupby(["workload", "ec2_type", "ec2_share", "lambda_slices", "lambda_memory_mb"], as_index=False).agg(
        wall=("wall_seconds", "mean"), cost=("total_cost_usd", "mean"), ec2_t=("ec2_part_seconds", "mean"),
        lam_t=("lambda_part_seconds", "mean"), price_hr=("ec2_price_usd_per_hour", "first"))
    sw = pd.concat([pd.read_csv(f) for f in glob.glob(f"{DATA}/fn_sweep/fn_sweep_*.csv")], ignore_index=True)
    assert sw.hash_ok.astype(str).eq("True").all(), "a sweep row failed the hash check"
    sw = sw.groupby(["workload", "lambda_memory_mb"], as_index=False).agg(
        wall=("wall_seconds", "mean"), lam_t=("lambda_part_seconds", "mean"), lcost=("lambda_cost_usd", "mean"))
    price = g.groupby("ec2_type")["price_hr"].first()
    extra = []
    for _, r in sw.iterrows():
        for t, p in price.items():
            extra.append(dict(workload=r.workload, ec2_type=t, ec2_share=0.0, lambda_slices=8,
                              lambda_memory_mb=int(r.lambda_memory_mb), wall=r.wall, ec2_t=0.0, lam_t=r.lam_t,
                              price_hr=p, cost=r.wall / 3600 * p + r.lcost))
    g = pd.concat([g, pd.DataFrame(extra)], ignore_index=True)
    g["family"] = g["ec2_type"].str.split(".").str[0]
    return g


def min_cost(t, c, eps):
    ok = np.where(t <= t.min() * (1 + eps))[0]
    return int(ok[np.argmin(c[ok])])


def find(s, share, nsl, mem):
    q = np.isclose(s.ec2_share, share) & (s.lambda_slices == nsl) & (s.lambda_memory_mb == mem)
    return int(np.where(q.values)[0][0]) if q.any() else None


def main():
    g = load()
    cr.NSL = [0, 8]                                     # the function grid only has 8 slices
    shares = np.array(sorted(g.ec2_share.unique()))
    rows = []
    for wl in FNS:
        gw = g[g.workload == wl].reset_index(drop=True)
        types = {t: s.reset_index(drop=True) for t, s in gw.groupby("ec2_type")}
        picks = {}
        for fam in sorted(gw.family.unique()):
            tr, te = gw[gw.family != fam], gw[gw.family == fam].reset_index(drop=True)
            fit = lambda y: RandomForestRegressor(n_estimators=100, n_jobs=-1, random_state=0).fit(tr[sp.cfg], tr[y])
            pt, pe, pl = (fit(y).predict(te[sp.cfg]) for y in ("wall", "ec2_t", "lam_t"))
            lam_rf = fit("lam_t")
            over = (tr["wall"] - np.maximum(tr["ec2_t"], tr["lam_t"])).mean()
            for t in te["ec2_type"].unique():
                idx = np.where(te["ec2_type"].values == t)[0]
                s = te.iloc[idx].reset_index(drop=True)
                cal = s[s.ec2_share == 1.0]["wall"].iloc[0]          # the ONE calibration run used by the formula
                e = s["ec2_share"].values * cal
                l = lam_rf.predict(s[sp.cfg])
                t_formula, c_formula = np.maximum(e, l) + over, sp.est_cost(s, e, l)
                c_sp = sp.est_cost(s, pe[idx], pl[idx])
                tried_all = [sp.bayes_search(s[sp.cfg].values.astype(float), pt[idx], np.random.default_rng(1000 + sd))
                             for sd in range(N_SEEDS)]
                for eps in sp.EPS:
                    picks[("Ours", eps, t)] = min_cost(t_formula, c_formula, eps)
                    picks[("Smartpick-style", eps, t)] = [int(tr_[sp.eq4(pt[idx][tr_], c_sp[tr_], eps)]) for tr_ in tried_all]
        for t, s in types.items():
            w, c = s["wall"].values, s["cost"].values
            fixed = {"EC2 only": find(s, 1.0, 0, 0), "Lambda only (8x1769)": find(s, 0.0, 8, MEM),
                     "Fixed 50/50 (8x1769)": find(s, 0.5, 8, MEM)}
            vm = s[s.ec2_share == 1.0].iloc[0]
            tvm = vm.wall * 2 / cr.NTASK
            c_vm_w = vm.price_hr / 3600 / 2
            for eps in sp.EPS:
                for name, k in fixed.items():
                    picks[(name, eps, t)] = k
                picks[("Best in grid", eps, t)] = sp.oracle(w, c, eps)
                for label, tcold in (("Cocoa (published)", 60.0), ("Cocoa (warm, sensitivity)", 0.0)):
                    _, _, nsl, nvm, share = cr.choose(tvm, 1.3 * tvm, tcold, c_vm_w, cr.THRESH[eps])
                    sh = shares[np.argmin(abs(shares - share))]
                    if nsl == 0 or sh == 1.0:
                        k = find(s, 1.0, 0, 0)
                    else:
                        k = find(s, float(sh), 8, MEM)
                    picks[(label, eps, t)] = k
        for (name, eps, t), k in picks.items():
            s = types[t]
            w, c = s["wall"].values, s["cost"].values
            j = sp.oracle(w, c, eps)
            ks = k if isinstance(k, list) else [k]
            feas = [w[x] <= (1 + eps) * w.min() for x in ks]
            rows.append((wl, name, eps, t, np.mean([w[x] for x in ks]), np.mean([c[x] * 1000 for x in ks]),
                         np.mean([max(0.0, w[x] / ((1 + eps) * w.min()) - 1) * 100 for x in ks]),
                         np.mean([(c[x] / c[j] - 1) * 100 for x in ks]), np.mean(feas) * 100,
                         (np.mean([(c[x] / c[j] - 1) * 100 for x, f in zip(ks, feas) if f]) if any(feas) else np.nan)))
    r = pd.DataFrame(rows, columns=["function", "method", "eps", "ec2_type", "wall_s", "cost_x1000", "overrun_%",
                                    "cost_regret_%", "feasible_%", "cost_regret_feasible_%"])
    os.makedirs(OUT, exist_ok=True)
    r.to_csv(f"{OUT}/fn_comparison_by_case.csv", index=False)
    order = ["EC2 only", "Lambda only (8x1769)", "Fixed 50/50 (8x1769)", "Smartpick-style", "Cocoa (published)",
             "Cocoa (warm, sensitivity)", "Ours", "Best in grid"]
    rng = np.random.default_rng(0)

    def ci(v):
        v = np.asarray(v, float); v = v[~np.isnan(v)]
        b = [rng.choice(v, len(v)).mean() for _ in range(2000)]
        lo, hi = np.percentile(b, [2.5, 97.5])
        return f"{v.mean():6.1f} [{lo:5.1f},{hi:5.1f}]"

    out = []
    for eps in sp.EPS:
        for m in order:
            d = r[(r.method == m) & (r.eps == eps)]
            out.append((eps, m, len(d), d.wall_s.mean(), d.cost_x1000.mean(), d["feasible_%"].mean(),
                        d["cost_regret_%"].mean(), d["cost_regret_feasible_%"].mean(),
                        ci(d["feasible_%"]), ci(d["cost_regret_%"])))
    summ = pd.DataFrame(out, columns=["eps", "method", "cases", "wall_s", "cost_x1000", "feasible_%", "regret_%",
                                      "regret_feasible_%", "feasible_% [95% CI]", "regret_% [95% CI]"])
    summ.to_csv(f"{OUT}/fn_comparison.csv", index=False)
    for eps in sp.EPS:
        print(f"\n=== all 6 functions x 10 EC2 types (60 cases), eps = {eps} ===")
        print(summ[summ.eps == eps].drop(columns="eps").round(2).to_string(index=False))


if __name__ == "__main__":
    main()
