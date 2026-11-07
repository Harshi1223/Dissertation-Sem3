"""Error-triggered retraining for the Smartpick-style selector (online replay on the measured grid).

What follows Smartpick (Mohapatra and Oh, Middleware 2023): after a job runs, the observed time is
compared with the predicted time; when the relative error ("errorDifference") exceeds a trigger the
Random Forest is retrained, warm-started from the existing model, with the new observation included.
The paper gives no code and no trigger value, so the following are OUR choices, reported as such:
  * trigger = relative time error |pred - actual| / actual, tried at several thresholds (--thresholds);
  * warm start = scikit-learn warm_start: keep the existing trees and add --add-frac more trees fitted on
    the training set plus the new observation (weighted --new-weight, because one row among hundreds
    would otherwise have almost no effect);
  * one observation (the configuration that was run) is added per trigger.
Replay: for each held-out instance family, the model starts trained on the other families (as in
smartpick_style.py). The same held-out instance type then receives --jobs consecutive jobs. Each job: predict,
GP+PI search, Eq. 4 choice, compare with the measured grid. Regret is measured against the best in-budget
configuration (same definition as smartpick_style.py).
Run from the project root:
    python src/smartpick_retrain.py --quick                       (fast check: 100 squared-error trees)
    python src/smartpick_retrain.py --paper --glob "results/new/grid_t*_2026*.csv"   (1000 trees, MAE as the authors said)
"""
import argparse
import copy
import glob
import warnings
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
import smartpick_style as sp

warnings.filterwarnings("ignore")
TARGETS = ["wall", "ec2_t", "lam_t"]
EPS_STREAM = 0.25


def load(pattern):
    extra = glob.glob("results/new_v5/grid_v5_*.csv") if pattern.startswith("results/new/") else []
    files = [f for f in sorted(glob.glob(pattern) + extra) if "tokens" not in f]
    if not files:
        raise SystemExit("no grid files match " + pattern)
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    g = df.groupby(["ec2_type"] + sp.cfg, as_index=False).agg(
        wall=("wall_seconds", "mean"), cost=("total_cost_usd", "mean"),
        ec2_t=("ec2_part_seconds", "mean"), lam_t=("lambda_part_seconds", "mean"))
    g = g.merge(pd.read_csv("data/instance_features.csv"), on="ec2_type", how="left")
    assert g["mem_gib"].notna().all(), "instance type missing from instance_features.csv"
    g["family"] = g["ec2_type"].str.split(".").str[0]
    print("grid files:", len(files), "| instance types:", g["ec2_type"].nunique(), "| rows:", len(g))
    return g


def new_rf(paper, n, seed):
    kw = dict(n_estimators=n, random_state=seed, warm_start=True, n_jobs=-1)
    if paper:
        kw["criterion"] = "absolute_error"
    return RandomForestRegressor(**kw)


class Predictor:
    """Three Random Forests (total time, EC2-part time, Lambda-part time) that can be retrained."""
    def __init__(self, train, cols, n_trees, paper, seed, new_weight, add_frac):
        self.cols, self.n_trees, self.new_weight, self.add_frac = cols, n_trees, new_weight, add_frac
        self.X = train[cols].values.astype(float)
        self.Y = {y: train[y].values.astype(float) for y in TARGETS}
        self.w = np.ones(len(train))
        self.m = {y: new_rf(paper, n_trees, seed) for y in TARGETS}
        for y in TARGETS:
            self.m[y].fit(self.X, self.Y[y], sample_weight=self.w)
        self.retrains = 0

    def predict(self, s):
        X = s[self.cols].values.astype(float)
        return {y: self.m[y].predict(X) for y in TARGETS}

    def observe(self, row):
        self.X = np.vstack([self.X, row[self.cols].values.astype(float)])
        for y in TARGETS:
            self.Y[y] = np.append(self.Y[y], float(row[y]))
        self.w = np.append(self.w, self.new_weight)
        extra = max(1, int(self.n_trees * self.add_frac))
        for y in TARGETS:
            self.m[y].n_estimators += extra          # warm start: old trees kept, new trees added
            self.m[y].fit(self.X, self.Y[y], sample_weight=self.w)
        self.retrains += 1


def replay(g, cols, thresholds, n_jobs, seeds, n_trees, paper, new_weight, add_frac):
    rows = []
    for fam in sorted(g["family"].unique()):
        tr = g[g["family"] != fam]
        te = g[g["family"] == fam]
        for seed in range(seeds):
            base = Predictor(tr, cols, n_trees, paper, seed, new_weight, add_frac)
            for t in te["ec2_type"].unique():
                s = te[te["ec2_type"] == t].reset_index(drop=True)
                w, c = s["wall"].values, s["cost"].values
                Xc = s[cols].values.astype(float)
                j_or = sp.oracle(w, c, EPS_STREAM)
                for thr in thresholds:
                    P = copy.deepcopy(base)
                    rng = np.random.default_rng(seed)
                    for job in range(n_jobs):
                        pr = P.predict(s)
                        ec = sp.est_cost(s, pr["ec2_t"], pr["lam_t"])
                        tried = sp.bayes_search(Xc, pr["wall"], rng)
                        k = tried[sp.eq4(pr["wall"][tried], ec[tried], EPS_STREAM)]
                        err = abs(pr["wall"][k] - w[k]) / w[k]
                        over = max(0.0, w[k] / ((1 + EPS_STREAM) * w.min()) - 1) * 100
                        trig = thr is not None and err > thr
                        rows.append(dict(family=fam, ec2_type=t, seed=seed,
                                         trigger="none" if thr is None else thr, job=job + 1,
                                         wall_s=w[k], cost_regret_pct=(c[k] / c[j_or] - 1) * 100,
                                         overrun_pct=over, time_error_pct=err * 100,
                                         retrained=int(trig), searches=len(tried)))
                        if trig:
                            P.observe(s.iloc[k])
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glob", default="results/new/grid_*_2026*.csv")
    ap.add_argument("--thresholds", default="0.1,0.2,0.3")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--new-weight", type=float, default=20.0)
    ap.add_argument("--add-frac", type=float, default=0.25)
    ap.add_argument("--features", choices=("config", "hardware"), default="config")
    ap.add_argument("--paper", action="store_true", help="1000 trees, MAE criterion (authors' reply)")
    ap.add_argument("--quick", action="store_true", help="100 trees, squared error")
    ap.add_argument("--out", default="results/smartpick_retrain.csv")
    a = ap.parse_args()
    paper = a.paper and not a.quick
    n_trees = 1000 if paper else 100
    cols = sp.cfg if a.features == "config" else sp.HW
    thr = [None] + [float(x) for x in a.thresholds.split(",")]
    g = load(a.glob)
    r = replay(g, cols, thr, a.jobs, a.seeds, n_trees, paper, a.new_weight, a.add_frac)
    r.to_csv(a.out, index=False)
    r["phase"] = pd.cut(r["job"], [0, 1, 3, 10**6], labels=["job 1", "jobs 2-3", "jobs 4+"])
    print("\nMean over families, types and seeds. trigger = relative time-error threshold; 'none' = no retraining")
    print(r.groupby(["trigger", "phase"], observed=True)[["cost_regret_pct", "overrun_pct", "time_error_pct"]].mean().round(2).to_string())
    print("\nRetrains per 10 jobs:")
    print((r.groupby("trigger")["retrained"].mean() * 10).round(2).to_string())
    print("\nSpread of mean regret across seeds (5th-95th percentile of per-seed means), by trigger:")
    ps = r.groupby(["trigger", "seed"])["cost_regret_pct"].mean().reset_index()
    print(ps.groupby("trigger")["cost_regret_pct"].quantile([0.05, 0.5, 0.95]).unstack().round(2).to_string())


if __name__ == "__main__":
    main()