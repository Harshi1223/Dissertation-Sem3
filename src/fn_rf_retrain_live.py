"""Row 10: retraining on LIVE runs (not a replay of grid data).  Run from the project root:

    python3 src/fn_rf_retrain_live.py

Setting: a random forest per function, trained on the 10-type grid (results/fn_raw/grid_10types_8fn, all 2-vCPU .large types),
is asked to predict the wall time of the pick the live tool made on c7i.2xlarge (8 vCPU, a type and size it has never seen).
Live runs: results/fn_raw/live_c7i2xlarge/*.json (hash-checked, 3 repeats per function, run in order r1, r2, r3).
After each job: compare predicted and measured wall time; if the relative error exceeds the trigger (0.10, our choice; the paper
gives none), retrain with warm start: keep the existing trees, add 25% more trees fitted on grid + live rows, live rows weighted 20.
Compared per job: (a) RF without retraining, (b) RF with retraining, (c) the live tool's own calibrated prediction (predicted_wall).
Features: ec2_share, lambda_slices, lambda_memory_mb, mem_gib, cpu_year, amd, burstable, price_hr and vcpus (vcpus is added here;
it is constant (2) in the grid, so the base model cannot use it until live rows arrive).
Limits (read before quoting): only gzip and pyaes exist in both the grid and the live runs (sortint and wcount have no grid), so
6 live runs; each function repeats ONE configuration three times, so after a retrain the next job's low error shows the model has
learned that configuration, not that it generalises. This demonstrates a real retraining step on live data; it does not measure
generalisation. Writes results/new_analysis/fn_rf_retrain_live.csv. Sensitivity: RETRAIN_WEIGHT=200 RETRAIN_ADD_FRAC=1.0 RETRAIN_OUT=fn_rf_retrain_live_strong.csv python3 src/fn_rf_retrain_live.py
"""
import glob
import json
import os
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RAW = os.path.join(ROOT, "results", "fn_raw")
OUT = os.path.join(ROOT, "results", "new_analysis")
FEATS = ["ec2_share", "lambda_slices", "lambda_memory_mb", "mem_gib", "cpu_year", "amd", "burstable", "price_hr", "vcpus"]
LIVE_HW = {"c7i.2xlarge": dict(mem_gib=16, cpu_year=2023, amd=0, burstable=0, price_hr=0.357, vcpus=8)}
TRIGGER, N_TREES, SEEDS = 0.10, 100, 10
NEW_W = float(os.environ.get("RETRAIN_WEIGHT", 20.0))      # weight of each live row (default 20)
ADD_FRAC = float(os.environ.get("RETRAIN_ADD_FRAC", 0.25))  # extra trees per retrain, as a share of 100 (default 0.25)
OUTNAME = os.environ.get("RETRAIN_OUT", "fn_rf_retrain_live.csv")


def grid(fn):
    feats = pd.read_csv(os.path.join(ROOT, "data", "instance_features.csv"))
    parts = [pd.read_csv(f) for f in glob.glob(os.path.join(RAW, "grid_10types_8fn", "*", f"fn_grid_{fn}.csv"))]
    d = pd.concat(parts, ignore_index=True)
    assert d.hash_ok.astype(str).eq("True").all()
    d = d.groupby(["ec2_type", "ec2_share", "lambda_slices", "lambda_memory_mb"], as_index=False).agg(
        wall=("wall_seconds", "mean"), price_hr=("ec2_price_usd_per_hour", "first"))
    d = d.merge(feats.drop(columns="price_hr"), on="ec2_type")
    d["vcpus"] = 2
    return d


def live(fn):
    out = []
    for f in sorted(glob.glob(os.path.join(RAW, "live_c7i2xlarge", f"{fn}_e0.25_r*.json"))):
        j = json.load(open(f))
        r = j["run"]
        assert r["hash_matches_expected"]
        row = dict(ec2_share=r["ec2_share"], lambda_slices=r["lambda_slices"], lambda_memory_mb=r["lambda_memory_mb"],
                   wall=r["wall_seconds"], tool_pred=j["predicted_wall"], rep=os.path.basename(f))
        row.update(LIVE_HW[r["ec2_type"]])
        out.append(row)
    return pd.DataFrame(out)


def run(fn, seed):
    g, lv = grid(fn), live(fn)
    X, y, w = g[FEATS].values.astype(float), g.wall.values.astype(float), np.ones(len(g))
    base = RandomForestRegressor(n_estimators=N_TREES, random_state=seed, warm_start=True, n_jobs=-1).fit(X, y, sample_weight=w)
    rt = RandomForestRegressor(n_estimators=N_TREES, random_state=seed, warm_start=True, n_jobs=-1).fit(X, y, sample_weight=w)
    rows, retr = [], 0
    for i, r in lv.iterrows():
        x = r[FEATS].values.astype(float).reshape(1, -1)
        pn, pr = base.predict(x)[0], rt.predict(x)[0]
        trig = abs(pr - r.wall) / r.wall > TRIGGER
        rows.append(dict(fn=fn, seed=seed, job=i + 1, measured_s=r.wall, rf_no_retrain_s=pn, rf_retrained_s=pr,
                         tool_calibrated_s=r.tool_pred, err_no_retrain_pct=abs(pn - r.wall) / r.wall * 100,
                         err_retrained_pct=abs(pr - r.wall) / r.wall * 100,
                         err_tool_pct=abs(r.tool_pred - r.wall) / r.wall * 100, retrained_after=int(trig)))
        if trig:
            X, y, w = np.vstack([X, x]), np.append(y, r.wall), np.append(w, NEW_W)
            rt.n_estimators += max(1, int(N_TREES * ADD_FRAC))
            rt.fit(X, y, sample_weight=w)
            retr += 1
    return rows


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for fn in ("gzip", "pyaes"):
        for s in range(SEEDS):
            rows += run(fn, s)
    r = pd.DataFrame(rows)
    r.to_csv(os.path.join(OUT, OUTNAME), index=False)
    t = r.groupby(["fn", "job"])[["measured_s", "rf_no_retrain_s", "rf_retrained_s", "tool_calibrated_s",
                                 "err_no_retrain_pct", "err_retrained_pct", "err_tool_pct", "retrained_after"]].mean().round(2)
    print(f"mean over {SEEDS} seeds; trigger {TRIGGER}; retrained_after = share of seeds that retrained after that job")
    print(t.to_string())


if __name__ == "__main__":
    main()
