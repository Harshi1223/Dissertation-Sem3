"""Row 4: random forest on CLUSTER-STATE features (the paper's feature type), fitted to our Spark runs.  Run from the project root:

    python3 src/spark_rf_clusterstate.py

Data: results/spark_runs.csv, the hash-verified rows (42 runs, 14 VM/Lambda mixes x 3 repeats; skill-count job, not SQL).
Features (cluster state): number of VM executors, number of Lambda executors, executors registered at start.
Note: executors registered = VM + Lambda in every run here, so the three features carry two independent numbers.
Target: Spark job time (job_s).  Evaluation: leave one MIX out (all 3 repeats of a mix are held out together), 14 folds.
Models: mean predictor; Amdahl-style linear fit on 1/executors; RF (paper settings: 1000 trees, absolute error) and RF (200 trees).
Intervals: bootstrap over the mixes (2000 resamples).  "interior" = mixes that are not at the edge of the grid
(a held-out edge mix needs extrapolation, which a random forest cannot do).
Limits: 42 runs, one job, one cluster. Not SQL.
Writes results/new_analysis/spark_rf_clusterstate.csv (per-run predictions) and spark_rf_clusterstate_summary.csv.
"""
import os
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "results", "new_analysis")
FEATS = ["vm", "lambda", "executors_registered"]


def load():
    d = pd.read_csv(os.path.join(ROOT, "results", "spark_runs.csv"))
    d = d[d.hash_ok.astype(str) == "True"].copy()
    d["mix"] = d["vm"].astype(str) + "+" + d["lambda"].astype(str)
    return d.reset_index(drop=True)


def predict(name, tr, te, seed=0):
    if name == "mean":
        return np.full(len(te), tr.job_s.mean())
    if name == "linear 1/executors":
        m = LinearRegression().fit(1.0 / tr[["executors_registered"]], tr.job_s)
        return m.predict(1.0 / te[["executors_registered"]])
    if name == "RF paper (1000 trees, MAE)":
        m = RandomForestRegressor(n_estimators=1000, criterion="absolute_error", random_state=seed, n_jobs=-1)
    else:
        m = RandomForestRegressor(n_estimators=200, random_state=seed, n_jobs=-1)
    return m.fit(tr[FEATS], tr.job_s).predict(te[FEATS])


def main():
    os.makedirs(OUT, exist_ok=True)
    d = load()
    names = ["mean", "linear 1/executors", "RF 200 trees", "RF paper (1000 trees, MAE)"]
    rows = []
    for mix in sorted(d.mix.unique()):
        te, tr = d[d.mix == mix], d[d.mix != mix]
        for nm in names:
            p = predict(nm, tr, te)
            for (_, r), pp in zip(te.iterrows(), p):
                rows.append(dict(mix=mix, model=nm, actual=r.job_s, pred=pp, ape=abs(pp - r.job_s) / r.job_s * 100))
    r = pd.DataFrame(rows)
    r.to_csv(os.path.join(OUT, "spark_rf_clusterstate.csv"), index=False)
    pm = r.groupby(["model", "mix"]).ape.mean().reset_index()
    # grid edge: smallest/largest Lambda count or VM count 0/2 with no other side to interpolate from
    edge = {"0+2", "0+16", "1+0", "1+16", "2+0", "2+16"}
    interior = sorted(set(d.mix.unique()) - edge)
    rng = np.random.default_rng(0)
    out = []
    for nm in names:
        for scope, mixes in (("all 14 mixes", sorted(d.mix.unique())), ("interior mixes", interior)):
            v = pm[(pm.model == nm)].set_index("mix").ape.loc[mixes].values
            bs = [rng.choice(v, len(v)).mean() for _ in range(2000)]
            out.append(dict(model=nm, scope=scope, n_mixes=len(v), mape_pct=round(v.mean(), 1),
                            ci95_low=round(np.percentile(bs, 2.5), 1), ci95_high=round(np.percentile(bs, 97.5), 1)))
    s = pd.DataFrame(out)
    s.to_csv(os.path.join(OUT, "spark_rf_clusterstate_summary.csv"), index=False)
    print("edge mixes excluded from 'interior':", sorted(edge))
    print(s.to_string(index=False))


if __name__ == "__main__":
    main()
