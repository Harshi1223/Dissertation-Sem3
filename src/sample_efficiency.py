"""How many measured runs on the NEW instance type does a Random Forest need to match the formula model?

Formula model : 2 calibration runs (all-EC2 and one small hybrid) + Lambda behaviour learned from other families.
Random Forest : trained on k randomly chosen measured configurations of the new type itself (Smartpick's own
                setting: it is trained on runs of the system it will predict), with
  (a) only those k runs, config features  (Smartpick-style, per-type training)
  (b) those k runs plus all runs of the other families, config + hardware features
Score : time error (%) on the remaining non-calibration configurations, 20 random draws per type.
Run from the project root:  python src\\sample_efficiency.py
"""
import warnings
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
import smartpick_style as sp

warnings.filterwarnings("ignore")
KS = [3, 5, 10, 20, 30]
DRAWS, N_BOOT = 20, 3000


def main():
    g = sp.load()
    a = g[g.ec2_share == 1.0].set_index("ec2_type")["wall"].rename("calib_ec2")
    hyb = (g.ec2_share == 0.1) & (g.lambda_slices == 8) & (g.lambda_memory_mb == 1769)
    g = g.join(a, on="ec2_type")
    g["is_cal"] = ((g.ec2_share == 1.0) | hyb).values
    rng = np.random.default_rng(0)
    res = {}  # (method, k) -> list of per-type mean errors
    for t in sorted(g["ec2_type"].unique()):
        fam = t.split(".")[0]
        tr = g[g["family"] != fam]
        s = g[g["ec2_type"] == t].reset_index(drop=True)
        lam_rf = RandomForestRegressor(n_estimators=100, random_state=0).fit(tr[sp.cfg], tr["lam_t"])
        over = (tr["wall"] - np.maximum(tr["ec2_t"], tr["lam_t"])).mean()
        form = np.maximum(s["ec2_share"].values * s["calib_ec2"].values, lam_rf.predict(s[sp.cfg])) + over
        pool = np.where(~s["is_cal"].values)[0]
        errs = {}
        for _ in range(DRAWS):
            order = rng.permutation(pool)
            for k in KS:
                train, test = order[:k], order[k:]
                w = s["wall"].values[test]
                fm = (np.abs(form[test] - w) / w).mean() * 100
                errs.setdefault(("formula, 2 calibration runs", k), []).append(fm)
                ra = RandomForestRegressor(n_estimators=100, random_state=0).fit(s.iloc[train][sp.cfg], s["wall"].values[train])
                errs.setdefault(("RF on k runs of the new type", k), []).append(
                    (np.abs(ra.predict(s.iloc[test][sp.cfg]) - w) / w).mean() * 100)
                both = pd.concat([tr, s.iloc[train]])
                rb = RandomForestRegressor(n_estimators=100, random_state=0).fit(both[sp.HW], both["wall"])
                errs.setdefault(("RF on other families + k runs", k), []).append(
                    (np.abs(rb.predict(s.iloc[test][sp.HW]) - w) / w).mean() * 100)
        for key, v in errs.items():
            res.setdefault(key, []).append(np.mean(v))

    def ci(v):
        v = np.array(v)
        b = [rng.choice(v, len(v)).mean() for _ in range(N_BOOT)]
        lo, hi = np.percentile(b, [2.5, 97.5])
        return f"{v.mean():5.1f} [{lo:5.1f},{hi:5.1f}]"

    print("Time error % on unseen configurations of a new instance type (mean [95% CI over 10 types])")
    print(f"{'k measured runs of the new type':34s}" + "".join(f"{('k=' + str(k)):>20s}" for k in KS))
    for m in ["formula, 2 calibration runs", "RF on k runs of the new type", "RF on other families + k runs"]:
        print(f"{m:34s}" + "".join(f"{ci(res[(m, k)]):>20s}" for k in KS))
    print("\n(the formula model always uses only its 2 calibration runs, whatever k is)")


if __name__ == "__main__":
    main()