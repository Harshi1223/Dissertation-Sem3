"""A3 + A4: calibration-run features and a formula model, on held-out instance families.

Calibration run = two short measured runs on the NEW instance type:
  calib_ec2 : the all-EC2 configuration (share 1.0)
  calib_hyb : one small hybrid (share 0.1, 8 slices, 1769 MB)
Predictors compared (all choose with the same min-cost-within-time-bound rule over all 49 candidates):
  config only (Smartpick) | hardware specs | calibration run | specs + calibration | formula (calibration)
Scored on the 47 non-calibration configurations. Run from the project root:  python src\\calibration_eval.py
"""
import warnings
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
import smartpick_style as sp

warnings.filterwarnings("ignore")
N_BOOT = 3000
CAL = ["calib_ec2", "calib_hyb"]


def min_cost(t, c, eps):
    ok = np.where(t <= t.min() * (1 + eps))[0]
    return int(ok[np.argmin(c[ok])])


def main():
    g = sp.load()
    a = g[g.ec2_share == 1.0].set_index("ec2_type")["wall"].rename("calib_ec2")
    hyb = (g.ec2_share == 0.1) & (g.lambda_slices == 8) & (g.lambda_memory_mb == 1769)
    b = g[hyb].set_index("ec2_type")["wall"].rename("calib_hyb")
    g = g.join(a, on="ec2_type").join(b, on="ec2_type")
    assert g[CAL].notna().all().all(), "calibration configurations missing for some type"
    g["is_cal"] = ((g.ec2_share == 1.0) | hyb).values
    feats = {"config only (Smartpick)": sp.cfg, "hardware specs": sp.HW,
             "calibration run": sp.cfg + CAL, "specs + calibration": sp.HW + CAL}
    rng = np.random.default_rng(0)
    rows = []
    for fam in sorted(g["family"].unique()):
        tr = g[g["family"] != fam]
        te = g[g["family"] == fam].reset_index(drop=True)
        preds = {}
        for name, cols in feats.items():
            fit = lambda y: RandomForestRegressor(n_estimators=100, random_state=0).fit(tr[cols], tr[y])
            preds[name] = (fit("wall").predict(te[cols]), fit("ec2_t").predict(te[cols]), fit("lam_t").predict(te[cols]))
        # formula model: EC2 part scales with its share of the calibrated all-EC2 time;
        # Lambda part does not depend on the EC2 type, so it is learned from the other families.
        lam_rf = RandomForestRegressor(n_estimators=100, random_state=0).fit(tr[sp.cfg], tr["lam_t"])
        over = (tr["wall"] - np.maximum(tr["ec2_t"], tr["lam_t"])).mean()
        e = te["ec2_share"].values * te["calib_ec2"].values
        l = lam_rf.predict(te[sp.cfg])
        preds["formula (calibration)"] = (np.maximum(e, l) + over, e, l)
        for t in te["ec2_type"].unique():
            idx = np.where(te["ec2_type"].values == t)[0]
            s = te.iloc[idx].reset_index(drop=True)
            w, c = s["wall"].values, s["cost"].values
            keep = ~s["is_cal"].values
            for name, (pw, pe, pl) in preds.items():
                pt = pw[idx]
                ec = sp.est_cost(s, pe[idx], pl[idx])
                wm = (np.abs(pt - w)[keep] / w[keep]).mean() * 100
                for eps in sp.EPS:
                    k, o = min_cost(pt, ec, eps), sp.oracle(w, c, eps)
                    rows.append((name, eps, t, wm, w[k], c[k] * 1000,
                                 max(0.0, w[k] / ((1 + eps) * w.min()) - 1) * 100, (c[k] / c[o] - 1) * 100))
    r = pd.DataFrame(rows, columns=["method", "eps", "type", "time_err_pct", "wall_s", "cost_x1000", "overrun_pct", "regret_pct"])

    def ci(v):
        bs = [rng.choice(v, len(v)).mean() for _ in range(N_BOOT)]
        lo, hi = np.percentile(bs, [2.5, 97.5])
        return f"{v.mean():6.2f} [{lo:6.2f},{hi:6.2f}]"

    order = list(feats) + ["formula (calibration)"]
    d0 = r[r.eps == sp.EPS[0]]
    print("Time prediction error on held-out families (mean % [95% CI over types], 47 non-calibration configs):")
    for n in order:
        print(f"  {n:26s} {ci(d0[d0.method == n]['time_err_pct'].values)}")
    for eps in sp.EPS:
        print(f"\n=== min-cost rule, all candidates, eps = {eps} ===")
        out = []
        for n in order:
            d = r[(r.method == n) & (r.eps == eps)]
            out.append((n, ci(d.wall_s.values), ci(d.cost_x1000.values), ci(d.overrun_pct.values), ci(d.regret_pct.values)))
        print(pd.DataFrame(out, columns=["predictor", "wall_s", "cost_x1000", "overrun_%", "cost_regret_%"]).to_string(index=False))


if __name__ == "__main__":
    main()