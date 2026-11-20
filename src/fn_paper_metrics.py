"""Metrics the Smartpick paper reports, computed for Smartpick-style and Ours on the same cases
(6 functions x 10 EC2 types = 60 cases, leave-one-family-out, Ours uses the 10% EC2-only calibration run).
 A  prediction accuracy (share of predictions within a tolerance of the measured time) and RMSE, over every candidate configuration
 B  time and cost against VM-only (EC2 only) and Lambda-only at eps = 0, plus Cocoa and fixed 50/50
 C  cost-performance curve over eps 0..1 (mean time and cost relative to the eps=0 best in grid)
Usage: python3 -I fn_paper_metrics.py <data_dir> <cal_dir> [out_dir]"""
import os, sys
import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fn_compare as fc, smartpick_style as sp, cocoa_rule as cr

CAL = sys.argv[2]; OUT = sys.argv[3] if len(sys.argv) > 3 else "."
EPSG = [round(0.1 * i, 1) for i in range(11)]
TOL_S = 10.0; MEM = 1769


def p10(t, fn):
    d = pd.read_csv(f"{CAL}/{t}/fn_cal_10pct_{fn}.csv").query("ec2_share==1.0")
    return d.wall_seconds.mean() / 0.10


def main():
    g = fc.load(); cr.NSL = [0, 8]; shares = np.array(sorted(g.ec2_share.unique()))
    acc, pk = [], []
    for wl in fc.FNS:
        gw = g[g.workload == wl].reset_index(drop=True)
        for fam in sorted(gw.family.unique()):
            tr, te = gw[gw.family != fam], gw[gw.family == fam].reset_index(drop=True)
            fit = lambda y: RandomForestRegressor(n_estimators=100, n_jobs=-1, random_state=0).fit(tr[sp.cfg], tr[y])
            pt, pe, pl = (fit(y).predict(te[sp.cfg]) for y in ("wall", "ec2_t", "lam_t"))
            lam_rf = fit("lam_t"); over = (tr["wall"] - np.maximum(tr["ec2_t"], tr["lam_t"])).mean()
            for t in te["ec2_type"].unique():
                idx = np.where(te["ec2_type"].values == t)[0]; s = te.iloc[idx].reset_index(drop=True)
                w, c = s["wall"].values, s["cost"].values
                cal = p10(t, wl); tf = np.maximum(s["ec2_share"].values * cal, lam_rf.predict(s[sp.cfg])) + over
                cf = sp.est_cost(s, s["ec2_share"].values * cal, lam_rf.predict(s[sp.cfg])); c_sp = sp.est_cost(s, pe[idx], pl[idx])
                ptt = pt[idx]
                for name, pred in (("Smartpick-style", ptt), ("Ours (10% run)", tf)):
                    for j in range(len(w)):
                        acc.append((wl, t, name, pred[j], w[j]))
                tried_all = [sp.bayes_search(s[sp.cfg].values.astype(float), ptt, np.random.default_rng(1000 + sd)) for sd in range(fc.N_SEEDS)]
                ok = lambda k: [k] if not isinstance(k, list) else k
                vm = s[s.ec2_share == 1.0].iloc[0]; tvm = vm.wall * 2 / cr.NTASK; c_vm_w = vm.price_hr / 3600 / 2
                kE, kL, kF = fc.find(s, 1.0, 0, 0), fc.find(s, 0.0, 8, MEM), fc.find(s, 0.5, 8, MEM)
                for eps in EPSG:
                    best = fc.sp.oracle(w, c, eps)
                    picks = {"Ours (10% run)": [fc.min_cost(tf, cf, eps)],
                             "Smartpick-style": [int(tr_[sp.eq4(ptt[tr_], c_sp[tr_], eps)]) for tr_ in tried_all],
                             "EC2 only": [kE], "Lambda only": [kL], "Fixed 50/50": [kF], "Best in grid": [best]}
                    _, _, nsl, nvm, share = cr.choose(tvm, 1.3 * tvm, 60.0, c_vm_w, 1 + eps)
                    sh = shares[np.argmin(abs(shares - share))]
                    picks["Cocoa (published)"] = [kE if (nsl == 0 or sh == 1.0) else fc.find(s, float(sh), 8, MEM)]
                    for m, ks in picks.items():
                        pk.append((wl, t, m, eps, np.mean([w[x] for x in ks]), np.mean([c[x] * 1000 for x in ks]),
                                   np.mean([w[x] <= (1 + eps) * w.min() for x in ks]) * 100,
                                   np.mean([abs(ptt[x] - w[x]) if m == "Smartpick-style" else abs(tf[x] - w[x]) for x in ks]) if m in ("Smartpick-style", "Ours (10% run)") else np.nan,
                                   w[kE], c[kE] * 1000, w[kL], c[kL] * 1000, w.min()))
    os.makedirs(OUT, exist_ok=True)
    a = pd.DataFrame(acc, columns=["function", "ec2_type", "method", "pred", "meas"]); a["err"] = a.pred - a.meas
    a["rel"] = a.err.abs() / a.meas
    A = a.groupby("method").apply(lambda d: pd.Series({"predictions": len(d), "within_10s_%": (d.err.abs() <= TOL_S).mean() * 100,
        "within_10%_%": (d.rel <= 0.10).mean() * 100, "within_15%_%": (d.rel <= 0.15).mean() * 100,
        "RMSE_s": np.sqrt((d.err ** 2).mean()), "MAE_s": d.err.abs().mean(), "mean_abs_%": d.rel.mean() * 100})).round(2)
    A.to_csv(f"{OUT}/paper_A_accuracy_rmse.csv")
    p = pd.DataFrame(pk, columns=["function", "ec2_type", "method", "eps", "wall", "cost", "inside", "abs_err", "wE", "cE", "wL", "cL", "wbest"])
    p.to_csv(f"{OUT}/paper_by_case.csv", index=False)
    z = p[p.eps == 0.0].copy()
    z["t_vs_vm_%"] = (1 - z.wall / z.wE) * 100; z["c_vs_vm_%"] = (1 - z.cost / z.cE) * 100
    z["t_vs_lam_%"] = (1 - z.wall / z.wL) * 100; z["c_vs_lam_%"] = (1 - z.cost / z.cL) * 100
    B = z.groupby("method")[["wall", "cost", "t_vs_vm_%", "c_vs_vm_%", "t_vs_lam_%", "c_vs_lam_%", "inside"]].mean().round(2)
    B.to_csv(f"{OUT}/paper_B_eps0_vs_vm_lambda.csv")
    ref = p[(p.eps == 0.0) & (p.method == "Best in grid")].set_index(["function", "ec2_type"])
    p = p.join(ref[["wall", "cost"]].rename(columns={"wall": "w0", "cost": "c0"}), on=["function", "ec2_type"])
    p["t_rel"] = p.wall / p.w0; p["c_rel"] = p.cost / p.c0
    C = p[p.method.isin(["Ours (10% run)", "Smartpick-style", "Best in grid", "Lambda only", "EC2 only", "Cocoa (published)"])].groupby(["method", "eps"])[["t_rel", "c_rel", "inside"]].mean().round(3)
    C.to_csv(f"{OUT}/paper_C_eps_curve.csv")
    print("A accuracy/RMSE\n", A.to_string()); print("\nB eps=0\n", B.to_string())
    print("\nC curve (time, cost relative to eps=0 best in grid)\n", C.unstack(0)[["t_rel", "c_rel"]].to_string())
main()
