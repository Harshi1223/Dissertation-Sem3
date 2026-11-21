"""Offline strengthening of the results (no AWS). Usage: python3 -I fn_extra_offline.py <data_dir> <paper_by_case.csv> <out_dir>
 A  SplitServe-style default allocation (2 VM : 16 Lambda executors -> EC2 share ~0.1, 8 slices, 1769 MB) against Ours and Lambda-only
 B  eps = 0 with a tolerance: share within 5% / 10% of the best time
 C  95% bootstrap intervals (over the 60 cases) for the headline numbers
 D  diminishing returns: best cost under the same time bound with 1, 2, 5, 10 EC2 types available
 E  measured profile per function (T_ec2, T_lam, share s*, spread across instance types)"""
import itertools, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc, smartpick_style as sp
fc.DATA = sys.argv[1]; P = pd.read_csv(sys.argv[2]); OUT = sys.argv[3]; os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(0)
g = fc.load(); MEM = 1769


def boot(v, n=3000):
    v = np.asarray(v, float); v = v[~np.isnan(v)]
    b = [rng.choice(v, len(v)).mean() for _ in range(n)]
    return f"{v.mean():.1f} [{np.percentile(b, 2.5):.1f}, {np.percentile(b, 97.5):.1f}]"

# ---- A
rowsA = []
for wl in fc.FNS:
    for t, s in g[g.workload == wl].groupby("ec2_type"):
        s = s.reset_index(drop=True); w, c = s.wall.values, s.cost.values
        kS, kL = fc.find(s, 0.1, 8, MEM), fc.find(s, 0.0, 8, MEM)
        for eps in (0.0, 0.25, 0.5, 1.0):
            j = sp.oracle(w, c, eps)
            rowsA.append((wl, t, eps, w[kS], c[kS] * 1000, float(w[kS] <= (1 + eps) * w.min()) * 100, (c[kS] / c[j] - 1) * 100,
                          (1 - w[kS] / w[kL]) * 100, (1 - c[kS] / c[kL]) * 100))
A = pd.DataFrame(rowsA, columns=["function", "ec2_type", "eps", "wall", "cost", "inside", "regret", "t_vs_lam", "c_vs_lam"])
A.to_csv(f"{OUT}/extra_A_splitserve_style_by_case.csv", index=False)
SA = A.groupby("eps")[["wall", "cost", "inside", "regret", "t_vs_lam", "c_vs_lam"]].mean().round(2); SA.to_csv(f"{OUT}/extra_A_splitserve_style.csv"); print("A SplitServe-style default share 0.1\n", SA.to_string())

# ---- B
z = P[P.eps == 0.0].copy()
B = z.groupby("method").apply(lambda d: pd.Series({"within_best_exact_%": (d.wall <= d.wbest + 1e-9).mean() * 100,
    "within_5%_%": (d.wall <= 1.05 * d.wbest).mean() * 100, "within_10%_%": (d.wall <= 1.10 * d.wbest).mean() * 100})).round(1)
B = B.loc[[m for m in ["Ours (10% run)", "Smartpick-style", "Cocoa (published)", "Fixed 50/50", "Lambda only", "EC2 only", "Best in grid"] if m in B.index]]
B.to_csv(f"{OUT}/extra_B_eps0_tolerance.csv"); print("\nB eps=0 tolerance\n", B.to_string())

# ---- C
rowsC = []
for m in ["Ours (10% run)", "Smartpick-style"]:
    for eps in (0.25, 0.5, 1.0):
        d = P[(P.method == m) & (P.eps == eps)]; rowsC.append((m, f"in bound, eps {eps}", boot(d.inside)))
    d = P[(P.method == m) & (P.eps == 0.0)]
    rowsC += [(m, "eps 0: time vs Lambda-only (% faster)", boot((1 - d.wall / d.wL) * 100)),
              (m, "eps 0: cost vs Lambda-only (% cheaper)", boot((1 - d.cost / d.cL) * 100)),
              (m, "eps 0: time vs EC2-only (% faster)", boot((1 - d.wall / d.wE) * 100))]
C = pd.DataFrame(rowsC, columns=["method", "metric", "mean [95% CI over cases]"]); C.to_csv(f"{OUT}/extra_C_confidence_intervals.csv", index=False); print("\nC\n", C.to_string(index=False))

# ---- D
types = sorted(g.ec2_type.unique()); rowsD = []
for wl in fc.FNS:
    d = g[g.workload == wl]; tbest = d.wall.min()
    for k in (1, 2, 5, 10):
        combos = list(itertools.combinations(types, k)); res = {0.25: [], 0.5: [], 1.0: []}; bt = []
        for cb in combos:
            sub = d[d.ec2_type.isin(cb)]; bt.append(sub.wall.min())
            for eps in res:
                ok = sub[sub.wall <= (1 + eps) * tbest]; res[eps].append(ok.cost.min() * 1000 if len(ok) else np.nan)
        rowsD.append(dict(function=wl, types_available=k, best_time=np.mean(bt), **{f"cost_eps{e}": np.nanmean(v) if not np.all(np.isnan(v)) else np.nan for e, v in res.items()},
                          **{f"feasible_eps{e}": 100 * np.mean(~np.isnan(v)) for e, v in res.items()}))
D = pd.DataFrame(rowsD); D.to_csv(f"{OUT}/extra_D_types_by_function.csv", index=False)
SD = D.groupby("types_available")[["best_time", "cost_eps0.25", "feasible_eps0.25", "cost_eps0.5", "feasible_eps0.5", "cost_eps1.0"]].mean().round(2)
SD.to_csv(f"{OUT}/extra_D_diminishing_returns.csv"); print("\nD diminishing returns (mean over 6 functions; cost x1000 USD)\n", SD.to_string())

# ---- E
rowsE = []
for wl in fc.FNS:
    d = g[g.workload == wl]
    te = d[d.ec2_share == 1.0].groupby("ec2_type").wall.mean(); tl = d[(d.ec2_share == 0.0) & (d.lambda_memory_mb == MEM)].wall.mean()
    rowsE.append((wl, te.mean(), te.std() / te.mean() * 100, tl, tl / (te.mean() + tl)))
E = pd.DataFrame(rowsE, columns=["function", "T_ec2_mean_s", "T_ec2_spread_across_types_%", "T_lambda_s", "balance_share_s*"]).round(2)
E.to_csv(f"{OUT}/extra_E_function_profile.csv", index=False); print("\nE profile\n", E.to_string(index=False))
